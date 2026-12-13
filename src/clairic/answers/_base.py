"""Base classes of every answer, the raw answer, the numeric type argument and spans."""

from __future__ import annotations

from typing import Any, NamedTuple, Required, TypeVar, cast

from pydantic import BaseModel, ConfigDict, with_config
from typing_extensions import NoDefault, TypedDict

from clairic.answers.labels import ConfidenceMethod, FailureReason, PNullMethod
from clairic.settings import FieldSettings

N = TypeVar("N", int, float)
"""Numeric type argument of an answer: `int` sends `integer: true` to Clairic."""


# Pydantic validates a TypedDict from typing_extensions only, on Python < 3.12. `extra="allow"`
# keeps the keys of one answer type, such as `median` or `spans`, for the answer class to read.
@with_config(ConfigDict(extra="allow"))
class RawAnswer(TypedDict, total=False):
    """One answer as Clairic returns it, before it is validated into an answer class.

    Every answer has `type` and `value`. The other keys depend on the answer type; the ones
    below are common to most of them.

    Attributes:
        type: str
            The Clairic field type of the answer, such as `text` or `estimate`.
        value: Any
            The extracted, generated or computed value, `None` when there is none.
        valid: bool
            False when Clairic marks a generated answer invalid.
        complete: bool
            False when Clairic marks a generated answer incomplete.
        confidence: float
            Clairic's confidence in the value.
        p_null: float
            Probability that the source holds no value for the field.
    """

    type: Required[str]
    value: Required[Any]
    valid: bool
    complete: bool
    confidence: float
    p_null: float


class Span(NamedTuple):
    """Location of an extracted text in the input, as end-exclusive character offsets.

    `state[span.start:span.end]` returns the extracted text.

    Usage:
    >>> state = "Invoice INV-2291 from Northwind Supply"
    >>> span = Span(8, 16)
    >>> state[span.start : span.end]
    'INV-2291'

    Attributes:
        start: int
            Offset of the first character of the extracted text.
        end: int
            Offset just after the last character of the extracted text.
    """

    start: int
    end: int


def read_settings_class(answer: type[BaseModel]) -> Any:
    """Return the settings type argument of a parametrized answer class.

    For a class whose settings are optional and not given, such as `NumberAnswer[float]` or a
    bare `TextAnswer`, return the settings TypeVar's default. Return `None` when the settings are
    required and missing, as for a bare `ForecastAnswer`. The result is not checked: it is what
    the annotation says, possibly not a settings class.

    Usage:
    >>> from clairic.answers import NumberAnswer, TextAnswer
    >>> read_settings_class(NumberAnswer[float]).__name__
    'NumberSettings'
    >>> read_settings_class(TextAnswer).__name__
    'TextSettings'
    """

    metadata = answer.__pydantic_generic_metadata__
    if metadata["args"]:
        last_type_argument = metadata["args"][-1]
        return last_type_argument
    origin = metadata["origin"] or answer
    variable = origin.__pydantic_generic_metadata__["parameters"][-1]
    default = getattr(variable, "__default__", NoDefault)
    if default is NoDefault:
        return None
    return default


def read_settings_bound(answer: type[BaseModel]) -> type[FieldSettings]:
    """Return the settings class an answer class accepts: the bound of its settings TypeVar.

    Usage:
    >>> from clairic.answers import EstimateAnswer
    >>> read_settings_bound(EstimateAnswer).__name__
    'EstimateSettings'
    """

    origin = answer.__pydantic_generic_metadata__["origin"] or answer
    variable = origin.__pydantic_generic_metadata__["parameters"][-1]
    bound = cast("type[FieldSettings]", variable.__bound__)
    return bound


class Answer(BaseModel):
    """Base class of every Clairic answer.

    Answers are immutable. Keys Clairic adds in the future are kept and readable through
    `model_extra`. Every answer class takes its field's settings class as its last type argument,
    and returns it as `settings`: the settings are read from the type, not from Clairic's answer.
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
    """Answer Clairic writes as JSON and checks against the field's settings.

    Text, number, boolean, enum, object, list and source-only fields are generated. When the
    written value breaks the field's settings, for example a source-only value Clairic cannot
    normalize, the answer is invalid: `valid` is `False`, `value` is `None` (an empty list for
    lists) and `failure_reason` says why. Any invalid or incomplete answer also sets
    `Result.truncated`.

    Attributes:
        valid: bool
            Whether the written value satisfied the field's settings.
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
