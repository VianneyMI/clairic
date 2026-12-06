import datetime as dt
from typing import Any, cast, get_args

import pytest
from pydantic import BaseModel, ValidationError
from recorded import RESPONSES, answers, load, state

from clairic.answers import (
    ConfidenceMethod,
    DateAnswer,
    DateEstimateAnswer,
    DatetimeAnswer,
    Decoder,
    DurationAnswer,
    EstimateAnswer,
    FailureReason,
    ForecastAnswer,
    GeneratedAnswer,
    GroundingMethod,
    ListAnswer,
    NormalizationMethod,
    NumberAnswer,
    PNullMethod,
    Span,
    SpanMethod,
    TextAnswer,
    TimeAnswer,
    TypedAnswer,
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


class Estimates(BaseModel):
    price_log: EstimateAnswer[int]
    price_linear: EstimateAnswer[int]
    days_on_market: EstimateAnswer[int]
    sale_date: DateEstimateAnswer
    sale_month: DateEstimateAnswer
    unknowable: EstimateAnswer[int]


class Forecasts(BaseModel):
    next_day: ForecastAnswer
    next_days: ForecastAnswer


def test_single_value_answers_parse_the_recorded_values() -> None:
    """Should parse every single-value and list type from a recorded response."""

    parsed = TypesPresent.model_validate(answers("types_present"))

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

    invoice = Invoice.model_validate(answers("invoice"))
    span = invoice.invoice_number.span
    assert span is not None
    assert span == Span(8, 16)
    assert state("invoice")[span.start : span.end] == invoice.invoice_number.value

    text = state("types_present")
    parsed = TypesPresent.model_validate(answers("types_present"))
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

    text = state("list_repeated_items")
    parsed = Notes.model_validate(answers("list_repeated_items"))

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

    parsed = TypesAbsent.model_validate(answers("types_absent"))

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


def test_estimates_parse_numeric_and_date_distributions() -> None:
    """Should parse numeric and date estimates, with 99 quantiles when they were requested."""
    parsed = Estimates.model_validate(answers("estimate_quantiles"))

    price = parsed.price_log
    assert price.value == 442000
    assert price.quantiles is not None
    assert len(price.quantiles) == 99
    assert (price.quantiles[9], price.quantiles[49], price.quantiles[89]) == (
        price.p10,
        price.median,
        price.p90,
    )
    assert parsed.sale_date.value == dt.date(2026, 6, 1)
    assert parsed.sale_month.p90 == dt.date(2026, 8, 1)


def test_estimate_value_is_the_mean_rounded_to_the_step_grid() -> None:
    """Should match the documented point-estimate semantics on recorded estimates."""
    parsed = Estimates.model_validate(answers("estimate_quantiles"))

    assert parsed.price_linear.value == round(parsed.price_linear.mean, -3)
    assert parsed.days_on_market.value == round(parsed.days_on_market.mean)
    assert parsed.unknowable.value == round(parsed.unknowable.mean)


def test_estimate_without_quantiles_leaves_them_unset() -> None:
    """Should set quantiles to None when the request did not ask for them."""
    parsed = EstimateAnswer[int].model_validate(answers("estimate_no_quantiles")["price_log"])

    assert parsed.quantiles is None


def test_forecasts_expose_parallel_lists_and_steps() -> None:
    """Should parse both the per-step lists and the steps of a forecast."""
    parsed = Forecasts.model_validate(answers("forecast_ok"))

    forecast = parsed.next_days
    assert len(forecast.value) == len(forecast.steps) == 4
    assert [step.p90 for step in forecast.steps] == forecast.p90
    assert forecast.steps[0].quantiles is not None
    assert len(forecast.steps[0].quantiles) == 99


def test_unknown_keys_are_kept_in_model_extra() -> None:
    """Should keep keys Clairic adds later instead of rejecting the answer."""

    raw = {**answers("invoice")["invoice_number"], "explanation": "new upstream key"}

    parsed = TextAnswer.model_validate(raw)

    assert parsed.model_extra is not None
    assert parsed.model_extra["explanation"] == "new upstream key"


def test_generated_answers_carry_decoder_metadata() -> None:
    """Should expose the validation and decoding metadata of generated answers."""

    parsed = TextAnswer.model_validate(answers("invoice")["invoice_number"])

    assert isinstance(parsed, GeneratedAnswer)
    assert parsed.valid is True
    assert parsed.complete is True
    assert parsed.decoder == "parallel-ar-json-scalar-v1"
    assert parsed.raw == '"INV-2291"'
    assert parsed.tokens > 0
    assert parsed.failure_reason is None
    assert parsed.confidence_method == "ar_sequence_probability"


def test_typed_answers_keep_a_guess() -> None:
    """Should parse date, time, datetime and duration answers as typed answers with a guess."""

    parsed = TypesPresent.model_validate(answers("types_present"))

    for answer in (
        parsed.delivery_date,
        parsed.delivery_time,
        parsed.meeting,
        parsed.rain_exposure,
    ):
        assert isinstance(answer, TypedAnswer)
        assert answer.guess == answer.value


class Lists(BaseModel):
    dates: ListAnswer[dt.date]
    quantities: ListAnswer[int]
    colors: ListAnswer[str]
    first_color: ListAnswer[str]


def test_lists_share_one_shape() -> None:
    """Should parse text, number and date lists with per-item confidences and null probabilities."""

    parsed = Lists.model_validate(answers("lists"))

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

    parsed = Lists.model_validate(answers("lists"))

    assert parsed.first_color.complete is False
    assert parsed.first_color.confidence == 0


def test_null_list_value_reads_as_empty() -> None:
    """Should read a null list value as an empty list, as the schema allows for invalid lists."""

    raw = {**answers("lists")["colors"], "value": None, "valid": False}

    parsed = ListAnswer[str].model_validate(raw)

    assert parsed.value == []
    assert parsed.valid is False


def test_launch_era_text_answers_are_rejected() -> None:
    """Should reject a text answer without the generated metadata Clairic now always sends."""

    launch_era = {
        "type": "text",
        "value": "INV-1",
        "guess": "INV-1",
        "p_null": 0.1,
        "confidence": 0.9,
    }

    with pytest.raises(ValidationError, match="valid"):
        TextAnswer.model_validate(launch_era)


def test_answers_are_immutable() -> None:
    """Should refuse attribute assignment on an answer."""
    parsed = TextAnswer.model_validate(answers("invoice")["invoice_number"])

    with pytest.raises(ValidationError):
        parsed.value = "edited"  # type: ignore[misc]


def test_integer_answer_rejects_a_fractional_number() -> None:
    """Should reject a fractional value for a field declared with an int parameter."""
    raw = answers("types_present")["amount_with_tax"]

    with pytest.raises(ValidationError):
        NumberAnswer[int].model_validate(raw)


LABELS = {
    "decoder": Decoder,
    "p_null_method": PNullMethod,
    "confidence_method": ConfidenceMethod,
    "grounding_method": GroundingMethod,
    "span_method": SpanMethod,
    "normalization_method": NormalizationMethod,
    "failure_reason": FailureReason,
}


@pytest.mark.parametrize("key", LABELS)
def test_label_aliases_list_every_recorded_value(key: str) -> None:
    """Should list in each label alias every value found in the recorded responses."""

    known = set(get_args(get_args(LABELS[key])[0]))
    recorded: set[Any] = set()
    for path in RESPONSES.glob("*.json"):
        response = load(path.stem)["response"]
        if not isinstance(response, dict):
            continue
        result = cast("dict[str, Any]", response.get("result") or {})
        for answer in cast("dict[str, dict[str, Any]]", result.get("answers") or {}).values():
            if answer.get(key) is not None:
                recorded.add(answer[key])

    assert recorded, f"no recording carries {key}"
    assert recorded <= known
