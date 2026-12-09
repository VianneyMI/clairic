"""Reading a field's annotation: its answer class, value type and settings class."""

from __future__ import annotations

import dataclasses
import datetime as dt
from collections.abc import Callable
from typing import Any, Literal, cast, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo

from clairic.answers import (
    Answer,
    BooleanAnswer,
    ComputeAnswer,
    DateAnswer,
    DateEstimateAnswer,
    DatetimeAnswer,
    DurationAnswer,
    EnumAnswer,
    EstimateAnswer,
    ForecastAnswer,
    ListAnswer,
    NumberAnswer,
    ObjectAnswer,
    SourceOnlyAnswer,
    SourceOnlyListAnswer,
    TextAnswer,
    TimeAnswer,
)
from clairic.answers._base import read_settings_bound, read_settings_class
from clairic.errors import ModelDefinitionError
from clairic.settings import FieldSettings
from clairic.settings._base import find_missing_settings

NUMBERS = (int, float)
SOURCE_ONLY_TYPES: dict[Any, str] = {
    int: "number",
    float: "number",
    dt.date: "date",
    dt.time: "time",
    dt.datetime: "datetime",
}
"""Value types of source-only answers, with the Clairic field type each one is sent as."""

LIST_ITEMS: dict[Any, str] = {str: "text", int: "number", float: "number", dt.date: "date"}
"""Item types of lists other than objects, with the Clairic `items` each one is sent as."""


@dataclasses.dataclass(frozen=True)
class AnswerAnnotation:
    """What a field's annotation says: the answer class, its value type and its settings.

    Attributes:
        origin: type[BaseModel]
            The unparametrized answer class, such as `NumberAnswer`.
        argument: Any
            The value type, such as `float`, or `None` for answers without one.
        settings: type[FieldSettings]
            The settings class, the TypeVar's default when the annotation gives none.
    """

    origin: type[BaseModel]
    argument: Any
    settings: type[FieldSettings]


def read_annotation(where: str, info: FieldInfo) -> AnswerAnnotation:
    """Return what a field's annotation says, after checking it describes a Clairic field."""

    origin, argument = _split_annotation(where, info.annotation)
    _check_argument(where, origin, argument)
    settings = _read_settings(where, info, origin)
    return AnswerAnnotation(origin, argument, settings)


def is_settings(item: Any) -> bool:
    """Return whether `item` is a settings class."""

    return isinstance(item, type) and issubclass(item, FieldSettings)


def is_plain_model(argument: Any) -> bool:
    """Return whether `argument` is a Pydantic model other than an answer, to describe objects."""

    return (
        isinstance(argument, type)
        and issubclass(argument, BaseModel)
        and not issubclass(argument, Answer)
    )


def is_str_literal(argument: Any) -> bool:
    """Return whether `argument` is one `Literal` of strings."""

    return get_origin(argument) is Literal and all(isinstance(v, str) for v in get_args(argument))


@dataclasses.dataclass(frozen=True)
class _ValueType:
    """The value type an answer class takes, for checks and error messages."""

    example: str
    accepts: Callable[[Any], bool]
    expected: str


def _is_number(argument: Any) -> bool:
    return argument in NUMBERS


_NUMBER = "int or float"

# Pydantic does not check a generic's type argument against the TypeVar's constraints or bound,
# and pyright maps `bool` to `int` for constrained TypeVars, so the compiler checks it.
_VALUE_TYPES: dict[type[BaseModel], _ValueType] = {
    NumberAnswer: _ValueType("NumberAnswer[float]", _is_number, _NUMBER),
    ComputeAnswer: _ValueType("ComputeAnswer[float]", _is_number, _NUMBER),
    DurationAnswer: _ValueType("DurationAnswer[float]", _is_number, _NUMBER),
    EstimateAnswer: _ValueType("EstimateAnswer[int, YourSettings]", _is_number, _NUMBER),
    EnumAnswer: _ValueType(
        'EnumAnswer[Literal["a", "b"]]',
        is_str_literal,
        'one Literal of strings, such as EnumAnswer[Literal["a", "b"]]',
    ),
    ObjectAnswer: _ValueType(
        "ObjectAnswer[YourModel]", is_plain_model, "a Pydantic model of plain fields"
    ),
    SourceOnlyAnswer: _ValueType(
        "SourceOnlyAnswer[date]",
        lambda argument: argument in SOURCE_ONLY_TYPES,
        "int, float, date, time or datetime",
    ),
    SourceOnlyListAnswer: _ValueType(
        "SourceOnlyListAnswer[float]",
        lambda argument: argument in (int, float, dt.date),
        "int, float or date",
    ),
    ListAnswer: _ValueType(
        "ListAnswer[str]",
        lambda argument: argument in LIST_ITEMS or is_plain_model(argument),
        "str, int, float, date or a Pydantic model",
    ),
}
"""Answer classes parametrized with a value type."""

_ANSWERS: tuple[type[BaseModel], ...] = (
    TextAnswer,
    NumberAnswer,
    ComputeAnswer,
    BooleanAnswer,
    EnumAnswer,
    ObjectAnswer,
    SourceOnlyAnswer,
    SourceOnlyListAnswer,
    DateAnswer,
    TimeAnswer,
    DatetimeAnswer,
    DurationAnswer,
    ListAnswer,
    EstimateAnswer,
    DateEstimateAnswer,
    ForecastAnswer,
)
_SUPPORTED = ", ".join(
    f"{answer.__name__}[...]" if answer in _VALUE_TYPES else answer.__name__ for answer in _ANSWERS
)


def _split_annotation(where: str, annotation: Any) -> tuple[type[BaseModel], Any]:
    """Return the unparametrized answer class of an annotation and its value type, if any."""

    metadata = getattr(annotation, "__pydantic_generic_metadata__", None)
    if isinstance(annotation, type) and issubclass(annotation, BaseModel) and metadata:
        origin = metadata["origin"] or annotation
        if origin in _ANSWERS:
            if origin not in _VALUE_TYPES:
                return origin, None
            if not metadata["args"]:
                raise ModelDefinitionError(
                    f"{where}: parametrize {origin.__name__} with its value type, "
                    f"for example {_VALUE_TYPES[origin].example}"
                )
            return origin, metadata["args"][0]
    raise ModelDefinitionError(
        f"{where}: annotate the field with a Clairic answer type ({_SUPPORTED}), "
        f"got {annotation!r}. Answers already allow a None value; do not wrap them in Optional"
    )


def _check_argument(where: str, origin: type[BaseModel], argument: Any) -> None:
    """Reject value types Clairic cannot answer."""

    value_type = _VALUE_TYPES.get(origin)
    if value_type is not None and not value_type.accepts(argument):
        raise ModelDefinitionError(
            f"{where}: parametrize {origin.__name__} with {value_type.expected}, got {argument!r}"
        )


def _read_settings(where: str, info: FieldInfo, origin: type[BaseModel]) -> type[FieldSettings]:
    """Return the settings class of a field, read from its annotation's last type argument."""

    for item in info.metadata:
        if is_settings(item):
            raise ModelDefinitionError(
                f"{where}: pass {item.__name__} as the answer's last type argument, such as "
                f"{origin.__name__}[..., {item.__name__}], not in Annotated"
            )
    bound = read_settings_bound(origin)
    # `_split_annotation` already checked that the annotation is an answer class.
    settings = read_settings_class(cast("type[BaseModel]", info.annotation))
    if settings is None:
        raise ModelDefinitionError(
            f"{where}: {origin.__name__} needs settings: subclass {bound.__name__} and pass it as "
            f"the last type argument, such as {origin.__name__}[..., YourSettings]"
        )
    if not (is_settings(settings) and issubclass(settings, bound)):
        raise ModelDefinitionError(
            f"{where}: {getattr(settings, '__name__', repr(settings))} does not apply to "
            f"{origin.__name__}; use a subclass of {bound.__name__}"
        )
    missing = find_missing_settings(settings)
    if missing:
        raise ModelDefinitionError(
            f"{where}: {settings.__name__} leaves {', '.join(missing)} unset; subclass it and set "
            "them"
        )
    return settings
