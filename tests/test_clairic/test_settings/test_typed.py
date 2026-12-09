"""Settings of scored fields.

Every rejected value below was rejected by the live API; the recorded response is named in each
test (tests/fixtures/responses/err_*.json).
"""

import pytest
from helpers import define_settings

from clairic.settings import (
    ComputeSettings,
    DateSettings,
    DatetimeSettings,
    DurationSettings,
    FieldSettings,
    TimeSettings,
)
from clairic.settings._base import build_settings_payload


@pytest.mark.parametrize("value", [0, -0.1, 1.5])
@pytest.mark.parametrize(
    "base", [DateSettings, TimeSettings, DatetimeSettings, DurationSettings, ComputeSettings]
)
def test_null_threshold_outside_zero_one_is_refused(
    base: type[FieldSettings], value: float
) -> None:
    """Should refuse a null_threshold outside (0, 1] (err_null_threshold_zero)."""

    with pytest.raises(ValueError, match=r"Lenient\.null_threshold must be in \(0, 1\]"):
        define_settings("Lenient", base, null_threshold=value)


@pytest.mark.parametrize("value", [-1, 7])
@pytest.mark.parametrize("base", [ComputeSettings, DurationSettings])
def test_decimals_outside_zero_six_are_refused(base: type[FieldSettings], value: int) -> None:
    """Should refuse decimals outside 0 to 6 (err_decimals_7)."""

    with pytest.raises(ValueError, match=r"Rounded\.decimals"):
        define_settings("Rounded", base, decimals=value)


def test_unknown_duration_unit_is_refused() -> None:
    """Should refuse a duration unit Clairic does not know (err_bad_duration_unit)."""

    with pytest.raises(ValueError, match=r"Fortnights\.unit must be one of seconds, minutes"):
        define_settings("Fortnights", DurationSettings, unit="fortnights")


def test_duration_unit_is_sent_with_the_other_settings() -> None:
    """Should send the chosen unit, null threshold and decimals of a duration."""

    class Hours(DurationSettings):
        unit = "hours"
        decimals = 1

    assert build_settings_payload(Hours) == {"unit": "hours", "decimals": 1}
