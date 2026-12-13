"""Base class of settings classes and the checks they run when they are defined."""

from __future__ import annotations

import dataclasses
import datetime as dt
import functools
from types import UnionType
from typing import (
    Any,
    ClassVar,
    Literal,
    NoReturn,
    TypedDict,
    Union,
    cast,
    get_args,
    get_origin,
    get_type_hints,
)

from pydantic import ConfigDict, TypeAdapter, ValidationError

from clairic.settings.literals import CalendarStep, Interval, Scale

__all__ = [
    "FieldSettings",
    "SettingsPayload",
    "build_settings_payload",
    "find_missing_settings",
    "read_settings",
]


class SettingsPayload(TypedDict, total=False):
    """Settings a settings class sends to Clairic, under Clairic's names.

    Every key is optional: a setting left unset is not sent. Dates are sent as ISO dates and
    tuples as lists.

    Attributes:
        unit: str
            Unit of a number, or of a duration such as `days`.
        nullable: bool
            Whether the answer may be `None`.
        decimals: int
            Number of decimals to round to.
        null_threshold: float
            Probability of absence above which Clairic answers `None`.
        enum: list[str | float]
            Allowed values.
        min: float | str
            Lowest value of an estimate or forecast; an ISO date for date estimates.
        max: float | str
            Highest value of an estimate or forecast; an ISO date for date estimates.
        step: float | CalendarStep
            Grid spacing of an estimate or forecast, or a calendar unit for date estimates.
        scale: Scale
            Scale of the grid.
        horizon: int
            Number of steps to forecast.
        interval: Interval
            Time between two forecast steps.
        knowledge: bool
            Whether Clairic may answer from prior knowledge that does not appear in the input.
        minimum: float
            Lowest value allowed.
        maximum: float
            Highest value allowed.
        exclusiveMinimum: float
            Value every answer must exceed.
        exclusiveMaximum: float
            Value every answer must stay below.
        max_items: int
            Largest number of items in a list.
        pattern: str
            Regular expression a text must match.
        minLength: int
            Shortest length of a text.
        maxLength: int
            Longest length of a text.
    """

    unit: str
    nullable: bool
    decimals: int
    null_threshold: float
    enum: list[str | float]
    min: float | str
    max: float | str
    step: float | CalendarStep
    scale: Scale
    horizon: int
    interval: Interval
    knowledge: bool
    minimum: float
    maximum: float
    exclusiveMinimum: float
    exclusiveMaximum: float
    max_items: int
    pattern: str
    minLength: int
    maxLength: int


class _SettingsMeta(type):
    """Metaclass that keeps settings classes immutable and refuses to instantiate them."""

    def __setattr__(cls, name: str, value: Any) -> None:
        raise AttributeError(f"{cls.__name__} cannot be changed; declare another settings class")

    def __delattr__(cls, name: str) -> None:
        raise AttributeError(f"{cls.__name__} cannot be changed; declare another settings class")

    def __call__(cls, *args: Any, **kwargs: Any) -> NoReturn:
        raise TypeError(
            f"{cls.__name__} is not instantiated: pass the class itself as the answer's last type "
            "argument"
        )


@dataclasses.dataclass(frozen=True)
class _Schema:
    """Settings that the settings class of a field type declares.

    Attributes:
        owner: type[FieldSettings]
            Settings class of a field type, such as `NumberSettings`.
        types: dict[str, Any]
            Type of each setting, by snake_case name.
        required: frozenset[str]
            Settings that have no default.
        keys: dict[str, str]
            Key Clairic expects for each setting whose name differs, such as `max_length` sent as
            `maxLength`.
    """

    owner: type[FieldSettings]
    types: dict[str, Any]
    required: frozenset[str]
    keys: dict[str, str]


_SCHEMAS: dict[type[FieldSettings], _Schema] = {}


class FieldSettings(metaclass=_SettingsMeta):
    """Base class of every settings class: the settings of one Clairic field type.

    Each field type has its own settings class, such as `NumberSettings` or `EstimateSettings`,
    which declares the settings Clairic accepts with their defaults. To set them, subclass it
    with constants, and pass the subclass as the answer's last type argument. The subclass is
    checked when it is defined, and cannot be changed or instantiated afterwards:

    - every name must be a setting of its field type;
    - every value must have the setting's type, checked by Pydantic in strict mode: `2` is not
      accepted for a text, nor `True` for a number, nor a list for a tuple;
    - values must be in the ranges Clairic accepts, such as `decimals` between 0 and 6;
    - required settings, such as the bounds of an estimate, must be set.

    A wrong type, an unknown name or a missing setting raises `TypeError`, and a value out of
    range raises `ValueError`.

    Usage:
    >>> from clairic.settings import NumberSettings
    >>> class UsdAmount(NumberSettings):
    ...     unit = "USD"
    ...     decimals = 2
    >>> UsdAmount.unit
    'USD'
    >>> class Typo(NumberSettings):
    ...     decimal = 2
    Traceback (most recent call last):
    ...
    TypeError: Typo.decimal is not a setting of NumberSettings; its settings are unit, ...
    """

    def __init_subclass__(
        cls, *, _declares: bool = False, _keys: dict[str, str] | None = None, **kwargs: Any
    ) -> None:
        super().__init_subclass__(**kwargs)
        if _declares:
            _declare(cls, _keys or {})
        else:
            _validate(cls)
            cls._check()

    @classmethod
    def _check(cls) -> None:
        """Check the ranges of the settings. Each field type's settings class overrides it."""


def _declare(cls: type[FieldSettings], keys: dict[str, str]) -> None:
    """Record the settings a field type's settings class declares as `ClassVar`.

    Args:
        cls: type[FieldSettings]
            Settings class of a field type, such as `NumberSettings`.
        keys: dict[str, str]
            Key Clairic expects for each setting whose name differs, such as `maxLength`.
    """

    types: dict[str, Any] = {}
    for name, hint in get_type_hints(cls).items():
        if name.startswith("_"):
            continue
        if get_origin(hint) is not ClassVar:
            raise TypeError(f"{cls.__name__}.{name}: declare settings as ClassVar")
        (types[name],) = get_args(hint)
    unset: list[str] = []
    for name in types:
        if not hasattr(cls, name):
            unset.append(name)
    required = frozenset(unset)
    _SCHEMAS[cls] = _Schema(owner=cls, types=types, required=required, keys=keys)


def _find_schema(settings: type[FieldSettings]) -> _Schema | None:
    """Return the schema of the field type `settings` belongs to, if any."""

    for base in settings.__mro__:
        if base in _SCHEMAS:
            schema = _SCHEMAS[base]
            return schema
    return None


def _validate(cls: type[FieldSettings]) -> None:
    """Check the names, types and presence of the settings a subclass sets."""

    schema = _find_schema(cls)
    if schema is None:
        raise TypeError(
            f"{cls.__name__}: subclass the settings class of a field type, such as NumberSettings, "
            "not FieldSettings"
        )
    for name in vars(cls):
        if not name.startswith("_") and name not in schema.types:
            settings_names = ", ".join(schema.types)
            raise TypeError(
                f"{cls.__name__}.{name} is not a setting of {schema.owner.__name__}; its settings "
                f"are {settings_names}"
            )
    missing = find_missing_settings(cls)
    if missing:
        if len(missing) > 1:
            first_names = ", ".join(missing[:-1])
            names = f"{first_names} and {missing[-1]}"
        else:
            names = missing[0]
        raise TypeError(f"{cls.__name__} must set {names}")
    for name, expected in schema.types.items():
        _check_type(cls, name, getattr(cls, name), expected)


def _check_type(cls: type[FieldSettings], name: str, value: Any, expected: Any) -> None:
    """Check a setting against its declared type with Pydantic in strict mode.

    Args:
        cls: type[FieldSettings]
            Settings class being defined, which error messages name.
        name: str
            Name of the setting.
        value: Any
            Value the settings class sets.
        expected: Any
            Declared type of the setting, such as `int | None`.
    """

    try:
        adapter = _build_adapter(expected)
        adapter.validate_python(value)
    except ValidationError:
        choices = _list_choices(expected)
        if isinstance(value, str) and choices:
            choices_names = ", ".join(choices)
            raise ValueError(
                f"{cls.__name__}.{name} must be one of {choices_names}, got {value!r}"
            ) from None
        expected_name = _describe(expected)
        raise TypeError(f"{cls.__name__}.{name} must be {expected_name}, got {value!r}") from None


@functools.cache
def _build_adapter(expected: Any) -> TypeAdapter[Any]:
    """Return a strict Pydantic validator for a declared setting type, built once per type."""

    strict = ConfigDict(strict=True)
    adapter = TypeAdapter(expected, config=strict)
    return adapter


def _split_union(expected: Any) -> tuple[Any, ...]:
    """Return the members of a union, or the type itself.

    Usage:
    >>> _split_union(int | None)
    (<class 'int'>, <class 'NoneType'>)
    >>> _split_union(int)
    (<class 'int'>,)
    """

    if get_origin(expected) in (Union, UnionType):
        members = get_args(expected)
        return members
    return (expected,)


def _list_choices(expected: Any) -> tuple[str, ...]:
    """Return the strings a Literal member of `expected` allows.

    Usage:
    >>> _list_choices(Literal["linear", "log"] | None)
    ('linear', 'log')
    """

    choices: list[str] = []
    for member in _split_union(expected):
        if get_origin(member) is Literal:
            choices.extend(get_args(member))
    choices_tuple = tuple(choices)
    return choices_tuple


def _describe(expected: Any) -> str:
    """Name a declared type for error messages: `int | None`, `date`.

    Usage:
    >>> _describe(int | None)
    'int | None'
    >>> _describe(dt.date)
    'date'
    """

    if isinstance(expected, type):
        return expected.__name__
    text = str(expected)
    without_typing = text.replace("typing.", "")
    name = without_typing.replace("datetime.", "")
    return name


def find_missing_settings(settings: type[FieldSettings]) -> list[str]:
    """Return the required settings a class leaves unset, which only a field type's class can do.

    Usage:
    >>> from clairic.settings import EstimateSettings
    >>> find_missing_settings(EstimateSettings)
    ['max', 'min']
    """

    schema = _find_schema(settings)
    if schema is None:
        return []
    missing: list[str] = []
    for name in schema.required:
        if not hasattr(settings, name):
            missing.append(name)
    missing.sort()
    return missing


def read_settings(settings: type[FieldSettings]) -> dict[str, Any]:
    """Return every setting of a settings class with its value, `None` when unset.

    Usage:
    >>> from clairic.settings import BooleanSettings
    >>> class Required(BooleanSettings):
    ...     nullable = False
    >>> read_settings(Required)
    {'nullable': False}
    """

    schema = _find_schema(settings)
    if schema is None:
        return {}
    values: dict[str, Any] = {}
    for name in schema.types:
        values[name] = getattr(settings, name, None)
    return values


def build_settings_payload(settings: type[FieldSettings]) -> SettingsPayload:
    """Return the settings a settings class sends to Clairic, leaving out the unset ones.

    Dates are sent as ISO dates, tuples as lists, and snake_case names under Clairic's camelCase
    keys, such as `minLength`.

    Usage:
    >>> from clairic.settings import TextSettings
    >>> class Code(TextSettings):
    ...     enum = ("A", "B")
    ...     max_length = 1
    >>> build_settings_payload(Code)
    {'enum': ['A', 'B'], 'maxLength': 1}
    """

    schema = _find_schema(settings)
    keys: dict[str, str] = schema.keys if schema else {}
    payload: dict[str, Any] = {}
    for name, value in read_settings(settings).items():
        if value is None:
            continue
        if isinstance(value, dt.date):
            value = value.isoformat()
        elif isinstance(value, tuple):
            value = list(cast("tuple[Any, ...]", value))
        key = keys.get(name, name)
        payload[key] = value
    # Built key by key from the settings class's schema; the drift test in
    # tests/test_clairic/test_settings/test_base.py checks every key is a SettingsPayload key.
    settings_payload = cast("SettingsPayload", payload)
    return settings_payload
