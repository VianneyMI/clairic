"""Checks every settings class runs when it is defined, and the payload it sends."""

import datetime as dt
import json

import pytest
from helpers import define_settings
from recorded import SCHEMAS

from clairic.settings import (
    BooleanSettings,
    ComputeSettings,
    DateEstimateSettings,
    DateSettings,
    DatetimeSettings,
    DurationSettings,
    EnumSettings,
    EstimateSettings,
    FieldSettings,
    ForecastSettings,
    ListSettings,
    NumberSettings,
    ObjectSettings,
    SourceOnlyListSettings,
    SourceOnlySettings,
    TextSettings,
    TimeSettings,
)
from clairic.settings._base import (
    _SCHEMAS,  # pyright: ignore[reportPrivateUsage]
    SettingsPayload,
    build_settings_payload,
    read_settings,
)


class UsdAmount(NumberSettings):
    unit = "USD"
    decimals = 2


def test_settings_cannot_be_changed() -> None:
    """Should refuse to set or delete a setting once the class is defined."""

    with pytest.raises(AttributeError, match="cannot be changed"):
        UsdAmount.decimals = 3
    with pytest.raises(AttributeError, match="cannot be changed"):
        del UsdAmount.unit

    assert UsdAmount.decimals == 2


def test_settings_cannot_be_instantiated() -> None:
    """Should refuse instances: settings classes are passed as type arguments."""

    with pytest.raises(TypeError, match="not instantiated"):
        UsdAmount()


def test_unknown_setting_is_refused() -> None:
    """Should refuse a name that is not a setting of the field type, such as a typo."""

    with pytest.raises(TypeError, match=r"Typo\.decimal is not a setting of NumberSettings"):
        define_settings("Typo", NumberSettings, decimal=2)


def test_private_names_are_allowed() -> None:
    """Should accept underscored names, which are not settings."""

    class Noted(NumberSettings):
        _source = "invoice template v2"
        unit = "USD"

    assert build_settings_payload(Noted) == {"unit": "USD"}


def test_settings_need_a_field_type() -> None:
    """Should refuse a subclass of FieldSettings itself, which belongs to no field type."""

    with pytest.raises(TypeError, match="subclass the settings class of a field type"):
        define_settings("Loose", FieldSettings)


def test_wrong_type_is_refused() -> None:
    """Should check every setting with Pydantic in strict mode when the class is defined."""

    with pytest.raises(TypeError, match=r"Quoted\.decimals must be int \| None, got '2'"):
        define_settings("Quoted", NumberSettings, decimals="2")


def test_bool_is_refused_for_a_number() -> None:
    """Should refuse True for an int setting, which pyright accepts since bool subclasses int."""

    with pytest.raises(TypeError, match=r"Flagged\.decimals"):
        define_settings("Flagged", NumberSettings, decimals=True)


def test_list_is_refused_for_a_tuple() -> None:
    """Should require tuples for enum values, so settings stay immutable."""

    with pytest.raises(TypeError, match=r"Listed\.enum"):
        define_settings("Listed", TextSettings, enum=["open", "closed"])


def test_int_is_accepted_for_a_float() -> None:
    """Should accept a whole number where a float is declared."""

    class NonNegative(NumberSettings):
        minimum = 0

    assert NonNegative.minimum == 0


def test_missing_required_settings_are_named() -> None:
    """Should name every required setting a class leaves unset."""

    with pytest.raises(TypeError, match="Empty must set max and min"):
        define_settings("Empty", EstimateSettings)


def test_settings_are_inherited_and_checked_again() -> None:
    """Should let a settings class extend another, and check the result again."""

    class Cents(UsdAmount):
        decimals = 0

    assert (Cents.unit, Cents.decimals) == ("USD", 0)
    with pytest.raises(ValueError, match=r"TooPrecise\.decimals"):
        define_settings("TooPrecise", UsdAmount, decimals=7)


def test_settings_of_lists_every_setting() -> None:
    """Should return every setting of the field type, None when unset."""

    assert read_settings(UsdAmount) == {
        "unit": "USD",
        "decimals": 2,
        "nullable": None,
        "knowledge": None,
        "enum": None,
        "minimum": None,
        "maximum": None,
        "exclusive_minimum": None,
        "exclusive_maximum": None,
    }


def test_payload_leaves_out_unset_settings() -> None:
    """Should send no key for a setting left unset."""

    class NoDecimals(NumberSettings):
        decimals = 0

    assert build_settings_payload(TextSettings) == {}
    assert build_settings_payload(NoDecimals) == {"decimals": 0}


def test_snake_case_settings_are_sent_in_camel_case() -> None:
    """Should send the schema's camelCase keys for length and exclusive-bound settings."""

    class Short(TextSettings):
        min_length = 1
        max_length = 5

    class Open(NumberSettings):
        exclusive_minimum = 0
        exclusive_maximum = 9

    assert build_settings_payload(Short) == {"minLength": 1, "maxLength": 5}
    assert build_settings_payload(Open) == {"exclusiveMinimum": 0, "exclusiveMaximum": 9}


def test_enum_values_are_sent_as_a_list() -> None:
    """Should send tuple settings as JSON arrays."""

    class Status(TextSettings):
        enum = ("a", "b")

    assert build_settings_payload(Status) == {"enum": ["a", "b"]}


def test_duration_unit_defaults_to_seconds() -> None:
    """Should always send a duration unit, defaulting to seconds as the API does."""

    assert build_settings_payload(DurationSettings) == {"unit": "seconds"}


def test_date_bounds_are_sent_as_iso_dates() -> None:
    """Should serialize date bounds of an estimate as ISO dates."""

    class Year(DateEstimateSettings):
        min = dt.date(2026, 1, 1)
        max = dt.date(2027, 1, 1)
        step = "month"

    assert build_settings_payload(Year) == {
        "min": "2026-01-01",
        "max": "2027-01-01",
        "step": "month",
    }


# Keys the live API accepts per field type, besides `type` and `instructions`, limited to the
# settings the published input schema documents (tests/fixtures/schemas/schema-input.json,
# 2026-11-24). Checked by sending each setting alone to each type in December 2026 (probe P7).
# Text rejects unit (err_text_unit) and null_threshold (err_text_null_threshold).
# Object was not probed: its nullable comes from the schema ("When false, text, number,
# boolean, enum and object answers cannot be null").
ACCEPTED_KEYS = {
    "text": {"nullable", "knowledge", "enum", "pattern", "minLength", "maxLength"},
    "number": {
        "unit",
        "integer",
        "decimals",
        "nullable",
        "knowledge",
        "enum",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
    },
    "compute": {"unit", "integer", "decimals", "null_threshold"},
    "boolean": {"nullable"},
    "enum": {"nullable", "enum"},
    "object": {"nullable", "properties"},
    "date": {"null_threshold"},
    "time": {"null_threshold"},
    "datetime": {"null_threshold"},
    "duration": {"unit", "null_threshold", "integer", "decimals"},
    "list": {"unit", "items", "integer", "decimals", "max_items", "knowledge", "enum"},
    "estimate": {"unit", "min", "max", "scale", "step"},
    "forecast": {"unit", "min", "max", "scale", "step", "horizon", "interval"},
}


class FullText(TextSettings):
    nullable = False
    knowledge = True
    enum = ("a",)
    pattern = "^a$"
    min_length = 1
    max_length = 5


class FullNumber(NumberSettings):
    unit = "USD"
    decimals = 2
    nullable = False
    knowledge = True
    enum = (1, 2)
    minimum = 0
    maximum = 10
    exclusive_minimum = -1
    exclusive_maximum = 11


class FullSourceOnly(SourceOnlySettings):
    unit = "USD"
    decimals = 2
    nullable = False
    enum = (1, 2)
    minimum = 0
    maximum = 10
    exclusive_minimum = -1
    exclusive_maximum = 11


class FullCompute(ComputeSettings):
    unit = "EUR"
    decimals = 2
    null_threshold = 0.9


class FullBoolean(BooleanSettings):
    nullable = False


class FullEnum(EnumSettings):
    nullable = False


class FullObject(ObjectSettings):
    nullable = False


class FullDate(DateSettings):
    null_threshold = 0.9


class FullTime(TimeSettings):
    null_threshold = 0.9


class FullDatetime(DatetimeSettings):
    null_threshold = 0.9


class FullDuration(DurationSettings):
    unit = "days"
    null_threshold = 0.9
    decimals = 1


class FullList(ListSettings):
    unit = "USD"
    decimals = 2
    max_items = 3
    knowledge = True
    enum = ("a", 1)


class FullSourceOnlyList(SourceOnlyListSettings):
    unit = "USD"
    decimals = 2
    max_items = 3
    enum = (1, 2)


class FullEstimate(EstimateSettings):
    min = 1
    max = 10
    step = 1
    scale = "log"
    unit = "USD"


class FullDateEstimate(DateEstimateSettings):
    min = dt.date(2026, 1, 1)
    max = dt.date(2027, 1, 1)
    step = "month"
    scale = "linear"
    unit = "days"


class FullForecast(ForecastSettings):
    min = 1
    max = 10
    horizon = 3
    interval = "day"
    step = 1
    scale = "log"
    unit = "visitors"


FULLY_SET: list[tuple[type[FieldSettings], str]] = [
    (FullText, "text"),
    (FullNumber, "number"),
    (FullSourceOnly, "number"),
    (FullCompute, "compute"),
    (FullBoolean, "boolean"),
    (FullEnum, "enum"),
    (FullObject, "object"),
    (FullDate, "date"),
    (FullTime, "time"),
    (FullDatetime, "datetime"),
    (FullDuration, "duration"),
    (FullList, "list"),
    (FullSourceOnlyList, "list"),
    (FullEstimate, "estimate"),
    (FullDateEstimate, "estimate"),
    (FullForecast, "forecast"),
]

SCHEMA_FIELD_KEYS = set(
    json.loads((SCHEMAS / "schema-input.json").read_text())["properties"]["fields"][
        "additionalProperties"
    ]["properties"]
)


@pytest.mark.parametrize(
    ("settings", "field_type"), FULLY_SET, ids=lambda x: getattr(x, "__name__", x)
)
def test_payload_only_uses_keys_the_api_accepts(
    settings: type[FieldSettings], field_type: str
) -> None:
    """Should send only keys the Clairic API accepts for the settings' field type."""

    assert set(build_settings_payload(settings)) <= ACCEPTED_KEYS[field_type]


@pytest.mark.parametrize(
    ("settings", "field_type"), FULLY_SET, ids=lambda x: getattr(x, "__name__", x)
)
def test_payload_keys_exist_in_the_published_schema(
    settings: type[FieldSettings], field_type: str
) -> None:
    """Should only send keys the vendored Clairic input schema defines, so drift shows up here."""

    assert set(build_settings_payload(settings)) <= SCHEMA_FIELD_KEYS


def test_every_settings_class_has_a_fully_set_example() -> None:
    """Should cover every field type's settings class in FULLY_SET."""

    bases = {settings.__mro__[1] for settings, _ in FULLY_SET}
    import clairic.settings as package

    declared = {
        getattr(package, name)
        for name in package.__all__
        if name.endswith("Settings") and name != "FieldSettings"
    }
    assert bases == declared


def test_settings_payload_types_every_key_a_settings_class_sends() -> None:
    """Should list in SettingsPayload exactly the Clairic keys the settings classes declare."""

    sent_keys: set[str] = set()
    for schema in _SCHEMAS.values():
        for name in schema.types:
            sent_keys.add(schema.keys.get(name, name))

    assert sent_keys == SettingsPayload.__optional_keys__
