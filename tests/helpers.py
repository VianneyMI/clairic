"""Helpers shared by the test modules."""

from __future__ import annotations

import base64
import json
import types
from collections.abc import Callable
from typing import Any

import httpx2
from pydantic import BaseModel, Field
from recorded import load

from clairic import (
    AsyncClairic,
    Clairic,
    DateAnswer,
    EstimateAnswer,
    EstimateSettings,
    ListAnswer,
    NumberAnswer,
    NumberSettings,
    TextAnswer,
)
from clairic.settings import FieldSettings


def define_settings(name: str, base: type[FieldSettings], **settings: Any) -> type[FieldSettings]:
    """Define a settings class as a class statement does, for definitions expected to fail.

    `define_settings("Typo", NumberSettings, decimal=2)` runs the same checks as:

        class Typo(NumberSettings):
            decimal = 2
    """

    return types.new_class(name, (base,), exec_body=lambda namespace: namespace.update(settings))


# Client tests: a mock transport replaying recorded responses, and the reference invoice.

ACCOUNT_ID = "0123456789abcdef0123456789abcdef"
TOKEN = "test-token"
URL = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/@cf/cloudflare/clairic"

INVOICE_STATE = (
    "Invoice INV-2291 from Northwind Supply, issued 2026-09-02, net 30. 4 pallets at $250.00 "
    "each, shipping $80.00. Contact: Dana Ruiz, Priya Shah."
)


class Receipt(BaseModel):
    total: NumberAnswer[float]


def receipt_image() -> bytes:
    """Return the PNG reading 'TOTAL 42.50' sent in the live recording."""

    request = load("receipt")["request"]
    assert isinstance(request, dict)
    return base64.b64decode(request["images"][0]["base64"])


class UsdAmount(NumberSettings):
    unit = "USD"
    decimals = 2


class PaymentDays(EstimateSettings):
    min = 0
    max = 120
    step = 1


class InvoiceExtraction(BaseModel):
    invoice_number: TextAnswer
    due_date: DateAnswer = Field(description="Issue date plus the net payment days")
    total: NumberAnswer[float, UsdAmount] = Field(description="Amount due including shipping")
    contacts: ListAnswer[str]
    po_number: TextAnswer = Field(description="Purchase order number")
    days_to_pay: EstimateAnswer[int, PaymentDays] = Field(
        description="Days after issue until this invoice is paid"
    )


Handler = Callable[[httpx2.Request], httpx2.Response]


class Recorder:
    """Mock transport handler replaying a recorded response and keeping the requests."""

    def __init__(self, fixture: str, edit: Callable[[dict[str, Any]], None] | None = None):
        recording = load(fixture)
        self.status = recording["status"]
        self.headers = recording["headers"]
        self.body = recording["response"]
        if edit is not None:
            assert isinstance(self.body, dict)
            edit(self.body)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        content = self.body if isinstance(self.body, str) else json.dumps(self.body)
        return httpx2.Response(self.status, headers=self.headers, content=content)


def make_client(handler: Handler) -> Clairic:
    return Clairic(
        account_id=ACCOUNT_ID,
        api_token=TOKEN,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )


def make_async_client(handler: Handler) -> AsyncClairic:
    return AsyncClairic(
        account_id=ACCOUNT_ID,
        api_token=TOKEN,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
