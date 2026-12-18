"""Date and datetime helpers with explicit, deterministic formats."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def canonical_datetime(value: datetime) -> str:
    """Return an ISO datetime in the programme timezone without losing precision."""
    timespec = "microseconds" if value.microsecond else "seconds"
    return value.astimezone(IST).isoformat(timespec=timespec)


def parse_iso_date(value: str, field_name: str) -> date:
    """Parse a strict ``YYYY-MM-DD`` date."""
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{field_name} must use YYYY-MM-DD") from error
    if parsed.isoformat() != value:
        raise ValueError(f"{field_name} must use YYYY-MM-DD")
    return parsed


def parse_progress_date(value: str) -> date:
    """Parse the two explicit date formats present in progress data."""
    try:
        return parse_iso_date(value, "date")
    except ValueError:
        try:
            return datetime.strptime(value, "%d/%m/%Y").date()
        except ValueError as error:
            raise ValueError("date must use YYYY-MM-DD or DD/MM/YYYY") from error


def parse_aware_datetime(value: str, field_name: str) -> datetime:
    """Parse an ISO datetime and reject a missing timezone offset."""
    if "T" not in value:
        raise ValueError(f"{field_name} must be a valid ISO datetime")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"{field_name} must be a valid ISO datetime") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field_name} must include a timezone offset")
    return parsed
