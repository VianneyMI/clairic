from pydantic import BaseModel
from recorded import read_answers

from clairic.answers import DateAnswer, DatetimeAnswer, DurationAnswer, TimeAnswer, TypedAnswer


class Typed(BaseModel):
    delivery_date: DateAnswer
    delivery_time: TimeAnswer
    meeting: DatetimeAnswer
    rain_exposure: DurationAnswer[float]


def test_typed_answers_keep_a_guess() -> None:
    """Should parse date, time, datetime and duration answers as typed answers with a guess."""

    parsed = Typed.model_validate(read_answers("types_present"))

    for answer in (
        parsed.delivery_date,
        parsed.delivery_time,
        parsed.meeting,
        parsed.rain_exposure,
    ):
        assert isinstance(answer, TypedAnswer)
        assert answer.guess == answer.value
