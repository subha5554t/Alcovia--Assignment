from datetime import date, datetime

import pytest
from app.models import Faq, ProgressLog, Session
from app.services.dates import (
    canonical_datetime,
    parse_aware_datetime,
    parse_iso_date,
    parse_progress_date,
)
from app.services.faq_search import relevance_score, search_faqs
from app.services.progress import progress_entries
from app.services.sessions import session_response, sessions_for_student
from app.store import get_store


def test_canonical_datetime_uses_ist() -> None:
    value = datetime.fromisoformat("2026-12-21T06:00:00+00:00")

    assert canonical_datetime(value) == "2026-12-21T11:30:00+05:30"


def test_canonical_datetime_preserves_fractional_seconds() -> None:
    value = datetime.fromisoformat("2026-12-28T17:30:00.500000+05:30")

    assert canonical_datetime(value) == "2026-12-28T17:30:00.500000+05:30"


def test_parse_iso_date_rejects_a_noncanonical_format() -> None:
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        parse_iso_date("20261201", "from")


def test_parse_progress_date_accepts_only_the_documented_formats() -> None:
    assert parse_progress_date("2026-12-17") == date(2026, 12, 17)
    assert parse_progress_date("17/12/2026") == date(2026, 12, 17)
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        parse_progress_date("12/31/2026")


def test_parse_aware_datetime_requires_an_offset() -> None:
    with pytest.raises(ValueError, match="timezone offset"):
        parse_aware_datetime("2026-12-28T17:30:00", "new_datetime")


def test_faq_relevance_uses_meaningful_query_terms() -> None:
    faq = Faq.model_validate(
        {
            "faq_id": "F004",
            "question": "How long is a mentor session?",
            "answer": "A session is 45 minutes.",
            "category": "sessions",
            "updated_at": "2026-02-11",
            "audience": "all",
        }
    )

    assert relevance_score("how long is a mentor session", faq) == 1.0
    assert relevance_score("quantum telescope", faq) == 0.0


def test_every_faq_question_retrieves_its_source_entry() -> None:
    faqs = get_store().read_state().faqs

    for faq in faqs:
        result_ids = [result.faq_id for result in search_faqs(faqs, faq.question)]
        assert faq.faq_id in result_ids


def test_faq_search_ranks_score_then_recency() -> None:
    older = Faq.model_validate(
        {
            "faq_id": "F003",
            "question": "What is the refund policy?",
            "answer": "Old policy",
            "category": "payments",
            "updated_at": "2025-06-01",
            "audience": "all",
        }
    )
    newer = Faq.model_validate(
        {
            "faq_id": "F018",
            "question": "What is the refund policy?",
            "answer": "New policy",
            "category": "payments",
            "updated_at": "2026-07-15",
            "audience": "all",
        }
    )

    assert [faq.faq_id for faq in search_faqs([older, newer], "refund policy")] == [
        "F018",
        "F003",
    ]


def test_progress_entries_are_sorted_and_inclusive() -> None:
    logs = [
        ProgressLog.model_validate(
            {
                "log_id": "L2",
                "student_id": "ST001",
                "date": "2026-12-10",
                "text": "two",
                "logged_by": "C01",
            }
        ),
        ProgressLog.model_validate(
            {
                "log_id": "L1",
                "student_id": "ST001",
                "date": "2026-12-01",
                "text": "one",
                "logged_by": "C01",
            }
        ),
    ]

    result = progress_entries(logs, "ST001", date(2026, 12, 1), date(2026, 12, 10))

    assert [log.log_id for log in result] == ["L1", "L2"]


def test_session_filter_and_response_shape() -> None:
    session = Session.model_validate(
        {
            "session_id": "S001",
            "student_id": "ST001",
            "mentor_id": "M01",
            "mentor_name": "Mentor",
            "type": "mentor_1on1",
            "start": "2026-12-22T18:00:00+05:30",
            "duration_min": 45,
            "status": "scheduled",
            "internal_note": "private",
            "summary_for_family": "",
        }
    )
    now = datetime.fromisoformat("2026-12-21T10:00:00+05:30")

    assert sessions_for_student([session], "ST001", "upcoming", now) == [session]
    assert sessions_for_student([session], "ST001", "past", now) == []
    response = session_response(session, include_internal=False)
    assert "internal_note" not in response
    assert response["summary"] is None
