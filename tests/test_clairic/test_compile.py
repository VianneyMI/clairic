import datetime as dt
from typing import Annotated, Any, Literal

import pytest
from pydantic import BaseModel, ConfigDict, Field, ValidationError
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
from clairic.settings import (
    ComputeSettings,
    DateEstimateSettings,
    DurationSettings,
    EstimateSettings,
    ForecastSettings,
    ListSettings,
    NumberSettings,
    SourceOnlySettings,
    TextSettings,
)


class UsdAmount(NumberSettings):
    unit = "USD"
    decimals = 2


class PaymentDays(EstimateSettings):
    min = 0
    max = 120
    step = 1


class Days(DurationSettings):
    unit = "days"


class Hours(DurationSettings):
    unit = "hours"


class SaleMonths(DateEstimateSettings):
    min = dt.date(2026, 1, 1)
    max = dt.date(2027, 1, 1)
    step = "month"


class DailyVisitors(ForecastSettings):
    min = 0
    max = 5000
    horizon = 4
    interval = "day"


class Invoice(BaseModel):
    """The invoice example of the Clairic model reference."""

    invoice_number: TextAnswer
    due_date: DateAnswer = Field(description="Issue date plus the net payment days")
    total: NumberAnswer[float, UsdAmount] = Field(description="Amount due including shipping")
    contacts: ListAnswer[str]
    po_number: TextAnswer = Field(description="Purchase order number")
    days_to_pay: EstimateAnswer[int, PaymentDays] = Field(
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
        wait: DurationAnswer[int, Days]
        waited: DurationAnswer[float]
        names: ListAnswer[str]
        quantities: ListAnswer[int]
        prices: ListAnswer[float]
        dates: ListAnswer[dt.date]
        sale: DateEstimateAnswer[SaleMonths]
        visitors: ForecastAnswer[DailyVisitors]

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


class TicketNumber(TextSettings):
    nullable = True
    pattern = r"^T-\d+$"
    min_length = 1
    max_length = 10
    knowledge = False


class BoundedAmount(NumberSettings):
    unit = "USD"
    decimals = 2
    nullable = True
    knowledge = False
    minimum = 0
    maximum = 1000
    exclusive_minimum = -1
    exclusive_maximum = 1001


class Flags(ListSettings):
    max_items = 3
    unit = "flag"
    knowledge = False


class OptionsAll(BaseModel):
    ticket: TextAnswer[TicketNumber]
    amount: NumberAnswer[float, BoundedAmount]
    flags: ListAnswer[str, Flags]


def test_text_number_and_list_options_compile_to_the_recorded_request() -> None:
    """Should compile every text, number and list option as sent in options_all (HTTP 200)."""

    expected = load("options_all")["request"]
    assert isinstance(expected, dict)

    assert fields_payload(OptionsAll) == expected["fields"]


class Euros(ComputeSettings):
    unit = "EUR"


class Deposit(ComputeSettings):
    decimals = 2
    null_threshold = 0.5


class Rent(BaseModel):
    total_rent: ComputeAnswer[float] = Field(description="Total rent over the lease")
    total_rent_int: ComputeAnswer[int, Euros] = Field(description="Total rent over the lease")
    deposit: ComputeAnswer[float, Deposit] = Field(description="The deposit")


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

    class FiftyLines(ListSettings):
        max_items = 50

    class Lines(BaseModel):
        lines: ListAnswer[Line, FiftyLines]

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


class PrintedCents(SourceOnlySettings):
    decimals = 2


class PrintedOrder(BaseModel):
    placed: SourceOnlyAnswer[dt.date]
    placed_time: SourceOnlyAnswer[dt.time]
    shipped: SourceOnlyAnswer[dt.datetime]
    total: SourceOnlyAnswer[float, PrintedCents]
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


class Known(TextSettings):
    knowledge = True


class Knowledge(BaseModel):
    landmark_country: TextAnswer = Field(description="Country where the landmark is")
    landmark_country_known: TextAnswer[Known] = Field(description="Country where the landmark is")
    supplier_city: TextAnswer = Field(description="City where the supplier is headquartered")
    supplier_city_known: TextAnswer[Known] = Field(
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

    class OpenOrClosed(TextSettings):
        enum = ("open", "closed")

    class Status(BaseModel):
        status: TextAnswer[OpenOrClosed]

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


class _HalfSteps(EstimateSettings):
    min = 0
    max = 10
    step = 0.5


class _NoStep(EstimateSettings):
    min = 0
    max = 10


class _TwoDecimals(ListSettings):
    decimals = 2


class _KnownItems(ListSettings):
    knowledge = True


class _UnitItems(ListSettings):
    unit = "USD"


class _BareForecast(BaseModel):
    visitors: ForecastAnswer  # type: ignore[type-arg]


class _WrongSettings(BaseModel):
    total: NumberAnswer[float, PaymentDays]  # pyright: ignore[reportInvalidTypeArguments]


class _NotSettings(BaseModel):
    total: NumberAnswer[float, int]  # pyright: ignore[reportInvalidTypeArguments]


class _BareRequiredSettings(BaseModel):
    days: EstimateAnswer[int, EstimateSettings]


class _SettingsInAnnotated(BaseModel):
    total: Annotated[NumberAnswer[float], UsdAmount]


class _DateBoundsOnNumbers(BaseModel):
    when: EstimateAnswer[int, SaleMonths]  # pyright: ignore[reportInvalidTypeArguments]


class _NumberBoundsOnDates(BaseModel):
    when: DateEstimateAnswer[PaymentDays]  # pyright: ignore[reportInvalidTypeArguments]


class _FractionalStep(BaseModel):
    days: EstimateAnswer[int, _HalfSteps]


class _MissingStep(BaseModel):
    days: EstimateAnswer[int, _NoStep]


class _InvalidName(BaseModel):
    total: TextAnswer = Field(alias="1total")


class _ValidationAlias(BaseModel):
    total: TextAnswer = Field(validation_alias="sum")


class _Empty(BaseModel):
    pass


class _TextListDecimals(BaseModel):
    tags: ListAnswer[str, _TwoDecimals]


class _DateListDecimals(BaseModel):
    dates: ListAnswer[dt.date, _TwoDecimals]


class _DateListKnowledge(BaseModel):
    dates: ListAnswer[dt.date, _KnownItems]


class _BoolList(BaseModel):
    flags: ListAnswer[bool]


class _DatetimeList(BaseModel):
    times: ListAnswer[dt.datetime]


class _TimeList(BaseModel):
    times: ListAnswer[dt.time]  # pyright: ignore[reportInvalidTypeArguments]


class _BytesList(BaseModel):
    blobs: ListAnswer[bytes]  # pyright: ignore[reportInvalidTypeArguments]


class _NumberSettingsOnCompute(BaseModel):
    total: ComputeAnswer[float, UsdAmount]  # pyright: ignore[reportInvalidTypeArguments]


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


class _SettingsProperty(BaseModel):
    total: Annotated[float, UsdAmount]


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


class _ObjectWithSettingsProperty(BaseModel):
    party: ObjectAnswer[_SettingsProperty]


class _ObjectWithBadName(BaseModel):
    party: ObjectAnswer[_BadPropertyName]


class _EmptyObject(BaseModel):
    party: ObjectAnswer[_NoFields]


class _ObjectOfAnswer(BaseModel):
    party: ObjectAnswer[TextAnswer]


class _ObjectListUnit(BaseModel):
    lines: ListAnswer[_Nested, _UnitItems]


class _BoolSourceOnly(BaseModel):
    flag: SourceOnlyAnswer[bool]


class _StrSourceOnly(BaseModel):
    name: SourceOnlyAnswer[str]  # pyright: ignore[reportInvalidTypeArguments]


class _NumberSettingsOnSourceOnly(BaseModel):
    total: SourceOnlyAnswer[float, UsdAmount]  # pyright: ignore[reportInvalidTypeArguments]


class _SettingsOnSourceOnlyDate(BaseModel):
    placed: SourceOnlyAnswer[dt.date, PrintedCents]


class _StrSourceOnlyList(BaseModel):
    names: SourceOnlyListAnswer[str]  # pyright: ignore[reportInvalidTypeArguments]


class _BoolNumber(BaseModel):
    flag: NumberAnswer[bool]


@pytest.mark.parametrize(
    ("model", "message"),
    [
        (_NotAnAnswer, "annotate the field with a Clairic answer type"),
        (_Optional, "do not wrap them in Optional"),
        (_Unparametrized, r"NumberAnswer\[float\]"),
        (_BareForecast, "ForecastAnswer needs settings"),
        (_WrongSettings, "PaymentDays does not apply to NumberAnswer; use a subclass of Number"),
        (_NotSettings, "int does not apply to NumberAnswer"),
        (_BareRequiredSettings, "EstimateSettings leaves max, min unset"),
        (_SettingsInAnnotated, r"pass UsdAmount as the answer's last type argument"),
        (_DateBoundsOnNumbers, "use a subclass of EstimateSettings"),
        (_NumberBoundsOnDates, "use a subclass of DateEstimateSettings"),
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
        (_NumberSettingsOnCompute, "use a subclass of ComputeSettings"),
        (_BoolSourceOnly, "parametrize SourceOnlyAnswer with int, float, date, time or datetime"),
        (_StrSourceOnly, "parametrize SourceOnlyAnswer with int, float, date, time or datetime"),
        (_NumberSettingsOnSourceOnly, "use a subclass of SourceOnlySettings"),
        (_SettingsOnSourceOnlyDate, r"SourceOnlyAnswer\[date\] takes no settings"),
        (_StrSourceOnlyList, "parametrize SourceOnlyListAnswer with int, float or date"),
        (_ObjectOfNested, "object properties must be"),
        (_ObjectOfList, "object properties must be"),
        (_ObjectOfDate, "object properties must be"),
        (_ObjectWithSettingsProperty, "take no settings"),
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
        rain_exposure: DurationAnswer[float, Hours]
        damage: ListAnswer[str]
        quantities: ListAnswer[int]

    raw: dict[str, Any] = answers("types_present")
    data = build_data(Recorded, raw)

    assert data.rain_exposure.unit == "hours"
    assert data.quantities.value == [2, 1, 4]


def test_missing_required_settings_fail_when_the_model_is_defined() -> None:
    """Should refuse an estimate without settings as soon as the model class is defined."""
    with pytest.raises(TypeError, match="Too few arguments"):

        class Missing(BaseModel):
            days: EstimateAnswer[int]  # pyright: ignore[reportInvalidTypeArguments]

        _ = Missing


def test_answers_expose_the_settings_of_their_type() -> None:
    """Should read the settings class from the annotation, with the default when omitted."""
    data = build_data(Invoice, answers("invoice"))

    assert data.total.settings is UsdAmount
    assert data.total.settings.unit == "USD"
    assert data.days_to_pay.settings.max == 120
    assert data.invoice_number.settings is TextSettings
    assert data.contacts.settings is ListSettings


def test_attribute_docstrings_are_sent_as_instructions() -> None:
    """Should send attribute docstrings as instructions when use_attribute_docstrings is set."""

    class Documented(BaseModel):
        model_config = ConfigDict(use_attribute_docstrings=True)

        total: NumberAnswer[float, UsdAmount]
        """Amount due including shipping"""

    assert fields_payload(Documented) == {
        "total": {
            "type": "number",
            "instructions": "Amount due including shipping",
            "unit": "USD",
            "decimals": 2,
        }
    }
