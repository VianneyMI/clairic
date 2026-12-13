"""Reading answer classes, type arguments and settings classes from annotations."""

import datetime as dt
from typing import Annotated, Literal

import pytest
from pydantic import BaseModel

from clairic._compile import compile_fields
from clairic.answers import (
    ComputeAnswer,
    DateEstimateAnswer,
    EnumAnswer,
    EstimateAnswer,
    ForecastAnswer,
    ListAnswer,
    NumberAnswer,
    ObjectAnswer,
    SourceOnlyAnswer,
    SourceOnlyListAnswer,
    TextAnswer,
)
from clairic.errors import ModelDefinitionError
from clairic.settings import DateEstimateSettings, EstimateSettings, NumberSettings, TextSettings


class UsdAmount(NumberSettings):
    unit = "USD"
    decimals = 2


class PaymentDays(EstimateSettings):
    min = 0
    max = 120
    step = 1


class ShortText(TextSettings):
    max_length = 20


class SaleMonths(DateEstimateSettings):
    min = dt.date(2026, 1, 1)
    max = dt.date(2027, 1, 1)
    step = "month"


class _NotAnAnswer(BaseModel):
    total: float


class _Optional(BaseModel):
    total: TextAnswer | None


class _Unparametrized(BaseModel):
    total: NumberAnswer  # type: ignore[type-arg]


class _BareForecast(BaseModel):
    visitors: ForecastAnswer  # type: ignore[type-arg]


class _WrongSettings(BaseModel):
    total: NumberAnswer[float, PaymentDays]  # pyright: ignore[reportInvalidTypeArguments]


class _NotSettings(BaseModel):
    total: NumberAnswer[float, int]  # pyright: ignore[reportInvalidTypeArguments]


class _BareRequiredSettings(BaseModel):
    days: EstimateAnswer[int, EstimateSettings]


class _SettingsInAnnotated(BaseModel):
    total: Annotated[NumberAnswer[float], UsdAmount]


class _TextSettingsInAnnotated(BaseModel):
    name: Annotated[TextAnswer, ShortText]


class _DateBoundsOnNumbers(BaseModel):
    when: EstimateAnswer[int, SaleMonths]  # pyright: ignore[reportInvalidTypeArguments]


class _NumberBoundsOnDates(BaseModel):
    when: DateEstimateAnswer[PaymentDays]  # pyright: ignore[reportInvalidTypeArguments]


class _BoolList(BaseModel):
    flags: ListAnswer[bool]


class _DatetimeList(BaseModel):
    times: ListAnswer[dt.datetime]


class _TimeList(BaseModel):
    times: ListAnswer[dt.time]  # pyright: ignore[reportInvalidTypeArguments]


class _BytesList(BaseModel):
    blobs: ListAnswer[bytes]  # pyright: ignore[reportInvalidTypeArguments]


class _NumberSettingsOnCompute(BaseModel):
    total: ComputeAnswer[float, UsdAmount]  # pyright: ignore[reportInvalidTypeArguments]


class _StrEnum(BaseModel):
    method: EnumAnswer[str]


class _UnionOfLiterals(BaseModel):
    method: EnumAnswer[Literal["card"] | Literal["cash"]]


class _UnparametrizedEnum(BaseModel):
    method: EnumAnswer  # type: ignore[type-arg]


class _ObjectOfAnswer(BaseModel):
    party: ObjectAnswer[TextAnswer]


class _BoolSourceOnly(BaseModel):
    flag: SourceOnlyAnswer[bool]


class _StrSourceOnly(BaseModel):
    name: SourceOnlyAnswer[str]  # pyright: ignore[reportInvalidTypeArguments]


class _NumberSettingsOnSourceOnly(BaseModel):
    total: SourceOnlyAnswer[float, UsdAmount]  # pyright: ignore[reportInvalidTypeArguments]


class _StrSourceOnlyList(BaseModel):
    names: SourceOnlyListAnswer[str]  # pyright: ignore[reportInvalidTypeArguments]


class _BoolNumber(BaseModel):
    flag: NumberAnswer[bool]


def test_pydantic_accepts_type_arguments_outside_the_typevar_constraints() -> None:
    """Should define models whose type arguments break the TypeVar constraints, unchecked.

    Pydantic does not check a generic's type argument, so the compiler has to: see
    `_ACCEPTED_TYPE_ARGUMENTS` in clairic/_compile/annotations.py.
    """

    class Unchecked(BaseModel):
        total: NumberAnswer[str]  # pyright: ignore[reportInvalidTypeArguments]
        name: SourceOnlyAnswer[str]  # pyright: ignore[reportInvalidTypeArguments]

    with pytest.raises(ModelDefinitionError, match="parametrize NumberAnswer with int or float"):
        compile_fields(Unchecked)


def test_missing_required_settings_fail_when_the_model_is_defined() -> None:
    """Should refuse an estimate without settings as soon as the model class is defined."""

    with pytest.raises(TypeError, match="Too few arguments"):

        class Missing(BaseModel):
            days: EstimateAnswer[int]  # pyright: ignore[reportInvalidTypeArguments]

        _ = Missing


@pytest.mark.parametrize(
    ("model", "message"),
    [
        (_NotAnAnswer, "annotate the field with a Clairic answer type"),
        (_NotAnAnswer, r"DateEstimateAnswer\[\.\.\.\], ForecastAnswer\[\.\.\.\]\)"),
        (_Optional, "do not wrap them in Optional"),
        (_Unparametrized, r"NumberAnswer\[float\]"),
        (_BareForecast, "ForecastAnswer needs settings"),
        (_BareForecast, r"such as ForecastAnswer\[YourSettings\]$"),
        (_WrongSettings, "PaymentDays does not apply to NumberAnswer; use a subclass of Number"),
        (_NotSettings, "int does not apply to NumberAnswer"),
        (_BareRequiredSettings, "EstimateSettings leaves max, min unset"),
        (_SettingsInAnnotated, r"pass UsdAmount as the answer's last type argument"),
        (_SettingsInAnnotated, r"such as NumberAnswer\[\.\.\., UsdAmount\], not in Annotated"),
        (_TextSettingsInAnnotated, r"such as TextAnswer\[ShortText\], not in Annotated"),
        (_DateBoundsOnNumbers, "use a subclass of EstimateSettings"),
        (_NumberBoundsOnDates, "use a subclass of DateEstimateSettings"),
        (_BoolList, "parametrize ListAnswer with str, int, float, date or a Pydantic model"),
        (_DatetimeList, "parametrize ListAnswer with str, int, float, date or a Pydantic model"),
        (_TimeList, "parametrize ListAnswer with str, int, float, date or a Pydantic model"),
        (_BytesList, "parametrize ListAnswer with str, int, float, date or a Pydantic model"),
        (_NumberSettingsOnCompute, "use a subclass of ComputeSettings"),
        (_BoolSourceOnly, "parametrize SourceOnlyAnswer with int, float, date, time or datetime"),
        (_StrSourceOnly, "parametrize SourceOnlyAnswer with int, float, date, time or datetime"),
        (_NumberSettingsOnSourceOnly, "use a subclass of SourceOnlySettings"),
        (_StrSourceOnlyList, "parametrize SourceOnlyListAnswer with int, float or date"),
        (_ObjectOfAnswer, "Pydantic model of plain fields"),
        (_StrEnum, "one Literal of strings"),
        (_UnionOfLiterals, "one Literal of strings"),
        (_UnparametrizedEnum, r'EnumAnswer\[Literal\["a", "b"\]\]'),
        (_BoolNumber, "parametrize NumberAnswer with int or float"),
    ],
)
def test_invalid_models_are_rejected_with_the_field_name(
    model: type[BaseModel], message: str
) -> None:
    """Should raise ModelDefinitionError naming the problem before any request."""

    with pytest.raises(ModelDefinitionError, match=message) as raised:
        compile_fields(model)

    assert model.__name__ in str(raised.value)
