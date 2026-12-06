"""Base classes of every answer, the numeric value type and spans."""

from __future__ import annotations

from typing import NamedTuple, TypeVar

from pydantic import BaseModel, ConfigDict

from clairic.answers.labels import ConfidenceMethod, FailureReason, PNullMethod

N = TypeVar("N", int, float)
"""Numeric value type of an answer: `int` sends `integer: true` to Clairic."""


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
