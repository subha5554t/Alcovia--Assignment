"""Reference clock backed only by the assignment metadata file."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.models import MetaData


class ReferenceClock:
    """Expose the fixed current instant from ``data/meta.json``."""

    def __init__(self, meta_path: Path) -> None:
        metadata = MetaData.model_validate_json(meta_path.read_text(encoding="utf-8"))
        if metadata.now.tzinfo is None or metadata.now.utcoffset() is None:
            raise ValueError("meta.json now must include a timezone offset")
        zone: tzinfo
        try:
            zone = ZoneInfo(metadata.timezone)
        except ZoneInfoNotFoundError:
            if metadata.timezone != "Asia/Kolkata":
                raise
            zone = timezone(timedelta(hours=5, minutes=30))
        self._now = metadata.now.astimezone(zone)

    def now(self) -> datetime:
        """Return the reference instant in the configured timezone."""
        return self._now
