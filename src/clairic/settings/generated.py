"""Settings of generated fields: text, number, boolean, enum, object and source-only."""

from __future__ import annotations

from typing import ClassVar

from clairic.settings._base import FieldSettings
from clairic.settings._checks import check_decimals

__all__ = [
    "BooleanSettings",
    "EnumSettings",
    "NumberSettings",
    "ObjectSettings",
    "SourceOnlySettings",
    "TextSettings",
]


class TextSettings(
    FieldSettings, _declares=True, _keys={"min_length": "minLength", "max_length": "maxLength"}
):
    """Settings of a `text` field, answered by `TextAnswer`.

    Attributes:
        nullable: bool | None
            Whether the answer may be null (Clairic's default). With `False`, Clairic must
            answer; when the input lacks the value it invents one and still marks it valid,
            so check `confidence`.
        knowledge: bool | None
            Allow answers from prior knowledge that do not appear in the input; such answers
            have no `span`. In December 2026 probes it turned some null text answers into known
            facts ("France" for the Eiffel Tower), while number answers already drew on prior
            knowledge without it.
        enum: tuple[str, ...] | None
            Allowed values. For a closed set of choices, prefer `EnumAnswer`.
        pattern: str | None
            Regular expression the answer must match. When nothing in the input matches,
            Clairic answers null.
        min_length: int | None
            Minimum length of the answer, sent as `minLength`.
        max_length: int | None
            Maximum length of the answer, sent as `maxLength`.

    Usage:
    >>> class TicketNumber(TextSettings):
    ...     pattern = r"^T-[0-9]+$"
    ...     max_length = 10
    >>> class Status(TextSettings):
    ...     enum = ["open", "closed"]
    Traceback (most recent call last):
    ...
    TypeError: Status.enum must be tuple[str, ...] | None, got ['open', 'closed']
    """

    nullable: ClassVar[bool | None] = None
    knowledge: ClassVar[bool | None] = None
    enum: ClassVar[tuple[str, ...] | None] = None
    pattern: ClassVar[str | None] = None
    min_length: ClassVar[int | None] = None
    max_length: ClassVar[int | None] = None


class NumberSettings(
    FieldSettings,
    _declares=True,
    _keys={"exclusive_minimum": "exclusiveMinimum", "exclusive_maximum": "exclusiveMaximum"},
):
    """Settings of a `number` field, answered by `NumberAnswer`.

    Whole numbers are requested by annotating `NumberAnswer[int]`.

    Attributes:
        unit: str | None
            Unit label, such as `"USD"`.
        decimals: int | None
            Number of decimals to round to, between 0 and 6. Values are rounded half-up.
        nullable: bool | None
            Whether the answer may be null (Clairic's default). With `False`, Clairic must
            answer; when the input lacks the value it invents one and still marks it valid,
            so check `confidence`.
        knowledge: bool | None
            Allow answers from prior knowledge that do not appear in the input; such answers
            have no `span`. In December 2026 probes it turned some null text answers into known
            facts ("France" for the Eiffel Tower), while number answers already drew on prior
            knowledge without it.
        enum: tuple[float, ...] | None
            Allowed values.
        minimum: float | None
            Smallest allowed value.
        maximum: float | None
            Largest allowed value.
        exclusive_minimum: float | None
            Value the answer must exceed, sent as `exclusiveMinimum`.
        exclusive_maximum: float | None
            Value the answer must stay below, sent as `exclusiveMaximum`.

    Usage:
    >>> from pydantic import BaseModel
    >>> from clairic import NumberAnswer
    >>> class UsdAmount(NumberSettings):
    ...     unit = "USD"
    ...     decimals = 2
    ...     minimum = 0
    >>> class Invoice(BaseModel):
    ...     total: NumberAnswer[float, UsdAmount]
    >>> class TooPrecise(NumberSettings):
    ...     decimals = 7
    Traceback (most recent call last):
    ...
    ValueError: TooPrecise.decimals must be between 0 and 6, got 7
    """

    unit: ClassVar[str | None] = None
    decimals: ClassVar[int | None] = None
    nullable: ClassVar[bool | None] = None
    knowledge: ClassVar[bool | None] = None
    enum: ClassVar[tuple[float, ...] | None] = None
    minimum: ClassVar[float | None] = None
    maximum: ClassVar[float | None] = None
    exclusive_minimum: ClassVar[float | None] = None
    exclusive_maximum: ClassVar[float | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the range of `decimals`."""

        check_decimals(cls.__name__, cls.decimals)


class BooleanSettings(FieldSettings, _declares=True):
    """Settings of a `boolean` field, answered by `BooleanAnswer`.

    Attributes:
        nullable: bool | None
            Whether the answer may be null (Clairic's default). With `False`, Clairic must
            answer; when the input lacks the value it invents one and still marks it valid,
            so check `confidence`.

    Usage:
    >>> class Answered(BooleanSettings):
    ...     nullable = False
    """

    nullable: ClassVar[bool | None] = None


class EnumSettings(FieldSettings, _declares=True):
    """Settings of an `enum` field, answered by `EnumAnswer`.

    The allowed values come from the annotation: `EnumAnswer[Literal["a", "b"]]`.

    Attributes:
        nullable: bool | None
            Whether the answer may be null (Clairic's default). With `False`, Clairic must
            answer; when the input lacks the value it invents one and still marks it valid,
            so check `confidence`.

    Usage:
    >>> class Chosen(EnumSettings):
    ...     nullable = False
    """

    nullable: ClassVar[bool | None] = None


class ObjectSettings(FieldSettings, _declares=True):
    """Settings of an `object` field, answered by `ObjectAnswer`.

    The properties come from the annotation: `ObjectAnswer[YourModel]`.

    Attributes:
        nullable: bool | None
            Whether the object may be null (Clairic's default). With `False`, Clairic must
            answer; when the input lacks the value it invents one and still marks it valid,
            so check `confidence`.

    Usage:
    >>> class Present(ObjectSettings):
    ...     nullable = False
    """

    nullable: ClassVar[bool | None] = None


class SourceOnlySettings(
    FieldSettings,
    _declares=True,
    _keys={"exclusive_minimum": "exclusiveMinimum", "exclusive_maximum": "exclusiveMaximum"},
):
    """Settings of a source-only field, answered by `SourceOnlyAnswer`.

    The settings of a number field, without `knowledge`: Clairic refuses it on source-only fields
    (err_knowledge_source_only). They apply to `SourceOnlyAnswer[int]` and
    `SourceOnlyAnswer[float]`; source-only dates, times and datetimes take none.

    Attributes:
        unit: str | None
            Unit label, such as `"USD"`.
        decimals: int | None
            Number of decimals to round to, between 0 and 6.
        nullable: bool | None
            Whether the answer may be null (Clairic's default).
        enum: tuple[float, ...] | None
            Allowed values.
        minimum: float | None
            Smallest allowed value.
        maximum: float | None
            Largest allowed value.
        exclusive_minimum: float | None
            Value the answer must exceed, sent as `exclusiveMinimum`.
        exclusive_maximum: float | None
            Value the answer must stay below, sent as `exclusiveMaximum`.

    Usage:
    >>> class PrintedTotal(SourceOnlySettings):
    ...     decimals = 2
    >>> class Known(SourceOnlySettings):
    ...     knowledge = True
    Traceback (most recent call last):
    ...
    TypeError: Known.knowledge is not a setting of SourceOnlySettings; its settings are unit, ...
    """

    unit: ClassVar[str | None] = None
    decimals: ClassVar[int | None] = None
    nullable: ClassVar[bool | None] = None
    enum: ClassVar[tuple[float, ...] | None] = None
    minimum: ClassVar[float | None] = None
    maximum: ClassVar[float | None] = None
    exclusive_minimum: ClassVar[float | None] = None
    exclusive_maximum: ClassVar[float | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the range of `decimals`."""

        check_decimals(cls.__name__, cls.decimals)
