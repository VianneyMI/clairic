"""Answers Clairic writes as JSON, each holding one value."""

from __future__ import annotations

import datetime as dt
from typing import Generic, Literal

from pydantic import BaseModel
from typing_extensions import TypeVar

from clairic.answers._base import GeneratedAnswer, N, Span, read_settings_class
from clairic.answers.labels import Decoder, GroundingMethod, NormalizationMethod, SpanMethod
from clairic.settings import (
    BooleanSettings,
    EnumSettings,
    NumberSettings,
    ObjectSettings,
    SourceOnlySettings,
    TextSettings,
)

E = TypeVar("E", bound=str)
"""Allowed values of an enum answer, given as `Literal["a", "b", ...]`."""

M = TypeVar("M", bound=BaseModel)
"""Plain Pydantic model describing an object: its fields are str, int, float, bool or Literal."""

S = TypeVar("S", int, float, dt.date, dt.time, dt.datetime)
"""Value type of a source-only answer."""

TextSettingsT = TypeVar("TextSettingsT", bound=TextSettings, default=TextSettings)
"""Settings of TextAnswer: `TextSettings` (the default) or a subclass of it."""

NumberSettingsT = TypeVar("NumberSettingsT", bound=NumberSettings, default=NumberSettings)
"""Settings of NumberAnswer: `NumberSettings` (the default) or a subclass of it."""

BooleanSettingsT = TypeVar("BooleanSettingsT", bound=BooleanSettings, default=BooleanSettings)
"""Settings of BooleanAnswer: `BooleanSettings` (the default) or a subclass of it."""

EnumSettingsT = TypeVar("EnumSettingsT", bound=EnumSettings, default=EnumSettings)
"""Settings of EnumAnswer: `EnumSettings` (the default) or a subclass of it."""

ObjectSettingsT = TypeVar("ObjectSettingsT", bound=ObjectSettings, default=ObjectSettings)
"""Settings of ObjectAnswer: `ObjectSettings` (the default) or a subclass of it."""

SourceOnlySettingsT = TypeVar(
    "SourceOnlySettingsT", bound=SourceOnlySettings, default=SourceOnlySettings
)
"""Settings of SourceOnlyAnswer: `SourceOnlySettings` (the default) or a subclass of it."""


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


class TextAnswer(_GeneratedValueAnswer, Generic[TextSettingsT]):
    """Answer to a `text` field.

    Attributes:
        value: str | None
            The extracted text, or `None` when the input does not contain it or the answer is
            invalid.
    """

    type: Literal["text"] = "text"
    value: str | None

    @property
    def settings(self) -> type[TextSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[TextSettingsT] = read_settings_class(answer_class)
        return settings


class NumberAnswer(_GeneratedValueAnswer, Generic[N, NumberSettingsT]):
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

    @property
    def settings(self) -> type[NumberSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[NumberSettingsT] = read_settings_class(answer_class)
        return settings


class BooleanAnswer(_GeneratedValueAnswer, Generic[BooleanSettingsT]):
    """Answer to a `boolean` field: a yes or no question about the input.

    Attributes:
        value: bool | None
            The answer, or `None` when the input does not determine it or the answer is invalid.
    """

    type: Literal["boolean"] = "boolean"
    value: bool | None

    @property
    def settings(self) -> type[BooleanSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[BooleanSettingsT] = read_settings_class(answer_class)
        return settings


class EnumAnswer(_GeneratedValueAnswer, Generic[E, EnumSettingsT]):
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

    @property
    def settings(self) -> type[EnumSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[EnumSettingsT] = read_settings_class(answer_class)
        return settings


class ObjectAnswer(_GeneratedValueAnswer, Generic[M, ObjectSettingsT]):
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

    @property
    def settings(self) -> type[ObjectSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[ObjectSettingsT] = read_settings_class(answer_class)
        return settings


class SourceOnlyAnswer(_GeneratedValueAnswer, Generic[S, SourceOnlySettingsT]):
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

    @property
    def settings(self) -> type[SourceOnlySettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[SourceOnlySettingsT] = read_settings_class(answer_class)
        return settings
