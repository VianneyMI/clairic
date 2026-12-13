"""Typed answers returned by Clairic, one class per response shape.

Declare an extraction model by annotating each field with one of these classes. The class
chooses the Clairic field type and the shape of the answer, and after extraction the field holds
the answer: the value and the metadata Clairic attaches to it.

Clairic answers in two ways. `GeneratedAnswer` subclasses (text, number, boolean, enum, object,
lists and source-only fields) are written by Clairic as JSON, then checked against the field's
settings: they report `valid`, `complete` and the raw output, and an invalid answer has no value.
`TypedAnswer` subclasses (date, time, datetime, duration, compute) are scored: Clairic reports its
best candidate as `guess`. Estimates and forecasts carry a distribution.

Each answer class takes the field's settings class as its last type argument, such as
`NumberAnswer[float, UsdAmount]` (see `clairic.settings`), and returns it as `settings`. Settings
are optional, except for estimates and forecasts, whose bounds are required.

Clairic answers with `value = None` when the input does not determine the value. Typed output
constrains the shape of an answer, not its correctness: use `confidence`, `p_null`, `valid` and
the percentile range to decide which answers to act on and which to review.

Source: https://developers.cloudflare.com/workers-ai/concepts/extraction-models/
"""

from clairic.answers._base import Answer, GeneratedAnswer, Span, TypedAnswer
from clairic.answers.distributions import (
    DateEstimateAnswer,
    EstimateAnswer,
    ForecastAnswer,
    ForecastStep,
)
from clairic.answers.generated import (
    BooleanAnswer,
    EnumAnswer,
    NumberAnswer,
    ObjectAnswer,
    SourceOnlyAnswer,
    TextAnswer,
)
from clairic.answers.labels import (
    ConfidenceMethod,
    Decoder,
    FailureReason,
    GroundingMethod,
    NormalizationMethod,
    PNullMethod,
    SpanMethod,
)
from clairic.answers.lists import ListAnswer, SourceOnlyListAnswer
from clairic.answers.typed import (
    ComputeAnswer,
    DateAnswer,
    DatetimeAnswer,
    DurationAnswer,
    DurationUnit,
    TimeAnswer,
)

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
