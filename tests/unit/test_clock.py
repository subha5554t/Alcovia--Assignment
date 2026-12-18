from datetime import timedelta
from pathlib import Path

import pytest
from app.clock import ReferenceClock
from app.models import MetaData

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def test_clock_uses_the_reference_time_from_meta_json() -> None:
    clock = ReferenceClock(DATA_DIR / "meta.json")

    assert clock.now().isoformat() == "2026-12-21T10:00:00+05:30"
    assert clock.now().utcoffset() == timedelta(hours=5, minutes=30)


def test_clock_rejects_reference_time_without_a_timezone(tmp_path: Path) -> None:
    meta_path = tmp_path / "meta.json"
    meta_path.write_text(
        '{"now":"2026-12-21T10:00:00","timezone":"Asia/Kolkata","note":"x"}',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="timezone"):
        ReferenceClock(meta_path)


def test_meta_model_rejects_naive_time() -> None:
    with pytest.raises(ValueError, match="timezone"):
        MetaData.model_validate(
            {"now": "2026-12-21T10:00:00", "timezone": "Asia/Kolkata", "note": "x"}
        )
