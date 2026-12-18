"""Typed errors used by every tool boundary."""

from __future__ import annotations

from typing import Any, ClassVar


class ToolError(Exception):
    """Base class for errors that map to the public error envelope."""

    code: ClassVar[str] = "invalid_request"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class Forbidden(ToolError):
    """The caller is not allowed to access or change the requested data."""

    code: ClassVar[str] = "forbidden"


class NotFound(ToolError):
    """The requested tool or authorized record does not exist."""

    code: ClassVar[str] = "not_found"


class InvalidRequest(ToolError):
    """The request or one of its arguments is invalid."""

    code: ClassVar[str] = "invalid_request"


class NeedsClarification(ToolError):
    """The request cannot be interpreted safely without more information."""

    code: ClassVar[str] = "needs_clarification"


def error_payload(error: ToolError) -> dict[str, Any]:
    """Return the stable public representation of a tool error."""
    return {
        "ok": False,
        "error": {"code": error.code, "message": error.message},
    }
