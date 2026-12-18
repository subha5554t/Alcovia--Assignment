"""Progress-log date parsing and filtering."""

from __future__ import annotations

from datetime import date

from app.models import ProgressLog
from app.services.dates import parse_progress_date


def progress_entries(
    logs: list[ProgressLog],
    student_id: str,
    from_date: date | None,
    to_date: date | None,
) -> list[ProgressLog]:
    """Return a student's progress entries in an inclusive date range."""
    matching = [log for log in logs if log.student_id == student_id]
    dated = [(parse_progress_date(log.date), log) for log in matching]
    filtered = [
        (entry_date, log)
        for entry_date, log in dated
        if (from_date is None or entry_date >= from_date)
        and (to_date is None or entry_date <= to_date)
    ]
    filtered.sort(key=lambda item: (item[0], item[1].log_id))
    return [log for _entry_date, log in filtered]
