"""Field names sent to Clairic."""

import pytest
from pydantic import BaseModel, Field
from recorded import read_answers

from clairic._compile import build_data, compile_fields
from clairic.answers import NumberAnswer, TextAnswer
from clairic.errors import ModelDefinitionError


def test_alias_is_the_clairic_field_name() -> None:
    """Should send the alias as the field name, allowing dots and dashes."""

    class Aliased(BaseModel):
        invoice_number: TextAnswer = Field(alias="invoice.number")
        total_usd: NumberAnswer[float] = Field(alias="total-usd")

    assert set(compile_fields(Aliased)) == {"invoice.number", "total-usd"}


def test_aliased_answers_are_read_back_into_the_model() -> None:
    """Should fill aliased attributes from answers keyed by the Clairic field name."""

    class Aliased(BaseModel):
        invoice_number: TextAnswer = Field(alias="invoice.number")
        total_usd: NumberAnswer[float] = Field(alias="total-usd")

    data = build_data(Aliased, read_answers("options_state_text"))

    assert data.invoice_number.value == "INV-9"
    assert data.total_usd.value == 10


class _InvalidName(BaseModel):
    total: TextAnswer = Field(alias="1total")


class _ValidationAlias(BaseModel):
    total: TextAnswer = Field(validation_alias="sum")


@pytest.mark.parametrize(
    ("model", "message"),
    [
        (_InvalidName, "field names must match"),
        (_ValidationAlias, "validation_alias"),
    ],
)
def test_invalid_models_are_rejected_with_the_field_name(
    model: type[BaseModel], message: str
) -> None:
    """Should raise ModelDefinitionError naming the problem before any request."""

    with pytest.raises(ModelDefinitionError, match=message) as raised:
        compile_fields(model)

    assert model.__name__ in str(raised.value)
