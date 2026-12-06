"""Translation between extraction models and the Clairic request and response."""

from __future__ import annotations

import copy
import datetime as dt
import functools
import re
from dataclasses import dataclass
from types import UnionType
from typing import Any, Literal, TypeVar, Union, get_args, get_origin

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
from clairic.errors import ModelDefinitionError
from clairic.specs import (
    Boolean,
    Compute,
    Date,
    Datetime,
    Duration,
    Enum,
    Estimate,
    Forecast,
    List,
    Number,
    Object,
    Spec,
    Text,
    Time,
)

M = TypeVar("M", bound=BaseModel)

FIELD_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]{0,63}$")
"""Field names the Clairic API accepts."""


@dataclass(frozen=True)
class _AnswerKind:
    """How an answer class maps to a Clairic field."""

    spec_type: type[Spec]
    spec_required: bool = False


_KINDS: dict[type[BaseModel], _AnswerKind] = {
    TextAnswer: _AnswerKind(Text),
    NumberAnswer: _AnswerKind(Number),
    ComputeAnswer: _AnswerKind(Compute),
    BooleanAnswer: _AnswerKind(Boolean),
    EnumAnswer: _AnswerKind(Enum),
    ObjectAnswer: _AnswerKind(Object),
    SourceOnlyListAnswer: _AnswerKind(List),
    DateAnswer: _AnswerKind(Date),
    TimeAnswer: _AnswerKind(Time),
    DatetimeAnswer: _AnswerKind(Datetime),
    DurationAnswer: _AnswerKind(Duration),
    ListAnswer: _AnswerKind(List),
    EstimateAnswer: _AnswerKind(Estimate, spec_required=True),
    DateEstimateAnswer: _AnswerKind(Estimate, spec_required=True),
    ForecastAnswer: _AnswerKind(Forecast, spec_required=True),
}
_GENERIC: dict[type[BaseModel], str] = {
    NumberAnswer: "NumberAnswer[float]",
    ComputeAnswer: "ComputeAnswer[float]",
    DurationAnswer: "DurationAnswer[float]",
    EnumAnswer: 'EnumAnswer[Literal["a", "b"]]',
    ObjectAnswer: "ObjectAnswer[YourModel]",
    SourceOnlyAnswer: "SourceOnlyAnswer[date]",
    SourceOnlyListAnswer: "SourceOnlyListAnswer[float]",
    ListAnswer: "ListAnswer[str]",
    EstimateAnswer: "EstimateAnswer[int]",
}
_SOURCE_ONLY_SPECS: dict[Any, type[Spec]] = {
    int: Number,
    float: Number,
    dt.date: Date,
    dt.time: Time,
    dt.datetime: Datetime,
}
_SUPPORTED = ", ".join(
    f"{answer.__name__}[...]" if answer in _GENERIC else answer.__name__
    for answer in [*_KINDS, SourceOnlyAnswer]
)


def fields_payload(model: type[BaseModel]) -> dict[str, dict[str, Any]]:
    """Return the Clairic `fields` object for an extraction model.

    Raises:
        ModelDefinitionError:
            When a field of `model` cannot be sent to Clairic. The message names the field.
    """
    return {name: copy.deepcopy(spec) for name, spec in _compile(model)}


def build_data(model: type[M], answers: dict[str, Any]) -> M:
    """Return an instance of `model` holding the answers Clairic returned, keyed by field name."""
    return model.model_validate(answers)


@functools.cache
def _compile(model: type[BaseModel]) -> tuple[tuple[str, dict[str, Any]], ...]:
    if not model.model_fields:
        raise ModelDefinitionError(f"{model.__name__} has no fields; Clairic needs at least one")
    return tuple(
        _compile_field(model, attribute, info) for attribute, info in model.model_fields.items()
    )


def _compile_field(
    model: type[BaseModel], attribute: str, info: FieldInfo
) -> tuple[str, dict[str, Any]]:
    where = f"{model.__name__}.{attribute}"
    name = _clairic_name(where, attribute, info)
    origin, argument = _answer_class(where, info.annotation)
    _check_argument(where, origin, argument)
    kind = (
        _AnswerKind(_SOURCE_ONLY_SPECS[argument]) if origin is SourceOnlyAnswer else _KINDS[origin]
    )
    spec = _spec(where, info, kind)

    payload: dict[str, Any] = {"type": spec.field_type}
    if info.description:
        payload["instructions"] = info.description
    payload.update(spec.to_payload())
    payload.update(_type_options(where, origin, argument, spec))
    return name, payload


def _clairic_name(where: str, attribute: str, info: FieldInfo) -> str:
    """Return the field name sent to Clairic: the alias when set, else the attribute name."""
    if info.validation_alias is not None and info.validation_alias != info.alias:
        raise ModelDefinitionError(
            f"{where}: validation_alias is not supported; use alias to rename the field"
        )
    name = info.alias or attribute
    if not FIELD_NAME.match(name):
        raise ModelDefinitionError(
            f"{where}: Clairic field names must match {FIELD_NAME.pattern}, got {name!r}"
        )
    return name


def _answer_class(where: str, annotation: Any) -> tuple[type[BaseModel], Any]:
    """Return the unparametrized answer class of an annotation and its type argument."""
    metadata = getattr(annotation, "__pydantic_generic_metadata__", None)
    if isinstance(annotation, type) and issubclass(annotation, BaseModel) and metadata:
        origin = metadata["origin"] or annotation
        if origin in _KINDS or origin is SourceOnlyAnswer:
            arguments = metadata["args"]
            if origin in _GENERIC and not arguments:
                raise ModelDefinitionError(
                    f"{where}: parametrize {origin.__name__} with its value type, "
                    f"for example {_GENERIC[origin]}"
                )
            return origin, arguments[0] if arguments else None
    raise ModelDefinitionError(
        f"{where}: annotate the field with a Clairic answer type ({_SUPPORTED}), "
        f"got {annotation!r}. Answers already allow a None value; do not wrap them in Optional"
    )


_NUMBERS = (int, float)
_NUMERIC = (NumberAnswer, ComputeAnswer, DurationAnswer, EstimateAnswer)
_LIST_ITEMS: dict[Any, str] = {str: "text", int: "number", float: "number", dt.date: "date"}


def _check_argument(where: str, origin: type[BaseModel], argument: Any) -> None:
    """Reject type arguments Clairic cannot answer.

    Pydantic does not check a generic's type argument against the TypeVar's constraints or bound,
    and pyright maps `bool` to `int` for constrained TypeVars, so the compiler checks it.
    """
    if origin in _NUMERIC and argument not in _NUMBERS:
        raise ModelDefinitionError(
            f"{where}: parametrize {origin.__name__} with int or float, got {argument!r}"
        )
    if origin is EnumAnswer and not _is_str_literal(argument):
        raise ModelDefinitionError(
            f"{where}: parametrize EnumAnswer with one Literal of strings, such as "
            f'EnumAnswer[Literal["a", "b"]], got {argument!r}'
        )
    if origin is SourceOnlyAnswer and argument not in _SOURCE_ONLY_SPECS:
        raise ModelDefinitionError(
            f"{where}: parametrize SourceOnlyAnswer with int, float, date, time or datetime, "
            f"got {argument!r}"
        )
    if origin is SourceOnlyListAnswer and argument not in (int, float, dt.date):
        raise ModelDefinitionError(
            f"{where}: parametrize SourceOnlyListAnswer with int, float or date, got {argument!r}"
        )
    if origin is ObjectAnswer and not _is_plain_model(argument):
        raise ModelDefinitionError(
            f"{where}: parametrize ObjectAnswer with a Pydantic model of plain fields, "
            f"got {argument!r}"
        )
    if origin is ListAnswer and argument not in _LIST_ITEMS and not _is_plain_model(argument):
        raise ModelDefinitionError(
            f"{where}: parametrize ListAnswer with str, int, float, date or a Pydantic model, "
            f"got {argument!r}"
        )


def _is_plain_model(argument: Any) -> bool:
    return (
        isinstance(argument, type)
        and issubclass(argument, BaseModel)
        and not issubclass(argument, Answer)
    )


def _is_str_literal(argument: Any) -> bool:
    return get_origin(argument) is Literal and all(isinstance(v, str) for v in get_args(argument))


def _spec(where: str, info: FieldInfo, kind: _AnswerKind) -> Spec:
    specs = [item for item in info.metadata if isinstance(item, Spec)]
    if len(specs) > 1:
        raise ModelDefinitionError(f"{where}: declare at most one spec, got {len(specs)}")
    if not specs:
        if kind.spec_required:
            raise ModelDefinitionError(
                f"{where}: add an {kind.spec_type.__name__}(...) spec with Annotated; "
                "its bounds are required"
            )
        return kind.spec_type()
    spec = specs[0]
    if not isinstance(spec, kind.spec_type):
        raise ModelDefinitionError(
            f"{where}: {type(spec).__name__} does not apply to this answer type; "
            f"use {kind.spec_type.__name__}"
        )
    return spec


def _type_options(where: str, origin: type[BaseModel], argument: Any, spec: Spec) -> dict[str, Any]:
    """Return the options implied by the answer type: `integer` and list `items`."""
    if origin in (NumberAnswer, ComputeAnswer, DurationAnswer):
        return {"integer": True} if argument is int else {}
    if origin is EnumAnswer:
        return {"enum": list(get_args(argument))}
    if origin is ObjectAnswer:
        return {"properties": _properties(where, argument)}
    if origin is SourceOnlyAnswer:
        _check_source_only(where, spec)
        return {"source_only": True, "integer": True} if argument is int else {"source_only": True}
    if origin is SourceOnlyListAnswer:
        items = _LIST_ITEMS[argument]
        _check_list_options(where, spec, items)
        _check_source_only(where, spec)
        options: dict[str, Any] = {"items": items, "source_only": True}
        return {**options, "integer": True} if argument is int else options
    if origin is ListAnswer:
        if _is_plain_model(argument):
            _check_list_options(where, spec, "object")
            return {"items": {"type": "object", "properties": _properties(where, argument)}}
        items = _LIST_ITEMS[argument]
        _check_list_options(where, spec, items)
        return {"items": items, "integer": True} if argument is int else {"items": items}
    if isinstance(spec, Estimate):
        _check_estimate_bounds(where, origin, argument, spec)
    return {}


def _check_list_options(where: str, spec: Spec, items: str) -> None:
    """Reject list options that do not apply to the item type, as the live API does.

    decimals applies to number items (err_text_list_decimals, err_list_date_decimals);
    knowledge applies to text and number items.
    """
    if not isinstance(spec, List):
        return
    if spec.decimals is not None and items != "number":
        raise ModelDefinitionError(
            f"{where}: decimals applies to number lists only, not {items} lists"
        )
    if spec.knowledge is not None and items not in ("text", "number"):
        raise ModelDefinitionError(
            f"{where}: knowledge applies to text and number lists only, not {items} lists"
        )
    if items == "object" and (spec.unit is not None or spec.enum is not None):
        raise ModelDefinitionError(
            f"{where}: lists of objects take only max_items, not unit or enum"
        )


def _check_source_only(where: str, spec: Spec) -> None:
    """Reject options Clairic forbids with source_only.

    knowledge (err_knowledge_source_only) and null_threshold (err_source_only_null_threshold).
    """
    if getattr(spec, "knowledge", None) is not None:
        raise ModelDefinitionError(f"{where}: source-only fields cannot take knowledge")
    if getattr(spec, "null_threshold", None) is not None:
        raise ModelDefinitionError(f"{where}: source-only fields cannot take null_threshold")


_PROPERTY_TYPES: dict[Any, dict[str, Any]] = {
    str: {"type": "text"},
    int: {"type": "number", "integer": True},
    float: {"type": "number"},
    bool: {"type": "boolean"},
}


def _properties(where: str, model: type[BaseModel]) -> dict[str, dict[str, Any]]:
    """Return the Clairic `properties` of an object described by a plain Pydantic model.

    Properties are text, number, boolean or enum (err_object_property_date). A field's alias sets
    the property name and its description the property's instructions.
    """
    if not model.model_fields:
        raise ModelDefinitionError(f"{where}: {model.__name__} has no fields; an object needs one")
    properties: dict[str, dict[str, Any]] = {}
    for attribute, info in model.model_fields.items():
        inner = f"{where} ({model.__name__}.{attribute})"
        if any(isinstance(item, Spec) for item in info.metadata):
            raise ModelDefinitionError(f"{inner}: object properties take no spec")
        prop = _property_type(inner, info.annotation)
        if info.description:
            prop["instructions"] = info.description
        properties[_clairic_name(inner, attribute, info)] = prop
    return properties


def _property_type(where: str, annotation: Any) -> dict[str, Any]:
    if get_origin(annotation) in (Union, UnionType):
        members = [arg for arg in get_args(annotation) if arg is not type(None)]
        if len(members) == 1:
            annotation = members[0]
    if annotation in _PROPERTY_TYPES:
        return dict(_PROPERTY_TYPES[annotation])
    if _is_str_literal(annotation):
        return {"type": "enum", "enum": list(get_args(annotation))}
    raise ModelDefinitionError(
        f"{where}: object properties must be str, int, float, bool or a Literal of strings, "
        f"optionally | None, got {annotation!r}"
    )


def _check_estimate_bounds(
    where: str, origin: type[BaseModel], argument: Any, spec: Estimate
) -> None:
    date_bounds = isinstance(spec.min, dt.date)
    if origin is DateEstimateAnswer and not date_bounds:
        raise ModelDefinitionError(f"{where}: DateEstimateAnswer needs date bounds")
    if origin is EstimateAnswer and date_bounds:
        raise ModelDefinitionError(f"{where}: use DateEstimateAnswer for date bounds")
    if argument is int and not (
        isinstance(spec.step, (int, float)) and float(spec.step).is_integer()
    ):
        raise ModelDefinitionError(
            f"{where}: EstimateAnswer[int] needs a whole-number step, got {spec.step!r}"
        )
