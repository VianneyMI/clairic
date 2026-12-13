"""Static typing guarantees of settings classes, checked by pyright (never executed).

Like answer_types.py, this file relies on `assert_type` and on
`reportUnnecessaryTypeIgnoreComment`, which turns each `pyright: ignore` below into an assertion
that the line is a type error.

pytest imports this file to collect doctests, and some of the mistakes below also fail at runtime
(a mistyped constant, missing estimate settings), so they sit under `if TYPE_CHECKING:`, which
pyright checks and Python skips. pyright does not see that settings classes cannot be changed or
instantiated; tests/test_clairic/test_settings covers that at runtime.
"""
# pyright: reportUnnecessaryTypeIgnoreComment=true

import datetime as dt
from typing import TYPE_CHECKING, assert_type

from pydantic import BaseModel

from clairic.answers import (
    DateEstimateAnswer,
    EstimateAnswer,
    ForecastAnswer,
    ListAnswer,
    NumberAnswer,
    SourceOnlyAnswer,
    TextAnswer,
)
from clairic.settings import (
    DateEstimateSettings,
    EstimateSettings,
    ForecastSettings,
    ListSettings,
    NumberSettings,
    SourceOnlyListSettings,
    TextSettings,
)


class UsdAmount(NumberSettings):
    unit = "USD"
    decimals = 2


class PaymentDays(EstimateSettings):
    min = 0
    max = 120
    step = 1


class SaleYear(DateEstimateSettings):
    min = dt.date(2026, 1, 1)
    max = dt.date(2027, 1, 1)
    step = "month"


class TwoDays(ForecastSettings):
    min = 0
    max = 10
    horizon = 2


class PrintedAmounts(SourceOnlyListSettings):
    decimals = 2


class Invoice(BaseModel):
    total: NumberAnswer[float, UsdAmount]
    count: NumberAnswer[int]
    number: TextAnswer
    tags: ListAnswer[str]
    days: EstimateAnswer[int, PaymentDays]
    sale: DateEstimateAnswer[SaleYear]
    visitors: ForecastAnswer[TwoDays]


def check_settings(data: Invoice) -> None:
    assert_type(data.total.settings, type[UsdAmount])
    assert_type(data.total.settings.unit, str | None)
    assert_type(data.total.settings.decimals, int | None)
    assert_type(data.count.settings, type[NumberSettings])
    assert_type(data.number.settings, type[TextSettings])
    assert_type(data.tags.settings, type[ListSettings])
    assert_type(data.days.settings.max, float)
    assert_type(data.days.settings.step, float | None)
    assert_type(data.sale.settings.max, dt.date)
    assert_type(data.visitors.settings.horizon, int)


if TYPE_CHECKING:

    class Mismatched(BaseModel):
        """Settings of another field type, or not settings at all."""

        total: NumberAnswer[float, PaymentDays]  # pyright: ignore[reportInvalidTypeArguments]
        printed: SourceOnlyAnswer[float, UsdAmount]  # pyright: ignore[reportInvalidTypeArguments]
        days: EstimateAnswer[int, SaleYear]  # pyright: ignore[reportInvalidTypeArguments]
        sale: DateEstimateAnswer[PaymentDays]  # pyright: ignore[reportInvalidTypeArguments]
        tags: ListAnswer[str, PrintedAmounts]  # pyright: ignore[reportInvalidTypeArguments]
        count: NumberAnswer[int, int]  # pyright: ignore[reportInvalidTypeArguments]

    class QuotedDecimals(NumberSettings):
        """A constant of the wrong type."""

        decimals = "2"  # pyright: ignore[reportAssignmentType]

    class DatedBounds(EstimateSettings):
        """Date bounds belong to DateEstimateSettings."""

        min = 0
        max = dt.date(2027, 1, 1)  # pyright: ignore[reportAssignmentType]

    class Missing(BaseModel):
        """Estimates and forecasts need settings."""

        days: EstimateAnswer[int]  # pyright: ignore[reportInvalidTypeArguments]
        visitors: ForecastAnswer  # pyright: ignore[reportMissingTypeArgument]
