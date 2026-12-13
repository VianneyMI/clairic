"""The sync and async clients: transport errors, lifecycle and async extraction."""

import httpx2
import pytest
from helpers import (
    ACCOUNT_ID,
    INVOICE_STATE,
    TOKEN,
    InvoiceExtraction,
    Recorder,
    make_async_client,
    make_client,
)
from pydantic import BaseModel, Field

from clairic import (
    APIConnectionError,
    APITimeoutError,
    Clairic,
    ClairicInvalidAnswerWarning,
    DateAnswer,
    InvalidRequestError,
    NumberAnswer,
    TextAnswer,
)


class Report(BaseModel):
    budget: NumberAnswer[float] = Field(description="The budget")
    due: DateAnswer = Field(description="When the report is due")
    owner: TextAnswer = Field(description="Who will send the report")


def test_timeout_raises_api_timeout_error() -> None:
    """Should raise APITimeoutError when Cloudflare does not answer in time."""

    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("timed out", request=request)

    with pytest.raises(APITimeoutError):
        make_client(handler).extract(INVOICE_STATE, InvoiceExtraction)


def test_connection_failure_raises_api_connection_error() -> None:
    """Should raise APIConnectionError when Cloudflare cannot be reached."""

    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused", request=request)

    with pytest.raises(APIConnectionError):
        make_client(handler).extract(INVOICE_STATE, InvoiceExtraction)


def test_repr_does_not_reveal_the_token() -> None:
    """Should leave the API token out of the client representation."""

    client = Clairic(account_id=ACCOUNT_ID, api_token=TOKEN)

    assert TOKEN not in repr(client)
    client.close()


def test_context_manager_closes_an_owned_httpmake_client() -> None:
    """Should close the HTTP client it created, and leave a passed-in one open."""

    with Clairic(account_id=ACCOUNT_ID, api_token=TOKEN) as owned:
        pass
    passed_in = httpx2.Client()
    with Clairic(account_id=ACCOUNT_ID, api_token=TOKEN, http_client=passed_in):
        pass

    assert owned._http_client.is_closed  # pyright: ignore[reportPrivateUsage]
    assert not passed_in.is_closed
    passed_in.close()


@pytest.mark.anyio
async def test_async_extract_returns_typed_answers() -> None:
    """Should extract with the async client like with the sync one."""

    recorder = Recorder("invoice")

    async with make_async_client(recorder) as client:
        result = await client.extract(INVOICE_STATE, InvoiceExtraction)

    assert result.data.invoice_number.value == "INV-2291"
    assert result.data.days_to_pay.p90 == 41
    assert len(recorder.requests) == 1


@pytest.mark.anyio
async def test_async_error_responses_raise_typed_errors() -> None:
    """Should map errors with the async client like with the sync one."""

    async with make_async_client(Recorder("err_list_no_items")) as client:
        with pytest.raises(InvalidRequestError) as raised:
            await client.extract(INVOICE_STATE, InvoiceExtraction)

    assert raised.value.code == 3030


@pytest.mark.anyio
async def test_async_timeout_raises_api_timeout_error() -> None:
    """Should raise APITimeoutError with the async client."""

    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("timed out", request=request)

    async with make_async_client(handler) as client:
        with pytest.raises(APITimeoutError):
            await client.extract(INVOICE_STATE, InvoiceExtraction)


@pytest.mark.anyio
async def test_async_invalid_answers_emit_a_warning() -> None:
    """Should warn, pointing at the caller, with the async client."""

    async with make_async_client(Recorder("truncated_invalid_answers")) as client:
        with pytest.warns(ClairicInvalidAnswerWarning, match="budget, due") as caught:
            await client.extract("Meeting notes.", Report)

    assert caught[0].filename == __file__
