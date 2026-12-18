"""Registration of the public tool implementations."""

from __future__ import annotations

from app.registry import TOOL_REGISTRY, register_tool


def register_all_tools() -> None:
    """Register every tool exactly once."""
    from app.tools.actions import (
        ESCALATE_TOOL,
        FEEDBACK_TOOL,
        RESCHEDULE_TOOL,
    )
    from app.tools.faqs import TOOL as FAQ_TOOL
    from app.tools.progress import TOOL as PROGRESS_TOOL
    from app.tools.roadmaps import TOOL as ROADMAP_TOOL
    from app.tools.sessions import TOOL as SESSIONS_TOOL
    from app.tools.students import TOOL as STUDENTS_TOOL

    for definition in (
        STUDENTS_TOOL,
        ROADMAP_TOOL,
        SESSIONS_TOOL,
        PROGRESS_TOOL,
        FAQ_TOOL,
        RESCHEDULE_TOOL,
        ESCALATE_TOOL,
        FEEDBACK_TOOL,
    ):
        if definition.name not in TOOL_REGISTRY:
            register_tool(definition)
