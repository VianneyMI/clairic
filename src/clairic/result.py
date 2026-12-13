"""The outcome of an extraction: answers, token usage and request metadata."""

from __future__ import annotations

from typing import Any, Generic, Literal, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    field_serializer,
)

from clairic.answers import Answer

__all__ = ["Result", "Usage"]

M = TypeVar("M", bound=BaseModel)
P = TypeVar("P", bound=BaseModel)


class Usage(BaseModel):
    """Token counts of an extraction.

    Cloudflare prices Clairic per input token. Each prompt holds the input and field definitions
    and must fit in 65,273 tokens; larger requests are rejected, never truncated.

    Attributes:
        state_tokens: int
            Tokens of the input text.
        image_tokens: int
            Tokens of the input images.
        schema_tokens: int
            Tokens of the field definitions.
        input_tokens: int
            All prompt tokens, including those spent on retries.
        output_tokens: int
            Tokens Clairic generated for text, number and list answers.
        passes: int
            Sequential decode steps Clairic ran to answer the fields.
    """

    model_config = ConfigDict(frozen=True, extra="allow")

    state_tokens: int
    image_tokens: int
    schema_tokens: int
    input_tokens: int
    output_tokens: int
    passes: int


class Result(BaseModel, Generic[M]):
    """Answers to an extraction, with its token usage and request metadata.

    A result serializes to JSON and back, so storing it keeps the answers, the usage and the
    request id together:

    ```python
    stored = res.model_dump_json()
    res = Result[Invoice].model_validate_json(stored)
    ```

    Attributes:
        data: M
            The extraction model, holding one answer per field.
        usage: Usage
            Token counts of the request.
        truncated: bool
            True when some generated answers are invalid or incomplete; their `value` is `None`.
            Clairic never truncates the input. The client also emits
            `ClairicInvalidAnswerWarning` naming those fields.
        model: Literal["clairic-27b"] | str
            Clairic model that answered.
        request_id: str | None
            Workers AI request id, to quote when contacting Cloudflare.
    """

    model_config = ConfigDict(frozen=True)

    data: M
    usage: Usage
    truncated: bool
    model: Literal["clairic-27b"] | str
    request_id: str | None = None

    @field_serializer("data", mode="wrap")
    def _serialize_data_by_alias(
        self, data: M, handler: SerializerFunctionWrapHandler, info: SerializationInfo
    ) -> Any:
        """Dump the answers by alias, since they arrive keyed by Clairic field name.

        Args:
            data: M
                The extraction model to dump.
            handler: SerializerFunctionWrapHandler
                Pydantic's default serializer, unused: the model dumps itself.
            info: SerializationInfo
                The serialization context, whose `mode` is passed on.
        """

        dumped = data.model_dump(mode=info.mode, by_alias=True)
        return dumped

    def values_as(self, target: type[P]) -> P:
        """Return the answer values as an instance of `target`, a model of plain values.

        Each field of `target` receives the `value` of the answer with the same attribute name;
        answers without a matching field are left out. Pydantic validates the values, so a
        `None` value in a field of `target` that does not accept `None` raises
        `pydantic.ValidationError`. Objects and lists of objects are passed on keyed by their
        Clairic property names, so `target` can reuse the models declared in the extraction.

        Args:
            target: type[P]
                Pydantic model with plain value fields, such as `total: float | None`.
        """

        values: dict[str, Any] = {}
        for attribute in type(self.data).model_fields:
            answer = getattr(self.data, attribute)
            if attribute in target.model_fields and isinstance(answer, Answer):
                dumped = answer.model_dump(include={"value"}, by_alias=True)
                values[attribute] = dumped["value"]
        result = target.model_validate(values)
        return result
