"""The field type and the options an answer type implies, with the checks that depend on it."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, get_args

from pydantic import BaseModel

from clairic._compile.annotations import (
    LIST_ITEMS,
    NUMBERS,
    SOURCE_ONLY_TYPES,
    AnswerAnnotation,
    is_plain_model,
)
from clairic._compile.properties import properties
from clairic.answers import (
    ComputeAnswer,
    DurationAnswer,
    EnumAnswer,
    EstimateAnswer,
    ListAnswer,
    NumberAnswer,
    ObjectAnswer,
    SourceOnlyAnswer,
    SourceOnlyListAnswer,
)
from clairic.errors import ModelDefinitionError
from clairic.settings._base import payload_of, settings_of


def field_type(answer: AnswerAnnotation) -> str:
    """Return the Clairic field type: the answer's `type`, or the source-only value's type."""

    if answer.origin is SourceOnlyAnswer:
        return SOURCE_ONLY_TYPES[answer.argument]
    return answer.origin.model_fields["type"].default


def type_options(where: str, answer: AnswerAnnotation) -> dict[str, Any]:
    """Return the options an answer type implies, such as `integer` and list `items`."""

    options = _OPTIONS.get(answer.origin)
    return options(where, answer) if options else {}


def _integer(argument: Any) -> dict[str, Any]:
    return {"integer": True} if argument is int else {}


def _number_options(where: str, answer: AnswerAnnotation) -> dict[str, Any]:
    return _integer(answer.argument)


def _enum_options(where: str, answer: AnswerAnnotation) -> dict[str, Any]:
    return {"enum": list(get_args(answer.argument))}


def _object_options(where: str, answer: AnswerAnnotation) -> dict[str, Any]:
    return {"properties": properties(where, answer.argument)}


def _source_only_options(where: str, answer: AnswerAnnotation) -> dict[str, Any]:
    """Reject settings on source-only dates, times and datetimes: they apply to numbers only."""

    payload = payload_of(answer.settings)
    if answer.argument not in NUMBERS and payload:
        raise ModelDefinitionError(
            f"{where}: SourceOnlyAnswer[{answer.argument.__name__}] takes no settings; "
            f"{', '.join(payload)} apply to numbers only"
        )
    return {"source_only": True, **_integer(answer.argument)}


def _source_only_list_options(where: str, answer: AnswerAnnotation) -> dict[str, Any]:
    items = LIST_ITEMS[answer.argument]
    _check_list_settings(where, answer, items)
    return {"items": items, "source_only": True, **_integer(answer.argument)}


def _list_options(where: str, answer: AnswerAnnotation) -> dict[str, Any]:
    if is_plain_model(answer.argument):
        _check_list_settings(where, answer, "object")
        return {"items": {"type": "object", "properties": properties(where, answer.argument)}}
    items = LIST_ITEMS[answer.argument]
    _check_list_settings(where, answer, items)
    return {"items": items, **_integer(answer.argument)}


def _estimate_options(where: str, answer: AnswerAnnotation) -> dict[str, Any]:
    """Require a whole-number step for whole-number estimates."""

    step = settings_of(answer.settings)["step"]
    if answer.argument is int and not (isinstance(step, (int, float)) and float(step).is_integer()):
        raise ModelDefinitionError(
            f"{where}: EstimateAnswer[int] needs a whole-number step, got {step!r}"
        )
    return {}


def _check_list_settings(where: str, answer: AnswerAnnotation, items: str) -> None:
    """Reject list settings that do not apply to the item type, as the live API does.

    decimals applies to number items (err_text_list_decimals, err_list_date_decimals);
    knowledge applies to text and number items.
    """

    values = settings_of(answer.settings)
    if values.get("decimals") is not None and items != "number":
        raise ModelDefinitionError(
            f"{where}: decimals applies to number lists only, not {items} lists"
        )
    if values.get("knowledge") is not None and items not in ("text", "number"):
        raise ModelDefinitionError(
            f"{where}: knowledge applies to text and number lists only, not {items} lists"
        )
    if items == "object" and (values.get("unit") is not None or values.get("enum") is not None):
        raise ModelDefinitionError(
            f"{where}: lists of objects take only max_items, not unit or enum"
        )


_OPTIONS: dict[type[BaseModel], Callable[[str, AnswerAnnotation], dict[str, Any]]] = {
    NumberAnswer: _number_options,
    ComputeAnswer: _number_options,
    DurationAnswer: _number_options,
    EnumAnswer: _enum_options,
    ObjectAnswer: _object_options,
    SourceOnlyAnswer: _source_only_options,
    SourceOnlyListAnswer: _source_only_list_options,
    ListAnswer: _list_options,
    EstimateAnswer: _estimate_options,
}
"""Options each answer class implies; the others imply none."""
