import datetime as dt

import pytest
from pydantic import BaseModel, ValidationError
from recorded import read_answers, read_state

from clairic.answers import (
    DateAnswer,
    DatetimeAnswer,
    DurationAnswer,
    ListAnswer,
    NumberAnswer,
    Span,
    TextAnswer,
    TimeAnswer,
)


class TypesPresent(BaseModel):
    order_id: TextAnswer
    amount_with_tax: NumberAnswer[float]
    item_count: NumberAnswer[int]
    delivery_date: DateAnswer
    delivery_time: TimeAnswer
    meeting: DatetimeAnswer
    rain_exposure: DurationAnswer[float]
    days_since_delivery: DurationAnswer[int]
    damage: ListAnswer[str]
    quantities: ListAnswer[int]
    other_deliveries: ListAnswer[dt.date]


class TypesAbsent(BaseModel):
    order_id: TextAnswer
    amount: NumberAnswer[float]
    delivery_date: DateAnswer
    delivery_time: TimeAnswer
    meeting: DatetimeAnswer
    wait: DurationAnswer[float]
    damage: ListAnswer[str]
    quantities: ListAnswer[float]
    dates: ListAnswer[dt.date]


def test_single_value_answers_parse_the_recorded_values() -> None:
    """Should parse every single-value and list type from a recorded response."""

    parsed = TypesPresent.model_validate(read_answers("types_present"))

    assert parsed.order_id.value == "A-55120"
    assert parsed.amount_with_tax.value == pytest.approx(140.39)
    assert parsed.item_count.value == 7
    assert parsed.delivery_date.value == dt.date(2026, 2, 20)
    assert parsed.delivery_time.value == dt.time(16, 30)
    assert parsed.meeting.value == dt.datetime(2026, 3, 5, 14, 0)
    assert parsed.rain_exposure.value == 3
    assert parsed.rain_exposure.unit == "hours"
    assert parsed.days_since_delivery.value == 11
    assert parsed.damage.value == ["cracked", "bent"]
    assert parsed.quantities.value == [2, 1, 4]
    assert len(parsed.quantities.confidences) == 3
    assert parsed.other_deliveries.value == [dt.date(2026, 1, 12), dt.date(2026, 2, 2)]


def test_spans_slice_the_input_to_the_extracted_text() -> None:
    """Should locate text answers and text list items in the input with end-exclusive spans."""

    class Invoice(BaseModel):
        invoice_number: TextAnswer

    invoice = Invoice.model_validate(read_answers("invoice"))
    span = invoice.invoice_number.span
    assert span is not None
    assert span == Span(8, 16)
    assert read_state("invoice")[span.start : span.end] == invoice.invoice_number.value

    text = read_state("types_present")
    parsed = TypesPresent.model_validate(read_answers("types_present"))
    assert parsed.damage.spans is not None
    spans = [s for s in parsed.damage.spans if s is not None]
    assert [text[s.start : s.end] for s in spans] == parsed.damage.value
    assert parsed.order_id.span is None  # "#A-55120" appears twice in the email


class Notes(BaseModel):
    attendees: ListAnswer[str]
    approver: TextAnswer
    manager: TextAnswer


def test_values_repeated_in_the_input_have_no_span() -> None:
    """Should accept a None span for items and values that occur more than once in the input.

    Recorded in list_repeated_items: Alice and Bob each appear more than once, Carol once.
    """

    text = read_state("list_repeated_items")
    parsed = Notes.model_validate(read_answers("list_repeated_items"))

    assert parsed.attendees.value == ["Alice", "Bob", "Carol"]
    assert parsed.attendees.spans is not None
    assert parsed.attendees.spans[:2] == [None, None]
    carol = parsed.attendees.spans[2]
    assert carol is not None
    assert text[carol.start : carol.end] == "Carol"
    assert parsed.approver.value == "Bob"
    assert parsed.approver.span is None
    assert parsed.manager.span is not None


def test_absent_values_are_none() -> None:
    """Should return None values with a high p_null, and a guess for typed answers only."""

    parsed = TypesAbsent.model_validate(read_answers("types_absent"))

    for answer in (parsed.order_id, parsed.amount):
        assert answer.value is None
        assert answer.p_null > 0.99
    for answer in (parsed.delivery_date, parsed.delivery_time, parsed.meeting):
        assert answer.value is None
        assert answer.guess is not None
        assert answer.p_null > 0.5
    assert parsed.wait.guess is not None  # Clairic answered 15 minutes, with p_null 0.38
    assert parsed.damage.value == []
    assert parsed.damage.spans == []
    assert parsed.quantities.value == []
    assert parsed.dates.value == []


def test_unknown_keys_are_kept_in_model_extra() -> None:
    """Should keep keys Clairic adds later instead of rejecting the answer."""

    raw = {**read_answers("invoice")["invoice_number"], "explanation": "new upstream key"}

    parsed = TextAnswer.model_validate(raw)

    assert parsed.model_extra is not None
    assert parsed.model_extra["explanation"] == "new upstream key"


def test_answers_are_immutable() -> None:
    """Should refuse attribute assignment on an answer."""

    parsed = TextAnswer.model_validate(read_answers("invoice")["invoice_number"])

    with pytest.raises(ValidationError):
        parsed.value = "edited"  # type: ignore[misc]
