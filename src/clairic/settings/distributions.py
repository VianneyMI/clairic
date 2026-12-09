"""Settings of estimate and forecast fields, whose bounds are required."""

from __future__ import annotations

import datetime as dt
from typing import ClassVar

from clairic.settings._base import FieldSettings
from clairic.settings._checks import check_date_bounds, check_horizon, check_number_bounds
from clairic.settings.literals import CalendarStep, Interval, Scale

__all__ = ["DateEstimateSettings", "EstimateSettings", "ForecastSettings"]


class EstimateSettings(FieldSettings, _declares=True):
    """Settings of a numeric `estimate` field, answered by `EstimateAnswer`.

    Clairic spreads a distribution over `[min, max]` on a grid of `step`. Estimates need evidence
    in the input, such as comparable sales for a price. `EstimateAnswer[int]` needs a whole-number
    `step`.

    Attributes:
        min: float
            Lower bound of the distribution. Required.
        max: float
            Upper bound of the distribution. Required.
        step: float | None
            Grid spacing, a positive number.
        scale: Scale | None
            `"linear"` (default) or `"log"`. A log scale suits quantities spanning orders of
            magnitude, such as prices, and needs `min > 0`.
        unit: str | None
            Unit label, such as `"USD"`.

    Usage:
    >>> from pydantic import BaseModel
    >>> from clairic import EstimateAnswer
    >>> class PaymentDays(EstimateSettings):
    ...     min = 0
    ...     max = 120
    ...     step = 1
    >>> class Invoice(BaseModel):
    ...     days_to_pay: EstimateAnswer[int, PaymentDays]
    >>> class Unbounded(EstimateSettings):
    ...     min = 0
    Traceback (most recent call last):
    ...
    TypeError: Unbounded must set max
    """

    min: ClassVar[float]
    max: ClassVar[float]
    step: ClassVar[float | None] = None
    scale: ClassVar[Scale | None] = None
    unit: ClassVar[str | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the ranges of `min`, `max`, `step` and `scale`."""

        check_number_bounds(cls.__name__, cls.min, cls.max, cls.step, cls.scale)


class DateEstimateSettings(FieldSettings, _declares=True):
    """Settings of an `estimate` field with date bounds, answered by `DateEstimateAnswer`.

    Clairic spreads a distribution over the dates from `min` to `max`. With a `"month"` or
    `"year"` step, every date it returns is the first day of its period.

    Attributes:
        min: date
            Earliest date of the distribution. Required.
        max: date
            Latest date of the distribution. Required.
        step: float | CalendarStep | None
            Grid spacing: a positive number of days, or `"month"` or `"year"`.
        scale: Scale | None
            `"linear"` (default) or `"log"`.
        unit: str | None
            Unit label.

    Usage:
    >>> import datetime as dt
    >>> class SaleMonth(DateEstimateSettings):
    ...     min = dt.date(2026, 4, 1)
    ...     max = dt.date(2027, 4, 1)
    ...     step = "month"
    >>> class SaleWeek(DateEstimateSettings):
    ...     min = dt.date(2026, 4, 1)
    ...     max = dt.date(2027, 4, 1)
    ...     step = "week"
    Traceback (most recent call last):
    ...
    ValueError: SaleWeek.step must be one of month, year, got 'week'
    """

    min: ClassVar[dt.date]
    max: ClassVar[dt.date]
    step: ClassVar[float | CalendarStep | None] = None
    scale: ClassVar[Scale | None] = None
    unit: ClassVar[str | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the ranges of `min`, `max` and `step`."""

        check_date_bounds(cls.__name__, cls.min, cls.max, cls.step)


class ForecastSettings(FieldSettings, _declares=True):
    """Settings of a `forecast` field, answered by `ForecastAnswer`.

    Clairic forecasts `horizon` future steps of the series found in the input, each as a
    distribution over `[min, max]`.

    Attributes:
        min: float
            Lower bound of every step. Required.
        max: float
            Upper bound of every step. Required.
        horizon: int
            Number of steps to forecast, between 1 and 64. Required.
        interval: Interval | None
            Spacing between steps, such as `"day"`.
        step: float | None
            Grid spacing of each step's distribution, a positive number.
        scale: Scale | None
            `"linear"` (default) or `"log"`, which needs `min > 0`.
        unit: str | None
            Unit label of the series.

    Usage:
    >>> class DailyVisitors(ForecastSettings):
    ...     min = 0
    ...     max = 5000
    ...     horizon = 3
    ...     interval = "day"
    >>> class TooFar(ForecastSettings):
    ...     min = 0
    ...     max = 5000
    ...     horizon = 65
    Traceback (most recent call last):
    ...
    ValueError: TooFar.horizon must be between 1 and 64, got 65
    """

    min: ClassVar[float]
    max: ClassVar[float]
    horizon: ClassVar[int]
    interval: ClassVar[Interval | None] = None
    step: ClassVar[float | None] = None
    scale: ClassVar[Scale | None] = None
    unit: ClassVar[str | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the ranges of `horizon`, `min`, `max`, `step` and `scale`."""

        check_horizon(cls.__name__, cls.horizon)
        check_number_bounds(cls.__name__, cls.min, cls.max, cls.step, cls.scale)
