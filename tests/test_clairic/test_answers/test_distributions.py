import datetime as dt

from pydantic import BaseModel
from recorded import answers

from clairic.answers import DateEstimateAnswer, EstimateAnswer, ForecastAnswer


class Estimates(BaseModel):
    price_log: EstimateAnswer[int]
    price_linear: EstimateAnswer[int]
    days_on_market: EstimateAnswer[int]
    sale_date: DateEstimateAnswer
    sale_month: DateEstimateAnswer
    unknowable: EstimateAnswer[int]


class Forecasts(BaseModel):
    next_day: ForecastAnswer
    next_days: ForecastAnswer


def test_estimates_parse_numeric_and_date_distributions() -> None:
    """Should parse numeric and date estimates, with 99 quantiles when they were requested."""
    parsed = Estimates.model_validate(answers("estimate_quantiles"))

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
    parsed = Estimates.model_validate(answers("estimate_quantiles"))

    assert parsed.price_linear.value == round(parsed.price_linear.mean, -3)
    assert parsed.days_on_market.value == round(parsed.days_on_market.mean)
    assert parsed.unknowable.value == round(parsed.unknowable.mean)


def test_estimate_without_quantiles_leaves_them_unset() -> None:
    """Should set quantiles to None when the request did not ask for them."""
    parsed = EstimateAnswer[int].model_validate(answers("estimate_no_quantiles")["price_log"])

    assert parsed.quantiles is None


def test_forecasts_expose_parallel_lists_and_steps() -> None:
    """Should parse both the per-step lists and the steps of a forecast."""
    parsed = Forecasts.model_validate(answers("forecast_ok"))

    forecast = parsed.next_days
    assert len(forecast.value) == len(forecast.steps) == 4
    assert [step.p90 for step in forecast.steps] == forecast.p90
    assert forecast.steps[0].quantiles is not None
    assert len(forecast.steps[0].quantiles) == 99
