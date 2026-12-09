"""The field type and the options an answer type implies, and the checks that depend on it."""

import datetime as dt

import pytest
from pydantic import BaseModel
from recorded import load

from clairic._compile import compile_fields
from clairic.answers import (
    DateAnswer,
    DateEstimateAnswer,
    DatetimeAnswer,
    DurationAnswer,
    EstimateAnswer,
    ForecastAnswer,
    ListAnswer,
    NumberAnswer,
    SourceOnlyAnswer,
    TimeAnswer,
)
from clairic.errors import ModelDefinitionError
from clairic.settings import (
    DateEstimateSettings,
    DurationSettings,
    EstimateSettings,
    ForecastSettings,
    ListSettings,
    SourceOnlySettings,
)


class Days(DurationSettings):
    unit = "days"


class SaleMonths(DateEstimateSettings):
    min = dt.date(2026, 1, 1)
    max = dt.date(2027, 1, 1)
    step = "month"


class DailyVisitors(ForecastSettings):
    min = 0
    max = 5000
    horizon = 4
    interval = "day"


def test_every_field_type_compiles_with_its_implied_options() -> None:
    """Should derive integer and list items from the answer type parameters."""

    class Everything(BaseModel):
        count: NumberAnswer[int]
        when: DateAnswer
        at: TimeAnswer
        meeting: DatetimeAnswer
        wait: DurationAnswer[int, Days]
        waited: DurationAnswer[float]
        names: ListAnswer[str]
        quantities: ListAnswer[int]
        prices: ListAnswer[float]
        dates: ListAnswer[dt.date]
        sale: DateEstimateAnswer[SaleMonths]
        visitors: ForecastAnswer[DailyVisitors]

    assert compile_fields(Everything) == {
        "count": {"type": "number", "integer": True},
        "when": {"type": "date"},
        "at": {"type": "time"},
        "meeting": {"type": "datetime"},
        "wait": {"type": "duration", "unit": "days", "integer": True},
        "waited": {"type": "duration", "unit": "seconds"},
        "names": {"type": "list", "items": "text"},
        "quantities": {"type": "list", "items": "number", "integer": True},
        "prices": {"type": "list", "items": "number"},
        "dates": {"type": "list", "items": "date"},
        "sale": {"type": "estimate", "min": "2026-01-01", "max": "2027-01-01", "step": "month"},
        "visitors": {"type": "forecast", "min": 0, "max": 5000, "horizon": 4, "interval": "day"},
    }


class Line(BaseModel):
    item: str
    quantity: int
    unit_price: float


def test_lists_of_objects_compile_to_the_recorded_request() -> None:
    """Should send object items with integer and enum properties (invoice_full, HTTP 200)."""

    class FiftyLines(ListSettings):
        max_items = 50

    class Lines(BaseModel):
        lines: ListAnswer[Line, FiftyLines]

    expected = load("invoice_full")["request"]
    assert isinstance(expected, dict)

    assert compile_fields(Lines)["lines"] == expected["fields"]["lines"]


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
