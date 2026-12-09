"""Range checks that settings classes run when they are defined, as the Clairic API does.

Each check names the setting as `Class.setting`. Every rejected value was rejected by the live API
(tests/fixtures/responses/err_*.json).
"""

from __future__ import annotations

import datetime as dt
import math


def check_null_threshold(owner: str, null_threshold: float | None) -> None:
    """Refuse a probability of absence outside (0, 1] (err_null_threshold_zero).

    Args:
        owner: str
            The name of the settings class, which error messages quote.
        null_threshold: float | None
            The probability of absence above which the answer is `None`.
    """

    if null_threshold is not None and not 0 < null_threshold <= 1:
        raise ValueError(f"{owner}.null_threshold must be in (0, 1], got {null_threshold}")


def check_decimals(owner: str, decimals: int | None) -> None:
    """Refuse a number of decimals outside 0 to 6 (err_decimals_7).

    Args:
        owner: str
            The name of the settings class, which error messages quote.
        decimals: int | None
            The number of decimals to round to.
    """

    if decimals is not None and not 0 <= decimals <= 6:
        raise ValueError(f"{owner}.decimals must be between 0 and 6, got {decimals}")


def check_horizon(owner: str, horizon: int) -> None:
    """Refuse a forecast horizon outside 1 to 64 (err_horizon_65).

    Args:
        owner: str
            The name of the settings class, which error messages quote.
        horizon: int
            The number of steps to forecast.
    """

    if not 1 <= horizon <= 64:
        raise ValueError(f"{owner}.horizon must be between 1 and 64, got {horizon}")


def check_number_bounds(
    owner: str, min: float, max: float, step: float | None, scale: str | None
) -> None:
    """Refuse number bounds Clairic rejects (err_estimate_min_ge_max, err_bad_step).

    Args:
        owner: str
            The name of the settings class, which error messages quote.
        min: float
            The lowest value of the estimate.
        max: float
            The highest value of the estimate.
        step: float | None
            The grid spacing, or `None` for none.
        scale: str | None
            The scale of the grid, such as `log`.
    """

    if not (math.isfinite(min) and math.isfinite(max)):
        raise ValueError(f"{owner}.min and max must be finite, got {min} and {max}")
    if not min < max:
        raise ValueError(f"{owner}.min must be lower than max, got {min} and {max}")
    if scale == "log" and min <= 0:
        raise ValueError(f"{owner}.scale 'log' needs min > 0, got {min}")
    check_step(owner, step)


def check_date_bounds(owner: str, min: dt.date, max: dt.date, step: float | str | None) -> None:
    """Refuse date bounds Clairic rejects: min must precede max, and a number step be positive.

    Args:
        owner: str
            The name of the settings class, which error messages quote.
        min: dt.date
            The earliest date of the estimate.
        max: dt.date
            The latest date of the estimate.
        step: float | str | None
            The grid spacing in days, a calendar unit such as `month`, or `None`.
    """

    if not min < max:
        raise ValueError(f"{owner}.min must be lower than max, got {min} and {max}")
    if not isinstance(step, str):
        check_step(owner, step)


def check_step(owner: str, step: float | None) -> None:
    """Refuse a grid spacing that is not positive (err_bad_step).

    Args:
        owner: str
            The name of the settings class, which error messages quote.
        step: float | None
            The grid spacing, or `None` for none.
    """

    if step is not None and not step > 0:
        raise ValueError(f"{owner}.step must be a positive number, got {step}")
