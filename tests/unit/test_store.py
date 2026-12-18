import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from app.models import EscalationTask
from app.store import DataIntegrityError, Store

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def make_store(tmp_path: Path) -> Store:
    return Store(data_dir=DATA_DIR, action_log_path=tmp_path / "actions_log.jsonl")


def test_store_loads_and_indexes_all_source_records(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    state = store.read_state()

    assert len(state.students) == 15
    assert len(state.parents) == 15
    assert len(state.coaches) == 3
    assert len(state.roadmaps) == 14
    assert len(state.sessions) == 68
    assert len(state.progress_logs) == 57
    assert len(state.faqs) == 24
    assert "ST015" not in state.roadmaps
    assert next(
        log for log in state.progress_logs if log.log_id == "L010"
    ).student_id == ("ST003")


def test_store_collapses_only_the_exact_duplicate_session(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    state = store.read_state()

    assert state.sessions["S057"].mentor_name == "Farah Siddiqui"
    assert len(state.sessions) == 68


def test_store_rejects_a_conflicting_duplicate_session(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    shutil.copytree(DATA_DIR, data_dir)
    sessions_path = data_dir / "sessions.json"
    sessions = json.loads(sessions_path.read_text(encoding="utf-8"))
    conflicting = dict(sessions[-1])
    conflicting["mentor_name"] = "Different Mentor"
    sessions.append(conflicting)
    sessions_path.write_text(json.dumps(sessions), encoding="utf-8")

    with pytest.raises(DataIntegrityError, match="conflicting duplicate session_id"):
        Store(data_dir=data_dir, action_log_path=tmp_path / "actions_log.jsonl")


def test_apply_action_changes_state_and_appends_one_log_line(tmp_path: Path) -> None:
    store = make_store(tmp_path)

    result = store.apply_action(
        caller_id="P009",
        role="parent",
        tool="escalate_to_coach",
        args={"student_id": "ST009"},
        mutation=lambda draft: _append_task(draft),
    )

    assert result == {"task_id": "T-0001"}
    assert len(store.read_state().tasks) == 1
    lines = store.action_log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry == {
        "caller_id": "P009",
        "role": "parent",
        "tool": "escalate_to_coach",
        "args": {"student_id": "ST009"},
        "result": {"task_id": "T-0001"},
        "timestamp": "2026-12-21T10:00:00+05:30",
    }


def test_failed_log_append_leaves_state_and_log_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = make_store(tmp_path)

    def fail_log(_entry: dict[str, Any]) -> None:
        raise OSError("disk unavailable")

    monkeypatch.setattr(store, "_append_log", fail_log)
    with pytest.raises(OSError, match="disk unavailable"):
        store.apply_action(
            caller_id="P009",
            role="parent",
            tool="escalate_to_coach",
            args={"student_id": "ST009"},
            mutation=lambda draft: _append_task(draft),
        )

    assert store.read_state().tasks == []
    assert not store.action_log_path.exists()


def test_reset_restores_pristine_state_and_clears_the_log(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    store.apply_action(
        caller_id="P009",
        role="parent",
        tool="escalate_to_coach",
        args={"student_id": "ST009"},
        mutation=lambda draft: _append_task(draft),
    )

    store.reset()

    assert store.read_state().tasks == []
    assert store.action_log_path.read_text(encoding="utf-8") == ""


def _append_task(draft: Any) -> dict[str, str]:
    draft.tasks.append(
        EscalationTask(
            task_id="T-0001",
            student_id="ST009",
            coach_id="C02",
            reason="mentor_change",
            summary="summary",
        )
    )
    return {"task_id": "T-0001"}
