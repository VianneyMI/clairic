# clairic

clairic is a typed Python SDK for [Clairic](https://developers.cloudflare.com/workers-ai/models/clairic/),
Cloudflare's Workers AI extraction model. Clairic reads a text and returns values for the fields you
name, whether extracted, computed, estimated or forecast. Each value comes with signals for
deciding what to automate: a confidence score, a probability of absence, a source span or a
percentile range. clairic turns your Pydantic model into the request and gives the answers back as
that model.

## Features

- Declare fields as a Pydantic model, with one answer type per field.
- Read each value with its confidence, probability of absence, span or percentiles one attribute
  away, and see whether Clairic's written answer was valid.
- Use all thirteen Clairic field types, from text and choices to objects, computations and
  forecasts.
- Catch invalid declarations before any request.
- Export plain values to your own domain model with `values_as`.
- Read Cloudflare's documentation in your editor, through the docstrings.
- Use a sync or an async client, fully typed for pyright.

## Installation

```sh
pip install clairic
```

Python 3.11 or later. The client reads `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`, or takes
them as arguments with `Clairic(account_id="...", api_token="...")`. Create the token in the
Cloudflare dashboard with access to Workers AI.

## Usage

> The examples below extract the same invoice. Outputs come from a call to Clairic.

### Basic usage

```python
from typing import Annotated

from pydantic import BaseModel, Field

from clairic import Clairic, DateAnswer, ListAnswer, Number, NumberAnswer, TextAnswer

INVOICE = (
    "Invoice INV-2291 from Northwind Supply, issued 2026-09-02, net 30. 4 pallets at $250.00 "
    "each, shipping $80.00. Contact: Dana Ruiz, Priya Shah."
)


# Declaring the fields to extract
class InvoiceExtraction(BaseModel):
    invoice_number: TextAnswer
    due_date: DateAnswer = Field(description="Issue date plus the net payment days")
    total: Annotated[NumberAnswer[float], Number(decimals=2, unit="USD")] = Field(
        description="Amount due including shipping"
    )
    contacts: ListAnswer[str]
    po_number: TextAnswer = Field(description="Purchase order number")


# Extracting
with Clairic() as clairic:
    result = clairic.extract(INVOICE, InvoiceExtraction)

invoice = result.data

invoice.invoice_number.value  # 'INV-2291'
invoice.due_date.value  # datetime.date(2026, 10, 2), computed from the issue date and net 30
invoice.total.value  # 1080.0, computed from the pallets and shipping
invoice.total.confidence  # 0.99782
invoice.contacts.value  # ['Dana Ruiz', 'Priya Shah']

invoice.po_number.value  # None
invoice.po_number.p_null  # 0.9996, the probability that the PO number is absent
```

### Estimates

An estimate field asks Clairic for a number the text only hints at. Continuing from the previous
example:

```python
from clairic import Estimate, EstimateAnswer


# Adding an estimate to the extraction model
class InvoiceForecast(InvoiceExtraction):
    days_to_pay: Annotated[EstimateAnswer[int], Estimate(min=0, max=120, step=1)] = Field(
        description="Days after issue until this invoice is paid"
    )


with Clairic() as clairic:
    result = clairic.extract(INVOICE, InvoiceForecast)

days = result.data.days_to_pay

days.value  # 27, the mean rounded to the step
days.p10  # 10
days.p90  # 41
```

### Plain values

`values_as` copies each answer value into the same-named field of your own model, ready for the rest
of your program. Continuing from the previous example:

```python
import datetime as dt


class Invoice(BaseModel):
    invoice_number: str
    due_date: dt.date
    total: float
    contacts: list[str]
    po_number: str | None
    days_to_pay: int


result.values_as(Invoice)
# Invoice(invoice_number='INV-2291', due_date=datetime.date(2026, 10, 2), total=1080.0,
#         contacts=['Dana Ruiz', 'Priya Shah'], po_number=None, days_to_pay=27)
```

Pydantic validates the values on the way. A `None` landing in a field typed `str` raises
`ValidationError`, and `str | None` accepts it.

### Choices, objects and printed values

Booleans, closed sets of values, objects and lists of objects take their shape from the annotation.
A source-only field keeps only what the text prints, as printed. Continuing from the basic example:

```python
import datetime as dt
from typing import Literal

from clairic import BooleanAnswer, ComputeAnswer, EnumAnswer, List, SourceOnlyAnswer

ORDER = (
    "Invoice INV-2207 from Acme GmbH, issued 3 Nov 2026. 4 x Widget at 12.50 EUR, "
    "2 x Gasket at 3.20 EUR. Paid by card."
)


class Line(BaseModel):
    item: str
    quantity: int
    unit_price: float


class OrderExtraction(BaseModel):
    issued: SourceOnlyAnswer[dt.date]
    paid: BooleanAnswer
    method: EnumAnswer[Literal["card", "transfer", "cash"]]
    total: ComputeAnswer[float] = Field(description="Sum of quantity times unit price")
    lines: Annotated[ListAnswer[Line], List(max_items=50)]


with Clairic() as clairic:
    order = clairic.extract(ORDER, OrderExtraction).data

order.issued.value  # datetime.date(2026, 11, 3)
order.issued.printed_value  # '3 Nov 2026'
order.paid.value  # True
order.method.value  # 'card'
order.total.value  # 56.4, with a confidence of 0.29
order.lines.value
# [Line(item='Widget', quantity=4, unit_price=12.5), Line(item='Gasket', quantity=2, unit_price=3.2)]
```

`values_as` exports objects and lists of objects too, so a domain model can declare
`lines: list[Line]`.

## Declaring fields

Each field of the extraction model has an answer type, which sets the Clairic field type and the
shape of the answer. An `Annotated` spec sets its options, `Field(description=...)` holds the
instructions, and a Pydantic `alias` sets the field name sent to Clairic.

Clairic answers fields in two ways. **Generated** fields are written by Clairic as JSON, then
checked against the field's options. **Typed** fields are scored: Clairic ranks the candidate
values and reports the best one as `guess`.

| Answer type | Clairic type | Spec (options) |
|---|---|---|
| `TextAnswer` | `text`, generated | `Text(nullable, knowledge, enum, pattern, min_length, max_length)` |
| `NumberAnswer[float]`, `NumberAnswer[int]` | `number`, generated (`int` requests whole numbers) | `Number(unit, decimals, nullable, knowledge, enum, minimum, maximum, exclusive_minimum, exclusive_maximum)` |
| `BooleanAnswer` | `boolean`, generated | `Boolean(nullable)` |
| `EnumAnswer[Literal["a", "b"]]` | `enum`, generated, values from the `Literal` | `Enum(nullable)` |
| `ObjectAnswer[Model]` | `object`, generated, properties from the model's fields | `Object(nullable)` |
| `SourceOnlyAnswer[T]`, T an `int`, `float`, `date`, `time` or `datetime` | the matching type with `source_only`, generated | `Number(...)`, `Date(...)`, `Time(...)` or `Datetime(...)`, without `knowledge` or `null_threshold` |
| `ListAnswer[T]`, T a `str`, `int`, `float`, `date` or model | `list`, generated | `List(unit, decimals, max_items, knowledge, enum)`: `decimals` for numbers, `knowledge` for texts and numbers, only `max_items` for objects |
| `SourceOnlyListAnswer[T]`, T an `int`, `float` or `date` | `list` with `source_only`, generated | `List(unit, decimals, max_items, enum)` |
| `DateAnswer`, `TimeAnswer`, `DatetimeAnswer` | `date`, `time`, `datetime`, typed | `Date(null_threshold)`, `Time(...)`, `Datetime(...)` |
| `DurationAnswer[float]`, `DurationAnswer[int]` | `duration`, typed | `Duration(unit, null_threshold, decimals)`, unit defaults to seconds |
| `ComputeAnswer[float]`, `ComputeAnswer[int]` | `compute`, typed: a number derived from the input | `Compute(unit, decimals, null_threshold)` |
| `EstimateAnswer[int]`, `EstimateAnswer[float]` | `estimate` with number bounds | `Estimate(min, max, step, scale, unit)`, required |
| `DateEstimateAnswer` | `estimate` with date bounds | `Estimate(min=date, max=date, step="month")`, required |
| `ForecastAnswer` | `forecast` of a series | `Forecast(min, max, horizon, interval, step, scale, unit)`, required |

Object properties come from a plain model whose fields are `str`, `int`, `float`, `bool` or a
`Literal` of strings. Clairic returns `null` for a property the text lacks, so declare such fields
`| None`.

Some options behave unexpectedly in December 2026 probes. With `nullable=False`, Clairic invents a
missing value and still marks it valid. `knowledge=True` lets text answers come from prior knowledge ("France" for the Eiffel Tower), but not reliably. `compute` totals were
sometimes wrong, with a low `confidence`. Import specs by name (`from clairic import Enum, List`),
since `Enum` and `List` shadow standard names.

Declarations are checked before any request. A field with a plain type, a missing or mismatched
spec, or an option Clairic rejects (such as `decimals=7`, or `scale="log"` with `min=0`) raises
`ModelDefinitionError` or `ValueError` with the problem named.

Fields that depend on today's date, or on dates written as day and month only, need a `reference_date`:

```python
clairic.extract(text, InvoiceExtraction, reference_date=date(2026, 9, 2))
```

## Reading answers

Every answer holds a `value` and the metadata Clairic attaches to it, all typed for your editor.

| Answers | Attributes |
|---|---|
| Generated: text, number, boolean, enum, object, source-only, lists | `value`, `valid`, `complete`, `confidence` (the probability of the written value), `p_null`, and `failure_reason` when invalid |
| Generated single values | `raw` (the JSON Clairic wrote), `decoder`, `tokens`, and `span`: end-exclusive offsets into the input (`text[span.start:span.end]`), `None` when the value is not printed there exactly once |
| Source-only values | `printed_value`, the text as printed |
| Lists | `confidences`, `p_nulls` and `spans`, one per item. Date lists have no spans |
| Typed: date, time, datetime, duration, compute | `value`, `guess` (the best candidate, even when `value` is `None`), `confidence` (the probability of `guess`), `p_null` |
| Estimates | `value` (the mean rounded to the `step` grid), `mean`, `median`, `p10`, `p90`. With number bounds, `p_below` and `p_above` hold the probability mass below `min` and above `max` |
| Forecasts | Per-step lists `value`, `median`, `p10`, `p90`, and `steps` with the full estimate of each step |

A generated answer is invalid when what Clairic wrote breaks the field's options, such as a
source-only date printed as "Friday": `value` is `None` (an empty list for lists) and
`failure_reason` says why. A typed answer is never invalid: `value` turns to `None` when `p_null`
exceeds the field's `null_threshold`, 0.5 by default.

The p10 to p90 range is an 80% interval. Cloudflare publishes calibration measurements, and
intervals can come out too narrow on new kinds of data.

## Storing results

A `Result` serializes to JSON and back with its answers, token usage and request id:

```python
stored = result.model_dump_json()
result = Result[InvoiceExtraction].model_validate_json(stored)
```

## Async

```python
from clairic import AsyncClairic

async with AsyncClairic() as clairic:
    result = await clairic.extract(text, InvoiceExtraction)
```

## Errors

| Exception | When |
|---|---|
| `ModelDefinitionError` | The extraction model is invalid for Clairic. Raised before any request. |
| `ClairicConfigurationError` | The account id or token is missing. |
| `AuthenticationError` | HTTP 401: invalid token or unknown account. |
| `InvalidRequestError` | HTTP 400 or 422: Cloudflare rejected the request content. |
| `ContextWindowExceededError` | HTTP 413: the input and field definitions exceed Clairic's 65,273-token limit. |
| `APIError` | Any other error response, or answers outside the model's shape. Base class of the API errors. |
| `APIConnectionError`, `APITimeoutError` | Cloudflare was unreachable, or the timeout expired (30 seconds by default). |

API errors carry `status_code`, the Cloudflare error `code`, `message` and `request_id`.

When a generated answer comes back invalid, for example a value Clairic could not normalize, its
`value` is `None` and Clairic reports `truncated: true`. The client then sets `result.truncated` and
emits `ClairicInvalidAnswerWarning` naming the fields. Turn it into an error with
`warnings.simplefilter("error", ClairicInvalidAnswerWarning)`.

## Cost

Cloudflare prices Clairic per input token, at $0.10 per million at the time of writing.
`result.usage.input_tokens` counts every prompt token, retries included, and `output_tokens` the
tokens Clairic generates for its generated answers. In December 2026 the invoice extraction with
its estimate took 1,808 input tokens over 9 decode steps (`usage.passes`).

## Preview status

Clairic is a preview model. Cloudflare provides it as is and may withdraw it at any time. Field
options and answers can change too, as they did in November 2026, and a weekly CI job compares
Cloudflare's published schemas with the ones vendored here.

## Upgrading from 0.2

- `TextListAnswer` is gone: declare `ListAnswer[str]`. Its `spans` may be `None`.
- Text and number answers are generated: `guess` is gone. Read `valid`, `raw` and
  `failure_reason` instead.
- Results stored from responses older than November 2026 no longer load, since text answers then
  lacked `valid` and the other generated metadata.
- `values_as` dumps nested values by alias, so domain models can reuse aliased object models.

## Going further

- [examples/invoice.py](examples/invoice.py) runs the invoice extraction end to end.
- [Cloudflare's Clairic documentation](https://developers.cloudflare.com/workers-ai/models/clairic/)
  covers every field type and option.
- [python-jev](https://github.com/VianneyMI/python-jev) applies the same approach to TypeSafe's
  Jev, a decision model.

## Development

```sh
uv sync
uv run ruff format --check && uv run ruff check && uv run pyright && uv run pytest
uv run pytest -m live                         # real API, needs credentials
uv run python scripts/check_schema_drift.py   # compare Cloudflare's schemas with the vendored ones
```

Cloudflare does not announce Clairic schema changes while the model is in preview. The
`Clairic schema drift` workflow checks every Monday. When the published schemas change, it opens an
issue labelled `schema-drift` with a summary of the changes, and a pull request from the
`schema-drift/update` branch with the new copies in `tests/fixtures/schemas/`. Push the SDK changes
to that branch; merging the pull request closes the issue.

## License and attribution

MIT. clairic is a community project, independent from Cloudflare. Docstrings adapt text from
Cloudflare's documentation, published under CC BY 4.0 (see `NOTICE`).
