"""Building the Clairic request: credentials, endpoint, headers and body."""

from __future__ import annotations

import datetime as dt
import os
from typing import Literal, NotRequired, TypedDict

from clairic._compile import FieldDefinition, compile_fields
from clairic._compile.type_systems import ExtractionModelType
from clairic._version import __version__
from clairic.errors import ClairicConfigurationError

DEFAULT_BASE_URL = "https://api.cloudflare.com/client/v4"
DEFAULT_TIMEOUT = 30.0
ACCOUNT_ID_VARIABLE = "CLOUDFLARE_ACCOUNT_ID"
API_TOKEN_VARIABLE = "CLOUDFLARE_API_TOKEN"


class ClairicRequest(TypedDict):
    """The body of a Clairic request.

    Attributes:
        model: Literal["clairic"]
            The model to run.
        state: str
            The text to extract from.
        fields: dict[str, FieldDefinition]
            The definition of each field to extract, keyed by Clairic field name.
        reference_date: NotRequired[str]
            The ISO date relative dates are resolved against; Clairic's default when absent.
    """

    model: Literal["clairic"]
    state: str
    fields: dict[str, FieldDefinition]
    reference_date: NotRequired[str]


def resolve_credentials(account_id: str | None, api_token: str | None) -> tuple[str, str]:
    """Return the account id and API token, falling back to the environment variables.

    Args:
        account_id: str | None
            The Cloudflare account id passed to the client, or `None` to read
            `CLOUDFLARE_ACCOUNT_ID`.
        api_token: str | None
            The Cloudflare API token passed to the client, or `None` to read
            `CLOUDFLARE_API_TOKEN`.
    """

    account_id = account_id or os.environ.get(ACCOUNT_ID_VARIABLE)
    api_token = api_token or os.environ.get(API_TOKEN_VARIABLE)
    if not account_id:
        raise ClairicConfigurationError(
            f"Pass account_id or set the {ACCOUNT_ID_VARIABLE} environment variable"
        )
    if not api_token:
        raise ClairicConfigurationError(
            f"Pass api_token or set the {API_TOKEN_VARIABLE} environment variable"
        )
    return account_id, api_token


def build_endpoint(base_url: str, account_id: str) -> str:
    """Return the URL of the Clairic model for an account.

    Args:
        base_url: str
            The Cloudflare API root, such as `https://api.cloudflare.com/client/v4`.
        account_id: str
            The Cloudflare account id.

    Usage:
    >>> build_endpoint("https://api.cloudflare.com/client/v4/", "abc123")
    'https://api.cloudflare.com/client/v4/accounts/abc123/ai/run/@cf/cloudflare/clairic'
    """

    api_root = base_url.rstrip("/")
    endpoint = f"{api_root}/accounts/{account_id}/ai/run/@cf/cloudflare/clairic"
    return endpoint


def build_headers(api_token: str) -> dict[str, str]:
    """Return the request headers: the bearer token and the SDK's user agent.

    Args:
        api_token: str
            The Cloudflare API token, sent as a bearer token.

    Usage:
    >>> build_headers("my-token")
    {'Authorization': 'Bearer my-token', 'User-Agent': 'clairic-python/...'}
    """

    return {
        "Authorization": f"Bearer {api_token}",
        "User-Agent": f"clairic-python/{__version__}",
    }


def build_body(
    state: str, model: ExtractionModelType, reference_date: dt.date | None
) -> ClairicRequest:
    """Return the request body; the model is compiled first, so its errors come before any other.

    Args:
        state: str
            The text to extract from.
        model: ExtractionModelType
            The extraction model, compiled into the Clairic `fields`.
        reference_date: dt.date | None
            The date relative dates are resolved against, or `None` for Clairic's default.

    Usage:
    >>> from pydantic import create_model
    >>> from clairic.answers import NumberAnswer
    >>> Invoice = create_model("Invoice", total=NumberAnswer[float])
    >>> body = build_body("Total due: $120.", Invoice, dt.date(2026, 12, 1))
    >>> body["fields"]
    {'total': {'type': 'number'}}
    >>> body["reference_date"]
    '2026-12-01'
    """

    fields = compile_fields(model)
    if not state:
        raise ValueError("state must be a non-empty text")
    body: ClairicRequest = {"model": "clairic", "state": state, "fields": fields}
    if reference_date is not None:
        if isinstance(reference_date, dt.datetime):
            reference_date = reference_date.date()
        body["reference_date"] = reference_date.isoformat()
    return body
