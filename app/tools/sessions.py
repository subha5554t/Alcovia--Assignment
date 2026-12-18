"""The list_sessions tool."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr

from app.policy import Caller, can_view_internal, require_access
from app.registry import ToolDefinition
from app.services.sessions import session_response, sessions_for_student
from app.store import Store
from app.tools.validation import parse_args


class ListSessionsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    student_id: StrictStr = Field(max_length=64)
    status: Literal["upcoming", "past"] | None = None


def list_sessions(store: Store, caller: Caller, args: dict[str, Any]) -> dict[str, Any]:
    """List an authorized student's sessions in chronological order."""
    parsed = parse_args(ListSessionsArgs, args)
    state = store.read_state()
    require_access(state, caller, parsed.student_id)
    student_id = parsed.student_id.strip().upper()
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
        "List a student's sessions. Omit status for all sessions, use upcoming for "
        "future scheduled sessions, or use past for sessions that have started. "
        "Family and teen callers receive family summaries; assigned coaches may also "
        "receive internal notes."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "student_id": {"type": "string"},
            "status": {"type": "string", "enum": ["upcoming", "past"]},
        },
        "required": ["student_id"],
        "additionalProperties": False,
    },
    handler=list_sessions,
)
