"""Settings of list fields."""

import pytest
from helpers import define_settings

from clairic.settings import ListSettings, SourceOnlyListSettings
from clairic.settings._base import build_settings_payload


@pytest.mark.parametrize("value", [-1, 7])
@pytest.mark.parametrize("base", [ListSettings, SourceOnlyListSettings])
def test_decimals_outside_zero_six_are_refused(
    base: type[ListSettings] | type[SourceOnlyListSettings], value: int
) -> None:
    """Should refuse decimals outside 0 to 6 (err_decimals_7)."""

    with pytest.raises(ValueError, match=r"Rounded\.decimals"):
        define_settings("Rounded", base, decimals=value)


def test_source_only_lists_take_no_knowledge() -> None:
    """Should have no knowledge setting (err_knowledge_source_only)."""

    with pytest.raises(TypeError, match="is not a setting of SourceOnlyListSettings"):
        define_settings("Printed", SourceOnlyListSettings, knowledge=True)


def test_list_enum_mixes_texts_and_numbers() -> None:
    """Should accept texts and numbers among the allowed items, sent as a JSON array."""

    class Tags(ListSettings):
        max_items = 5
        enum = ("urgent", 1)

    assert build_settings_payload(Tags) == {"max_items": 5, "enum": ["urgent", 1]}
