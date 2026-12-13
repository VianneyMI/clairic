"""Checks that a field's settings class fits the answer's type argument."""

import datetime as dt

import pytest
from pydantic import BaseModel

from clairic._compile import compile_fields
from clairic.answers import EstimateAnswer, ListAnswer, SourceOnlyAnswer
from clairic.errors import ModelDefinitionError
from clairic.settings import EstimateSettings, ListSettings, SourceOnlySettings


class PrintedCents(SourceOnlySettings):
    decimals = 2


class _HalfSteps(EstimateSettings):
    min = 0
    max = 10
    step = 0.5


class _NoStep(EstimateSettings):
    min = 0
    max = 10


class _TwoDecimals(ListSettings):
    decimals = 2


class _KnownItems(ListSettings):
    knowledge = True


class _UnitItems(ListSettings):
    unit = "USD"


class _FractionalStep(BaseModel):
    days: EstimateAnswer[int, _HalfSteps]


class _MissingStep(BaseModel):
    days: EstimateAnswer[int, _NoStep]


class _TextListDecimals(BaseModel):
    tags: ListAnswer[str, _TwoDecimals]


class _DateListDecimals(BaseModel):
    dates: ListAnswer[dt.date, _TwoDecimals]


class _DateListKnowledge(BaseModel):
    dates: ListAnswer[dt.date, _KnownItems]


class _Nested(BaseModel):
    name: str


class _ObjectListUnit(BaseModel):
    lines: ListAnswer[_Nested, _UnitItems]


class _SettingsOnSourceOnlyDate(BaseModel):
    placed: SourceOnlyAnswer[dt.date, PrintedCents]


@pytest.mark.parametrize(
    ("model", "message"),
    [
        (_FractionalStep, "whole-number step"),
        (_MissingStep, "whole-number step"),
        (_TextListDecimals, "decimals applies to number lists only"),
        (_DateListDecimals, "decimals applies to number lists only"),
        (_DateListKnowledge, "knowledge applies to text and number lists only"),
        (_SettingsOnSourceOnlyDate, r"SourceOnlyAnswer\[date\] takes no settings"),
        (_ObjectListUnit, "take only max_items"),
    ],
)
def test_invalid_models_are_rejected_with_the_field_name(
    model: type[BaseModel], message: str
) -> None:
    """Should raise ModelDefinitionError naming the problem before any request."""

    with pytest.raises(ModelDefinitionError, match=message) as raised:
        compile_fields(model)

    assert model.__name__ in str(raised.value)
