"""Business rules for safely rescheduling mentor sessions."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.errors import Forbidden
from app.models import Session
from app.services.dates import IST
from app.store import StoreState


def _overlaps(
    first_start: datetime,
    first_duration: int,
    second_start: datetime,
    second_duration: int,
) -> bool:
    first_end = first_start + timedelta(minutes=first_duration)
    second_end = second_start + timedelta(minutes=second_duration)
    return first_start < second_end and second_start < first_end


def validate_reschedule(
    state: StoreState,
    session: Session,
    new_start: datetime,
    now: datetime,
) -> None:
    """Refuse unsafe session changes before any state is published."""
    student = state.students.get(session.student_id)
    if student is None:
        raise Forbidden("You do not have access to the requested student or record.")
    if student.status != "active":
        raise Forbidden("A paused student's sessions cannot be rescheduled.")
    if session.status != "scheduled" or session.start <= now:
        raise Forbidden("This session cannot be rescheduled.")
    if new_start <= now:
        raise Forbidden("The new session time must be in the future.")
    if new_start == session.start:
        raise Forbidden("The new session time must differ from the current time.")

    for existing in state.sessions.values():
        if existing.session_id == session.session_id:
            continue
        if existing.status != "scheduled":
            continue
        same_student = existing.student_id == session.student_id
        same_mentor = existing.mentor_id == session.mentor_id
        if not (same_student or same_mentor):
            continue
        if _overlaps(
            new_start,
            session.duration_min,
            existing.start,
            existing.duration_min,
        ):
            raise Forbidden("The new session time conflicts with another session.")


def apply_reschedule(session: Session, new_start: datetime) -> None:
    """Publish a validated new start time on a session."""
    session.start = new_start.astimezone(IST)
