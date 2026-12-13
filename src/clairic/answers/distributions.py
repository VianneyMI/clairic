"""Answers holding a distribution: estimates and forecasts."""

from __future__ import annotations

import datetime as dt
from typing import Generic, Literal

from pydantic import BaseModel, ConfigDict
from typing_extensions import TypeVar

from clairic.answers._base import Answer, N, read_settings_class
from clairic.settings import DateEstimateSettings, EstimateSettings, ForecastSettings

EstimateSettingsT = TypeVar("EstimateSettingsT", bound=EstimateSettings)
"""Settings of EstimateAnswer: a subclass of `EstimateSettings`, required."""

DateEstimateSettingsT = TypeVar("DateEstimateSettingsT", bound=DateEstimateSettings)
"""Settings of DateEstimateAnswer: a subclass of `DateEstimateSettings`, required."""

ForecastSettingsT = TypeVar("ForecastSettingsT", bound=ForecastSettings)
"""Settings of ForecastAnswer: a subclass of `ForecastSettings`, required."""


class EstimateAnswer(Answer, Generic[N, EstimateSettingsT]):
    """Answer to a numeric `estimate` field: a distribution over the `[min, max]` range.

    An estimate predicts a value the input does not state, such as a likely sale price, from the
    evidence the input contains. The 80% interval from `p10` to `p90` is calibrated on
    Cloudflare's measurements, which does not guarantee that a given outcome falls inside it.
    Intervals can be too narrow on unfamiliar data.

    Attributes:
        value: N | None
            Point estimate: the mean rounded to the field's `step` grid.
        mean: float
            Mean of the distribution.
        median: N
            50th percentile.
        p10: N
            10th percentile, lower bound of the 80% interval.
        p90: N
            90th percentile, upper bound of the 80% interval.
        p_below: float
            Probability mass below `min`.
        p_above: float
            Probability mass above `max`.
        quantiles: list[N] | None
            Percentiles 1 to 99 (`quantiles[9] == p10`), when requested with
            `include_quantiles`.
    """

    type: Literal["estimate"] = "estimate"
    value: N | None
    mean: float
    median: N
    p10: N
    p90: N
    p_below: float
    p_above: float
    quantiles: list[N] | None = None

    @property
    def settings(self) -> type[EstimateSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[EstimateSettingsT] = read_settings_class(answer_class)
        return settings


class DateEstimateAnswer(Answer, Generic[DateEstimateSettingsT]):
    """Answer to an `estimate` field with date bounds: a distribution over dates.

    With a `"month"` or `"year"` step, every date is the first day of its period.

    Attributes:
        value: date | None
            Point estimate: the mean date rounded to the field's `step` grid.
        mean: date
            Mean of the distribution.
        median: date
            50th percentile.
        p10: date
            10th percentile, lower bound of the 80% interval.
        p90: date
            90th percentile, upper bound of the 80% interval.
        quantiles: list[date] | None
            Percentiles 1 to 99, when requested with `include_quantiles`.
    """

    type: Literal["estimate"] = "estimate"
    value: dt.date | None
    mean: dt.date
    median: dt.date
    p10: dt.date
    p90: dt.date
    quantiles: list[dt.date] | None = None

    @property
    def settings(self) -> type[DateEstimateSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[DateEstimateSettingsT] = read_settings_class(answer_class)
        return settings


class ForecastStep(BaseModel):
    """Estimate for one future step of a forecast series.

    Attributes:
        value: float
            Point forecast for the step.
        mean: float
            Mean of the step's distribution.
        median: float
            50th percentile.
        p10: float
            10th percentile, lower bound of the 80% interval.
        p90: float
            90th percentile, upper bound of the 80% interval.
        p_below: float
            Probability mass below `min`.
        p_above: float
            Probability mass above `max`.
        quantiles: list[float] | None
            Percentiles 1 to 99, when requested with `include_quantiles`.
    """

    model_config = ConfigDict(frozen=True, extra="allow")

    value: float
    mean: float
    median: float
    p10: float
    p90: float
    p_below: float
    p_above: float
    quantiles: list[float] | None = None


class ForecastAnswer(Answer, Generic[ForecastSettingsT]):
    """Answer to a `forecast` field: one estimate per future step of a series.

    Clairic reads the history as plain text in the input (a CSV export, a pasted table, rows
    mixed with notes) and forecasts `horizon` steps ahead within `[min, max]`. It learns patterns
    from the series only, so events the series does not show, such as holidays, are missed.
    Forecasting is basic and does not replace a dedicated time-series model.

    The parallel lists hold one entry per step. `steps` holds the same per-step figures together
    with the mean and tail probabilities.

    Attributes:
        value: list[float]
            Point forecast for each step.
        median: list[float]
            50th percentile for each step.
        p10: list[float]
            10th percentile for each step.
        p90: list[float]
            90th percentile for each step.
        steps: list[ForecastStep]
            Full estimate for each step.
    """

    type: Literal["forecast"] = "forecast"
    value: list[float]
    median: list[float]
    p10: list[float]
    p90: list[float]
    steps: list[ForecastStep]

    @property
    def settings(self) -> type[ForecastSettingsT]:
        """The settings class the field was declared with, read from the answer's type."""

        answer_class = type(self)
        settings: type[ForecastSettingsT] = read_settings_class(answer_class)
        return settings
