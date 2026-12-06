"""Typed answers returned by Clairic, one class per response shape.

Declare an extraction model by annotating each field with one of these classes. The class
chooses the Clairic field type and the shape of the answer, and after extraction the field holds
the answer: the value and the metadata Clairic attaches to it.

Clairic answers in two ways. `GeneratedAnswer` subclasses (text, number, boolean, enum, object,
lists and source-only fields) are written by Clairic as JSON, then checked against the field's
options: they report `valid`, `complete` and the raw output, and an invalid answer has no value.
`TypedAnswer` subclasses (date, time, datetime, duration, compute) are scored: Clairic reports its
best candidate as `guess`. Estimates and forecasts carry a distribution.

Clairic answers with `value = None` when the input does not determine the value. Typed output
constrains the shape of an answer, not its correctness: use `confidence`, `p_null`, `valid` and
the percentile range to decide which answers to act on and which to review.

Source: https://developers.cloudflare.com/workers-ai/concepts/extraction-models/
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any, Generic, Literal, NamedTuple, TypeVar

from pydantic import BaseModel, BeforeValidator, ConfigDict

__all__ = [
    "Answer",
    "BooleanAnswer",
    "ComputeAnswer",
    "ConfidenceMethod",
    "DateAnswer",
    "DateEstimateAnswer",
    "DatetimeAnswer",
    "Decoder",
    "DurationAnswer",
    "DurationUnit",
    "EnumAnswer",
    "EstimateAnswer",
    "FailureReason",
    "ForecastAnswer",
    "ForecastStep",
    "GeneratedAnswer",
    "GroundingMethod",
    "ListAnswer",
    "NormalizationMethod",
    "NumberAnswer",
    "ObjectAnswer",
    "PNullMethod",
    "SourceOnlyAnswer",
    "SourceOnlyListAnswer",
    "Span",
    "SpanMethod",
    "TextAnswer",
    "TimeAnswer",
    "TypedAnswer",
]

N = TypeVar("N", int, float)
"""Numeric value type of an answer: `int` sends `integer: true` to Clairic."""

E = TypeVar("E", bound=str)
"""Allowed values of an enum answer, given as `Literal["a", "b", ...]`."""

M = TypeVar("M", bound=BaseModel)
"""Plain Pydantic model describing an object: its fields are str, int, float, bool or Literal."""

S = TypeVar("S", int, float, dt.date, dt.time, dt.datetime)
"""Value type of a source-only answer."""

L = TypeVar("L", int, float, dt.date)
"""Item type of a source-only list."""

V = TypeVar("V", bound=str | int | float | dt.date | BaseModel)
"""Item type of a list: `str`, `int` (sends `integer: true`), `float`, `date` or a plain model."""

DurationUnit = Literal["seconds", "minutes", "hours", "days", "weeks", "months", "years"]
"""Unit in which Clairic expresses a duration."""

# Labels Clairic attaches to generated answers. Cloudflare documents no closed set: each alias
# lists the values seen in recorded responses (or named in the published schema), and Clairic
# may send others, which `| str` accepts. They document; they do not restrict.

Decoder = Literal["parallel-ar-json-scalar-v1", "native_source_scalar_v1"] | str
"""Decoder that produced a generated value. Known values; Clairic may send others."""

PNullMethod = (
    Literal[
        "ar_first_token_null_probability", "first_item_null_probability", "schema_disallows_null"
    ]
    | str
)
"""How Clairic computed `p_null`: from the first generated token (single values), from the first
list item (lists), or 0 because the field forbids null. Known values; Clairic may send others."""

ConfidenceMethod = Literal["ar_sequence_probability"] | str
"""How Clairic computed `confidence`: the probability of the generated sequence. Known values;
Clairic may send others."""

GroundingMethod = Literal["literal_source"] | str
"""How Clairic grounded a value in the input. Known values; Clairic may send others."""

SpanMethod = Literal["unique_literal_match"] | str
"""How Clairic located a span: the value occurs exactly once in the input. Known values; Clairic
may send others."""

NormalizationMethod = Literal["printed_temporal_v1", "printed_number_v1"] | str
"""How Clairic normalized a printed value. Known values; Clairic may send others."""

FailureReason = Literal["invalid_printed_number", "invalid_printed_temporal"] | str
"""Why a generated answer is invalid. Known values; Clairic may send others."""


class Span(NamedTuple):
    """Location of an extracted text in the input, as end-exclusive character offsets.

    `state[span.start:span.end]` returns the extracted text.

    Usage:
    >>> state = "Invoice INV-2291 from Northwind Supply"
    >>> span = Span(8, 16)
    >>> state[span.start : span.end]
    'INV-2291'
    """

    start: int
    end: int


class Answer(BaseModel):
    """Base class of every Clairic answer.

    Answers are immutable. Keys Clairic adds in the future are kept and readable through
    `model_extra`.
    """

    model_config = ConfigDict(frozen=True, extra="allow")


class TypedAnswer(Answer):
    """Answer Clairic scores rather than writes: date, time, datetime, duration and compute fields.

    Clairic ranks the candidate values of the field type and reports the best one as `guess`, with
    the probability that the input determines no value at all. `value` is `guess`, or `None` when
    that probability exceeds the field's `null_threshold`.

    Attributes:
        p_null: float
            Probability that the input does not determine the value. `value` is `None` when it
            exceeds the field's `null_threshold` (default 0.5).
        confidence: float
            Probability that `guess` is the correct value, given that a value exists.
    """

    p_null: float
    confidence: float


class GeneratedAnswer(Answer):
    """Answer Clairic writes as JSON and checks against the field's options.

    Text, number, boolean, enum, object, list and source-only fields are generated. When the
    written value breaks the field's options, for example a source-only value Clairic cannot
    normalize, the answer is invalid: `valid` is `False`, `value` is `None` (an empty list for
    lists) and `failure_reason` says why. Any invalid or incomplete answer also sets
    `Result.truncated`.

    Attributes:
        valid: bool
            Whether the written value satisfied the field's options.
        complete: bool
            Whether generation ended normally.
            For example, a list cut short by `max_items` is incomplete.
        p_null: float
            Probability that the input does not determine the value: the probability Clairic gave
            to writing `null`. It is 0 when the field forbids null (`nullable=False`).
        confidence: float
            Probability of the returned value, `null` included; 0 when the answer is invalid.
        log_probability: float | None
            Log probability of the generated sequence: the sum of the log probabilities of the
            tokens Clairic wrote. For a valid answer, `confidence` equals its exponential. See
            https://cookbook.openai.com/examples/using_logprobs and
            https://en.wikipedia.org/wiki/Log_probability.
        failure_reason: FailureReason | None
            Why the answer is invalid, such as `invalid_printed_number`.
        retry_input_tokens: int | None
            Input tokens Clairic spent retrying this field.
        null_recovered: bool | None
            Flag Clairic sets without documenting it.
        p_null_method: PNullMethod | None
            How Clairic computed `p_null`; see `PNullMethod` for the known values.
        confidence_method: ConfidenceMethod | None
            How Clairic computed `confidence`; see `ConfidenceMethod` for the known values.
    """

    valid: bool
    complete: bool
    p_null: float
    confidence: float
    log_probability: float | None = None
    failure_reason: FailureReason | None = None
    retry_input_tokens: int | None = None
    null_recovered: bool | None = None
    p_null_method: PNullMethod | None = None
    confidence_method: ConfidenceMethod | None = None


# Generated answers split by shape: single values always carry decoder, raw, tokens and one
# span, while lists never carry decoder, raw or tokens and have one span per item
# (_GeneratedListAnswer). Merging the two would make those fields optional everywhere.
class _GeneratedValueAnswer(GeneratedAnswer):
    """Generated answer holding one value: text, number, boolean, enum, object, source-only.

    Attributes:
        decoder: Decoder
            Decoder that produced the value; see `Decoder` for the known values.
        raw: str
            The JSON Clairic wrote, before validation.
        tokens: int
            Tokens Clairic generated for this answer, retries included.
        span: Span | None
            Location of the value in the input, or `None` when the value is not printed there
            exactly once. Always `None` for booleans and objects.
        grounding_method: GroundingMethod | None
            How Clairic grounded the value in the input; see `GroundingMethod`.
        span_method: SpanMethod | None
            How Clairic located the span; see `SpanMethod`.
    """

    decoder: Decoder
    raw: str
    tokens: int
    span: Span | None = None
    grounding_method: GroundingMethod | None = None
    span_method: SpanMethod | None = None


class TextAnswer(_GeneratedValueAnswer):
    """Answer to a `text` field.

    Attributes:
        value: str | None
            The extracted text, or `None` when the input does not contain it or the answer is
            invalid.
    """

    type: Literal["text"] = "text"
    value: str | None


class NumberAnswer(_GeneratedValueAnswer, Generic[N]):
    """Answer to a `number` field, read from the input or computed from it.

    Parametrize with `int` for whole numbers (`NumberAnswer[int]` sends `integer: true`) or with
    `float`. Clairic rounds to the field's `decimals` and returns numbers without trailing
    zeros (`1080` for a two-decimal amount). Multi-step arithmetic is not yet reliable: prefer
    extracting the operands and computing in code.

    Attributes:
        value: N | None
            The number, or `None` when the input does not determine it or the answer is invalid.
    """

    type: Literal["number"] = "number"
    value: N | None


class BooleanAnswer(_GeneratedValueAnswer):
    """Answer to a `boolean` field: a yes or no question about the input.

    Attributes:
        value: bool | None
            The answer, or `None` when the input does not determine it or the answer is invalid.
    """

    type: Literal["boolean"] = "boolean"
    value: bool | None


class EnumAnswer(_GeneratedValueAnswer, Generic[E]):
    """Answer to an `enum` field: one value from a closed set.

    Parametrize with the allowed values, as in `EnumAnswer[Literal["card", "transfer", "cash"]]`;
    they are sent as the field's `enum`.

    Attributes:
        value: E | None
            One of the allowed values, or `None` when the input does not determine it or the
            answer is invalid.
    """

    type: Literal["enum"] = "enum"
    value: E | None


class ObjectAnswer(_GeneratedValueAnswer, Generic[M]):
    """Answer to an `object` field: several related values read together, such as a party.

    Parametrize with a plain Pydantic model whose fields are `str`, `int`, `float`, `bool` or a
    `Literal` of strings, optionally `| None`; they become the object's properties, and a field's
    `Field(description=...)` its instructions. Clairic returns `null` for a property the input
    lacks: declare such fields `| None`, since a null in a non-optional field fails extraction.

    Attributes:
        value: M | None
            The object, or `None` when the input does not determine it or the answer is invalid.
    """

    type: Literal["object"] = "object"
    value: M | None


class SourceOnlyAnswer(_GeneratedValueAnswer, Generic[S]):
    """Answer to a source-only field: a number, date, time or datetime printed in the input.

    Parametrize with `int`, `float`, `date`, `time` or `datetime`. The field is sent with
    `source_only: true` and the matching type, and its answer is generated even for dates:
    Clairic copies the value as printed (`printed_value`) and normalizes it. When the printed text
    cannot be normalized, such as "1,200 EUR" or "Friday", the answer is invalid: `value` is
    `None` and `failure_reason` says why.

    Attributes:
        type: str
            Clairic field type: `number`, `date`, `time` or `datetime`.
        value: S | None
            The normalized value, or `None` when the input does not print it or the answer is
            invalid.
        printed_value: str | None
            The value as printed in the input.
        normalization_method: NormalizationMethod | None
            How Clairic normalized the printed text; see `NormalizationMethod`.
    """

    type: Literal["number", "date", "time", "datetime"]
    value: S | None
    printed_value: str | None = None
    normalization_method: NormalizationMethod | None = None


class ComputeAnswer(TypedAnswer, Generic[N]):
    """Answer to a `compute` field: a number Clairic derives from the input, such as a total.

    Parametrize with `int` for whole numbers (`ComputeAnswer[int]` sends `integer: true`) or with
    `float`. Clairic scores the result instead of writing it, so the answer carries a `guess`.
    Probes in December 2026 got a simple invoice total wrong with a confidence of 0.45: read
    `confidence`, or extract the operands and compute in code when it matters.

    Attributes:
        value: N | None
            The computed number, or `None` when the input does not determine it.
        guess: N | None
            The best candidate result, reported even when `value` is `None`.
    """

    type: Literal["compute"] = "compute"
    value: N | None
    guess: N | None = None


class DateAnswer(TypedAnswer):
    """Answer to a `date` field, read from the input or worked out from it.

    Pass `reference_date` when extracting to anchor dates written without a year and relative
    dates such as "net 30".

    Attributes:
        value: date | None
            The date, or `None` when the input does not determine it.
        guess: date | None
            The best candidate date, reported even when `value` is `None`.
    """

    type: Literal["date"] = "date"
    value: dt.date | None
    guess: dt.date | None = None


class TimeAnswer(TypedAnswer):
    """Answer to a `time` field: a time of day, without time zone.

    Attributes:
        value: time | None
            The time, or `None` when the input does not determine it.
        guess: time | None
            The best candidate time, reported even when `value` is `None`.
    """

    type: Literal["time"] = "time"
    value: dt.time | None
    guess: dt.time | None = None


class DatetimeAnswer(TypedAnswer):
    """Answer to a `datetime` field: a date and time of day, without time zone.

    Attributes:
        value: datetime | None
            The date and time, or `None` when the input does not determine them.
        guess: datetime | None
            The best candidate, reported even when `value` is `None`.
    """

    type: Literal["datetime"] = "datetime"
    value: dt.datetime | None
    guess: dt.datetime | None = None


class DurationAnswer(TypedAnswer, Generic[N]):
    """Answer to a `duration` field: a length of time expressed in `unit`.

    Parametrize with `int` for whole units (`DurationAnswer[int]` sends `integer: true`) or with
    `float`. Choose the unit with the `Duration` spec; it defaults to seconds.

    Attributes:
        value: N | None
            The duration in `unit`, or `None` when the input does not determine it.
        guess: N | None
            The best candidate duration, reported even when `value` is `None`.
        unit: DurationUnit
            The unit of `value` and `guess`.
    """

    type: Literal["duration"] = "duration"
    value: N | None
    guess: N | None = None
    unit: DurationUnit


def _empty_if_none(value: Any) -> Any:
    return [] if value is None else value


class _GeneratedListAnswer(GeneratedAnswer):
    """Generated answer holding a list.

    Attributes:
        confidences: list[float]
            Confidence in each item of `value`.
        p_nulls: list[float]
            Probability that each item is absent.
        spans: list[Span | None] | None
            Location of each item in the input, `None` for an item that is not printed there
            exactly once. Clairic returns no spans for date lists.
    """

    type: Literal["list"] = "list"
    confidences: list[float]
    p_nulls: list[float]
    spans: list[Span | None] | None = None


class ListAnswer(_GeneratedListAnswer, Generic[V]):
    """Answer to a `list` field, in input order.

    Parametrize with the item type: `str`, `int` (whole numbers, sends `integer: true`), `float`,
    `date`, or a plain Pydantic model for a list of objects (see `ObjectAnswer`). An empty list
    means nothing in the input matches, or that the answer is invalid: check `valid` and
    `complete`.

    Attributes:
        value: list[V]
            The extracted items, in input order. Empty when the answer is invalid.
        property_spans: list[dict[str, Span | None]] | None
            For lists of objects read from a table, the location of each property, per row.
    """

    value: Annotated[list[V], BeforeValidator(_empty_if_none)]
    property_spans: list[dict[str, Span | None]] | None = None


class SourceOnlyListAnswer(_GeneratedListAnswer, Generic[L]):
    """Answer to a source-only `list` field: numbers or dates printed in the input.

    Parametrize with `int`, `float` or `date`; the field is sent with `source_only: true`. Clairic
    keeps only items printed in the input and normalizes them from the printed text. When it
    cannot normalize them, the list is invalid and empty: check `valid`.

    Attributes:
        value: list[L]
            The items, in input order. Empty when the answer is invalid.
    """

    value: Annotated[list[L], BeforeValidator(_empty_if_none)]


class EstimateAnswer(Answer, Generic[N]):
    """Answer to a numeric `estimate` field: a distribution over the `[min, max]` range.

    An estimate predicts a value the input does not state, such as a likely sale price, from the
    evidence the input contains. The 80% interval from `p10` to `p90` is calibrated on
    Cloudflare's measurements, which does not guarantee that a given outcome falls inside it.
    Intervals can be too narrow on unfamiliar data.

    Attributes:
        value: N | None
            Point estimate: the mean rounded to the field's `step` grid.
        mean: float
            Mean of the distribution.
        median: N
            50th percentile.
        p10: N
            10th percentile, lower bound of the 80% interval.
        p90: N
            90th percentile, upper bound of the 80% interval.
        p_below: float
            Probability mass below `min`.
        p_above: float
            Probability mass above `max`.
        quantiles: list[N] | None
            Percentiles 1 to 99 (`quantiles[9] == p10`), when requested with
            `include_quantiles`.
    """

    type: Literal["estimate"] = "estimate"
    value: N | None
    mean: float
    median: N
    p10: N
    p90: N
    p_below: float
    p_above: float
    quantiles: list[N] | None = None


class DateEstimateAnswer(Answer):
    """Answer to an `estimate` field with date bounds: a distribution over dates.

    With a `"month"` or `"year"` step, every date is the first day of its period.

    Attributes:
        value: date | None
            Point estimate: the mean date rounded to the field's `step` grid.
        mean: date
            Mean of the distribution.
        median: date
            50th percentile.
        p10: date
            10th percentile, lower bound of the 80% interval.
        p90: date
            90th percentile, upper bound of the 80% interval.
        quantiles: list[date] | None
            Percentiles 1 to 99, when requested with `include_quantiles`.
    """

    type: Literal["estimate"] = "estimate"
    value: dt.date | None
    mean: dt.date
    median: dt.date
    p10: dt.date
    p90: dt.date
    quantiles: list[dt.date] | None = None


class ForecastStep(BaseModel):
    """Estimate for one future step of a forecast series.

    Attributes:
        value: float
            Point forecast for the step.
        mean: float
            Mean of the step's distribution.
        median: float
            50th percentile.
        p10: float
            10th percentile, lower bound of the 80% interval.
        p90: float
            90th percentile, upper bound of the 80% interval.
        p_below: float
            Probability mass below `min`.
        p_above: float
            Probability mass above `max`.
        quantiles: list[float] | None
            Percentiles 1 to 99, when requested with `include_quantiles`.
    """

    model_config = ConfigDict(frozen=True, extra="allow")

    value: float
    mean: float
    median: float
    p10: float
    p90: float
    p_below: float
    p_above: float
    quantiles: list[float] | None = None


class ForecastAnswer(Answer):
    """Answer to a `forecast` field: one estimate per future step of a series.

    Clairic reads the history as plain text in the input (a CSV export, a pasted table, rows
    mixed with notes) and forecasts `horizon` steps ahead within `[min, max]`. It learns patterns
    from the series only, so events the series does not show, such as holidays, are missed.
    Forecasting is basic and does not replace a dedicated time-series model.

    The parallel lists hold one entry per step. `steps` holds the same per-step figures together
    with the mean and tail probabilities.

    Attributes:
        value: list[float]
            Point forecast for each step.
        median: list[float]
            50th percentile for each step.
        p10: list[float]
            10th percentile for each step.
        p90: list[float]
            90th percentile for each step.
        steps: list[ForecastStep]
            Full estimate for each step.
    """

    type: Literal["forecast"] = "forecast"
    value: list[float]
    median: list[float]
    p10: list[float]
    p90: list[float]
    steps: list[ForecastStep]
