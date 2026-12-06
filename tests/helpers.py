"""Helpers shared by the test modules."""

from __future__ import annotations

import types
from typing import Any

from clairic.settings import FieldSettings


def define_settings(name: str, base: type[FieldSettings], **settings: Any) -> type[FieldSettings]:
    """Define a settings class as a class statement does, for definitions expected to fail.

    `define_settings("Typo", NumberSettings, decimal=2)` runs the same checks as:

        class Typo(NumberSettings):
            decimal = 2
    """
    return types.new_class(name, (base,), exec_body=lambda namespace: namespace.update(settings))
