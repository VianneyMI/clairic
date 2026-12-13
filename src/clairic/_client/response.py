"""Parsing the Clairic response: the Cloudflare wrapper, errors, answers and the warning."""

from __future__ import annotations

import warnings
from typing import Generic, Literal, TypeVar

import httpx2
from pydantic import BaseModel, ConfigDict, ValidationError

from clairic._compile import build_data
from clairic.answers._base import RawAnswer
from clairic.errors import (
    APIError,
    AuthenticationError,
    ClairicInvalidAnswerWarning,
    ContextWindowExceededError,
    InvalidRequestError,
)
from clairic.result import Result, Usage

M = TypeVar("M", bound=BaseModel)
R = TypeVar("R")


class _CloudflareError(BaseModel):
    """One error of a failed Cloudflare API call.

    Attributes:
        code: int | None
            Cloudflare's error code.
        message: str
            Cloudflare's explanation of the error.
    """

    code: int | None = None
    message: str = ""


class _CloudflareResponse(BaseModel, Generic[R]):
    """The body of every Cloudflare v4 API response, which wraps the payload of the API called.

    Attributes:
        success: bool
            True when the call succeeded.
        errors: list[_CloudflareError]
            What went wrong, when the call failed.
        result: R | None
            The payload of the API called: for Clairic, a `_ClairicResult` on success.
    """

    success: bool = False
    errors: list[_CloudflareError] = []
    result: R | None = None


class _EmptyResult(BaseModel):
    """The empty `result` object Cloudflare sends with most failed calls."""

    model_config = ConfigDict(extra="forbid")


class _ClairicResult(BaseModel):
    """The payload of a successful Clairic response.

    Attributes:
        answers: dict[str, RawAnswer]
            One raw answer per field, keyed by Clairic field name.
        truncated: bool
            True when some generated answers are invalid or incomplete.
        usage: Usage
            Token counts of the request.
        model: Literal["clairic-27b"] | str
            The Clairic model that answered.
    """

    answers: dict[str, RawAnswer]
    truncated: bool
    usage: Usage
    model: Literal["clairic-27b"] | str


def parse_response(response: httpx2.Response, model: type[M]) -> Result[M]:
    """Return the result of a Clairic response, or raise the error it reports.

    Call it directly from `extract`: the invalid-answer warning points two frames up, at the
    caller of `extract`.

    Args:
        response: httpx2.Response
            The HTTP response of the Clairic call.
        model: type[M]
            The extraction model the request was compiled from, which receives the answers.
    """

    status_code = response.status_code
    request_id = response.headers.get("cf-ai-req-id")
    response_type = _CloudflareResponse[_ClairicResult | _EmptyResult]
    try:
        cloudflare_response = response_type.model_validate_json(response.content)
    except ValidationError as error:
        raise _build_unexpected_response_error(response, request_id) from error
    if response.is_error or not cloudflare_response.success:
        raise _build_api_error(status_code, cloudflare_response, request_id)
    clairic_result = cloudflare_response.result
    if not isinstance(clairic_result, _ClairicResult):
        raise _build_unexpected_response_error(response, request_id)

    try:
        data = build_data(model, clairic_result.answers)
    except ValidationError as error:
        raise APIError(
            f"Clairic returned answers that do not fit {model.__name__}: {error}",
            status_code=status_code,
            request_id=request_id,
        ) from error
    if clairic_result.truncated:
        message = _describe_invalid_or_incomplete_answers(clairic_result.answers)
        warnings.warn(message, ClairicInvalidAnswerWarning, stacklevel=3)
    result = Result[model](
        data=data,
        usage=clairic_result.usage,
        truncated=clairic_result.truncated,
        model=clairic_result.model,
        request_id=request_id,
    )
    return result


def _describe_invalid_or_incomplete_answers(answers: dict[str, RawAnswer]) -> str:
    """Name the fields whose raw answer Clairic marks invalid or incomplete.

    Usage:
    >>> invalid_total: RawAnswer = {"type": "number", "value": None, "valid": False}
    >>> owner: RawAnswer = {"type": "text", "value": "Alice"}
    >>> _describe_invalid_or_incomplete_answers({"total": invalid_total, "owner": owner})
    'Clairic returned 1 invalid or incomplete answer: total'
    """

    flagged: list[str] = []
    for name, answer in answers.items():
        if _is_invalid_or_incomplete(answer):
            flagged.append(name)
    if not flagged:
        return "Clairic reported truncated: true"
    count = len(flagged)
    noun = "answer" if count == 1 else "answers"
    names = ", ".join(flagged)
    message = f"Clairic returned {count} invalid or incomplete {noun}: {names}"
    return message


def _is_invalid_or_incomplete(answer: RawAnswer) -> bool:
    """Return whether Clairic marks a raw answer invalid or incomplete."""

    is_valid = answer.get("valid") is not False
    is_complete = answer.get("complete") is not False
    is_invalid_or_incomplete = not (is_valid and is_complete)
    return is_invalid_or_incomplete


def _build_unexpected_response_error(response: httpx2.Response, request_id: str | None) -> APIError:
    """Return the error for a response that is not a Clairic response."""

    body_start = response.text[:500]
    error = APIError(
        f"Unexpected response from Cloudflare: {body_start!r}",
        status_code=response.status_code,
        request_id=request_id,
    )
    return error


def _build_api_error(
    status_code: int,
    cloudflare_response: _CloudflareResponse[_ClairicResult | _EmptyResult],
    request_id: str | None,
) -> APIError:
    """Return the typed error for an error response, from its status code and first error.

    Args:
        status_code: int
            The HTTP status code, which selects the error class.
        cloudflare_response: _CloudflareResponse[_ClairicResult | _EmptyResult]
            The parsed response, whose first error gives the message and code.
        request_id: str | None
            The Workers AI request id, kept on the error.

    Usage:
    >>> failure = _CloudflareError(code=10000, message="Authentication error")
    >>> cloudflare_response = _CloudflareResponse[_ClairicResult | _EmptyResult](errors=[failure])
    >>> error = _build_api_error(401, cloudflare_response, None)
    >>> type(error).__name__, error.code
    ('AuthenticationError', 10000)
    """

    first = cloudflare_response.errors[0] if cloudflare_response.errors else _CloudflareError()
    message = first.message or f"HTTP {status_code}"
    if status_code == 401:
        error_type: type[APIError] = AuthenticationError
    elif status_code == 413:
        error_type = ContextWindowExceededError
    elif status_code in (400, 422):
        error_type = InvalidRequestError
    else:
        error_type = APIError
    error = error_type(message, status_code=status_code, code=first.code, request_id=request_id)
    return error
