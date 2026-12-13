"""Compiling extraction models end to end, checked against the recorded requests."""

import datetime as dt
from typing import Any, Literal

import pytest
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from recorded import load, read_answers, read_state

from clairic._compile import build_data, compile_fields
from clairic.answers import (
    BooleanAnswer,
    ComputeAnswer,
    DateAnswer,
    DurationAnswer,
    EnumAnswer,
    EstimateAnswer,
    ListAnswer,
    NumberAnswer,
    SourceOnlyAnswer,
    SourceOnlyListAnswer,
    TextAnswer,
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

    assert compile_fields(Invoice) == request["fields"]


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

    assert compile_fields(OptionsAll) == expected["fields"]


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

    assert compile_fields(Rent) == expected["fields"]


def test_compute_answers_are_typed_with_a_guess() -> None:
    """Should parse compute answers as typed answers carrying a guess."""

    rent = build_data(Rent, read_answers("compute"))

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

    assert compile_fields(Payment) == recorded


def test_boolean_and_enum_answers_parse() -> None:
    """Should parse boolean and enum answers, with no span for booleans."""

    payment = build_data(Payment, read_answers("generated_types"))

    assert payment.paid.value is True
    assert payment.paid.span is None
    assert payment.refunded.value is None
    assert payment.method.value == "card"
    assert payment.currency.value is None


def test_enum_value_outside_the_literal_is_rejected() -> None:
    """Should refuse an enum answer whose value is not one of the declared values."""

    raw = read_answers("generated_types")
    raw["method"]["value"] = "bitcoin"

    with pytest.raises(ValidationError, match="method"):
        build_data(Payment, raw)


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

    assert compile_fields(PrintedOrder) == expected["fields"]


def test_source_only_answers_carry_the_printed_value() -> None:
    """Should normalize printed values and locate them, or mark the answer invalid."""

    text = read_state("source_only")
    order = build_data(PrintedOrder, read_answers("source_only"))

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
    assert compile_fields(Payments) == expected["fields"]

    payments = build_data(Payments, read_answers("source_only_lists"))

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
    assert compile_fields(Knowledge) == expected["fields"]

    data = build_data(Knowledge, read_answers("knowledge_effect"))

    assert data.landmark_country.value is None
    assert data.landmark_country_known.value == "France"
    assert data.landmark_country_known.span is None
    assert data.supplier_city_known.value is None  # not reliable: Cupertino only when asked alone


def test_nested_payload_values_are_copied() -> None:
    """Should not let a caller mutate a list shared with the settings class."""

    class OpenOrClosed(TextSettings):
        enum = ("open", "closed")

    class Status(BaseModel):
        status: TextAnswer[OpenOrClosed]

    first_enum = compile_fields(Status)["status"].get("enum")
    assert first_enum is not None
    first_enum.append("lost")

    assert compile_fields(Status)["status"].get("enum") == ["open", "closed"]


def test_payload_is_a_fresh_copy_on_every_call() -> None:
    """Should build a new payload on every call, unaffected by changes to an earlier one."""

    compile_fields(Invoice)["total"]["decimals"] = 6

    assert compile_fields(Invoice)["total"].get("decimals") == 2


class _Empty(BaseModel):
    pass


def test_recorded_types_compile_and_read_back() -> None:
    """Should read every recorded answer of a full extraction back into the model."""

    class Recorded(BaseModel):
        order_id: TextAnswer
        amount_with_tax: NumberAnswer[float]
        delivery_date: DateAnswer
        rain_exposure: DurationAnswer[float, Hours]
        damage: ListAnswer[str]
        quantities: ListAnswer[int]

    raw: dict[str, Any] = read_answers("types_present")
    data = build_data(Recorded, raw)

    assert data.rain_exposure.unit == "hours"
    assert data.quantities.value == [2, 1, 4]


def test_answers_expose_the_settings_of_their_type() -> None:
    """Should read the settings class from the annotation, with the default when omitted."""

    data = build_data(Invoice, read_answers("invoice"))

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

    assert compile_fields(Documented) == {
        "total": {
            "type": "number",
            "instructions": "Amount due including shipping",
            "unit": "USD",
            "decimals": 2,
        }
    }


@pytest.mark.parametrize(
    ("model", "message"),
    [
        (_Empty, "no fields"),
    ],
)
def test_invalid_models_are_rejected_with_the_field_name(
    model: type[BaseModel], message: str
) -> None:
    """Should raise ModelDefinitionError naming the problem before any request."""

    with pytest.raises(ModelDefinitionError, match=message) as raised:
        compile_fields(model)

    assert model.__name__ in str(raised.value)
