"""The Clairic field types, and the Python types that map to them."""

from __future__ import annotations

import datetime as dt
from typing import Literal, TypeAlias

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

PythonNativeType: TypeAlias = type
"""A built-in or standard-library type given as an answer's value type, such as `int` or `date`."""

NUMBER_TYPES: frozenset[PythonNativeType] = frozenset({int, float})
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
