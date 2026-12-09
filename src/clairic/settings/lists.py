"""Settings of list fields."""

from __future__ import annotations

from typing import ClassVar

from clairic.settings._base import FieldSettings
from clairic.settings._checks import check_decimals

__all__ = ["ListSettings", "SourceOnlyListSettings"]


class ListSettings(FieldSettings, _declares=True):
    """Settings of a `list` field, answered by `ListAnswer`.

    The item type comes from the annotation: `ListAnswer[str]`, `ListAnswer[int]`,
    `ListAnswer[float]`, `ListAnswer[date]` or a list of objects. Some settings depend on the item
    type, which the compiler checks: `decimals` applies to numbers, `knowledge` to texts and
    numbers, and lists of objects take only `max_items`.

    Attributes:
        unit: str | None
            Unit label of the items.
        decimals: int | None
            Number of decimals to round number items to, between 0 and 6. Number items only.
        max_items: int | None
            Maximum number of items. A longer list comes back with `complete=False`.
        knowledge: bool | None
            Allow items from prior knowledge that do not appear in the input. Text and number
            items only.
        enum: tuple[str | float, ...] | None
            Allowed item values.

    Usage:
    >>> class Tags(ListSettings):
    ...     max_items = 5
    ...     enum = ("urgent", "fragile")
    """

    unit: ClassVar[str | None] = None
    decimals: ClassVar[int | None] = None
    max_items: ClassVar[int | None] = None
    knowledge: ClassVar[bool | None] = None
    enum: ClassVar[tuple[str | float, ...] | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the range of `decimals`."""

        check_decimals(cls.__name__, cls.decimals)


class SourceOnlyListSettings(FieldSettings, _declares=True):
    """Settings of a source-only `list` field, answered by `SourceOnlyListAnswer`.

    The settings of a list field, without `knowledge`: Clairic refuses it on source-only fields
    (err_knowledge_source_only). `decimals` applies to number items only.

    Attributes:
        unit: str | None
            Unit label of the items.
        decimals: int | None
            Number of decimals to round number items to, between 0 and 6. Number items only.
        max_items: int | None
            Maximum number of items. A longer list comes back with `complete=False`.
        enum: tuple[str | float, ...] | None
            Allowed item values.

    Usage:
    >>> class PrintedAmounts(SourceOnlyListSettings):
    ...     decimals = 2
    ...     max_items = 10
    """

    unit: ClassVar[str | None] = None
    decimals: ClassVar[int | None] = None
    max_items: ClassVar[int | None] = None
    enum: ClassVar[tuple[str | float, ...] | None] = None

    @classmethod
    def _check(cls) -> None:
        """Check the range of `decimals`."""

        check_decimals(cls.__name__, cls.decimals)
