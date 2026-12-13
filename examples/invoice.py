"""Extract invoices with Clairic, then hand plain values to the rest of the program.

Run with `uv run python examples/invoice.py` after setting CLOUDFLARE_ACCOUNT_ID and
CLOUDFLARE_API_TOKEN (a local .env file works).
"""

import datetime as dt
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field

from clairic import (
    BooleanAnswer,
    Clairic,
    ComputeAnswer,
    DateAnswer,
    EnumAnswer,
    EstimateAnswer,
    EstimateSettings,
    ListAnswer,
    ListSettings,
    NumberAnswer,
    NumberSettings,
    SourceOnlyAnswer,
    TextAnswer,
)

INVOICE = (
    "Invoice INV-2291 from Northwind Supply, issued 2026-09-02, net 30. 4 pallets at $250.00 "
    "each, shipping $80.00. Contact: Dana Ruiz, Priya Shah."
)


class UsdAmount(NumberSettings):
    """Amounts in dollars and cents."""

    unit = "USD"
    decimals = 2


class PaymentDays(EstimateSettings):
    """Days to pay, from 0 to 120, a whole number of days."""

    min = 0
    max = 120
    step = 1


class InvoiceExtraction(BaseModel):
    """What to extract, and how: each field is a Clairic answer."""

    invoice_number: TextAnswer
    due_date: DateAnswer = Field(description="Issue date plus the net payment days")
    total: NumberAnswer[float, UsdAmount] = Field(description="Amount due including shipping")
    contacts: ListAnswer[str]
    po_number: TextAnswer = Field(description="Purchase order number")
    days_to_pay: EstimateAnswer[int, PaymentDays] = Field(
        description="Days after issue until this invoice is paid"
    )


class Invoice(BaseModel):
    """The plain domain object the rest of the program works with."""

    invoice_number: str
    due_date: dt.date
    total: float
    contacts: list[str]
    po_number: str | None
    days_to_pay: int


ORDER = (
    "Invoice INV-2207 from Acme GmbH, issued 3 Nov 2026. 4 x Widget at 12.50 EUR, "
    "2 x Gasket at 3.20 EUR. Paid by card."
)


class Line(BaseModel):
    """One invoice line: the properties of each object in the list."""

    item: str
    quantity: int
    unit_price: float


class FiftyLines(ListSettings):
    """At most 50 lines."""

    max_items = 50


class OrderExtraction(BaseModel):
    """Choices, objects and printed values."""

    issued: SourceOnlyAnswer[dt.date]
    paid: BooleanAnswer
    method: EnumAnswer[Literal["card", "transfer", "cash"]]
    total: ComputeAnswer[float] = Field(description="Sum of quantity times unit price")
    lines: ListAnswer[Line, FiftyLines]


class Order(BaseModel):
    issued: dt.date | None
    method: str | None
    lines: list[Line]


def main() -> None:
    load_dotenv()
    with Clairic() as clairic:
        result = clairic.extract(INVOICE, InvoiceExtraction, reference_date=dt.date(2026, 9, 2))

    data = result.data
    number, po, estimate = data.invoice_number, data.po_number, data.days_to_pay
    print(f"Invoice number: {number.value} (confidence {number.confidence:.4f})")
    print(f"Due date:       {data.due_date.value}")
    print(f"Total:          {data.total.value} USD")
    print(f"PO number:      {po.value} (p_null {po.p_null:.4f})")
    print(f"Days to pay:    {estimate.value} (80% interval {estimate.p10} to {estimate.p90})")
    usage = result.usage
    print(f"Input tokens:   {usage.input_tokens} over {usage.passes} passes (decode steps)")
    print()
    print(result.values_as(Invoice))

    with Clairic() as clairic:
        order = clairic.extract(ORDER, OrderExtraction)

    issued, total = order.data.issued, order.data.total
    print()
    print(f"Issued:         {issued.value} (printed as {issued.printed_value!r})")
    print(f"Paid:           {order.data.paid.value} by {order.data.method.value}")
    print(f"Total:          {total.value} EUR (confidence {total.confidence:.2f})")
    print(order.values_as(Order))


if __name__ == "__main__":
    main()
