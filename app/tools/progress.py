"""The get_progress tool."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr

from app.errors import InvalidRequest
from app.models import normalize_identifier
from app.policy import Caller, require_access
from app.registry import ToolDefinition
from app.services.dates import parse_iso_date, parse_progress_date
from app.services.progress import progress_entries
from app.store import Store
from app.tools.descriptions import ERROR_RECOVERY
from app.tools.validation import Identifier, parse_args


class GetProgressArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    student_id: Identifier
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
    student_id = normalize_identifier(parsed.student_id)
    require_access(state, caller, student_id)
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
        "Get one authorized student's dated progress entries. Pass a student_id "
        "returned by list_students. Use for progress-log questions, not roadmap "
        "milestones or session summaries. The optional from and to arguments are "
        "inclusive YYYY-MM-DD dates; omit both for all entries. Entries are returned "
        "oldest first. " + ERROR_RECOVERY
    ),
    args_model=GetProgressArgs,
    handler=get_progress,
)
