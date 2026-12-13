"""Reading a field's annotation: its answer class, type argument and settings class."""

from __future__ import annotations

import dataclasses
from typing import Any, Literal, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo
from typing_extensions import TypeIs

from clairic._compile.type_systems import (
    NUMBER_TYPES,
    PYTHON_TO_CLAIRIC_LIST_ITEM_TYPE,
    PYTHON_TO_CLAIRIC_SOURCE_ONLY_TYPE,
    AnswerType,
    ObjectModelType,
    PythonNativeType,
    TypeArgument,
)
from clairic.answers import (
    Answer,
    BooleanAnswer,
    ComputeAnswer,
    DateAnswer,
    DateEstimateAnswer,
    DatetimeAnswer,
    DurationAnswer,
    EnumAnswer,
    EstimateAnswer,
    ForecastAnswer,
    ListAnswer,
    NumberAnswer,
    ObjectAnswer,
    SourceOnlyAnswer,
    SourceOnlyListAnswer,
    TextAnswer,
    TimeAnswer,
)
from clairic.answers._base import read_settings_bound, read_settings_class
from clairic.errors import ModelDefinitionError
from clairic.settings import FieldSettings
from clairic.settings._base import find_missing_settings


@dataclasses.dataclass(frozen=True)
class AnswerAnnotation:
    """What a field's annotation says: the answer class, its type argument and its settings.

    Attributes:
        origin: AnswerType
            Unparametrized answer class, such as `NumberAnswer`.
        type_argument: TypeArgument | None
            Type argument, such as `float`, or `None` for answers without one.
        settings: type[FieldSettings]
            Settings class: the last type argument, or the settings TypeVar's default when the
            annotation gives none.
    """

    origin: AnswerType
    type_argument: TypeArgument | None
    settings: type[FieldSettings]


def read_annotation(field_path: str, info: FieldInfo) -> AnswerAnnotation:
    """Return what a field's annotation says, after checking it describes a Clairic field.

    Args:
        field_path: str
            Path of the field in error messages: `Model.attribute`, such as `Invoice.total`, or
            `Invoice.party (Party.name)` for a property of an object.
        info: FieldInfo
            Pydantic's description of the field: its annotation, alias, description and metadata.

    Usage:
    >>> from pydantic import BaseModel
    >>> class Invoice(BaseModel):
    ...     total: NumberAnswer[int]
    >>> answer = read_annotation("Invoice.total", Invoice.model_fields["total"])
    >>> answer.origin.__name__, answer.type_argument.__name__, answer.settings.__name__
    ('NumberAnswer', 'int', 'NumberSettings')
    """

    origin, type_argument = _split_annotation(field_path, info.annotation)
    _check_type_argument(field_path, origin, type_argument)
    settings = _read_settings(field_path, info, origin)
    answer = AnswerAnnotation(origin, type_argument, settings)
    return answer


def is_settings(item: Any) -> bool:
    """Return whether `item` is a settings class."""

    is_class = isinstance(item, type)
    is_settings_class = is_class and issubclass(item, FieldSettings)
    return is_settings_class


def is_plain_model(argument: Any) -> TypeIs[ObjectModelType]:
    """Return whether `argument` is a Pydantic model other than an answer, to describe objects."""

    if not isinstance(argument, type):
        return False
    is_model = issubclass(argument, BaseModel)
    is_answer = issubclass(argument, Answer)
    is_plain = is_model and not is_answer
    return is_plain


def read_object_model(type_argument: TypeArgument | None) -> ObjectModelType:
    """Return a type argument that is a plain Pydantic model, such as `Party`.

    `read_annotation` checks the type argument of `ObjectAnswer` and of lists of objects first, so
    anything else here is a bug in the compiler.

    Args:
        type_argument: TypeArgument | None
            Type argument of an answer class that takes a plain Pydantic model.
    """

    if not is_plain_model(type_argument):
        raise TypeError(f"expected a plain Pydantic model as type argument, got {type_argument!r}")
    return type_argument


def is_str_literal(argument: Any) -> bool:
    """Return whether `argument` is one `Literal` of strings."""

    if get_origin(argument) is not Literal:
        return False
    values = get_args(argument)
    are_strings = all(isinstance(value, str) for value in values)
    return are_strings


@dataclasses.dataclass(frozen=True)
class _TypeArgumentRule:
    """Type arguments an answer class accepts, and how error messages name them.

    Attributes:
        example: str
            Valid annotation, shown when the type argument is missing, such as
            `NumberAnswer[float]`.
        types: tuple[PythonNativeType, ...]
            Python types accepted, such as `int` and `float`, in the order error messages list them.
        str_literal: bool
            Whether one `Literal` of strings is accepted, as for enums.
        plain_model: bool
            Whether a Pydantic model of plain fields is accepted, as for objects.
    """

    example: str
    types: tuple[PythonNativeType, ...] = ()
    str_literal: bool = False
    plain_model: bool = False

    def accepts(self, argument: Any) -> bool:
        """Return whether `argument` is a type argument that this rule accepts."""

        is_accepted_type = argument in self.types
        is_accepted_literal = self.str_literal and is_str_literal(argument)
        is_accepted_model = self.plain_model and is_plain_model(argument)
        is_accepted = is_accepted_type or is_accepted_literal or is_accepted_model
        return is_accepted

    def describe_expected(self) -> str:
        """Name the accepted type arguments for error messages, such as `int, float or date`.

        Usage:
        >>> _ACCEPTED_TYPE_ARGUMENTS[ListAnswer].describe_expected()
        'str, int, float, date or a Pydantic model of plain fields'
        """

        names = [accepted.__name__ for accepted in self.types]
        if self.str_literal:
            names.append(f"one Literal of strings, such as {self.example}")
        if self.plain_model:
            names.append("a Pydantic model of plain fields")
        if len(names) == 1:
            only_name = names[0]
            return only_name
        first_names = ", ".join(names[:-1])
        last_name = names[-1]
        expected = f"{first_names} or {last_name}"
        return expected


def _list_source_only_item_types() -> tuple[PythonNativeType, ...]:
    """Return the list item types without `str`: source-only lists hold numbers and dates only.

    Usage:
    >>> _list_source_only_item_types()
    (<class 'int'>, <class 'float'>, <class 'datetime.date'>)
    """

    item_types: list[PythonNativeType] = []
    for item_type in PYTHON_TO_CLAIRIC_LIST_ITEM_TYPE:
        if item_type is not str:
            item_types.append(item_type)
    source_only_item_types = tuple(item_types)
    return source_only_item_types


_SOURCE_ONLY_LIST_ITEM_TYPES = _list_source_only_item_types()
"""Item types of source-only lists: numbers and dates printed in the input, never text."""

_ACCEPTED_TYPE_ARGUMENTS: dict[AnswerType, _TypeArgumentRule] = {
    NumberAnswer: _TypeArgumentRule("NumberAnswer[float]", NUMBER_TYPES),
    ComputeAnswer: _TypeArgumentRule("ComputeAnswer[float]", NUMBER_TYPES),
    DurationAnswer: _TypeArgumentRule("DurationAnswer[float]", NUMBER_TYPES),
    EstimateAnswer: _TypeArgumentRule("EstimateAnswer[int, YourSettings]", NUMBER_TYPES),
    EnumAnswer: _TypeArgumentRule('EnumAnswer[Literal["a", "b"]]', str_literal=True),
    ObjectAnswer: _TypeArgumentRule("ObjectAnswer[YourModel]", plain_model=True),
    SourceOnlyAnswer: _TypeArgumentRule(
        "SourceOnlyAnswer[date]", tuple(PYTHON_TO_CLAIRIC_SOURCE_ONLY_TYPE)
    ),
    SourceOnlyListAnswer: _TypeArgumentRule(
        "SourceOnlyListAnswer[float]", _SOURCE_ONLY_LIST_ITEM_TYPES
    ),
    ListAnswer: _TypeArgumentRule(
        "ListAnswer[str]", tuple(PYTHON_TO_CLAIRIC_LIST_ITEM_TYPE), plain_model=True
    ),
}
"""Answer classes that take a type argument, with the type arguments Clairic can answer.

The answer classes declare these limits as TypeVar constraints and bounds, but nothing enforces
them: Pydantic does not check a generic's type argument (see
tests/test_clairic/test_compile/test_annotations.py::
test_pydantic_accepts_type_arguments_outside_the_typevar_constraints), and pyright accepts
`bool` where `int` is allowed (see `UnsupportedButAcceptedByPyright` in
tests/typing/answer_types.py). So the compiler checks every type argument against this table.
"""

_ANSWERS: tuple[AnswerType, ...] = (
    TextAnswer,
    NumberAnswer,
    ComputeAnswer,
    BooleanAnswer,
    EnumAnswer,
    ObjectAnswer,
    SourceOnlyAnswer,
    SourceOnlyListAnswer,
    DateAnswer,
    TimeAnswer,
    DatetimeAnswer,
    DurationAnswer,
    ListAnswer,
    EstimateAnswer,
    DateEstimateAnswer,
    ForecastAnswer,
)
"""Every answer class a field of an extraction model can be annotated with."""


def _list_supported_answers() -> str:
    """Name every answer class for error messages, with `[...]` when it needs type arguments.

    An answer class needs them when it takes a type argument, such as `NumberAnswer[...]`, or
    when its settings are required, such as `ForecastAnswer[...]`.

    Usage:
    >>> _list_supported_answers()
    'TextAnswer, NumberAnswer[...], ComputeAnswer[...], BooleanAnswer, ...'
    """

    names: list[str] = []
    for answer in _ANSWERS:
        takes_type_argument = answer in _ACCEPTED_TYPE_ARGUMENTS
        needs_settings = read_settings_class(answer) is None
        if takes_type_argument or needs_settings:
            names.append(f"{answer.__name__}[...]")
        else:
            names.append(answer.__name__)
    supported = ", ".join(names)
    return supported


_SUPPORTED = _list_supported_answers()
"""Answer classes, as listed by the error for a field annotated with anything else."""


def _split_annotation(field_path: str, annotation: Any) -> tuple[AnswerType, Any]:
    """Return the unparametrized answer class of an annotation and its type argument, if any.

    Args:
        field_path: str
            Path of the field in error messages: `Model.attribute`, such as `Invoice.total`, or
            `Invoice.party (Party.name)` for a property of an object.
        annotation: Any
            Annotation of the field, such as `NumberAnswer[float, UsdAmount]`.

    Usage:
    >>> origin, type_argument = _split_annotation("Invoice.total", NumberAnswer[float])
    >>> origin.__name__, type_argument.__name__
    ('NumberAnswer', 'float')
    """

    metadata = getattr(annotation, "__pydantic_generic_metadata__", None)
    if isinstance(annotation, type) and issubclass(annotation, BaseModel) and metadata:
        origin = metadata["origin"] or annotation
        if origin in _ANSWERS:
            if origin not in _ACCEPTED_TYPE_ARGUMENTS:
                return origin, None
            if not metadata["args"]:
                raise ModelDefinitionError(
                    f"{field_path}: parametrize {origin.__name__} with its type argument, "
                    f"for example {_ACCEPTED_TYPE_ARGUMENTS[origin].example}"
                )
            type_argument = metadata["args"][0]
            return origin, type_argument
    raise ModelDefinitionError(
        f"{field_path}: annotate the field with a Clairic answer type ({_SUPPORTED}), "
        f"got {annotation!r}. Answers already allow a None value; do not wrap them in Optional"
    )


def _check_type_argument(field_path: str, origin: AnswerType, type_argument: Any) -> None:
    """Reject type arguments Clairic cannot answer.

    Args:
        field_path: str
            Path of the field in error messages: `Model.attribute`, such as `Invoice.total`, or
            `Invoice.party (Party.name)` for a property of an object.
        origin: AnswerType
            Unparametrized answer class, such as `NumberAnswer`.
        type_argument: Any
            Type argument read from the annotation, such as `float`.
    """

    rule = _ACCEPTED_TYPE_ARGUMENTS.get(origin)
    if rule is not None and not rule.accepts(type_argument):
        expected = rule.describe_expected()
        raise ModelDefinitionError(
            f"{field_path}: parametrize {origin.__name__} with {expected}, got {type_argument!r}"
        )


def _read_settings(field_path: str, info: FieldInfo, origin: AnswerType) -> type[FieldSettings]:
    """Return the settings class of a field, read from its annotation's last type argument.

    Args:
        field_path: str
            Path of the field in error messages: `Model.attribute`, such as `Invoice.total`, or
            `Invoice.party (Party.name)` for a property of an object.
        info: FieldInfo
            Pydantic's description of the field: its annotation, alias, description and metadata.
        origin: AnswerType
            Unparametrized answer class, whose settings TypeVar bounds the settings class.
    """

    for item in info.metadata:
        if is_settings(item):
            suggestion = _suggest_annotation(origin, item.__name__)
            raise ModelDefinitionError(
                f"{field_path}: pass {item.__name__} as the answer's last type argument, such as "
                f"{suggestion}, not in Annotated"
            )
    bound = read_settings_bound(origin)
    answer_class = _read_answer_class(info.annotation)
    settings = read_settings_class(answer_class)
    if settings is None:
        suggestion = _suggest_annotation(origin, "YourSettings")
        raise ModelDefinitionError(
            f"{field_path}: {origin.__name__} needs settings: subclass {bound.__name__} and pass "
            f"it as the last type argument, such as {suggestion}"
        )
    if not (is_settings(settings) and issubclass(settings, bound)):
        settings_name = getattr(settings, "__name__", repr(settings))
        raise ModelDefinitionError(
            f"{field_path}: {settings_name} does not apply to {origin.__name__}; use a subclass of "
            f"{bound.__name__}"
        )
    missing = find_missing_settings(settings)
    if missing:
        missing_names = ", ".join(missing)
        raise ModelDefinitionError(
            f"{field_path}: {settings.__name__} leaves {missing_names} unset; subclass it and set "
            "them"
        )
    return settings


def _read_answer_class(annotation: Any) -> type[BaseModel]:
    """Return an annotation that is a Pydantic model class, such as `NumberAnswer[float]`.

    `_split_annotation` checks that the annotation is an answer class first, so anything else here
    is a bug in the compiler.

    Usage:
    >>> _read_answer_class(NumberAnswer[float]).__name__
    'NumberAnswer[float, NumberSettings]'
    >>> _read_answer_class(float)
    Traceback (most recent call last):
    ...
    TypeError: expected an answer class as annotation, got <class 'float'>
    """

    if not isinstance(annotation, type) or not issubclass(annotation, BaseModel):
        raise TypeError(f"expected an answer class as annotation, got {annotation!r}")
    return annotation


def _suggest_annotation(origin: AnswerType, settings_name: str) -> str:
    """Return an annotation that passes a settings class to `origin`, for error messages.

    Answer classes with a type argument take the settings class after it; the others take only
    the settings class.

    Args:
        origin: AnswerType
            Unparametrized answer class, such as `NumberAnswer`.
        settings_name: str
            Name of the settings class, such as `UsdAmount`.

    Usage:
    >>> _suggest_annotation(NumberAnswer, "UsdAmount")
    'NumberAnswer[..., UsdAmount]'
    >>> _suggest_annotation(ForecastAnswer, "YourSettings")
    'ForecastAnswer[YourSettings]'
    """

    if origin in _ACCEPTED_TYPE_ARGUMENTS:
        suggestion = f"{origin.__name__}[..., {settings_name}]"
    else:
        suggestion = f"{origin.__name__}[{settings_name}]"
    return suggestion
