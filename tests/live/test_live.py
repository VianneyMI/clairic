"""Extractions against the real Cloudflare API. Run with `uv run pytest -m live`."""

import datetime as dt
from typing import Literal

import pytest
from helpers import Receipt, receipt_image
from pydantic import BaseModel, Field
from recorded import load

from clairic import (
    AsyncClairic,
    AuthenticationError,
    BooleanAnswer,
    Clairic,
    ComputeAnswer,
    DateAnswer,
    DateEstimateAnswer,
    DateEstimateSettings,
    DatetimeAnswer,
    DurationAnswer,
    DurationSettings,
    EnumAnswer,
    EstimateAnswer,
    EstimateSettings,
    ForecastAnswer,
    ForecastSettings,
    ListAnswer,
    ListSettings,
    NumberAnswer,
    NumberSettings,
    ObjectAnswer,
    SourceOnlyAnswer,
    TextAnswer,
    TextSettings,
    TimeAnswer,
)

pytestmark = pytest.mark.live

EMAIL = (
    "Sent: Tuesday, March 3, 2026 9:14 AM\n"
    "Hi, my order #A-55120 was delivered on Feb 20 at 4:30 PM. I paid $129.99 plus 8% tax. "
    "The lid is cracked and one hinge is bent. The courier left it outside for about 3 hours. "
    "Our meeting is booked for 2026-03-05T14:00:00. Order quantities: 2 chairs, 1 table. "
    "Other deliveries arrived on 2026-01-12 and 2026-02-02."
)


class UsdAmount(NumberSettings):
    unit = "USD"
    decimals = 2


class Hours(DurationSettings):
    unit = "hours"


class Claim(BaseModel):
    order_id: TextAnswer = Field(description="Order number")
    amount_paid: NumberAnswer[float, UsdAmount] = Field(description="Total paid including tax")
    delivery_date: DateAnswer = Field(description="Date the order was delivered")
    delivery_time: TimeAnswer = Field(description="Time of day the order was delivered")
    meeting: DatetimeAnswer = Field(description="When the meeting is booked")
    rain_exposure: DurationAnswer[float, Hours] = Field(
        description="How long the parcel sat outside"
    )
    damage: ListAnswer[str] = Field(description="Each kind of damage described")
    quantities: ListAnswer[int] = Field(description="Quantities of each product ordered")
    other_deliveries: ListAnswer[dt.date] = Field(description="Dates of other deliveries")
    tracking_number: TextAnswer = Field(description="Parcel tracking number")


class Claimed(BaseModel):
    order_id: str
    delivery_date: dt.date
    tracking_number: str | None


def test_every_single_value_and_list_type(clairic: Clairic) -> None:
    """Should extract every single-value and list type from a real response."""

    result = clairic.extract(EMAIL, Claim, reference_date=dt.date(2026, 3, 3))
    data = result.data

    assert data.order_id.value is not None
    assert "A-55120" in data.order_id.value
    assert data.amount_paid.value == pytest.approx(140.39, abs=0.01)
    assert data.delivery_date.value == dt.date(2026, 2, 20)
    assert data.delivery_time.value == dt.time(16, 30)
    assert data.meeting.value == dt.datetime(2026, 3, 5, 14, 0)
    assert data.rain_exposure.value == pytest.approx(3)
    assert data.damage.value
    assert data.quantities.value == [2, 1]
    assert data.other_deliveries.value == [dt.date(2026, 1, 12), dt.date(2026, 2, 2)]
    assert data.tracking_number.value is None
    assert result.request_id is not None
    assert result.values_as(Claimed).tracking_number is None


def test_image_only_receipt(clairic: Clairic) -> None:
    """Should recover the recorded total from the image alone."""

    response = load("receipt")["response"]
    assert isinstance(response, dict)
    result = clairic.extract("", Receipt, images=[receipt_image()])

    assert result.data.total.value == response["result"]["answers"]["total"]["value"]
    assert 0 < result.usage.image_tokens <= result.usage.input_tokens


class LogPrice(EstimateSettings):
    min = 50_000
    max = 5_000_000
    step = 1000
    scale = "log"


class SaleMonth(DateEstimateSettings):
    min = dt.date(2026, 4, 1)
    max = dt.date(2027, 4, 1)
    step = "month"


class Pricing(BaseModel):
    price: EstimateAnswer[int, LogPrice] = Field(description="Likely sale price of the subject")
    sale_month: DateEstimateAnswer[SaleMonth] = Field(description="Month the subject sells")


def test_numeric_and_date_estimates(clairic: Clairic) -> None:
    """Should return distributions ordered from p10 to p90."""

    homes = (
        "Comparable sales, same street, 2025: 12 Oak St, 1,650 sqft, sold $402,000. "
        "18 Oak St, 1,720 sqft, sold $431,000. Subject: 21 Oak St, 1,700 sqft. Listed 2026-04-01."
    )

    data = clairic.extract(homes, Pricing).data

    assert data.price.p10 <= data.price.median <= data.price.p90
    assert data.sale_month.p10 <= data.sale_month.p90
    assert data.sale_month.median.day == 1


class NextThreeDays(ForecastSettings):
    min = 0
    max = 5000
    horizon = 3
    interval = "day"


class Visitors(BaseModel):
    visitors: ForecastAnswer[NextThreeDays] = Field(description="Visitors on each of the next days")


def test_forecast(clairic: Clairic) -> None:
    """Should return one forecast step per horizon step."""

    series = "date,visitors\n" + "\n".join(f"2026-09-{d:02d},{1000 + 10 * d}" for d in range(1, 29))

    forecast = clairic.extract(series, Visitors).data.visitors

    assert len(forecast.value) == len(forecast.steps) == 3


class Meeting(BaseModel):
    attendees: ListAnswer[str] = Field(description="Everyone who attended")


def test_text_list_with_repeated_items(clairic: Clairic) -> None:
    """Should extract a text list whose items occur more than once in the input."""

    notes = "Attendees: Alice, Bob and Alice's manager Carol. Alice sends the report, Bob approves."

    result = clairic.extract(notes, Meeting)

    assert set(result.data.attendees.value) >= {"Alice", "Bob"}
    assert result.data.attendees.spans is not None
    assert len(result.data.attendees.spans) == len(result.data.attendees.value)


class TicketNumber(TextSettings):
    pattern = r"^T-\d+$"
    min_length = 1
    max_length = 10
    knowledge = False


class BoundedAmount(NumberSettings):
    unit = "USD"
    decimals = 2
    minimum = 0
    maximum = 1000
    exclusive_minimum = -1


class ThreeFlags(ListSettings):
    max_items = 3
    knowledge = False


class Ticket(BaseModel):
    ticket: TextAnswer[TicketNumber]
    amount: NumberAnswer[float, BoundedAmount]
    flags: ListAnswer[str, ThreeFlags]


def test_text_number_and_list_options_are_accepted(clairic: Clairic) -> None:
    """Should send every text, number and list option without an InvalidRequestError."""

    result = clairic.extract("Ticket T-42 opened by Ana. Amount 250.00 USD.", Ticket)

    assert result.data.ticket.value == "T-42"
    assert result.data.amount.value == pytest.approx(250)


class Lease(BaseModel):
    total: ComputeAnswer[int] = Field(description="Total rent over the lease")


def test_compute_field(clairic: Clairic) -> None:
    """Should answer a compute field with a typed answer."""

    result = clairic.extract("Rent is 1,200 EUR per month. The lease runs 18 months.", Lease)

    assert result.data.total.guess is not None
    assert 0 <= result.data.total.confidence <= 1


class Payment(BaseModel):
    paid: BooleanAnswer = Field(description="Whether the invoice is paid")
    method: EnumAnswer[Literal["card", "transfer", "cash"]]


def test_boolean_and_enum_fields(clairic: Clairic) -> None:
    """Should answer boolean and enum fields."""

    result = clairic.extract("Invoice INV-2207, 56.40 EUR. Paid by card.", Payment)

    assert result.data.paid.value is True
    assert result.data.method.value == "card"


class Line(BaseModel):
    item: str
    quantity: int
    unit_price: float


class Supplier(BaseModel):
    name: str | None


class Order(BaseModel):
    supplier: ObjectAnswer[Supplier]
    lines: ListAnswer[Line]


class OrderValues(BaseModel):
    lines: list[Line]


def test_objects_and_lists_of_objects(clairic: Clairic) -> None:
    """Should extract an object and a list of objects, and export them as plain values."""

    text = "Invoice from Acme GmbH. 4 x Widget at 12.50 EUR, 2 x Gasket at 3.20 EUR."

    result = clairic.extract(text, Order)

    assert result.data.supplier.value is not None
    assert [line.item for line in result.data.lines.value] == ["Widget", "Gasket"]
    assert result.values_as(OrderValues).lines[0].quantity == 4


class Shipment(BaseModel):
    shipped: SourceOnlyAnswer[dt.datetime] = Field(description="When the order shipped")
    items: SourceOnlyAnswer[int] = Field(description="Number of items")


def test_source_only_fields(clairic: Clairic) -> None:
    """Should answer source-only fields: a valid answer has a value and its printed text."""

    result = clairic.extract("Shipped 2026-11-05T09:30, 7 items.", Shipment)

    for answer in (result.data.shipped, result.data.items):
        if answer.valid:
            assert answer.value is not None
            assert answer.printed_value is not None
        else:
            assert answer.value is None


def test_invalid_token_raises_authentication_error() -> None:
    """Should raise AuthenticationError for a token Cloudflare rejects."""

    client = Clairic(account_id="0123456789abcdef0123456789abcdef", api_token="invalid")
    with client, pytest.raises(AuthenticationError):
        client.extract("Total $10.", Visitors)


@pytest.mark.anyio
async def test_async_client(async_clairic: AsyncClairic) -> None:
    """Should extract with the async client."""

    async with async_clairic as client:
        result = await client.extract(EMAIL, Claim, reference_date=dt.date(2026, 3, 3))

    assert result.data.delivery_date.value == dt.date(2026, 2, 20)
