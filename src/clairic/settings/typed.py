"""Settings of scored fields: compute, date, time, datetime and duration."""

from __future__ import annotations

from typing import ClassVar

from clairic.settings._base import FieldSettings
from clairic.settings._checks import check_decimals, check_null_threshold
from clairic.settings.literals import DurationUnit

__all__ = [
    "ComputeSettings",
    "DateSettings",
    "DatetimeSettings",
    "DurationSettings",
    "TimeSettings",
]


class ComputeSettings(FieldSettings, _declares=True):
    """Settings of a `compute` field, answered by `ComputeAnswer`.

    Whole numbers are requested by annotating `ComputeAnswer[int]`. Compute answers may always be
    null, so there is no `nullable` setting.

    Attributes:
        unit: str | None
            Unit label of the result, such as `"EUR"`.
        decimals: int | None
            Number of decimals to round to, between 0 and 6. Values are rounded half-up.
        null_threshold: float | None
            Probability of absence above which the value is `None`, in (0, 1]. Defaults to 0.5.

    Usage:
    >>> class Euros(ComputeSettings):
    ...     unit = "EUR"
    ...     decimals = 2
    """

    unit: ClassVar[str | None] = None
    decimals: ClassVar[int | None] = None
    null_threshold: ClassVar[float | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the ranges of `decimals` and `null_threshold`."""

        check_decimals(cls.__name__, cls.decimals)
        check_null_threshold(cls.__name__, cls.null_threshold)


class DateSettings(FieldSettings, _declares=True):
    """Settings of a `date` field, answered by `DateAnswer`.

    Attributes:
        null_threshold: float | None
            Probability of absence above which the value is `None`, in (0, 1]. Defaults to 0.5.

    Usage:
    >>> class Strict(DateSettings):
    ...     null_threshold = 0
    Traceback (most recent call last):
    ...
    ValueError: Strict.null_threshold must be in (0, 1], got 0
    """

    null_threshold: ClassVar[float | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the range of `null_threshold`."""

        check_null_threshold(cls.__name__, cls.null_threshold)


class TimeSettings(FieldSettings, _declares=True):
    """Settings of a `time` field, answered by `TimeAnswer`.

    Attributes:
        null_threshold: float | None
            Probability of absence above which the value is `None`, in (0, 1]. Defaults to 0.5.

    Usage:
    >>> class Lenient(TimeSettings):
    ...     null_threshold = 0.9
    """

    null_threshold: ClassVar[float | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the range of `null_threshold`."""

        check_null_threshold(cls.__name__, cls.null_threshold)


class DatetimeSettings(FieldSettings, _declares=True):
    """Settings of a `datetime` field, answered by `DatetimeAnswer`.

    Attributes:
        null_threshold: float | None
            Probability of absence above which the value is `None`, in (0, 1]. Defaults to 0.5.

    Usage:
    >>> class Lenient(DatetimeSettings):
    ...     null_threshold = 0.9
    """

    null_threshold: ClassVar[float | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the range of `null_threshold`."""

        check_null_threshold(cls.__name__, cls.null_threshold)


class DurationSettings(FieldSettings, _declares=True):
    """Settings of a `duration` field, answered by `DurationAnswer`.

    Whole units are requested by annotating `DurationAnswer[int]`.

    Attributes:
        unit: DurationUnit
            Unit of the answer. Defaults to seconds, and is always sent.
        null_threshold: float | None
            Probability of absence above which the value is `None`, in (0, 1]. Defaults to 0.5.
        decimals: int | None
            Number of decimals to round to, between 0 and 6.

    Usage:
    >>> class Hours(DurationSettings):
    ...     unit = "hours"
    >>> class Fortnights(DurationSettings):
    ...     unit = "fortnights"
    Traceback (most recent call last):
    ...
    ValueError: Fortnights.unit must be one of seconds, minutes, hours, days, weeks, months, ...
    """

    unit: ClassVar[DurationUnit] = "seconds"
    null_threshold: ClassVar[float | None] = None
    decimals: ClassVar[int | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the ranges of `null_threshold` and `decimals`."""

        check_null_threshold(cls.__name__, cls.null_threshold)
        check_decimals(cls.__name__, cls.decimals)
