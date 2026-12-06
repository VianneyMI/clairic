import datetime as dt
from typing import Annotated, Any, Literal

import pytest
from pydantic import BaseModel, Field, ValidationError
from recorded import answers, load, state

from clairic._compile import build_data, fields_payload
from clairic.answers import (
    BooleanAnswer,
    ComputeAnswer,
    DateAnswer,
    DateEstimateAnswer,
    DatetimeAnswer,
    DurationAnswer,
    EnumAnswer,
    EstimateAnswer,
    ForecastAnswer,
    ListAnswer,
    NumberAnswer,
    ObjectAnswer,
    SourceOnlyAnswer,
    SourceOnlyListAnswer,
    TextAnswer,
    TimeAnswer,
)
from clairic.errors import ModelDefinitionError
from clairic.specs import Compute, Date, Duration, Estimate, Forecast, List, Number, Text


class Invoice(BaseModel):
    """The invoice example of the Clairic model reference."""

    invoice_number: TextAnswer
    due_date: DateAnswer = Field(description="Issue date plus the net payment days")
    total: Annotated[NumberAnswer[float], Number(decimals=2, unit="USD")] = Field(
        description="Amount due including shipping"
    )
    contacts: ListAnswer[str]
    po_number: TextAnswer = Field(description="Purchase order number")
    days_to_pay: Annotated[EstimateAnswer[int], Estimate(min=0, max=120, step=1)] = Field(
        description="Days after issue until this invoice is paid"
    )


def test_reference_invoice_compiles_to_the_documented_fields() -> None:
    """Should produce the `fields` object of the Clairic reference invoice example."""
    request = load("invoice")["request"]
    assert isinstance(request, dict)

    assert fields_payload(Invoice) == request["fields"]


def test_every_field_type_compiles_with_its_implied_options() -> None:
    """Should derive integer and list items from the answer type parameters."""

    class Everything(BaseModel):
        count: NumberAnswer[int]
        when: DateAnswer
        at: TimeAnswer
        meeting: DatetimeAnswer
        wait: Annotated[DurationAnswer[int], Duration(unit="days")]
        waited: DurationAnswer[float]
        names: ListAnswer[str]
        quantities: ListAnswer[int]
        prices: ListAnswer[float]
        dates: ListAnswer[dt.date]
        sale: Annotated[
            DateEstimateAnswer,
            Estimate(min=dt.date(2026, 1, 1), max=dt.date(2027, 1, 1), step="month"),
        ]
        visitors: Annotated[ForecastAnswer, Forecast(min=0, max=5000, horizon=4, interval="day")]

    assert fields_payload(Everything) == {
        "count": {"type": "number", "integer": True},
        "when": {"type": "date"},
        "at": {"type": "time"},
        "meeting": {"type": "datetime"},
        "wait": {"type": "duration", "unit": "days", "integer": True},
        "waited": {"type": "duration", "unit": "seconds"},
        "names": {"type": "list", "items": "text"},
        "quantities": {"type": "list", "items": "number", "integer": True},
        "prices": {"type": "list", "items": "number"},
        "dates": {"type": "list", "items": "date"},
        "sale": {"type": "estimate", "min": "2026-01-01", "max": "2027-01-01", "step": "month"},
        "visitors": {"type": "forecast", "min": 0, "max": 5000, "horizon": 4, "interval": "day"},
    }


def test_alias_is_the_clairic_field_name() -> None:
    """Should send the alias as the field name, allowing dots and dashes."""

    class Aliased(BaseModel):
        invoice_number: TextAnswer = Field(alias="invoice.number")
        total_usd: NumberAnswer[float] = Field(alias="total-usd")

    assert set(fields_payload(Aliased)) == {"invoice.number", "total-usd"}


def test_aliased_answers_are_read_back_into_the_model() -> None:
    """Should fill aliased attributes from answers keyed by the Clairic field name."""

    class Aliased(BaseModel):
        invoice_number: TextAnswer = Field(alias="invoice.number")
        total_usd: NumberAnswer[float] = Field(alias="total-usd")

    data = build_data(Aliased, answers("options_state_text"))

    assert data.invoice_number.value == "INV-9"
    assert data.total_usd.value == 10


class OptionsAll(BaseModel):
    ticket: Annotated[
        TextAnswer,
        Text(nullable=True, pattern=r"^T-\d+$", min_length=1, max_length=10, knowledge=False),
    ]
    amount: Annotated[
        NumberAnswer[float],
        Number(
            unit="USD",
            decimals=2,
            nullable=True,
            knowledge=False,
            minimum=0,
            maximum=1000,
            exclusive_minimum=-1,
            exclusive_maximum=1001,
        ),
    ]
    flags: Annotated[ListAnswer[str], List(max_items=3, unit="flag", knowledge=False)]


def test_text_number_and_list_options_compile_to_the_recorded_request() -> None:
    """Should compile every text, number and list option as sent in options_all (HTTP 200)."""

    expected = load("options_all")["request"]
    assert isinstance(expected, dict)

    assert fields_payload(OptionsAll) == expected["fields"]


class Rent(BaseModel):
    total_rent: ComputeAnswer[float] = Field(description="Total rent over the lease")
    total_rent_int: Annotated[ComputeAnswer[int], Compute(unit="EUR")] = Field(
        description="Total rent over the lease"
    )
    deposit: Annotated[ComputeAnswer[float], Compute(decimals=2, null_threshold=0.5)] = Field(
        description="The deposit"
    )


def test_compute_fields_compile_to_the_recorded_request() -> None:
    """Should send compute fields, with integer for ComputeAnswer[int] (compute, HTTP 200)."""

    expected = load("compute")["request"]
    assert isinstance(expected, dict)

    assert fields_payload(Rent) == expected["fields"]


def test_compute_answers_are_typed_with_a_guess() -> None:
    """Should parse compute answers as typed answers carrying a guess."""

    rent = build_data(Rent, answers("compute"))

    assert rent.total_rent.value == 21600
    assert rent.total_rent.guess == 21600
    assert rent.total_rent_int.value == 21600
    assert 0 <= rent.deposit.confidence <= 1


class Payment(BaseModel):
    paid: BooleanAnswer = Field(description="Whether the invoice is paid")
    refunded: BooleanAnswer = Field(description="Whether the invoice was refunded")
    method: EnumAnswer[Literal["card", "transfer", "cash"]]
    currency: EnumAnswer[Literal["USD", "GBP"]] = Field(description="Currency")


def test_boolean_and_enum_fields_compile_to_the_recorded_request() -> None:
    """Should send enum values from the Literal (generated_types, HTTP 200)."""

    expected = load("generated_types")["request"]
    assert isinstance(expected, dict)
    recorded = {
        name: expected["fields"][name] for name in ("paid", "refunded", "method", "currency")
    }

    assert fields_payload(Payment) == recorded


def test_boolean_and_enum_answers_parse() -> None:
    """Should parse boolean and enum answers, with no span for booleans."""

    payment = build_data(Payment, answers("generated_types"))

    assert payment.paid.value is True
    assert payment.paid.span is None
    assert payment.refunded.value is None
    assert payment.method.value == "card"
    assert payment.currency.value is None


def test_enum_value_outside_the_literal_is_rejected() -> None:
    """Should refuse an enum answer whose value is not one of the declared values."""

    raw = {
        **answers("generated_types"),
        "method": {**answers("generated_types")["method"], "value": "bitcoin"},
    }

    with pytest.raises(ValidationError, match="method"):
        build_data(Payment, raw)


class Party(BaseModel):
    name: str | None
    email: str | None
    phone: str | None


class Seller(BaseModel):
    name: str | None
    vip: bool | None


class Carrier(BaseModel):
    name: str | None


class Parties(BaseModel):
    buyer: ObjectAnswer[Party]
    seller: ObjectAnswer[Seller]
    carrier: ObjectAnswer[Carrier] = Field(description="Shipping carrier")


def test_objects_compile_to_the_recorded_request() -> None:
    """Should turn model fields into object properties (objects, HTTP 200)."""

    expected = load("objects")["request"]
    assert isinstance(expected, dict)

    assert fields_payload(Parties) == expected["fields"]


def test_objects_parse_with_null_properties() -> None:
    """Should parse objects whose properties the input lacks as None, and absent objects."""

    parties = build_data(Parties, answers("objects"))

    assert parties.buyer.value == Party(name="Maya Chen", email="maya@example.com", phone=None)
    assert parties.seller.value is not None
    assert parties.seller.value.vip is None
    assert parties.carrier.value is None


class Line(BaseModel):
    item: str
    quantity: int
    unit_price: float


def test_lists_of_objects_compile_to_the_recorded_request() -> None:
    """Should send object items with integer and enum properties (invoice_full, HTTP 200)."""

    class Lines(BaseModel):
        lines: Annotated[ListAnswer[Line], List(max_items=50)]

    expected = load("invoice_full")["request"]
    assert isinstance(expected, dict)

    assert fields_payload(Lines)["lines"] == expected["fields"]["lines"]


def test_property_options_follow_the_annotation() -> None:
    """Should map Literal to enum, unwrap optional types, and use aliases and descriptions."""

    class Shipment(BaseModel):
        status: Literal["sent", "lost"] | None
        weight: float = Field(alias="weight-kg", description="Weight in kilograms")

    class Model(BaseModel):
        shipment: ObjectAnswer[Shipment]

    assert fields_payload(Model)["shipment"]["properties"] == {
        "status": {"type": "enum", "enum": ["sent", "lost"]},
        "weight-kg": {"type": "number", "instructions": "Weight in kilograms"},
    }


class PrintedOrder(BaseModel):
    placed: SourceOnlyAnswer[dt.date]
    placed_time: SourceOnlyAnswer[dt.time]
    shipped: SourceOnlyAnswer[dt.datetime]
    total: Annotated[SourceOnlyAnswer[float], Number(decimals=2)]
    items: SourceOnlyAnswer[int]


def test_source_only_fields_compile_to_the_recorded_request() -> None:
    """Should send the type matching the argument with source_only (source_only, HTTP 200)."""

    expected = load("source_only")["request"]
    assert isinstance(expected, dict)

    assert fields_payload(PrintedOrder) == expected["fields"]


def test_source_only_answers_carry_the_printed_value() -> None:
    """Should normalize printed values and locate them, or mark the answer invalid."""

    text = state("source_only")
    order = build_data(PrintedOrder, answers("source_only"))

    assert order.shipped.value == dt.datetime(2026, 11, 5, 9, 30)
    assert order.shipped.printed_value == "2026-11-05T09:30"
    span = order.shipped.span
    assert span is not None
    assert text[span.start : span.end] == order.shipped.printed_value
    assert order.items.value == 7
    assert order.placed.value is None
    assert order.placed.valid is False
    assert order.placed.failure_reason == "invalid_printed_temporal"
    assert order.total.failure_reason == "invalid_printed_number"


class Payments(BaseModel):
    amounts: SourceOnlyListAnswer[float]
    dates: SourceOnlyListAnswer[dt.date]


def test_source_only_lists_compile_and_parse() -> None:
    """Should send source-only lists and read an invalid one as empty (source_only_lists)."""

    expected = load("source_only_lists")["request"]
    assert isinstance(expected, dict)
    assert fields_payload(Payments) == expected["fields"]

    payments = build_data(Payments, answers("source_only_lists"))

    assert payments.amounts.value == []
    assert payments.amounts.valid is False
    assert payments.dates.value == [dt.date(2026, 1, 5), dt.date(2026, 2, 5)]


class Knowledge(BaseModel):
    landmark_country: TextAnswer = Field(description="Country where the landmark is")
    landmark_country_known: Annotated[TextAnswer, Text(knowledge=True)] = Field(
        description="Country where the landmark is"
    )
    supplier_city: TextAnswer = Field(description="City where the supplier is headquartered")
    supplier_city_known: Annotated[TextAnswer, Text(knowledge=True)] = Field(
        description="City where the supplier is headquartered"
    )


def test_knowledge_lets_text_answers_come_from_prior_knowledge() -> None:
    """Should answer a fact the input does not state only with knowledge (knowledge_effect)."""

    expected = load("knowledge_effect")["request"]
    assert isinstance(expected, dict)
    assert fields_payload(Knowledge) == expected["fields"]

    data = build_data(Knowledge, answers("knowledge_effect"))

    assert data.landmark_country.value is None
    assert data.landmark_country_known.value == "France"
    assert data.landmark_country_known.span is None
    assert data.supplier_city_known.value is None  # not reliable: Cupertino only when asked alone


def test_nested_payload_values_are_copied() -> None:
    """Should not let a caller mutate a cached list option."""

    class Status(BaseModel):
        status: Annotated[TextAnswer, Text(enum=("open", "closed"))]

    fields_payload(Status)["status"]["enum"].append("lost")

    assert fields_payload(Status)["status"]["enum"] == ["open", "closed"]


def test_payload_is_a_fresh_copy_on_every_call() -> None:
    """Should not let a caller mutate the cached compilation."""
    fields_payload(Invoice)["total"]["decimals"] = 6

    assert fields_payload(Invoice)["total"]["decimals"] == 2


class _NotAnAnswer(BaseModel):
    total: float


class _Optional(BaseModel):
    total: TextAnswer | None


class _Unparametrized(BaseModel):
    total: NumberAnswer  # type: ignore[type-arg]


class _MissingSpec(BaseModel):
    days: EstimateAnswer[int]


class _WrongSpec(BaseModel):
    total: Annotated[NumberAnswer[float], Text()]


class _TwoSpecs(BaseModel):
    total: Annotated[NumberAnswer[float], Number(decimals=1), Number(decimals=2)]


class _DateBoundsOnNumbers(BaseModel):
    when: Annotated[EstimateAnswer[int], Estimate(min=dt.date(2026, 1, 1), max=dt.date(2027, 1, 1))]


class _NumberBoundsOnDates(BaseModel):
    when: Annotated[DateEstimateAnswer, Estimate(min=0, max=10)]


class _FractionalStep(BaseModel):
    days: Annotated[EstimateAnswer[int], Estimate(min=0, max=10, step=0.5)]


class _MissingStep(BaseModel):
    days: Annotated[EstimateAnswer[int], Estimate(min=0, max=10)]


class _InvalidName(BaseModel):
    total: TextAnswer = Field(alias="1total")


class _ValidationAlias(BaseModel):
    total: TextAnswer = Field(validation_alias="sum")


class _Empty(BaseModel):
    pass


class _TextListDecimals(BaseModel):
    tags: Annotated[ListAnswer[str], List(decimals=2)]


class _DateListDecimals(BaseModel):
    dates: Annotated[ListAnswer[dt.date], List(decimals=2)]


class _DateListKnowledge(BaseModel):
    dates: Annotated[ListAnswer[dt.date], List(knowledge=True)]


class _BoolList(BaseModel):
    flags: ListAnswer[bool]


class _DatetimeList(BaseModel):
    times: ListAnswer[dt.datetime]


class _TimeList(BaseModel):
    times: ListAnswer[dt.time]  # pyright: ignore[reportInvalidTypeArguments]


class _BytesList(BaseModel):
    blobs: ListAnswer[bytes]  # pyright: ignore[reportInvalidTypeArguments]


class _NumberSpecOnCompute(BaseModel):
    total: Annotated[ComputeAnswer[float], Number(decimals=2)]


class _StrEnum(BaseModel):
    method: EnumAnswer[str]


class _UnionOfLiterals(BaseModel):
    method: EnumAnswer[Literal["card"] | Literal["cash"]]


class _UnparametrizedEnum(BaseModel):
    method: EnumAnswer  # type: ignore[type-arg]


class _Nested(BaseModel):
    name: str


class _NestedProperty(BaseModel):
    owner: _Nested


class _ListProperty(BaseModel):
    tags: list[str]


class _DateProperty(BaseModel):
    when: dt.date


class _SpecProperty(BaseModel):
    total: Annotated[float, Number(decimals=2)]


class _BadPropertyName(BaseModel):
    total: float = Field(alias="1total")


class _NoFields(BaseModel):
    pass


class _ObjectOfNested(BaseModel):
    party: ObjectAnswer[_NestedProperty]


class _ObjectOfList(BaseModel):
    party: ObjectAnswer[_ListProperty]


class _ObjectOfDate(BaseModel):
    party: ObjectAnswer[_DateProperty]


class _ObjectWithSpecProperty(BaseModel):
    party: ObjectAnswer[_SpecProperty]


class _ObjectWithBadName(BaseModel):
    party: ObjectAnswer[_BadPropertyName]


class _EmptyObject(BaseModel):
    party: ObjectAnswer[_NoFields]


class _ObjectOfAnswer(BaseModel):
    party: ObjectAnswer[TextAnswer]


class _ObjectListUnit(BaseModel):
    lines: Annotated[ListAnswer[_Nested], List(unit="USD")]


class _BoolSourceOnly(BaseModel):
    flag: SourceOnlyAnswer[bool]


class _StrSourceOnly(BaseModel):
    name: SourceOnlyAnswer[str]  # pyright: ignore[reportInvalidTypeArguments]


class _TextSpecOnSourceOnly(BaseModel):
    total: Annotated[SourceOnlyAnswer[float], Text()]


class _SourceOnlyKnowledge(BaseModel):
    total: Annotated[SourceOnlyAnswer[float], Number(knowledge=True)]


class _SourceOnlyNullThreshold(BaseModel):
    placed: Annotated[SourceOnlyAnswer[dt.date], Date(null_threshold=0.5)]


class _StrSourceOnlyList(BaseModel):
    names: SourceOnlyListAnswer[str]  # pyright: ignore[reportInvalidTypeArguments]


class _SourceOnlyListKnowledge(BaseModel):
    amounts: Annotated[SourceOnlyListAnswer[float], List(knowledge=True)]


class _BoolNumber(BaseModel):
    flag: NumberAnswer[bool]


@pytest.mark.parametrize(
    ("model", "message"),
    [
        (_NotAnAnswer, "annotate the field with a Clairic answer type"),
        (_Optional, "do not wrap them in Optional"),
        (_Unparametrized, r"NumberAnswer\[float\]"),
        (_MissingSpec, "add an Estimate"),
        (_WrongSpec, "use Number"),
        (_TwoSpecs, "at most one spec"),
        (_DateBoundsOnNumbers, "use DateEstimateAnswer"),
        (_NumberBoundsOnDates, "needs date bounds"),
        (_FractionalStep, "whole-number step"),
        (_MissingStep, "whole-number step"),
        (_InvalidName, "field names must match"),
        (_ValidationAlias, "validation_alias"),
        (_Empty, "no fields"),
        (_TextListDecimals, "decimals applies to number lists only"),
        (_DateListDecimals, "decimals applies to number lists only"),
        (_DateListKnowledge, "knowledge applies to text and number lists only"),
        (_BoolList, "parametrize ListAnswer with str, int, float, date or a Pydantic model"),
        (_DatetimeList, "parametrize ListAnswer with str, int, float, date or a Pydantic model"),
        (_TimeList, "parametrize ListAnswer with str, int, float, date or a Pydantic model"),
        (_BytesList, "parametrize ListAnswer with str, int, float, date or a Pydantic model"),
        (_NumberSpecOnCompute, "use Compute"),
        (_BoolSourceOnly, "parametrize SourceOnlyAnswer with int, float, date, time or datetime"),
        (_StrSourceOnly, "parametrize SourceOnlyAnswer with int, float, date, time or datetime"),
        (_TextSpecOnSourceOnly, "use Number"),
        (_SourceOnlyKnowledge, "cannot take knowledge"),
        (_SourceOnlyNullThreshold, "cannot take null_threshold"),
        (_StrSourceOnlyList, "parametrize SourceOnlyListAnswer with int, float or date"),
        (_SourceOnlyListKnowledge, "cannot take knowledge"),
        (_ObjectOfNested, "object properties must be"),
        (_ObjectOfList, "object properties must be"),
        (_ObjectOfDate, "object properties must be"),
        (_ObjectWithSpecProperty, "take no spec"),
        (_ObjectWithBadName, "field names must match"),
        (_EmptyObject, "an object needs one"),
        (_ObjectOfAnswer, "Pydantic model of plain fields"),
        (_ObjectListUnit, "take only max_items"),
        (_StrEnum, "one Literal of strings"),
        (_UnionOfLiterals, "one Literal of strings"),
        (_UnparametrizedEnum, r'EnumAnswer\[Literal\["a", "b"\]\]'),
        (_BoolNumber, "parametrize NumberAnswer with int or float"),
    ],
)
def test_invalid_models_are_rejected_with_the_field_name(
    model: type[BaseModel], message: str
) -> None:
    """Should raise ModelDefinitionError naming the problem before any request."""
    with pytest.raises(ModelDefinitionError, match=message) as raised:
        fields_payload(model)

    assert model.__name__ in str(raised.value)


def test_recorded_types_compile_and_read_back() -> None:
    """Should read every recorded answer of a full extraction back into the model."""

    class Recorded(BaseModel):
        order_id: TextAnswer
        amount_with_tax: NumberAnswer[float]
        delivery_date: DateAnswer
        rain_exposure: Annotated[DurationAnswer[float], Duration(unit="hours")]
        damage: ListAnswer[str]
        quantities: ListAnswer[int]

    raw: dict[str, Any] = answers("types_present")
    data = build_data(Recorded, raw)

    assert data.rain_exposure.unit == "hours"
    assert data.quantities.value == [2, 1, 4]
