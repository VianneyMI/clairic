"""Settings of generated fields.

Every rejected value below was rejected by the live API; the recorded response is named in each
test (tests/fixtures/responses/err_*.json).
"""

import pytest
from helpers import define_settings

from clairic.settings import NumberSettings, SourceOnlySettings, TextSettings
from clairic.settings._base import build_settings_payload


@pytest.mark.parametrize("value", [-1, 7])
@pytest.mark.parametrize("base", [NumberSettings, SourceOnlySettings])
def test_decimals_outside_zero_six_are_refused(
    base: type[NumberSettings] | type[SourceOnlySettings], value: int
) -> None:
    """Should refuse decimals outside 0 to 6 (err_decimals_7)."""

    with pytest.raises(ValueError, match=r"Rounded\.decimals must be between 0 and 6"):
        define_settings("Rounded", base, decimals=value)


@pytest.mark.parametrize("name", ["knowledge", "null_threshold"])
def test_source_only_settings_refuse_what_clairic_forbids(name: str) -> None:
    """Should have no knowledge nor null_threshold (err_knowledge_source_only,
    err_source_only_null_threshold)."""

    with pytest.raises(TypeError, match="is not a setting of SourceOnlySettings"):
        define_settings("Printed", SourceOnlySettings, **{name: True})


def test_text_settings_send_their_pattern_and_lengths() -> None:
    """Should send pattern and lengths, the latter under their camelCase keys."""

    class TicketNumber(TextSettings):
        pattern = r"^T-\d+$"
        min_length = 1
        max_length = 10

    assert build_settings_payload(TicketNumber) == {
        "pattern": r"^T-\d+$",
        "minLength": 1,
        "maxLength": 10,
    }


def test_number_enum_accepts_whole_numbers() -> None:
    """Should accept whole numbers among the allowed values of a number field."""

    class Sizes(NumberSettings):
        enum = (1, 2.5)

    assert build_settings_payload(Sizes) == {"enum": [1, 2.5]}
