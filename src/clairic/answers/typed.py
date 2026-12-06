"""Answers Clairic scores rather than writes: compute, date, time, datetime, duration."""

from __future__ import annotations

import datetime as dt
from typing import Generic, Literal

from clairic.answers._base import N, TypedAnswer
from clairic.settings.literals import DurationUnit

__all__ = [
    "ComputeAnswer",
    "DateAnswer",
    "DatetimeAnswer",
    "DurationAnswer",
    "DurationUnit",
    "TimeAnswer",
]


class ComputeAnswer(TypedAnswer, Generic[N]):
    """Answer to a `compute` field: a number Clairic derives from the input, such as a total.

    Parametrize with `int` for whole numbers (`ComputeAnswer[int]` sends `integer: true`) or with
    `float`. Clairic scores the result instead of writing it, so the answer carries a `guess`.
    Probes in December 2026 got a simple invoice total wrong with a confidence of 0.45: read
    `confidence`, or extract the operands and compute in code when it matters.

    Attributes:
        value: N | None
            The computed number, or `None` when the input does not determine it.
        guess: N | None
            The best candidate result, reported even when `value` is `None`.
    """

    type: Literal["compute"] = "compute"
    value: N | None
    guess: N | None = None


class DateAnswer(TypedAnswer):
    """Answer to a `date` field, read from the input or worked out from it.

    Pass `reference_date` when extracting to anchor dates written without a year and relative
    dates such as "net 30".

    Attributes:
        value: date | None
            The date, or `None` when the input does not determine it.
        guess: date | None
            The best candidate date, reported even when `value` is `None`.
    """

    type: Literal["date"] = "date"
    value: dt.date | None
    guess: dt.date | None = None


class TimeAnswer(TypedAnswer):
    """Answer to a `time` field: a time of day, without time zone.

    Attributes:
        value: time | None
            The time, or `None` when the input does not determine it.
        guess: time | None
            The best candidate time, reported even when `value` is `None`.
    """

    type: Literal["time"] = "time"
    value: dt.time | None
    guess: dt.time | None = None


class DatetimeAnswer(TypedAnswer):
    """Answer to a `datetime` field: a date and time of day, without time zone.

    Attributes:
        value: datetime | None
            The date and time, or `None` when the input does not determine them.
        guess: datetime | None
            The best candidate, reported even when `value` is `None`.
    """

    type: Literal["datetime"] = "datetime"
    value: dt.datetime | None
    guess: dt.datetime | None = None


class DurationAnswer(TypedAnswer, Generic[N]):
    """Answer to a `duration` field: a length of time expressed in `unit`.

    Parametrize with `int` for whole units (`DurationAnswer[int]` sends `integer: true`) or with
    `float`. Choose the unit with the `Duration` spec; it defaults to seconds.

    Attributes:
        value: N | None
            The duration in `unit`, or `None` when the input does not determine it.
        guess: N | None
            The best candidate duration, reported even when `value` is `None`.
        unit: DurationUnit
            The unit of `value` and `guess`.
    """

    type: Literal["duration"] = "duration"
    value: N | None
    guess: N | None = None
    unit: DurationUnit
