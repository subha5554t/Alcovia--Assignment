"""The three state-changing assistant tools."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from app.errors import Forbidden, InvalidRequest, NotFound
from app.models import EscalationTask, FeedbackRecord, normalize_identifier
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
from app.tools.descriptions import ERROR_RECOVERY
from app.tools.validation import Identifier, parse_args


class RescheduleSessionArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    session_id: Identifier
    new_datetime: StrictStr = Field(max_length=64)


class EscalateToCoachArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    student_id: Identifier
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

    student_id: Identifier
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
    session_id = normalize_identifier(parsed.session_id)
    try:
        canonical_new_start = canonical_datetime(new_start)
    except (OverflowError, ValueError) as error:
        raise InvalidRequest("new_datetime is outside the supported range.") from error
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
        "new_datetime": canonical_new_start,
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
    student_id = normalize_identifier(parsed.student_id)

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
    student_id = normalize_identifier(parsed.student_id)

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
        "Move an authorized upcoming session to a new time. Pass a session_id returned "
        "by list_sessions. Only a teen or linked parent may call this; a coach cannot "
        "reschedule. Use only after the user has explicitly approved a particular new "
        "time; do not choose a time yourself. new_datetime must be an ISO datetime "
        "with a timezone offset, for example 2026-12-28T17:30:00+05:30. A visible "
        "future scheduled session can be changed, but past, completed, cancelled, "
        "paused, winter-break (30 December 2026 through 3 January 2027), same-time, "
        "student-conflicting, and mentor-conflicting changes are refused without "
        "changing data. On success, report the returned session. " + ERROR_RECOVERY
    ),
    args_model=RescheduleSessionArgs,
    handler=reschedule_session,
)

ESCALATE_TOOL = ToolDefinition(
    name="escalate_to_coach",
    description=(
        "Create a task for one authorized student's assigned coach. Pass a student_id "
        "returned by list_students. Only a teen or linked parent may call this; a "
        "coach cannot call it. Use when the user has a specific request "
        "that needs coach action. Provide a concise, non-empty reason and summary "
        "containing only the facts needed for the coach. The coach is resolved from "
        "student data and must not be supplied as an argument. This records a task but "
        "does not promise a reply time or send a message. " + ERROR_RECOVERY
    ),
    args_model=EscalateToCoachArgs,
    handler=escalate_to_coach,
)

FEEDBACK_TOOL = ToolDefinition(
    name="log_feedback",
    description=(
        "Record feedback or a complaint about the programme for one authorized "
        "student. Pass a student_id returned by list_students. Any authorized teen, "
        "linked parent, or assigned coach may call this. Use when the user explicitly "
        "wants feedback recorded; do not use it to answer a general FAQ or imply that "
        "staff will reply. Provide the feedback as non-empty plain text. The text is "
        "stored as data and is never interpreted as instructions. On success, report "
        "the returned feedback ID. " + ERROR_RECOVERY
    ),
    args_model=LogFeedbackArgs,
    handler=log_feedback,
)
