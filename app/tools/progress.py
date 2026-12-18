"""The get_progress tool."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr

from app.errors import InvalidRequest
from app.policy import Caller, require_access
from app.registry import ToolDefinition
from app.services.dates import parse_iso_date, parse_progress_date
from app.services.progress import progress_entries
from app.store import Store
from app.tools.validation import parse_args


class GetProgressArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    student_id: StrictStr = Field(max_length=64)
    from_date: StrictStr | None = Field(default=None, alias="from", max_length=10)
    to_date: StrictStr | None = Field(default=None, alias="to", max_length=10)


def get_progress(store: Store, caller: Caller, args: dict[str, Any]) -> dict[str, Any]:
    """Return an authorized student's progress entries in an inclusive range."""
    parsed = parse_args(GetProgressArgs, args)
    try:
        from_date = (
            parse_iso_date(parsed.from_date, "from") if parsed.from_date else None
        )
        to_date = parse_iso_date(parsed.to_date, "to") if parsed.to_date else None
    except ValueError as error:
        raise InvalidRequest(str(error)) from error
    if from_date is not None and to_date is not None and from_date > to_date:
        raise InvalidRequest("from must be on or before to.")

    state = store.read_state()
    require_access(state, caller, parsed.student_id)
    student_id = parsed.student_id.strip().upper()
    logs = progress_entries(state.progress_logs, student_id, from_date, to_date)
    return {
        "entries": [
            {
                "log_id": log.log_id,
                "student_id": log.student_id,
                "date": parse_progress_date(log.date).isoformat(),
                "text": log.text,
            }
            for log in logs
        ]
    }


TOOL = ToolDefinition(
    name="get_progress",
    description=(
        "Get a student's dated progress entries. Both from and to are optional, "
        "inclusive YYYY-MM-DD dates; omit both for all entries. Use for progress-log "
        "questions, not roadmap milestones."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "student_id": {"type": "string"},
            "from": {"type": "string", "format": "date"},
            "to": {"type": "string", "format": "date"},
        },
        "required": ["student_id"],
        "additionalProperties": False,
    },
    handler=get_progress,
)
