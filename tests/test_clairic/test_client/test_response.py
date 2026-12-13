"""Parsing responses: answers, typed errors and the invalid-answer warning."""

import datetime as dt
import warnings
from typing import Any

import httpx2
import pytest
from helpers import (
    INVOICE_STATE,
    InvoiceExtraction,
    Recorder,
    make_client,
)
from pydantic import BaseModel, Field

from clairic import (
    APIError,
    AuthenticationError,
    ClairicInvalidAnswerWarning,
    ContextWindowExceededError,
    DateAnswer,
    InvalidRequestError,
    ListAnswer,
    NumberAnswer,
    SourceOnlyAnswer,
    TextAnswer,
)


def test_extract_returns_typed_answers_and_metadata() -> None:
    """Should return the answers in the model with usage and request id."""

    recorder = Recorder("model_full_name")

    class Total(BaseModel):
        total: NumberAnswer[float]

    result = make_client(recorder).extract("Total $10.", Total)

    assert result.data.total.value == 10
    assert result.usage.input_tokens == 110
    assert result.truncated is False
    assert result.model == "clairic-27b"
    assert result.request_id == "c1cd5186-e636-4f83-8586-120b1d156001"


def test_extract_accepts_list_items_without_a_span() -> None:
    """Should return a text list whose repeated items have no span instead of failing."""

    recorder = Recorder("list_repeated_items")

    class Attendees(BaseModel):
        attendees: ListAnswer[str] = Field(description="Everyone who attended")

    result = make_client(recorder).extract("Meeting notes.", Attendees)

    assert result.data.attendees.value == ["Alice", "Bob", "Carol"]
    assert result.data.attendees.spans is not None
    assert result.data.attendees.spans[0] is None


@pytest.mark.parametrize(
    ("fixture", "error_type", "status_code", "code", "has_request_id"),
    [
        ("err_bad_token", AuthenticationError, 401, 10000, False),
        ("err_bad_account", AuthenticationError, 401, 10000, False),
        ("err_bad_type", InvalidRequestError, 400, 5006, True),
        ("err_list_no_items", InvalidRequestError, 422, 3030, True),
        ("err_malformed_json", InvalidRequestError, 400, 6003, False),
        ("trunc_70k", ContextWindowExceededError, 413, 5021, True),
    ],
)
def test_error_responses_raise_typed_errors(
    fixture: str,
    error_type: type[APIError],
    status_code: int,
    code: int,
    has_request_id: bool,
) -> None:
    """Should map each recorded Cloudflare error to its exception with code and request id."""

    recorder = Recorder(fixture)
    expected_message = recorder.body["errors"][0]["message"]  # type: ignore[index]

    with pytest.raises(error_type) as raised:
        make_client(recorder).extract(INVOICE_STATE, InvoiceExtraction)

    error = raised.value
    assert error.status_code == status_code
    assert error.code == code
    assert error.message == expected_message
    assert (error.request_id is not None) is has_request_id


def test_unknown_error_status_raises_api_error() -> None:
    """Should raise the base APIError for statuses without a dedicated exception."""

    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            503, json={"success": False, "errors": [{"code": 7000, "message": "Unavailable"}]}
        )

    with pytest.raises(APIError) as raised:
        make_client(handler).extract(INVOICE_STATE, InvoiceExtraction)

    assert type(raised.value) is APIError
    assert raised.value.code == 7000


def test_non_json_response_raises_api_error() -> None:
    """Should raise APIError carrying the body when the response is not JSON."""

    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(502, text="<html>Bad gateway</html>")

    with pytest.raises(APIError, match="Bad gateway"):
        make_client(handler).extract(INVOICE_STATE, InvoiceExtraction)


@pytest.mark.parametrize("result", [None, {}])
def test_successful_response_without_a_clairic_result_raises_api_error(
    result: dict[str, Any] | None,
) -> None:
    """Should raise APIError when a successful response carries no Clairic result."""

    def drop_result(body: dict[str, Any]) -> None:
        body["result"] = result

    with pytest.raises(APIError, match="Unexpected response from Cloudflare"):
        make_client(Recorder("invoice", drop_result)).extract(INVOICE_STATE, InvoiceExtraction)


def test_answers_that_do_not_fit_the_model_raise_api_error() -> None:
    """Should raise APIError naming the model when an answer does not validate."""

    class WholeTotal(BaseModel):
        amount_with_tax: NumberAnswer[int]

    with pytest.raises(APIError, match="WholeTotal"):
        make_client(Recorder("types_present")).extract("Total $140.39", WholeTotal)


class Report(BaseModel):
    budget: NumberAnswer[float] = Field(description="The budget")
    due: DateAnswer = Field(description="When the report is due")
    owner: TextAnswer = Field(description="Who will send the report")


def test_invalid_answers_emit_a_warning_naming_them() -> None:
    """Should warn, pointing at the caller, naming the answers Clairic marks invalid.

    Recorded in truncated_invalid_answers: two source-only fields read "1,200 EUR" and "Friday",
    which Clairic could not normalize, so it reported truncated: true.
    """

    with pytest.warns(
        ClairicInvalidAnswerWarning, match="2 invalid or incomplete answers: budget, due"
    ) as caught:
        result = make_client(Recorder("truncated_invalid_answers")).extract(
            "Meeting notes.", Report
        )

    assert result.truncated is True
    assert result.data.budget.value is None
    assert result.data.owner.value == "Alice"
    assert caught[0].filename == __file__


def test_invalid_source_only_answers_are_named_in_the_warning() -> None:
    """Should name invalid source-only fields when they set truncated (source_only_invalid)."""

    class Budget(BaseModel):
        budget: SourceOnlyAnswer[float] = Field(description="The budget")
        due: SourceOnlyAnswer[dt.date] = Field(description="When the report is due")

    with pytest.warns(
        ClairicInvalidAnswerWarning, match="2 invalid or incomplete answers: budget, due"
    ):
        result = make_client(Recorder("source_only_invalid")).extract("Budget notes.", Budget)

    assert result.data.budget.failure_reason == "invalid_printed_number"


def test_truncated_result_without_invalid_answers_still_warns() -> None:
    """Should warn with a generic message when no answer is marked invalid."""

    def truncate(body: dict[str, Any]) -> None:
        body["result"]["truncated"] = True

    with pytest.warns(ClairicInvalidAnswerWarning, match="reported truncated: true"):
        make_client(Recorder("invoice", truncate)).extract(INVOICE_STATE, InvoiceExtraction)


def test_untruncated_result_emits_no_warning() -> None:
    """Should not warn on a complete result."""

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        make_client(Recorder("invoice")).extract(INVOICE_STATE, InvoiceExtraction)
