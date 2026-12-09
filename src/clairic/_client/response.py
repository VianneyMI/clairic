"""Parsing the Clairic response: the envelope, errors, answers and the invalid-answer warning."""

from __future__ import annotations

import warnings
from typing import Any, TypeVar, cast

import httpx2
from pydantic import BaseModel, ValidationError

from clairic._compile import build_data
from clairic.errors import (
    APIError,
    AuthenticationError,
    ClairicInvalidAnswerWarning,
    ContextWindowExceededError,
    InvalidRequestError,
)
from clairic.result import Result, Usage

M = TypeVar("M", bound=BaseModel)


class _ErrorItem(BaseModel):
    code: int | None = None
    message: str = ""


class _Envelope(BaseModel):
    """Cloudflare API response envelope."""

    success: bool = False
    errors: list[_ErrorItem] = []
    result: Any = None


class _ResultBody(BaseModel):
    """`result` of a successful Clairic response."""

    answers: dict[str, Any]
    truncated: bool
    usage: Usage
    model: str


def parse_response(response: httpx2.Response, model: type[M]) -> Result[M]:
    """Return the result of a Clairic response, or raise the error it reports.

    Call it directly from `extract`: the invalid-answer warning points two frames up, at the
    caller of `extract`.
    """

    status_code = response.status_code
    request_id = response.headers.get("cf-ai-req-id")
    try:
        envelope = _Envelope.model_validate_json(response.content)
    except ValidationError as error:
        raise APIError(
            f"Unexpected response from Cloudflare: {response.text[:500]!r}",
            status_code=status_code,
            request_id=request_id,
        ) from error
    if response.is_error or not envelope.success:
        raise _build_api_error(status_code, envelope, request_id)

    try:
        result = _ResultBody.model_validate(envelope.result)
        data = build_data(model, result.answers)
    except ValidationError as error:
        raise APIError(
            f"Clairic returned answers that do not fit {model.__name__}: {error}",
            status_code=status_code,
            request_id=request_id,
        ) from error
    if result.truncated:
        warnings.warn(
            _describe_invalid_answers(result.answers), ClairicInvalidAnswerWarning, stacklevel=3
        )
    return Result[model](
        data=data,
        usage=result.usage,
        truncated=result.truncated,
        model=result.model,
        request_id=request_id,
    )


def _describe_invalid_answers(answers: dict[str, Any]) -> str:
    """Name the fields whose raw answer Clairic marks invalid or incomplete."""

    invalid = [name for name, answer in answers.items() if _is_invalid(answer)]
    if not invalid:
        return "Clairic reported truncated: true"
    noun = "answer" if len(invalid) == 1 else "answers"
    return f"Clairic returned {len(invalid)} invalid {noun}: {', '.join(invalid)}"


def _is_invalid(answer: Any) -> bool:
    if not isinstance(answer, dict):
        return False
    fields = cast("dict[str, Any]", answer)
    return fields.get("valid") is False or fields.get("complete") is False


def _build_api_error(status_code: int, envelope: _Envelope, request_id: str | None) -> APIError:
    """Return the typed error for an error response, from its status code and first error."""

    first = envelope.errors[0] if envelope.errors else _ErrorItem()
    message = first.message or f"HTTP {status_code}"
    if status_code == 401:
        error_type: type[APIError] = AuthenticationError
    elif status_code == 413:
        error_type = ContextWindowExceededError
    elif status_code in (400, 422):
        error_type = InvalidRequestError
    else:
        error_type = APIError
    return error_type(message, status_code=status_code, code=first.code, request_id=request_id)
