"""Field names sent to Clairic."""

from __future__ import annotations

import re

from pydantic.fields import FieldInfo

from clairic.errors import ModelDefinitionError

FIELD_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]{0,63}$")
"""Field names the Clairic API accepts."""


def resolve_clairic_name(field_path: str, attribute: str, info: FieldInfo) -> str:
    """Return the field name sent to Clairic: the alias when set, else the attribute name.

    Args:
        field_path: str
            Path of the field in error messages: `Model.attribute`, such as `Invoice.total`, or
            `Invoice.party (Party.name)` for a property of an object.
        attribute: str
            Attribute name of the field in its extraction model.
        info: FieldInfo
            Pydantic's description of the field: its annotation, alias, description and metadata.

    Usage:
    >>> from pydantic import Field
    >>> resolve_clairic_name("Invoice.total", "total", Field(alias="amount_due"))
    'amount_due'
    >>> resolve_clairic_name("Invoice.total", "total", Field())
    'total'
    """

    if info.validation_alias is not None and info.validation_alias != info.alias:
        raise ModelDefinitionError(
            f"{field_path}: validation_alias is not supported; use alias to rename the field"
        )
    name = info.alias or attribute
    if not FIELD_NAME.match(name):
        raise ModelDefinitionError(
            f"{field_path}: Clairic field names must match {FIELD_NAME.pattern}, got {name!r}"
        )
    return name
