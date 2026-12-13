"""Labels Clairic attaches to generated answers."""

from __future__ import annotations

from typing import Literal

__all__ = [
    "ConfidenceMethod",
    "Decoder",
    "FailureReason",
    "GroundingMethod",
    "NormalizationMethod",
    "PNullMethod",
    "SpanMethod",
]

# Labels Clairic attaches to generated answers. Cloudflare documents no closed set: each alias
# lists the values seen in recorded responses (or named in the published schema), and Clairic
# may send others, which `| str` accepts. They document; they do not restrict.

Decoder = Literal["parallel-ar-json-scalar-v1", "native_source_scalar_v1"] | str
"""Decoder that produced a generated value. Known values; Clairic may send others."""

PNullMethod = (
    Literal[
        "ar_first_token_null_probability", "first_item_null_probability", "schema_disallows_null"
    ]
    | str
)
"""How Clairic computed `p_null`: from the first generated token (single values), from the first
list item (lists), or 0 because the field forbids null. Known values; Clairic may send others."""

ConfidenceMethod = Literal["ar_sequence_probability"] | str
"""How Clairic computed `confidence`: the probability of the generated sequence. Known values;
Clairic may send others."""

GroundingMethod = Literal["literal_source"] | str
"""How Clairic grounded a value in the input. Known values; Clairic may send others."""

SpanMethod = Literal["unique_literal_match"] | str
"""How Clairic located a span: the value occurs exactly once in the input. Known values; Clairic
may send others."""

NormalizationMethod = Literal["printed_temporal_v1", "printed_number_v1"] | str
"""How Clairic normalized a printed value. Known values; Clairic may send others."""

FailureReason = Literal["invalid_printed_number", "invalid_printed_temporal"] | str
"""Why a generated answer is invalid. Known values; Clairic may send others."""
