"""Building the request: credentials, endpoint, headers and body."""

import datetime as dt
import json

import httpx2
import pytest
from helpers import (
    ACCOUNT_ID,
    INVOICE_STATE,
    TOKEN,
    URL,
    InvoiceExtraction,
    Recorder,
    make_client,
)
from pydantic import BaseModel
from recorded import load

from clairic import (
    Clairic,
    ClairicConfigurationError,
    ModelDefinitionError,
)


def test_extract_sends_the_documented_request() -> None:
    """Should post the model, state and compiled fields with bearer authentication."""

    recorder = Recorder("invoice")

    make_client(recorder).extract(
        INVOICE_STATE, InvoiceExtraction, reference_date=dt.date(2026, 9, 2)
    )

    (request,) = recorder.requests
    expected = load("invoice")["request"]
    assert isinstance(expected, dict)
    assert str(request.url) == URL
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["User-Agent"].startswith("clairic-python/")
    assert json.loads(request.content) == {**expected, "reference_date": "2026-09-02"}


def test_datetime_reference_date_is_sent_as_a_date() -> None:
    """Should send only the date part of a datetime reference date."""

    recorder = Recorder("invoice")

    make_client(recorder).extract(
        INVOICE_STATE, InvoiceExtraction, reference_date=dt.datetime(2026, 9, 2, 15, 30)
    )

    assert json.loads(recorder.requests[0].content)["reference_date"] == "2026-09-02"


def test_invalid_model_fails_before_any_request() -> None:
    """Should raise ModelDefinitionError without sending a request."""

    recorder = Recorder("invoice")

    class Invalid(BaseModel):
        total: float

    with pytest.raises(ModelDefinitionError):
        make_client(recorder).extract(INVOICE_STATE, Invalid)

    assert recorder.requests == []


def test_empty_state_fails_before_any_request() -> None:
    """Should reject an empty state without sending a request (err_empty_state)."""

    recorder = Recorder("err_empty_state")

    with pytest.raises(ValueError, match="state"):
        make_client(recorder).extract("", InvoiceExtraction)

    assert recorder.requests == []


def test_credentials_fall_back_to_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Should read the account id and token from the Cloudflare environment variables."""

    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", ACCOUNT_ID)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", TOKEN)
    recorder = Recorder("invoice")

    Clairic(http_client=httpx2.Client(transport=httpx2.MockTransport(recorder))).extract(
        INVOICE_STATE, InvoiceExtraction
    )

    assert str(recorder.requests[0].url) == URL
    assert recorder.requests[0].headers["Authorization"] == f"Bearer {TOKEN}"


@pytest.mark.parametrize("missing", ["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"])
def test_missing_credentials_raise_a_configuration_error(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    """Should name the missing environment variable."""

    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", ACCOUNT_ID)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", TOKEN)
    monkeypatch.delenv(missing)

    with pytest.raises(ClairicConfigurationError, match=missing):
        Clairic()
