"""Object properties, described by a plain Pydantic model."""

from __future__ import annotations

from types import UnionType
from typing import Any, Required, TypedDict, Union, get_args, get_origin

from clairic._compile.annotations import is_settings, is_str_literal
from clairic._compile.names import resolve_clairic_name
from clairic._compile.type_systems import ClairicType, ObjectModelType, PythonNativeType
from clairic.errors import ModelDefinitionError


class PropertyDefinition(TypedDict, total=False):
    """Definition of one property of a Clairic object, as sent in `properties`.

    Attributes:
        type: ClairicType
            Clairic type of the property: text, number, boolean or enum.
        integer: bool
            True for whole numbers, given by an `int` property.
        enum: list[str]
            Allowed values of an enum property, given by a `Literal` of strings.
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


def compile_properties(field_path: str, model: ObjectModelType) -> dict[str, PropertyDefinition]:
    """Return the Clairic `properties` of an object described by a plain Pydantic model.

    Properties are text, number, boolean or enum (err_object_property_date). A field's alias sets
    the property name and its description the property's instructions.

    Args:
        field_path: str
            Path of the field in error messages: `Model.attribute`, such as `Invoice.total`, or
            `Invoice.party (Party.name)` for a property of an object.
        model: ObjectModelType
            Plain Pydantic model that describes the object.

    Usage:
    >>> from typing import Literal
    >>> from pydantic import Field, create_model
    >>> Party = create_model(
    ...     "Party",
    ...     name=(str, Field(description="Legal name")),
    ...     role=Literal["buyer", "seller"],
    ... )
    >>> properties = compile_properties("Invoice.party", Party)
    >>> properties["name"]
    {'type': 'text', 'instructions': 'Legal name'}
    >>> properties["role"]
    {'type': 'enum', 'enum': ['buyer', 'seller']}
    """

    if not model.model_fields:
        raise ModelDefinitionError(
            f"{field_path}: {model.__name__} has no fields; an object needs one"
        )
    result: dict[str, PropertyDefinition] = {}
    for attribute, info in model.model_fields.items():
        property_path = f"{field_path} ({model.__name__}.{attribute})"
        for item in info.metadata:
            if is_settings(item):
                raise ModelDefinitionError(f"{property_path}: object properties take no settings")
        prop = _compile_property(property_path, info.annotation)
        if info.description:
            prop["instructions"] = info.description
        name = resolve_clairic_name(property_path, attribute, info)
        result[name] = prop
    return result


def _compile_property(field_path: str, annotation: Any) -> PropertyDefinition:
    """Return the Clairic type of a property, unwrapping `| None`.

    Args:
        field_path: str
            Path of the field in error messages: `Model.attribute`, such as `Invoice.total`, or
            `Invoice.party (Party.name)` for a property of an object.
        annotation: Any
            Annotation of the property, such as `str` or `int | None`.

    Usage:
    >>> _compile_property("Invoice.party (Party.count)", int | None)
    {'type': 'number', 'integer': True}
    """

    if get_origin(annotation) in (Union, UnionType):
        members: list[Any] = []
        for member in get_args(annotation):
            if member is not type(None):
                members.append(member)
        if len(members) == 1:
            annotation = members[0]
    if annotation in _PYTHON_TO_CLAIRIC_PROPERTY:
        shared_definition = _PYTHON_TO_CLAIRIC_PROPERTY[annotation]
        definition = shared_definition.copy()
        return definition
    if is_str_literal(annotation):
        values = list(get_args(annotation))
        return {"type": "enum", "enum": values}
    raise ModelDefinitionError(
        f"{field_path}: object properties must be str, int, float, bool or a Literal of strings, "
        f"optionally | None, got {annotation!r}"
    )
