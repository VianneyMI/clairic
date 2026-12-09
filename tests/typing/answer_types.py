"""Static typing guarantees of extraction models, checked by pyright (never executed).

pyright checks this file as part of `uv run pyright`; pytest only imports it. It uses two
techniques:

- `assert_type(expression, T)` fails pyright unless the expression's inferred type is exactly `T`,
  so it pins the types users see in their editor, such as `list[Line]` for a list of objects.
- `reportUnnecessaryTypeIgnoreComment` turns each `pyright: ignore` below into an assertion that
  the line is a type error, such as reading `valid` on a typed answer or declaring
  `ListAnswer[bytes]`. If the line ever stops being an error, pyright fails.
"""
# pyright: reportUnnecessaryTypeIgnoreComment=true

import datetime as dt
from typing import Literal, assert_type

from pydantic import BaseModel

from clairic import AsyncClairic, Clairic
from clairic.answers import (
    BooleanAnswer,
    ComputeAnswer,
    DateEstimateAnswer,
    Decoder,
    DurationAnswer,
    EnumAnswer,
    EstimateAnswer,
    FailureReason,
    ForecastAnswer,
    ListAnswer,
    NumberAnswer,
    ObjectAnswer,
    SourceOnlyAnswer,
    SourceOnlyListAnswer,
    Span,
    SpanMethod,
    TextAnswer,
)
from clairic.result import Result
from clairic.settings import DateEstimateSettings, EstimateSettings, ForecastSettings


class PaymentDays(EstimateSettings):
    min = 0
    max = 120
    step = 1


class SaleYear(DateEstimateSettings):
    min = dt.date(2026, 1, 1)
    max = dt.date(2027, 1, 1)


class TwoSteps(ForecastSettings):
    min = 0
    max = 10
    horizon = 2


class Line(BaseModel):
    item: str
    quantity: int


class Party(BaseModel):
    name: str | None


class Extraction(BaseModel):
    invoice_number: TextAnswer
    total: NumberAnswer[float]
    items: NumberAnswer[int]
    wait: DurationAnswer[int]
    rent: ComputeAnswer[float]
    paid: BooleanAnswer
    method: EnumAnswer[Literal["card", "cash"]]
    buyer: ObjectAnswer[Party]
    lines: ListAnswer[Line]
    issued: SourceOnlyAnswer[dt.date]
    shipped: SourceOnlyAnswer[dt.datetime]
    amounts: SourceOnlyListAnswer[float]
    contacts: ListAnswer[str]
    dates: ListAnswer[dt.date]
    days_to_pay: EstimateAnswer[int, PaymentDays]
    sale: DateEstimateAnswer[SaleYear]
    visitors: ForecastAnswer[TwoSteps]


def check(data: Extraction) -> None:
    assert_type(data.invoice_number.value, str | None)
    assert_type(data.invoice_number.span, Span | None)
    assert_type(data.total.value, float | None)
    assert_type(data.wait.guess, int | None)
    assert_type(data.rent.guess, float | None)
    assert_type(data.paid.value, bool | None)
    assert_type(data.method.value, Literal["card", "cash"] | None)
    assert_type(data.buyer.value, Party | None)
    assert_type(data.lines.value, list[Line])
    assert_type(data.lines.value[0].quantity, int)
    assert_type(data.issued.value, dt.date | None)
    assert_type(data.shipped.value, dt.datetime | None)
    assert_type(data.issued.printed_value, str | None)
    assert_type(data.amounts.value, list[float])
    assert_type(data.invoice_number.valid, bool)
    assert_type(data.invoice_number.raw, str)
    assert_type(data.invoice_number.failure_reason, FailureReason | None)
    assert_type(data.invoice_number.decoder, Decoder)
    assert_type(data.invoice_number.span_method, SpanMethod | None)
    assert_type(data.total.span, Span | None)
    assert_type(data.dates.p_nulls, list[float])
    assert_type(data.wait.value, int | None)
    assert_type(data.contacts.value, list[str])
    assert_type(data.contacts.spans, list[Span | None] | None)
    assert_type(data.dates.value, list[dt.date])
    assert_type(data.dates.confidences, list[float])
    assert_type(data.days_to_pay.p90, int)
    assert_type(data.days_to_pay.mean, float)
    assert_type(data.sale.median, dt.date)
    assert_type(data.visitors.steps[0].p10, float)

    _ = data.invoice_number.guess  # pyright: ignore
    _ = data.items.guess  # pyright: ignore
    _ = data.wait.valid  # pyright: ignore
    _ = data.rent.raw  # pyright: ignore
    _ = data.lines.raw  # pyright: ignore
    _ = data.total.printed_value  # pyright: ignore
    _ = data.days_to_pay.confidence  # pyright: ignore
    _ = data.sale.p_below  # pyright: ignore
    _ = data.invoice_numbr  # pyright: ignore


class Unsupported(BaseModel):
    blobs: ListAnswer[bytes]  # pyright: ignore
    level: EnumAnswer[Literal[1, 2]]  # pyright: ignore
    count: ObjectAnswer[int]  # pyright: ignore
    name: SourceOnlyAnswer[str]  # pyright: ignore


class UnsupportedButAcceptedByPyright(BaseModel):
    """Type arguments pyright accepts although Clairic does not, so the compiler rejects them.

    `bool` is a subtype of `int`, so pyright solves the TypeVar constrained to `int` and `float`
    with `int`. Cited by `_ACCEPTED_TYPE_ARGUMENTS` in clairic/_compile/annotations.py.
    """

    flag: NumberAnswer[bool]
    flags: SourceOnlyListAnswer[bool]


class Values(BaseModel):
    total: float | None


def check_result(result: Result[Extraction]) -> None:
    assert_type(result.data, Extraction)
    assert_type(result.data.total.value, float | None)
    assert_type(result.values_as(Values), Values)
    assert_type(result.usage.input_tokens, int)


def check_clients(clairic: Clairic, async_clairic: AsyncClairic) -> None:
    result = clairic.extract("text", Extraction)
    assert_type(result, Result[Extraction])
    assert_type(result.data.days_to_pay.p10, int)


async def check_async_client(async_clairic: AsyncClairic) -> None:
    result = await async_clairic.extract("text", Extraction)
    assert_type(result, Result[Extraction])
