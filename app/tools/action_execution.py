"""Shared execution boundary for state-changing tools."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.errors import InvalidRequest
from app.store import Store, StoreState


def execute_action(
    store: Store,
    *,
    caller_id: str,
    role: str,
    tool: str,
    args: dict[str, Any],
    mutation: Callable[[StoreState], dict[str, Any]],
) -> dict[str, Any]:
    """Execute an action and map a log-write failure to a safe refusal."""
    try:
        return store.apply_action(
            caller_id=caller_id,
            role=role,
            tool=tool,
            args=args,
            mutation=mutation,
        )
    except OSError as error:
        raise InvalidRequest("The action could not be recorded.") from error
