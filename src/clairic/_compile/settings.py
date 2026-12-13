"""Checks that a field's settings class fits the answer's type argument.

A settings class is checked on its own when it is defined (see `clairic.settings`). Some settings
also depend on the type argument the answer is parametrized with, such as `decimals`, which
applies to lists of numbers but not to lists of texts. The compiler checks those here, as the
live API does.
"""

from __future__ import annotations

from clairic._compile.annotations import AnswerAnnotation, is_plain_model
from clairic._compile.type_systems import (
    NUMBER_TYPES,
    PYTHON_TO_CLAIRIC_LIST_ITEM_TYPE,
    ClairicType,
    TypeArgument,
    read_python_type,
)
from clairic.answers import EstimateAnswer, ListAnswer, SourceOnlyAnswer, SourceOnlyListAnswer
from clairic.errors import ModelDefinitionError
from clairic.settings._base import build_settings_payload, read_settings

_LIST_ANSWERS = (ListAnswer, SourceOnlyListAnswer)
"""Answer classes whose type argument is the type of the list's items."""


def check_settings_fit_type_argument(field_path: str, answer: AnswerAnnotation) -> None:
    """Reject settings that do not apply to the answer's type argument.

    Args:
        field_path: str
            The path of the field, quoted by error messages: `Model.attribute`, such as
            `Invoice.total`, or `Invoice.party (Party.name)` for a property of an object.
        answer: AnswerAnnotation
            What the field's annotation says: its answer class, type argument and settings class.

    Usage:
    >>> from clairic.answers import ListAnswer
    >>> from clairic.settings import ListSettings
    >>> class TwoDecimals(ListSettings):
    ...     decimals = 2
    >>> check_settings_fit_type_argument(
    ...     "Invoice.tags", AnswerAnnotation(ListAnswer, str, TwoDecimals)
    ... )
    Traceback (most recent call last):
    ...
    clairic.errors.ModelDefinitionError: Invoice.tags: decimals applies to number lists only, ...
    """

    origin = answer.origin
    if origin is SourceOnlyAnswer:
        _check_source_only_settings(field_path, answer)
    elif origin in _LIST_ANSWERS:
        _check_list_settings(field_path, answer)
    elif origin is EstimateAnswer:
        _check_estimate_step(field_path, answer)


def _check_source_only_settings(field_path: str, answer: AnswerAnnotation) -> None:
    """Reject settings on source-only dates, times and datetimes: they apply to numbers only.

    Args:
        field_path: str
            The path of the field, quoted by error messages: `Model.attribute`, such as
            `Invoice.total`, or `Invoice.party (Party.name)` for a property of an object.
        answer: AnswerAnnotation
            What the field's annotation says: its answer class, type argument and settings class.
    """

    payload = build_settings_payload(answer.settings)
    python_type = read_python_type(answer.type_argument)
    is_number = python_type in NUMBER_TYPES
    if payload and not is_number:
        settings_names = ", ".join(payload)
        raise ModelDefinitionError(
            f"{field_path}: SourceOnlyAnswer[{python_type.__name__}] takes no settings; "
            f"{settings_names} apply to numbers only"
        )


def _check_list_settings(field_path: str, answer: AnswerAnnotation) -> None:
    """Reject list settings that do not apply to the item type, as the live API does.

    decimals applies to number items (err_text_list_decimals, err_list_date_decimals);
    knowledge applies to text and number items; lists of objects take only max_items.

    Args:
        field_path: str
            The path of the field, quoted by error messages: `Model.attribute`, such as
            `Invoice.total`, or `Invoice.party (Party.name)` for a property of an object.
        answer: AnswerAnnotation
            What the field's annotation says: its answer class, type argument and settings class.
    """

    items = _resolve_items_type(answer.type_argument)
    values = read_settings(answer.settings)
    if values.get("decimals") is not None and items != "number":
        raise ModelDefinitionError(
            f"{field_path}: decimals applies to number lists only, not {items} lists"
        )
    if values.get("knowledge") is not None and items not in ("text", "number"):
        raise ModelDefinitionError(
            f"{field_path}: knowledge applies to text and number lists only, not {items} lists"
        )
    has_unit_or_enum = values.get("unit") is not None or values.get("enum") is not None
    if items == "object" and has_unit_or_enum:
        raise ModelDefinitionError(
            f"{field_path}: lists of objects take only max_items, not unit or enum"
        )


def _resolve_items_type(item_type: TypeArgument | None) -> ClairicType:
    """Return the Clairic type of a list's items: `object` for a plain Pydantic model.

    Usage:
    >>> from pydantic import BaseModel
    >>> class Line(BaseModel):
    ...     item: str
    >>> _resolve_items_type(int), _resolve_items_type(Line)
    ('number', 'object')
    """

    if is_plain_model(item_type):
        items: ClairicType = "object"
    else:
        python_type = read_python_type(item_type)
        items = PYTHON_TO_CLAIRIC_LIST_ITEM_TYPE[python_type]
    return items


def _check_estimate_step(field_path: str, answer: AnswerAnnotation) -> None:
    """Require a whole-number step for whole-number estimates.

    Args:
        field_path: str
            The path of the field, quoted by error messages: `Model.attribute`, such as
            `Invoice.total`, or `Invoice.party (Party.name)` for a property of an object.
        answer: AnswerAnnotation
            What the field's annotation says: its answer class, type argument and settings class.
    """

    step = read_settings(answer.settings)["step"]
    is_whole_step = isinstance(step, (int, float)) and float(step).is_integer()
    if answer.type_argument is int and not is_whole_step:
        raise ModelDefinitionError(
            f"{field_path}: EstimateAnswer[int] needs a whole-number step, got {step!r}"
        )
