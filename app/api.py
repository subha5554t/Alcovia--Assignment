"""HTTP routes for tool calls, discovery, reset, and health."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.errors import NotFound
from app.models import Role
from app.policy import resolve_caller
from app.registry import TOOL_REGISTRY, get_tool
from app.store import get_store
from app.tools import register_all_tools
from app.tools.validation import parse_args

router = APIRouter()
register_all_tools()


class ToolRequest(BaseModel):
    """Strict outer envelope accepted by every tool."""

    model_config = ConfigDict(extra="forbid", strict=True)

    caller_id: str = Field(max_length=64)
    role: Role
    args: dict[str, Any]

    @field_validator("args")
    @classmethod
    def limit_argument_container(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) > 20:
            raise ValueError("too many arguments")
        if any(len(key) > 64 for key in value):
            raise ValueError("argument name is too long")
        return value


@router.post("/tools/{tool_name}")
def call_tool(tool_name: str, payload: ToolRequest) -> dict[str, Any]:
    """Validate and dispatch one assistant tool call."""
    definition = get_tool(tool_name)
    if definition is None:
        raise NotFound("The requested tool does not exist.")
    store = get_store()
    caller = resolve_caller(store.read_state(), payload.caller_id, payload.role)
    parse_args(definition.args_model, payload.args)
    data = definition.handler(store, caller, payload.args)
    return {"ok": True, "data": data}


@router.get("/tools")
def list_tools() -> dict[str, Any]:
    """Return model-facing metadata for every registered tool."""
    return {
        "tools": [
            {
                "name": definition.name,
                "description": definition.description,
                "input_schema": definition.input_schema,
            }
            for definition in TOOL_REGISTRY.values()
        ]
    }


@router.post("/reset")
def reset_service() -> dict[str, bool]:
    """Restore pristine data and clear the runtime action log."""
    get_store().reset()
    return {"ok": True}


@router.get("/health")
def health() -> dict[str, bool]:
    """Report that the service is ready to accept tool calls."""
    return {"ok": True}
