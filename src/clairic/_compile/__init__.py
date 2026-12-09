"""Translation between extraction models and the Clairic request and response.

- `names`: the field name sent to Clairic.
- `annotations`: the answer class, value type and settings class of a field.
- `options`: the field type and the options its answer type implies.
- `properties`: the properties of objects.
"""

from __future__ import annotations

import copy
import functools
from typing import Any, TypeVar

from pydantic import BaseModel
from pydantic.fields import FieldInfo

from clairic._compile.annotations import read_annotation
from clairic._compile.names import clairic_name
from clairic._compile.options import field_type, type_options
from clairic.errors import ModelDefinitionError
from clairic.settings._base import payload_of

__all__ = ["build_data", "fields_payload"]

M = TypeVar("M", bound=BaseModel)


def fields_payload(model: type[BaseModel]) -> dict[str, dict[str, Any]]:
    """Return the Clairic `fields` object for an extraction model.

    Raises:
        ModelDefinitionError:
            When a field of `model` cannot be sent to Clairic. The message names the field.
    """

    return {name: copy.deepcopy(field) for name, field in _compile(model)}


def build_data(model: type[M], answers: dict[str, Any]) -> M:
    """Return an instance of `model` holding the answers Clairic returned, keyed by field name."""

    return model.model_validate(answers)


@functools.cache
def _compile(model: type[BaseModel]) -> tuple[tuple[str, dict[str, Any]], ...]:
    """Compile every field of `model` once; `fields_payload` hands out copies."""

    if not model.model_fields:
        raise ModelDefinitionError(f"{model.__name__} has no fields; Clairic needs at least one")
    return tuple(
        _compile_field(model, attribute, info) for attribute, info in model.model_fields.items()
    )


def _compile_field(
    model: type[BaseModel], attribute: str, info: FieldInfo
) -> tuple[str, dict[str, Any]]:
    """Return a field's Clairic name and definition: type, instructions, settings, options."""

    where = f"{model.__name__}.{attribute}"
    name = clairic_name(where, attribute, info)
    answer = read_annotation(where, info)
    field: dict[str, Any] = {"type": field_type(answer)}
    if info.description:
        field["instructions"] = info.description
    field.update(payload_of(answer.settings))
    field.update(type_options(where, answer))
    return name, field
