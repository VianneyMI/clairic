"""Object properties, described by a plain Pydantic model."""

from __future__ import annotations

from types import UnionType
from typing import Any, Required, TypedDict, Union, get_args, get_origin

from pydantic import BaseModel

from clairic._compile.annotations import is_settings, is_str_literal
from clairic._compile.names import resolve_clairic_name
from clairic._compile.type_systems import ClairicType, PythonNativeType
from clairic.errors import ModelDefinitionError


class PropertyDefinition(TypedDict, total=False):
    """The definition of one property of a Clairic object, as sent in `properties`.

    Attributes:
        type: ClairicType
            The property's Clairic type: text, number, boolean or enum.
        integer: bool
            True for whole numbers, given by an `int` property.
        enum: list[str]
            The allowed values of an enum property, given by a `Literal` of strings.
        instructions: str
            What to extract, given by the field's description.
    """

    type: Required[ClairicType]
    integer: bool
    enum: list[str]
    instructions: str


_PYTHON_TO_CLAIRIC_PROPERTY: dict[PythonNativeType, PropertyDefinition] = {
    str: {"type": "text"},
    int: {"type": "number", "integer": True},
    float: {"type": "number"},
    bool: {"type": "boolean"},
}
"""Python types of object properties, with the Clairic property each one is sent as."""


def compile_properties(where: str, model: type[BaseModel]) -> dict[str, PropertyDefinition]:
    """Return the Clairic `properties` of an object described by a plain Pydantic model.

    Properties are text, number, boolean or enum (err_object_property_date). A field's alias sets
    the property name and its description the property's instructions.

    Args:
        where: str
            The location of the field in error messages: `Model.attribute`, such as
            `Invoice.total`, followed by `(Object.attribute)` for an object's property.
        model: type[BaseModel]
            The plain Pydantic model that describes the object.
    """

    if not model.model_fields:
        raise ModelDefinitionError(f"{where}: {model.__name__} has no fields; an object needs one")
    result: dict[str, PropertyDefinition] = {}
    for attribute, info in model.model_fields.items():
        inner = f"{where} ({model.__name__}.{attribute})"
        if any(is_settings(item) for item in info.metadata):
            raise ModelDefinitionError(f"{inner}: object properties take no settings")
        prop = _compile_property(inner, info.annotation)
        if info.description:
            prop["instructions"] = info.description
        result[resolve_clairic_name(inner, attribute, info)] = prop
    return result


def _compile_property(where: str, annotation: Any) -> PropertyDefinition:
    """Return the Clairic type of a property, unwrapping `| None`.

    Args:
        where: str
            The location of the field in error messages: `Model.attribute`, such as
            `Invoice.total`, followed by `(Object.attribute)` for an object's property.
        annotation: Any
            The property's annotation, such as `str` or `int | None`.
    """

    if get_origin(annotation) in (Union, UnionType):
        members = [arg for arg in get_args(annotation) if arg is not type(None)]
        if len(members) == 1:
            annotation = members[0]
    if annotation in _PYTHON_TO_CLAIRIC_PROPERTY:
        return _PYTHON_TO_CLAIRIC_PROPERTY[annotation].copy()
    if is_str_literal(annotation):
        return {"type": "enum", "enum": list(get_args(annotation))}
    raise ModelDefinitionError(
        f"{where}: object properties must be str, int, float, bool or a Literal of strings, "
        f"optionally | None, got {annotation!r}"
    )
