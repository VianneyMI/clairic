"""Answers Clairic writes as JSON lists."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any, Generic, Literal

from pydantic import BaseModel, BeforeValidator
from typing_extensions import TypeVar

from clairic.answers._base import GeneratedAnswer, Span, read_settings_class
from clairic.settings import ListSettings, SourceOnlyListSettings

L = TypeVar("L", int, float, dt.date)
"""Item type of a source-only list."""

V = TypeVar("V", bound=str | int | float | dt.date | BaseModel)
"""Item type of a list: `str`, `int` (sends `integer: true`), `float`, `date` or a plain model."""


ListSettingsT = TypeVar("ListSettingsT", bound=ListSettings, default=ListSettings)
"""Settings of ListAnswer: `ListSettings` (the default) or a subclass of it."""

SourceOnlyListSettingsT = TypeVar(
    "SourceOnlyListSettingsT", bound=SourceOnlyListSettings, default=SourceOnlyListSettings
)
"""Settings of SourceOnlyListAnswer: `SourceOnlyListSettings` (the default) or a subclass of it."""


def _replace_none_with_empty(value: Any) -> Any:
    """Return an empty list for a `None` value, and any other value unchanged."""

    if value is None:
        return []
    return value


class _GeneratedListAnswer(GeneratedAnswer):
    """Generated answer holding a list.

    Attributes:
        confidences: list[float]
            Confidence in each item of `value`.
        p_nulls: list[float]
            Probability that each item is absent.
        spans: list[Span | None] | None
            Location of each item in the input, `None` for an item that is not printed there
            exactly once. Clairic returns no spans for date lists.
    """

    type: Literal["list"] = "list"
    confidences: list[float]
    p_nulls: list[float]
    spans: list[Span | None] | None = None


class ListAnswer(_GeneratedListAnswer, Generic[V, ListSettingsT]):
    """Answer to a `list` field, in input order.

    Parametrize with the item type: `str`, `int` (whole numbers, sends `integer: true`), `float`,
    `date`, or a plain Pydantic model for a list of objects (see `ObjectAnswer`). An empty list
    means nothing in the input matches, or that the answer is invalid: check `valid` and
    `complete`.

    Attributes:
        value: list[V]
            The extracted items, in input order. Empty when the answer is invalid.
        property_spans: list[dict[str, Span | None]] | None
            For lists of objects read from a table, the location of each property, per row.
    """

    value: Annotated[list[V], BeforeValidator(_replace_none_with_empty)]
    property_spans: list[dict[str, Span | None]] | None = None

    @property
    def settings(self) -> type[ListSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[ListSettingsT] = read_settings_class(answer_class)
        return settings


class SourceOnlyListAnswer(_GeneratedListAnswer, Generic[L, SourceOnlyListSettingsT]):
    """Answer to a source-only `list` field: numbers or dates printed in the input.

    Parametrize with `int`, `float` or `date`; the field is sent with `source_only: true`. Clairic
    keeps only items printed in the input and normalizes them from the printed text. When it
    cannot normalize them, the list is invalid and empty: check `valid`.

    Attributes:
        value: list[L]
            The items, in input order. Empty when the answer is invalid.
    """

    value: Annotated[list[L], BeforeValidator(_replace_none_with_empty)]

    @property
    def settings(self) -> type[SourceOnlyListSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[SourceOnlyListSettingsT] = read_settings_class(answer_class)
        return settings
