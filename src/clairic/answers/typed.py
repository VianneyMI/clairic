"""Answers Clairic scores rather than writes: compute, date, time, datetime, duration."""

from __future__ import annotations

import datetime as dt
from typing import Generic, Literal

from typing_extensions import TypeVar

from clairic.answers._base import N, TypedAnswer, read_settings_class
from clairic.settings import (
    ComputeSettings,
    DateSettings,
    DatetimeSettings,
    DurationSettings,
    TimeSettings,
)
from clairic.settings.literals import DurationUnit

__all__ = [
    "ComputeAnswer",
    "DateAnswer",
    "DatetimeAnswer",
    "DurationAnswer",
    "DurationUnit",
    "TimeAnswer",
]


ComputeSettingsT = TypeVar("ComputeSettingsT", bound=ComputeSettings, default=ComputeSettings)
"""Settings of ComputeAnswer: `ComputeSettings` (the default) or a subclass of it."""

DateSettingsT = TypeVar("DateSettingsT", bound=DateSettings, default=DateSettings)
"""Settings of DateAnswer: `DateSettings` (the default) or a subclass of it."""

TimeSettingsT = TypeVar("TimeSettingsT", bound=TimeSettings, default=TimeSettings)
"""Settings of TimeAnswer: `TimeSettings` (the default) or a subclass of it."""

DatetimeSettingsT = TypeVar("DatetimeSettingsT", bound=DatetimeSettings, default=DatetimeSettings)
"""Settings of DatetimeAnswer: `DatetimeSettings` (the default) or a subclass of it."""

DurationSettingsT = TypeVar("DurationSettingsT", bound=DurationSettings, default=DurationSettings)
"""Settings of DurationAnswer: `DurationSettings` (the default) or a subclass of it."""


class ComputeAnswer(TypedAnswer, Generic[N, ComputeSettingsT]):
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

    @property
    def settings(self) -> type[ComputeSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[ComputeSettingsT] = read_settings_class(answer_class)
        return settings


class DateAnswer(TypedAnswer, Generic[DateSettingsT]):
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

    @property
    def settings(self) -> type[DateSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[DateSettingsT] = read_settings_class(answer_class)
        return settings


class TimeAnswer(TypedAnswer, Generic[TimeSettingsT]):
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

    @property
    def settings(self) -> type[TimeSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[TimeSettingsT] = read_settings_class(answer_class)
        return settings


class DatetimeAnswer(TypedAnswer, Generic[DatetimeSettingsT]):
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

    @property
    def settings(self) -> type[DatetimeSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[DatetimeSettingsT] = read_settings_class(answer_class)
        return settings


class DurationAnswer(TypedAnswer, Generic[N, DurationSettingsT]):
    """Answer to a `duration` field: a length of time expressed in `unit`.

    Parametrize with `int` for whole units (`DurationAnswer[int]` sends `integer: true`) or with
    `float`. Choose the unit with `DurationSettings`, as in `DurationAnswer[float, Hours]`; it
    defaults to seconds.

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

    @property
    def settings(self) -> type[DurationSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[DurationSettingsT] = read_settings_class(answer_class)
        return settings
