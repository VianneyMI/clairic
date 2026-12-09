import pytest
from pydantic import ValidationError
from recorded import read_answers

from clairic.answers import GeneratedAnswer, NumberAnswer, TextAnswer


def test_generated_answers_carry_decoder_metadata() -> None:
    """Should expose the validation and decoding metadata of generated answers."""

    parsed = TextAnswer.model_validate(read_answers("invoice")["invoice_number"])

    assert isinstance(parsed, GeneratedAnswer)
    assert parsed.valid is True
    assert parsed.complete is True
    assert parsed.decoder == "parallel-ar-json-scalar-v1"
    assert parsed.raw == '"INV-2291"'
    assert parsed.tokens > 0
    assert parsed.failure_reason is None
    assert parsed.confidence_method == "ar_sequence_probability"


def test_launch_era_text_answers_are_rejected() -> None:
    """Should reject a text answer without the generated metadata Clairic now always sends."""

    launch_era = {
        "type": "text",
        "value": "INV-1",
        "guess": "INV-1",
        "p_null": 0.1,
        "confidence": 0.9,
    }

    with pytest.raises(ValidationError, match="valid"):
        TextAnswer.model_validate(launch_era)


def test_integer_answer_rejects_a_fractional_number() -> None:
    """Should reject a fractional value for a field declared with an int parameter."""

    raw = read_answers("types_present")["amount_with_tax"]

    with pytest.raises(ValidationError):
        NumberAnswer[int].model_validate(raw)
