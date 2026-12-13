"""The field type and the keys the answer's type argument implies."""

import datetime as dt

from pydantic import BaseModel
from recorded import load

from clairic._compile import compile_fields
from clairic.answers import (
    DateAnswer,
    DateEstimateAnswer,
    DatetimeAnswer,
    DurationAnswer,
    ForecastAnswer,
    ListAnswer,
    NumberAnswer,
    TimeAnswer,
)
from clairic.settings import (
    DateEstimateSettings,
    DurationSettings,
    ForecastSettings,
    ListSettings,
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


def test_every_field_type_compiles_with_the_keys_its_type_argument_implies() -> None:
    """Should derive integer and list items from the answers' type arguments."""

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
