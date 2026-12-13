"""Translation of an extraction model into the Clairic `fields`, and of the answers back into it."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypedDict, TypeVar

from pydantic import BaseModel
from pydantic.fields import FieldInfo

from clairic._compile.annotations import read_annotation
from clairic._compile.names import resolve_clairic_name
from clairic._compile.settings import check_settings_fit_type_argument
from clairic._compile.type_arguments import build_type_argument_keys
from clairic._compile.type_systems import AnswerType, resolve_field_type
from clairic.answers import SourceOnlyAnswer, SourceOnlyListAnswer
from clairic.answers._base import RawAnswer
from clairic.errors import ModelDefinitionError
from clairic.settings._base import build_settings_payload

M = TypeVar("M", bound=BaseModel)

_SOURCE_ONLY_ANSWERS = (SourceOnlyAnswer, SourceOnlyListAnswer)
"""Answer classes whose values Clairic copies from the input instead of generating them."""


class AnswerClassKeys(TypedDict, total=False):
    """The keys of a field definition that the answer class implies, whatever its type argument.

    Attributes:
        source_only: bool
            True for answers Clairic copies from the input: `SourceOnlyAnswer` and
            `SourceOnlyListAnswer`.
    """

    source_only: bool


def compile_fields(model: type[BaseModel]) -> dict[str, dict[str, Any]]:
    """Return the Clairic `fields` object for an extraction model, one definition per field.

    Raises:
        ModelDefinitionError:
            When a field of `model` cannot be sent to Clairic. The message names the field.
    """

    if not model.model_fields:
        raise ModelDefinitionError(f"{model.__name__} has no fields; Clairic needs at least one")
    fields: dict[str, dict[str, Any]] = {}
    for attribute, info in model.model_fields.items():
        name, field = _compile_field(model, attribute, info)
        fields[name] = field
    return fields


def build_data(model: type[M], answers: Mapping[str, RawAnswer]) -> M:
    """Return an instance of `model` holding the answers Clairic returned, keyed by field name.

    Args:
        model: type[M]
            The extraction model the request was compiled from.
        answers: Mapping[str, RawAnswer]
            The raw answers of the response, keyed by Clairic field name.
    """

    return model.model_validate(answers)


def _compile_field(
    model: type[BaseModel], attribute: str, info: FieldInfo
) -> tuple[str, dict[str, Any]]:
    """Return a field's Clairic name and definition, built from each part of its annotation.

    The answer class gives `type` and `source_only`, the type argument gives `integer`, `enum`,
    `properties` and `items`, the settings class gives the settings, and the field's description
    gives `instructions`.

    Args:
        model: type[BaseModel]
            The extraction model the field belongs to.
        attribute: str
            The field's attribute name in `model`.
        info: FieldInfo
            Pydantic's description of the field: its annotation, alias, description and metadata.
    """

    field_path = f"{model.__name__}.{attribute}"
    name = resolve_clairic_name(field_path, attribute, info)
    answer = read_annotation(field_path, info)
    check_settings_fit_type_argument(field_path, answer)
    field_type = resolve_field_type(answer.origin, answer.type_argument)
    answer_class_keys = _build_answer_class_keys(answer.origin)
    type_argument_keys = build_type_argument_keys(field_path, answer)
    settings_payload = build_settings_payload(answer.settings)
    field: dict[str, Any] = {
        "type": field_type,
        **answer_class_keys,
        **type_argument_keys,
        **settings_payload,
    }
    if info.description:
        field["instructions"] = info.description
    return name, field


def _build_answer_class_keys(origin: AnswerType) -> AnswerClassKeys:
    """Return `source_only: true` for source-only answer classes, and no key for the others."""

    keys = AnswerClassKeys()
    if origin in _SOURCE_ONLY_ANSWERS:
        keys["source_only"] = True
    return keys
