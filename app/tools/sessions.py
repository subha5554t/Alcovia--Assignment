"""The list_sessions tool."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.models import normalize_identifier
from app.policy import Caller, can_view_internal, require_access
from app.registry import ToolDefinition
from app.services.sessions import session_response, sessions_for_student
from app.store import Store
from app.tools.descriptions import ERROR_RECOVERY
from app.tools.validation import Identifier, parse_args


class ListSessionsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    student_id: Identifier
    status: Literal["upcoming", "past"] | None = None


def list_sessions(store: Store, caller: Caller, args: dict[str, Any]) -> dict[str, Any]:
    """List an authorized student's sessions in chronological order."""
    parsed = parse_args(ListSessionsArgs, args)
    state = store.read_state()
    student_id = normalize_identifier(parsed.student_id)
    require_access(state, caller, student_id)
    sessions = sessions_for_student(
        list(state.sessions.values()),
        student_id,
        parsed.status,
        store.now(),
    )
    include_internal = can_view_internal(caller)
    return {
        "sessions": [
            session_response(session, include_internal) for session in sessions
        ]
    }


TOOL = ToolDefinition(
    name="list_sessions",
    description=(
        "List one authorized student's mentor sessions in chronological order. Pass a "
        "student_id returned by list_students. Use for 'when is my next session' or "
        "session-history questions. Omit status for all sessions, use upcoming for "
        "future scheduled sessions, and use past for sessions that have started; both "
        "filters use the service reference time. Do not use it for roadmap milestones "
        "or progress logs. Teen and parent callers receive family summaries only; an "
        "assigned coach may also receive an internal note. " + ERROR_RECOVERY
    ),
    args_model=ListSessionsArgs,
    handler=list_sessions,
)
