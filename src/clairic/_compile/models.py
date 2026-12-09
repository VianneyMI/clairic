"""Translation of an extraction model into the Clairic `fields`, and of the answers back into it."""

from __future__ import annotations

import copy
import functools
from collections.abc import Mapping
from typing import Any, TypeVar

from pydantic import BaseModel
from pydantic.fields import FieldInfo

from clairic._compile.annotations import read_annotation
from clairic._compile.names import resolve_clairic_name
from clairic._compile.options import build_type_options, resolve_field_type
from clairic.answers._base import RawAnswer
from clairic.errors import ModelDefinitionError
from clairic.settings._base import build_settings_payload

M = TypeVar("M", bound=BaseModel)


def compile_fields(model: type[BaseModel]) -> dict[str, dict[str, Any]]:
    """Return the Clairic `fields` object for an extraction model.

    Raises:
        ModelDefinitionError:
            When a field of `model` cannot be sent to Clairic. The message names the field.
    """

    return {name: copy.deepcopy(field) for name, field in _compile(model)}


def build_data(model: type[M], answers: Mapping[str, RawAnswer]) -> M:
    """Return an instance of `model` holding the answers Clairic returned, keyed by field name.

    Args:
        model: type[M]
            The extraction model the request was compiled from.
        answers: Mapping[str, RawAnswer]
            The raw answers of the response, keyed by Clairic field name.
    """

    return model.model_validate(answers)


@functools.cache
def _compile(model: type[BaseModel]) -> tuple[tuple[str, dict[str, Any]], ...]:
    """Compile every field of `model` once; `compile_fields` hands out copies."""

    if not model.model_fields:
        raise ModelDefinitionError(f"{model.__name__} has no fields; Clairic needs at least one")
    return tuple(
        _compile_field(model, attribute, info) for attribute, info in model.model_fields.items()
    )


def _compile_field(
    model: type[BaseModel], attribute: str, info: FieldInfo
) -> tuple[str, dict[str, Any]]:
    """Return a field's Clairic name and definition: type, instructions, settings, options.

    Args:
        model: type[BaseModel]
            The extraction model the field belongs to.
        attribute: str
            The field's attribute name in `model`.
        info: FieldInfo
            Pydantic's description of the field: its annotation, alias, description and metadata.
    """

    where = f"{model.__name__}.{attribute}"
    name = resolve_clairic_name(where, attribute, info)
    answer = read_annotation(where, info)
    field: dict[str, Any] = {"type": resolve_field_type(answer)}
    if info.description:
        field["instructions"] = info.description
    field.update(build_settings_payload(answer.settings))
    field.update(build_type_options(where, answer))
    return name, field
