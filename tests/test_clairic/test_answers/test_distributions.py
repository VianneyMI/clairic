import datetime as dt

from pydantic import BaseModel
from recorded import read_answers

from clairic.answers import DateEstimateAnswer, EstimateAnswer, ForecastAnswer
from clairic.settings import DateEstimateSettings, EstimateSettings, ForecastSettings

# Settings as sent in estimate_quantiles and forecast_ok.


class LogPrice(EstimateSettings):
    unit = "USD"
    min = 50_000
    max = 5_000_000
    step = 1000
    scale = "log"


class LinearPrice(EstimateSettings):
    unit = "USD"
    min = 50_000
    max = 5_000_000
    step = 1000


class DaysOnMarket(EstimateSettings):
    min = 0
    max = 365
    step = 1


class SaleDay(DateEstimateSettings):
    min = dt.date(2026, 4, 1)
    max = dt.date(2027, 4, 1)
    step = 1


class SaleMonth(DateEstimateSettings):
    min = dt.date(2026, 4, 1)
    max = dt.date(2027, 4, 1)
    step = "month"


class DogAge(EstimateSettings):
    min = 0
    max = 100
    step = 1


class Tomorrow(ForecastSettings):
    min = 0
    max = 5000
    horizon = 1
    interval = "day"


class NextFourDays(ForecastSettings):
    min = 100
    max = 5000
    horizon = 4
    interval = "day"
    scale = "log"


class Estimates(BaseModel):
    price_log: EstimateAnswer[int, LogPrice]
    price_linear: EstimateAnswer[int, LinearPrice]
    days_on_market: EstimateAnswer[int, DaysOnMarket]
    sale_date: DateEstimateAnswer[SaleDay]
    sale_month: DateEstimateAnswer[SaleMonth]
    unknowable: EstimateAnswer[int, DogAge]


class Forecasts(BaseModel):
    next_day: ForecastAnswer[Tomorrow]
    next_days: ForecastAnswer[NextFourDays]


def test_estimates_parse_numeric_and_date_distributions() -> None:
    """Should parse numeric and date estimates, with 99 quantiles when they were requested."""

    parsed = Estimates.model_validate(read_answers("estimate_quantiles"))

    price = parsed.price_log
    assert price.value == 442000
    assert price.quantiles is not None
    assert len(price.quantiles) == 99
    assert (price.quantiles[9], price.quantiles[49], price.quantiles[89]) == (
        price.p10,
        price.median,
        price.p90,
    )
    assert parsed.sale_date.value == dt.date(2026, 6, 1)
    assert parsed.sale_month.p90 == dt.date(2026, 8, 1)


def test_estimate_value_is_the_mean_rounded_to_the_step_grid() -> None:
    """Should match the documented point-estimate semantics on recorded estimates."""

    parsed = Estimates.model_validate(read_answers("estimate_quantiles"))

    assert parsed.price_linear.value == round(parsed.price_linear.mean, -3)
    assert parsed.days_on_market.value == round(parsed.days_on_market.mean)
    assert parsed.unknowable.value == round(parsed.unknowable.mean)


def test_estimate_without_quantiles_leaves_them_unset() -> None:
    """Should set quantiles to None when the request did not ask for them."""

    parsed = EstimateAnswer[int, LogPrice].model_validate(
        read_answers("estimate_no_quantiles")["price_log"]
    )

    assert parsed.quantiles is None


def test_forecasts_expose_parallel_lists_and_steps() -> None:
    """Should parse both the per-step lists and the steps of a forecast."""

    parsed = Forecasts.model_validate(read_answers("forecast_ok"))

    forecast = parsed.next_days
    assert len(forecast.value) == len(forecast.steps) == 4
    assert [step.p90 for step in forecast.steps] == forecast.p90
    assert forecast.steps[0].quantiles is not None
    assert len(forecast.steps[0].quantiles) == 99
