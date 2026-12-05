"""Translation between extraction models and the Clairic request and response."""

from __future__ import annotations

import copy
import datetime as dt
import functools
import re
from dataclasses import dataclass
from typing import Any, Literal, TypeVar, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo

from clairic.answers import (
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
    ListAnswer: "ListAnswer[str]",
    EstimateAnswer: "EstimateAnswer[int]",
}
_SUPPORTED = ", ".join(
    f"{answer.__name__}[...]" if answer in _GENERIC else answer.__name__ for answer in _KINDS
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
    kind = _KINDS[origin]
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
        if origin in _KINDS:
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
    if origin is ListAnswer and argument not in _LIST_ITEMS:
        raise ModelDefinitionError(
            f"{where}: parametrize ListAnswer with str, int, float or date, got {argument!r}"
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
    if origin is ListAnswer:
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
