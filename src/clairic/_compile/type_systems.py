"""The Clairic field types, and the Python types and answer classes that map to them."""

from __future__ import annotations

import datetime as dt
from typing import Literal, TypeAlias

from pydantic import BaseModel
from typing_extensions import TypeForm

from clairic.answers import SourceOnlyAnswer

ClairicType: TypeAlias = Literal[
    "text",
    "number",
    "compute",
    "date",
    "time",
    "datetime",
    "duration",
    "boolean",
    "enum",
    "object",
    "list",
    "estimate",
    "forecast",
]
"""Field types of the Clairic request schema: the values of `fields.*.type`."""

AnswerType: TypeAlias = type[BaseModel]
"""Unparametrized answer class, such as `NumberAnswer`."""

ExtractionModelType: TypeAlias = type[BaseModel]
"""Pydantic model of answers that describes what to extract, such as `Invoice`."""

ObjectModelType: TypeAlias = type[BaseModel]
"""Plain Pydantic model that describes an object or a list item, such as `Party` or `Line`."""

PythonNativeType: TypeAlias = type
"""A built-in or standard-library type given as a type argument, such as `int` or `date`."""

ValueType: TypeAlias = int | float | str | dt.date | dt.time | dt.datetime | BaseModel
"""Values an answer can hold: numbers, texts, dates, times and objects described by a model."""

TypeArgument: TypeAlias = TypeForm[ValueType]
"""Type expression an answer class is parametrized with, such as `int` in `NumberAnswer[int]`.

`Literal["card", "cash"]` counts as a type expression of `str`, and a plain Pydantic model as one
of `BaseModel`. `bool` passes as a subtype of `int`, so `_ACCEPTED_TYPE_ARGUMENTS` in
`annotations.py` still checks every type argument at runtime.
"""

NUMBER_TYPES: tuple[PythonNativeType, ...] = (int, float)
"""Python types of numeric values; `int` also sends `integer: true` to Clairic."""

PYTHON_TO_CLAIRIC_SOURCE_ONLY_TYPE: dict[PythonNativeType, ClairicType] = {
    int: "number",
    float: "number",
    dt.date: "date",
    dt.time: "time",
    dt.datetime: "datetime",
}
"""Value types of `SourceOnlyAnswer`, with the Clairic field type each one is sent as."""

PYTHON_TO_CLAIRIC_LIST_ITEM_TYPE: dict[PythonNativeType, ClairicType] = {
    str: "text",
    int: "number",
    float: "number",
    dt.date: "date",
}
"""Item types of lists other than lists of objects, with the Clairic `items` each one is sent as."""


def resolve_field_type(origin: AnswerType, type_argument: TypeArgument | None) -> ClairicType:
    """Return the Clairic field type of an answer class parametrized with a type argument.

    The answer class gives the field type, except for `SourceOnlyAnswer`, whose type argument does.

    Args:
        origin: AnswerType
            The unparametrized answer class, such as `NumberAnswer`.
        type_argument: TypeArgument | None
            The answer's type argument, such as `float`, or `None` for answers without one.

    Usage:
    >>> from clairic.answers import NumberAnswer
    >>> resolve_field_type(NumberAnswer, float)
    'number'
    >>> resolve_field_type(SourceOnlyAnswer, dt.date)
    'date'
    """

    if origin is SourceOnlyAnswer:
        python_type = read_python_type(type_argument)
        field_type = PYTHON_TO_CLAIRIC_SOURCE_ONLY_TYPE[python_type]
    else:
        type_field = origin.model_fields["type"]
        field_type = type_field.default
    return field_type


def read_python_type(type_argument: TypeArgument | None) -> PythonNativeType:
    """Return a type argument that is a Python class, such as `int` or `date`.

    Answer classes that take a Python class, such as `SourceOnlyAnswer[date]`, have their type
    argument checked by `read_annotation` first, so anything else here is a bug in the compiler.

    Args:
        type_argument: TypeArgument | None
            Type argument of an answer class that takes a Python class.

    Usage:
    >>> read_python_type(dt.date)
    <class 'datetime.date'>
    >>> read_python_type(Literal["card", "cash"])
    Traceback (most recent call last):
    ...
    TypeError: expected a Python class as type argument, got typing.Literal['card', 'cash']
    """

    if not isinstance(type_argument, type):
        raise TypeError(f"expected a Python class as type argument, got {type_argument!r}")
    return type_argument
