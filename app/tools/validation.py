"""Shared validation for tool-specific argument models."""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.errors import InvalidRequest

ArgsT = TypeVar("ArgsT", bound=BaseModel)


def parse_args(model: type[ArgsT], args: dict[str, object]) -> ArgsT:
    """Validate arguments without echoing untrusted values in an error."""
    try:
        return model.model_validate(args)
    except ValidationError as error:
        raise InvalidRequest("The tool arguments are invalid.") from error
