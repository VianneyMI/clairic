"""Object properties, described by plain Pydantic models."""

import datetime as dt
from typing import Annotated, Literal

import pytest
from pydantic import BaseModel, Field
from recorded import load, read_answers

from clairic._compile import build_data, compile_fields
from clairic.answers import ObjectAnswer
from clairic.errors import ModelDefinitionError
from clairic.settings import NumberSettings


class UsdAmount(NumberSettings):
    unit = "USD"
    decimals = 2


class Party(BaseModel):
    name: str | None
    email: str | None
    phone: str | None


class Seller(BaseModel):
    name: str | None
    vip: bool | None


class Carrier(BaseModel):
    name: str | None


class Parties(BaseModel):
    buyer: ObjectAnswer[Party]
    seller: ObjectAnswer[Seller]
    carrier: ObjectAnswer[Carrier] = Field(description="Shipping carrier")


def test_objects_compile_to_the_recorded_request() -> None:
    """Should turn model fields into object properties (objects, HTTP 200)."""

    expected = load("objects")["request"]
    assert isinstance(expected, dict)

    assert compile_fields(Parties) == expected["fields"]


def test_objects_parse_with_null_properties() -> None:
    """Should parse objects whose properties the input lacks as None, and absent objects."""

    parties = build_data(Parties, read_answers("objects"))

    assert parties.buyer.value == Party(name="Maya Chen", email="maya@example.com", phone=None)
    assert parties.seller.value is not None
    assert parties.seller.value.vip is None
    assert parties.carrier.value is None


def test_property_options_follow_the_annotation() -> None:
    """Should map Literal to enum, unwrap optional types, and use aliases and descriptions."""

    class Shipment(BaseModel):
        status: Literal["sent", "lost"] | None
        weight: float = Field(alias="weight-kg", description="Weight in kilograms")

    class Model(BaseModel):
        shipment: ObjectAnswer[Shipment]

    assert compile_fields(Model)["shipment"].get("properties") == {
        "status": {"type": "enum", "enum": ["sent", "lost"]},
        "weight-kg": {"type": "number", "instructions": "Weight in kilograms"},
    }


class _Nested(BaseModel):
    name: str


class _NestedProperty(BaseModel):
    owner: _Nested


class _ListProperty(BaseModel):
    tags: list[str]


class _DateProperty(BaseModel):
    when: dt.date


class _SettingsProperty(BaseModel):
    total: Annotated[float, UsdAmount]


class _BadPropertyName(BaseModel):
    total: float = Field(alias="1total")


class _NoFields(BaseModel):
    pass


class _ObjectOfNested(BaseModel):
    party: ObjectAnswer[_NestedProperty]


class _ObjectOfList(BaseModel):
    party: ObjectAnswer[_ListProperty]


class _ObjectOfDate(BaseModel):
    party: ObjectAnswer[_DateProperty]


class _ObjectWithSettingsProperty(BaseModel):
    party: ObjectAnswer[_SettingsProperty]


class _ObjectWithBadName(BaseModel):
    party: ObjectAnswer[_BadPropertyName]


class _EmptyObject(BaseModel):
    party: ObjectAnswer[_NoFields]


@pytest.mark.parametrize(
    ("model", "message"),
    [
        (_ObjectOfNested, "object properties must be"),
        (_ObjectOfList, "object properties must be"),
        (_ObjectOfDate, "object properties must be"),
        (_ObjectWithSettingsProperty, "take no settings"),
        (_ObjectWithBadName, "field names must match"),
        (_EmptyObject, "an object needs one"),
    ],
)
def test_invalid_models_are_rejected_with_the_field_name(
    model: type[BaseModel], message: str
) -> None:
    """Should raise ModelDefinitionError naming the problem before any request."""

    with pytest.raises(ModelDefinitionError, match=message) as raised:
        compile_fields(model)

    assert model.__name__ in str(raised.value)
