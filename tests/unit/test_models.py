from app.models import ProgressLog, Session, normalize_identifier


def test_identifiers_are_trimmed_and_uppercased() -> None:
    assert normalize_identifier(" st003 ") == "ST003"


def test_session_normalizes_student_id() -> None:
    session = Session.model_validate(
        {
            "session_id": " s001 ",
            "student_id": " st001 ",
            "mentor_id": "m01",
            "mentor_name": "Mentor",
            "type": "mentor_1on1",
            "start": "2026-12-22T18:00:00+05:30",
            "duration_min": 45,
            "status": "scheduled",
            "internal_note": "",
            "summary_for_family": "",
        }
    )

    assert session.session_id == "S001"
    assert session.student_id == "ST001"
    assert session.mentor_id == "M01"


def test_progress_log_keeps_non_iso_date_for_explicit_parsing() -> None:
    log = ProgressLog.model_validate(
        {
            "log_id": "L006",
            "student_id": "st002",
            "date": "17/12/2026",
            "text": "text",
            "logged_by": "c01",
        }
    )

    assert log.student_id == "ST002"
    assert log.logged_by == "C01"
    assert log.date == "17/12/2026"
