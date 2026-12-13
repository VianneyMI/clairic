"""Closed sets of values that settings and answers share."""

from typing import Literal

__all__ = ["CalendarStep", "DurationUnit", "Interval", "Scale"]

DurationUnit = Literal["seconds", "minutes", "hours", "days", "weeks", "months", "years"]
"""Unit in which Clairic expresses a duration."""

Scale = Literal["linear", "log"]
"""Grid on which estimates and forecasts spread their distribution."""

Interval = Literal["step", "minute", "hour", "day", "week", "month", "quarter", "year"]
"""Spacing between the steps of a forecast."""

CalendarStep = Literal["month", "year"]
"""Step for estimates with date bounds that snaps dates to the first day of a month or year."""
