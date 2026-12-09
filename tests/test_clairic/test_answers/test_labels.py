from typing import Any, cast, get_args

import pytest
from recorded import RESPONSES, load

from clairic.answers import (
    ConfidenceMethod,
    Decoder,
    FailureReason,
    GroundingMethod,
    NormalizationMethod,
    PNullMethod,
    SpanMethod,
)

LABELS = {
    "decoder": Decoder,
    "p_null_method": PNullMethod,
    "confidence_method": ConfidenceMethod,
    "grounding_method": GroundingMethod,
    "span_method": SpanMethod,
    "normalization_method": NormalizationMethod,
    "failure_reason": FailureReason,
}


@pytest.mark.parametrize("key", LABELS)
def test_label_aliases_list_every_recorded_value(key: str) -> None:
    """Should list in each label alias every value found in the recorded responses."""

    known = set(get_args(get_args(LABELS[key])[0]))
    recorded: set[Any] = set()
    for path in RESPONSES.glob("*.json"):
        response = load(path.stem)["response"]
        if not isinstance(response, dict):
            continue
        result = cast("dict[str, Any]", response.get("result") or {})
        for answer in cast("dict[str, dict[str, Any]]", result.get("answers") or {}).values():
            if answer.get(key) is not None:
                recorded.add(answer[key])

    assert recorded, f"no recording carries {key}"
    assert recorded <= known
