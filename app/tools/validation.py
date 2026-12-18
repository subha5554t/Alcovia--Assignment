"""Shared validation for tool-specific argument models."""

from __future__ import annotations

from typing import Annotated, TypeVar

from pydantic import AfterValidator, BaseModel, Field, StrictStr, ValidationError

from app.errors import InvalidRequest

ArgsT = TypeVar("ArgsT", bound=BaseModel)


def _nonblank_identifier(value: str) -> str:
    """Trim an identifier and reject a value that contains only whitespace."""
    stripped = value.strip()
    if not stripped:
        raise ValueError("identifier cannot be blank")
    return stripped


Identifier = Annotated[
    StrictStr,
    Field(min_length=1, max_length=64),
    AfterValidator(_nonblank_identifier),
]


def parse_args(model: type[ArgsT], args: dict[str, object]) -> ArgsT:
    """Validate arguments without echoing untrusted values in an error."""
    try:
        return model.model_validate(args)
    except ValidationError as error:
        raise InvalidRequest("The tool arguments are invalid.") from error
