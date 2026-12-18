"""The three state-changing assistant tools."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from app.errors import Forbidden, InvalidRequest, NotFound
from app.models import EscalationTask, FeedbackRecord
from app.policy import (
    Caller,
    can_view_internal,
    require_escalate_access,
    require_feedback_access,
    require_reschedule_access,
)
from app.registry import ToolDefinition
from app.services.dates import canonical_datetime, parse_aware_datetime
from app.services.rescheduling import apply_reschedule, validate_reschedule
from app.services.sessions import session_response
from app.store import Store, StoreState
from app.tools.action_execution import execute_action
from app.tools.validation import parse_args


class RescheduleSessionArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    session_id: StrictStr = Field(max_length=64)
    new_datetime: StrictStr = Field(max_length=64)


class EscalateToCoachArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    student_id: StrictStr = Field(max_length=64)
    reason: StrictStr = Field(min_length=1, max_length=64)
    summary: StrictStr = Field(min_length=1, max_length=2000)

    @field_validator("reason", "summary")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("text cannot be blank")
        return stripped


class LogFeedbackArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    student_id: StrictStr = Field(max_length=64)
    text: StrictStr = Field(min_length=1, max_length=2000)

    @field_validator("text")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("text cannot be blank")
        return stripped


def reschedule_session(
    store: Store, caller: Caller, args: dict[str, Any]
) -> dict[str, Any]:
    """Move a visible upcoming session to a safe new time."""
    parsed = parse_args(RescheduleSessionArgs, args)
    try:
        new_start = parse_aware_datetime(parsed.new_datetime, "new_datetime")
    except ValueError as error:
        raise InvalidRequest(str(error)) from error
    session_id = parsed.session_id.strip().upper()
    now = store.now()

    def mutation(state: StoreState) -> dict[str, Any]:
        session = state.sessions.get(session_id)
        if session is None:
            raise Forbidden(
                "You do not have access to the requested student or record."
            )
        require_reschedule_access(state, caller, session.student_id)
        validate_reschedule(state, session, new_start, now)
        apply_reschedule(session, new_start)
        return {"session": session_response(session, can_view_internal(caller))}

    action_args = {
        "session_id": session_id,
        "new_datetime": canonical_datetime(new_start),
    }
    return execute_action(
        store,
        caller_id=caller.caller_id,
        role=caller.role,
        tool="reschedule_session",
        args=action_args,
        mutation=mutation,
    )


def escalate_to_coach(
    store: Store, caller: Caller, args: dict[str, Any]
) -> dict[str, Any]:
    """Create a coach task from an authorized escalation."""
    parsed = parse_args(EscalateToCoachArgs, args)
    student_id = parsed.student_id.strip().upper()

    def mutation(state: StoreState) -> dict[str, Any]:
        require_escalate_access(state, caller, student_id)
        student = state.students[student_id]
        coach = state.coaches.get(student.coach_id)
        if coach is None or student_id not in coach.student_ids:
            raise NotFound("No coach is assigned to this student.")
        task_id = f"T-{state.next_task_number:04d}"
        state.tasks.append(
            EscalationTask(
                task_id=task_id,
                student_id=student_id,
                coach_id=coach.coach_id,
                reason=parsed.reason,
                summary=parsed.summary,
            )
        )
        state.next_task_number += 1
        return {
            "task": {
                "task_id": task_id,
                "student_id": student_id,
                "coach_id": coach.coach_id,
                "reason": parsed.reason,
            }
        }

    action_args = {
        "student_id": student_id,
        "reason": parsed.reason,
        "summary": parsed.summary,
    }
    return execute_action(
        store,
        caller_id=caller.caller_id,
        role=caller.role,
        tool="escalate_to_coach",
        args=action_args,
        mutation=mutation,
    )


def log_feedback(store: Store, caller: Caller, args: dict[str, Any]) -> dict[str, Any]:
    """Record feedback for an authorized student."""
    parsed = parse_args(LogFeedbackArgs, args)
    student_id = parsed.student_id.strip().upper()

    def mutation(state: StoreState) -> dict[str, Any]:
        require_feedback_access(state, caller, student_id)
        feedback_id = f"FB-{state.next_feedback_number:04d}"
        state.feedback.append(
            FeedbackRecord(
                feedback_id=feedback_id,
                student_id=student_id,
                text=parsed.text,
            )
        )
        state.next_feedback_number += 1
        return {
            "feedback": {
                "feedback_id": feedback_id,
                "student_id": student_id,
            }
        }

    action_args = {"student_id": student_id, "text": parsed.text}
    return execute_action(
        store,
        caller_id=caller.caller_id,
        role=caller.role,
        tool="log_feedback",
        args=action_args,
        mutation=mutation,
    )


RESCHEDULE_TOOL = ToolDefinition(
    name="reschedule_session",
    description=(
        "Move an authorized upcoming session to a new ISO datetime. Use only when "
        "the user explicitly wants to change a session. new_datetime must include a "
        "timezone offset. Past, completed, cancelled, paused, conflicting, and "
        "same-time changes are refused without changing data."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "session_id": {"type": "string"},
            "new_datetime": {"type": "string", "format": "date-time"},
        },
        "required": ["session_id", "new_datetime"],
        "additionalProperties": False,
    },
    handler=reschedule_session,
)

ESCALATE_TOOL = ToolDefinition(
    name="escalate_to_coach",
    description=(
        "Create a task for the student's assigned coach. Use for a specific support "
        "request that needs coach action; include a non-empty reason and a concise "
        "summary. The coach is resolved from student data, never from arguments."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "student_id": {"type": "string"},
            "reason": {"type": "string", "minLength": 1, "maxLength": 64},
            "summary": {"type": "string", "minLength": 1, "maxLength": 2000},
        },
        "required": ["student_id", "reason", "summary"],
        "additionalProperties": False,
    },
    handler=escalate_to_coach,
)

FEEDBACK_TOOL = ToolDefinition(
    name="log_feedback",
    description=(
        "Record feedback or a complaint about the programme for an authorized "
        "student. Use when the user wants feedback recorded, not to answer a general "
        "FAQ. The text must be non-empty and is stored as plain data."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "student_id": {"type": "string"},
            "text": {"type": "string", "minLength": 1, "maxLength": 2000},
        },
        "required": ["student_id", "text"],
        "additionalProperties": False,
    },
    handler=log_feedback,
)
