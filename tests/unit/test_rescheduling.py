from datetime import datetime

import pytest
from app.errors import Forbidden
from app.models import Session
from app.services.rescheduling import apply_reschedule, validate_reschedule
from app.store import StoreState


def session(
    session_id: str = "S001",
    student_id: str = "ST001",
    mentor_id: str = "M01",
    start: str = "2026-12-22T18:00:00+05:30",
    status: str = "scheduled",
) -> Session:
    return Session.model_validate(
        {
            "session_id": session_id,
            "student_id": student_id,
            "mentor_id": mentor_id,
            "mentor_name": "Mentor",
            "type": "mentor_1on1",
            "start": start,
            "duration_min": 45,
            "status": status,
            "internal_note": None,
            "summary_for_family": None,
        }
    )


def empty_state() -> StoreState:
    return StoreState(
        students={},
        parents={},
        coaches={},
        roadmaps={},
        sessions={},
        progress_logs=[],
        faqs=[],
    )


def test_apply_reschedule_canonicalizes_to_ist() -> None:
    item = session()

    apply_reschedule(item, datetime.fromisoformat("2026-12-23T13:00:00Z"))

    assert item.start.isoformat() == "2026-12-23T18:30:00+05:30"


def test_validate_reschedule_rejects_an_unknown_student() -> None:
    state = empty_state()
    state.sessions["S001"] = session()

    with pytest.raises(Forbidden, match="access"):
        validate_reschedule(
            state,
            state.sessions["S001"],
            datetime.fromisoformat("2026-12-23T18:00:00+05:30"),
            datetime.fromisoformat("2026-12-21T10:00:00+05:30"),
        )
