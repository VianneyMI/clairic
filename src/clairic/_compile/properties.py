"""Object properties, described by a plain Pydantic model."""

from __future__ import annotations

from types import UnionType
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel

from clairic._compile.annotations import is_settings, is_str_literal
from clairic._compile.names import resolve_clairic_name
from clairic.errors import ModelDefinitionError

_PROPERTY_TYPES: dict[Any, dict[str, Any]] = {
    str: {"type": "text"},
    int: {"type": "number", "integer": True},
    float: {"type": "number"},
    bool: {"type": "boolean"},
}


def compile_properties(where: str, model: type[BaseModel]) -> dict[str, dict[str, Any]]:
    """Return the Clairic `properties` of an object described by a plain Pydantic model.

    Properties are text, number, boolean or enum (err_object_property_date). A field's alias sets
    the property name and its description the property's instructions.
    """

    if not model.model_fields:
        raise ModelDefinitionError(f"{where}: {model.__name__} has no fields; an object needs one")
    result: dict[str, dict[str, Any]] = {}
    for attribute, info in model.model_fields.items():
        inner = f"{where} ({model.__name__}.{attribute})"
        if any(is_settings(item) for item in info.metadata):
            raise ModelDefinitionError(f"{inner}: object properties take no settings")
        prop = _compile_property(inner, info.annotation)
        if info.description:
            prop["instructions"] = info.description
        result[resolve_clairic_name(inner, attribute, info)] = prop
    return result


def _compile_property(where: str, annotation: Any) -> dict[str, Any]:
    """Return the Clairic type of a property, unwrapping `| None`."""

    if get_origin(annotation) in (Union, UnionType):
        members = [arg for arg in get_args(annotation) if arg is not type(None)]
        if len(members) == 1:
            annotation = members[0]
    if annotation in _PROPERTY_TYPES:
        return dict(_PROPERTY_TYPES[annotation])
    if is_str_literal(annotation):
        return {"type": "enum", "enum": list(get_args(annotation))}
    raise ModelDefinitionError(
        f"{where}: object properties must be str, int, float, bool or a Literal of strings, "
        f"optionally | None, got {annotation!r}"
    )
