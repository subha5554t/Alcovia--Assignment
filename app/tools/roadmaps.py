"""The get_roadmap tool."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr

from app.errors import NotFound
from app.policy import Caller, require_access
from app.registry import ToolDefinition
from app.store import Store
from app.tools.descriptions import ERROR_RECOVERY
from app.tools.validation import parse_args


class GetRoadmapArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    student_id: StrictStr = Field(max_length=64)


def get_roadmap(store: Store, caller: Caller, args: dict[str, Any]) -> dict[str, Any]:
    """Return one authorized student's roadmap."""
    parsed = parse_args(GetRoadmapArgs, args)
    state = store.read_state()
    require_access(state, caller, parsed.student_id)
    roadmap = state.roadmaps.get(parsed.student_id.strip().upper())
    if roadmap is None:
        raise NotFound("No roadmap is available for this student.")
    return roadmap.model_dump(mode="json")


TOOL = ToolDefinition(
    name="get_roadmap",
    description=(
        "Get one authorized student's roadmap goals and milestones, including status "
        "and due date. Pass a student_id returned by list_students. Use for questions "
        "about roadmap goals or milestone completion. Do not use it for mentor "
        "sessions or dated progress-log entries. " + ERROR_RECOVERY
    ),
    args_model=GetRoadmapArgs,
    handler=get_roadmap,
)
