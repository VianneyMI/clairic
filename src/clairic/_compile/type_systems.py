"""The Clairic field types, and the Python types and answer classes that map to them."""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal, TypeAlias

from pydantic import BaseModel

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
"""An unparametrized answer class, such as `NumberAnswer`."""

PythonNativeType: TypeAlias = type
"""A built-in or standard-library type given as a type argument, such as `int` or `date`."""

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


def resolve_field_type(origin: AnswerType, type_argument: Any) -> ClairicType:
    """Return the Clairic field type of an answer class parametrized with a type argument.

    The answer class gives the field type, except for `SourceOnlyAnswer`, whose type argument does.

    Args:
        origin: AnswerType
            The unparametrized answer class, such as `NumberAnswer`.
        type_argument: Any
            The answer's type argument, such as `float`, or `None` for answers without one.

    Usage:
    >>> from clairic.answers import NumberAnswer
    >>> resolve_field_type(NumberAnswer, float)
    'number'
    >>> resolve_field_type(SourceOnlyAnswer, dt.date)
    'date'
    """

    if origin is SourceOnlyAnswer:
        field_type = PYTHON_TO_CLAIRIC_SOURCE_ONLY_TYPE[type_argument]
    else:
        type_field = origin.model_fields["type"]
        field_type = type_field.default
    return field_type
