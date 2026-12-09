import datetime as dt

from pydantic import BaseModel
from recorded import read_answers

from clairic.answers import ListAnswer


class Lists(BaseModel):
    dates: ListAnswer[dt.date]
    quantities: ListAnswer[int]
    colors: ListAnswer[str]
    first_color: ListAnswer[str]


def test_lists_share_one_shape() -> None:
    """Should parse text, number and date lists with per-item confidences and null probabilities."""

    parsed = Lists.model_validate(read_answers("lists"))

    assert parsed.dates.value == [dt.date(2026, 1, 12), dt.date(2026, 2, 2)]
    assert parsed.dates.spans is None
    assert parsed.quantities.value == [3, 1, 5]
    assert parsed.quantities.spans is not None
    assert None in parsed.quantities.spans  # "1" also appears inside the dates
    assert parsed.colors.value == ["red", "blue"]
    for answer in (parsed.dates, parsed.quantities, parsed.colors):
        assert answer.valid is True
        assert len(answer.confidences) == len(answer.p_nulls) == len(answer.value)


def test_list_cut_short_by_max_items_is_incomplete() -> None:
    """Should report a list that overflows max_items as incomplete, with confidence 0."""

    parsed = Lists.model_validate(read_answers("lists"))

    assert parsed.first_color.complete is False
    assert parsed.first_color.confidence == 0


def test_null_list_value_reads_as_empty() -> None:
    """Should read a null list value as an empty list, as the schema allows for invalid lists."""

    raw = {**read_answers("lists")["colors"], "value": None, "valid": False}

    parsed = ListAnswer[str].model_validate(raw)

    assert parsed.value == []
    assert parsed.valid is False
