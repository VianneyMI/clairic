"""Settings of estimate and forecast fields.

Every rejected value below was rejected by the live API; the recorded response is named in each
test (tests/fixtures/responses/err_*.json).
"""

import datetime as dt
import math
from typing import Any

import pytest
from helpers import define_settings

from clairic.settings import DateEstimateSettings, EstimateSettings, ForecastSettings


@pytest.mark.parametrize(
    ("base", "low", "high"),
    [
        (EstimateSettings, 10, 5),
        (EstimateSettings, 5, 5),
        (ForecastSettings, 10, 5),
        (DateEstimateSettings, dt.date(2027, 1, 1), dt.date(2026, 1, 1)),
    ],
)
def test_min_not_below_max_is_refused(base: type[Any], low: Any, high: Any) -> None:
    """Should refuse bounds where min is not lower than max (err_estimate_min_ge_max)."""

    extra = {"horizon": 1} if base is ForecastSettings else {}
    with pytest.raises(ValueError, match=r"Bounds\.min must be lower than max"):
        define_settings("Bounds", base, min=low, max=high, **extra)


def test_infinite_bounds_are_refused() -> None:
    """Should refuse infinite bounds, which the API refuses as not finite."""

    with pytest.raises(ValueError, match="finite"):
        define_settings("Endless", EstimateSettings, min=0, max=math.inf)


def test_date_bounds_need_date_estimate_settings() -> None:
    """Should refuse date bounds on numeric estimates, and number bounds on date estimates."""

    with pytest.raises(TypeError, match=r"Dated\.min must be float"):
        define_settings("Dated", EstimateSettings, min=dt.date(2026, 1, 1), max=dt.date(2027, 1, 1))
    with pytest.raises(TypeError, match=r"Numbered\.min must be date"):
        define_settings("Numbered", DateEstimateSettings, min=0, max=10)


def test_bool_bounds_are_refused() -> None:
    """Should refuse True and False as bounds, as 0.3 did."""

    with pytest.raises(TypeError, match=r"Flags\.max must be float"):
        define_settings("Flags", EstimateSettings, min=0, max=True)


@pytest.mark.parametrize("low", [0, -5])
def test_log_scale_needs_positive_min(low: float) -> None:
    """Should refuse a log scale whose min is not positive (forecast probe with min 0)."""

    with pytest.raises(ValueError, match="log"):
        define_settings("Logged", ForecastSettings, min=low, max=10, horizon=1, scale="log")


@pytest.mark.parametrize("value", [0, -1])
def test_non_positive_step_is_refused(value: float) -> None:
    """Should refuse a step that is not positive (err_bad_step)."""

    with pytest.raises(ValueError, match="positive"):
        define_settings("Stepped", EstimateSettings, min=0, max=10, step=value)
    with pytest.raises(ValueError, match="positive"):
        define_settings(
            "Stepped",
            DateEstimateSettings,
            min=dt.date(2026, 1, 1),
            max=dt.date(2027, 1, 1),
            step=value,
        )


def test_unknown_calendar_step_is_refused() -> None:
    """Should refuse a calendar step other than month or year (err_bad_step)."""

    with pytest.raises(ValueError, match=r"Weekly\.step must be one of month, year"):
        define_settings(
            "Weekly",
            DateEstimateSettings,
            min=dt.date(2026, 1, 1),
            max=dt.date(2027, 1, 1),
            step="week",
        )


def test_calendar_step_needs_date_bounds() -> None:
    """Should refuse a calendar step on a numeric estimate."""

    with pytest.raises(TypeError, match=r"Monthly\.step must be float \| None"):
        define_settings("Monthly", EstimateSettings, min=0, max=10, step="month")


@pytest.mark.parametrize("value", [0, 65])
def test_horizon_outside_one_sixty_four_is_refused(value: int) -> None:
    """Should refuse a forecast horizon outside 1 to 64 (err_horizon_65)."""

    with pytest.raises(ValueError, match=r"Far\.horizon must be between 1 and 64"):
        define_settings("Far", ForecastSettings, min=0, max=10, horizon=value)


def test_forecast_needs_bounds_and_horizon() -> None:
    """Should name every required forecast setting left unset."""

    with pytest.raises(TypeError, match="Bare must set horizon, max and min"):
        define_settings("Bare", ForecastSettings)


def test_unknown_interval_is_refused() -> None:
    """Should refuse a forecast interval Clairic does not know."""

    with pytest.raises(ValueError, match=r"Hourly\.interval must be one of step, minute"):
        define_settings("Hourly", ForecastSettings, min=0, max=10, horizon=1, interval="hourly")
