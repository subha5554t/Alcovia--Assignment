"""Registry of tools exposed to the future assistant."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.policy import Caller
from app.store import Store

ToolHandler = Callable[[Store, Caller, dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class ToolDefinition:
    """Metadata, argument model, and handler for one public tool."""

    name: str
    description: str
    args_model: type[BaseModel]
    handler: ToolHandler

    @property
    def input_schema(self) -> dict[str, Any]:
        """Return the JSON schema generated from the handler's argument model."""
        schema = self.args_model.model_json_schema()
        schema.pop("title", None)
        return schema


TOOL_REGISTRY: dict[str, ToolDefinition] = {}


def register_tool(definition: ToolDefinition) -> None:
    """Register one tool, rejecting duplicate public names."""
    if definition.name in TOOL_REGISTRY:
        raise ValueError(f"duplicate tool: {definition.name}")
    TOOL_REGISTRY[definition.name] = definition


def get_tool(name: str) -> ToolDefinition | None:
    """Return a registered tool by exact name."""
    return TOOL_REGISTRY.get(name)
