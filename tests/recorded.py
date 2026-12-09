"""Access to responses recorded from the live Clairic API and to the vendored schemas.

See tests/fixtures/responses and tests/fixtures/schemas.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypedDict, cast

from clairic.answers._base import RawAnswer

RESPONSES = Path(__file__).parent / "fixtures" / "responses"
SCHEMAS = Path(__file__).parent / "fixtures" / "schemas"


class Recording(TypedDict):
    status: int
    headers: dict[str, str]
    request: dict[str, Any] | str
    response: dict[str, Any] | str


def load(name: str) -> Recording:
    """Return the recording stored in `fixtures/responses/<name>.json`."""

    return cast(Recording, json.loads((RESPONSES / f"{name}.json").read_text()))


def read_answers(name: str) -> dict[str, RawAnswer]:
    """Return the raw `answers` object of a successful recording."""

    response = load(name)["response"]
    assert isinstance(response, dict)
    return cast(dict[str, RawAnswer], response["result"]["answers"])


def read_state(name: str) -> str:
    """Return the `state` sent in a recording."""

    request = load(name)["request"]
    assert isinstance(request, dict)
    return cast(str, request["state"])
