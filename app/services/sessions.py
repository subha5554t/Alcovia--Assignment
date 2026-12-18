"""Session filtering and response shaping."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from app.models import Session
from app.services.dates import canonical_datetime

SessionFilter = Literal["upcoming", "past"]


def sessions_for_student(
    sessions: list[Session],
    student_id: str,
    status: SessionFilter | None,
    now: datetime,
) -> list[Session]:
    """Filter one student's sessions by reference time."""
    matching = [session for session in sessions if session.student_id == student_id]
    if status == "upcoming":
        matching = [
            session
            for session in matching
            if session.start > now and session.status == "scheduled"
        ]
    elif status == "past":
        matching = [session for session in matching if session.start <= now]
    return sorted(matching, key=lambda session: session.start)


def session_response(session: Session, include_internal: bool) -> dict[str, object]:
    """Shape a session according to the caller's visibility."""
    response: dict[str, object] = {
        "session_id": session.session_id,
        "student_id": session.student_id,
        "type": session.type,
        "mentor_name": session.mentor_name,
        "start": canonical_datetime(session.start),
        "duration_min": session.duration_min,
        "status": session.status,
        "summary": session.summary_for_family or None,
    }
    if include_internal:
        response["internal_note"] = session.internal_note or None
    return response
