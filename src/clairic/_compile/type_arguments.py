"""The keys of a Clairic field definition that the answer's type argument implies.

An answer class is parametrized with a type argument, such as `int` in `NumberAnswer[int]` or
`Line` in `ListAnswer[Line]`. Some type arguments imply keys of the field definition:

- `integer: true` for `int`;
- `enum` for a `Literal` of strings;
- `properties` for a plain Pydantic model;
- `items` for the item type of a list.

Settings come from the settings class instead, the answer's last type argument: see
`clairic._compile.settings` for the checks that a settings class fits the type argument.
"""

from __future__ import annotations

from typing import Literal, TypedDict, get_args

from pydantic import BaseModel

from clairic._compile.annotations import AnswerAnnotation, is_plain_model, read_object_model
from clairic._compile.properties import PropertyDefinition, compile_properties
from clairic._compile.type_systems import (
    PYTHON_TO_CLAIRIC_LIST_ITEM_TYPE,
    ClairicType,
    TypeArgument,
    read_python_type,
)
from clairic.answers import (
    ComputeAnswer,
    DurationAnswer,
    EnumAnswer,
    ListAnswer,
    NumberAnswer,
    ObjectAnswer,
    SourceOnlyAnswer,
    SourceOnlyListAnswer,
)

_NUMBER_ANSWERS = (NumberAnswer, ComputeAnswer, DurationAnswer, SourceOnlyAnswer)
"""Answer classes whose type argument is a number, which `int` makes a whole number."""

_LIST_ANSWERS = (ListAnswer, SourceOnlyListAnswer)
"""Answer classes whose type argument is the type of the list's items."""


class ObjectItemsDefinition(TypedDict):
    """The `items` of a list of objects.

    Attributes:
        type: Literal["object"]
            The items' Clairic type.
        properties: dict[str, PropertyDefinition]
            The properties of each item, keyed by property name.
    """

    type: Literal["object"]
    properties: dict[str, PropertyDefinition]


class TypeArgumentKeys(TypedDict, total=False):
    """The keys of a field definition that the answer's type argument implies.

    Attributes:
        integer: bool
            True for whole numbers, given by `int`.
        enum: list[str | float]
            The allowed values, given by a `Literal` of strings.
        properties: dict[str, PropertyDefinition]
            The properties of an object, given by a plain Pydantic model.
        items: ClairicType | ObjectItemsDefinition
            The type of a list's items, given by the list's type argument.
    """

    integer: bool
    enum: list[str | float]
    properties: dict[str, PropertyDefinition]
    items: ClairicType | ObjectItemsDefinition


def build_type_argument_keys(field_path: str, answer: AnswerAnnotation) -> TypeArgumentKeys:
    """Return the keys of a field definition that the answer's type argument implies.

    Args:
        field_path: str
            The path of the field, quoted by error messages: `Model.attribute`, such as
            `Invoice.total`, or `Invoice.party (Party.name)` for a property of an object.
        answer: AnswerAnnotation
            What the field's annotation says: its answer class, type argument and settings class.

    Usage:
    >>> from clairic.answers import ListAnswer, NumberAnswer
    >>> from clairic.settings import ListSettings, NumberSettings
    >>> count = AnswerAnnotation(NumberAnswer, int, NumberSettings)
    >>> build_type_argument_keys("Invoice.count", count)
    {'integer': True}
    >>> tags = AnswerAnnotation(ListAnswer, str, ListSettings)
    >>> build_type_argument_keys("Invoice.tags", tags)
    {'items': 'text'}
    """

    origin = answer.origin
    type_argument = answer.type_argument
    if type_argument is None:
        keys = TypeArgumentKeys()
    elif origin in _NUMBER_ANSWERS:
        keys = _build_integer_key(type_argument)
    elif origin is EnumAnswer:
        keys = _build_enum_key(type_argument)
    elif origin is ObjectAnswer:
        model = read_object_model(type_argument)
        keys = _build_properties_key(field_path, model)
    elif origin in _LIST_ANSWERS:
        keys = _build_items_keys(field_path, type_argument)
    else:
        keys = TypeArgumentKeys()
    return keys


def _build_integer_key(type_argument: TypeArgument) -> TypeArgumentKeys:
    """Return `integer: true` for an `int` type argument, and no key for any other."""

    keys = TypeArgumentKeys()
    if type_argument is int:
        keys["integer"] = True
    return keys


def _build_enum_key(type_argument: TypeArgument) -> TypeArgumentKeys:
    """Return the allowed values of an enum, read from its `Literal` of strings.

    Usage:
    >>> from typing import Literal
    >>> _build_enum_key(Literal["card", "cash"])
    {'enum': ['card', 'cash']}
    """

    values: list[str | float] = list(get_args(type_argument))
    return {"enum": values}


def _build_properties_key(field_path: str, model: type[BaseModel]) -> TypeArgumentKeys:
    """Return the properties of an object, described by a plain Pydantic model.

    Args:
        field_path: str
            The path of the field, quoted by error messages: `Model.attribute`, such as
            `Invoice.total`, or `Invoice.party (Party.name)` for a property of an object.
        model: type[BaseModel]
            The plain Pydantic model that describes the object.
    """

    properties = compile_properties(field_path, model)
    return {"properties": properties}


def _build_items_keys(field_path: str, item_type: TypeArgument) -> TypeArgumentKeys:
    """Return the `items` of a list, and `integer: true` for a list of whole numbers.

    Args:
        field_path: str
            The path of the field, quoted by error messages: `Model.attribute`, such as
            `Invoice.total`, or `Invoice.party (Party.name)` for a property of an object.
        item_type: TypeArgument
            The type of the list's items: a Python type such as `str`, or a plain Pydantic model.

    Usage:
    >>> _build_items_keys("Invoice.quantities", int)
    {'integer': True, 'items': 'number'}
    """

    if is_plain_model(item_type):
        properties = compile_properties(field_path, item_type)
        object_items: ObjectItemsDefinition = {"type": "object", "properties": properties}
        return {"items": object_items}
    python_type = read_python_type(item_type)
    keys = _build_integer_key(item_type)
    keys["items"] = PYTHON_TO_CLAIRIC_LIST_ITEM_TYPE[python_type]
    return keys
