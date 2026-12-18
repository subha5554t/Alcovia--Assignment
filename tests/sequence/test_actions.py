import json
from typing import Any

import pytest
from app.store import get_store
from fastapi.testclient import TestClient


def post_tool(
    client: TestClient, tool: str, caller_id: str, role: str, **args: Any
) -> dict:
    response = client.post(
        f"/tools/{tool}",
        json={"caller_id": caller_id, "role": role, "args": args},
    )
    assert response.status_code == 200
    return response.json()


def test_reschedule_is_visible_to_a_later_list_call(client: TestClient) -> None:
    response = post_tool(
        client,
        "reschedule_session",
        "P014",
        "parent",
        session_id="S005",
        new_datetime="2026-12-28T17:30:00+05:30",
    )
    assert response["ok"] is True

    listed = post_tool(client, "list_sessions", "P014", "parent", student_id="ST014")

    session = next(
        item for item in listed["data"]["sessions"] if item["session_id"] == "S005"
    )
    assert session["start"] == "2026-12-28T17:30:00+05:30"


def test_refused_action_changes_no_state_and_writes_no_log(
    client: TestClient,
) -> None:
    original = get_store().read_state().sessions["S005"].start.isoformat()

    response = post_tool(
        client,
        "reschedule_session",
        "P014",
        "parent",
        session_id="S005",
        new_datetime="2026-12-20T17:30:00+05:30",
    )

    assert response["ok"] is False
    assert get_store().read_state().sessions["S005"].start.isoformat() == original
    assert get_store().action_log_path.read_text(encoding="utf-8") == ""


def test_retrying_the_same_reschedule_is_refused_without_a_second_log(
    client: TestClient,
) -> None:
    arguments = {
        "session_id": "S005",
        "new_datetime": "2026-12-28T17:30:00+05:30",
    }

    first = post_tool(client, "reschedule_session", "P014", "parent", **arguments)
    second = post_tool(client, "reschedule_session", "P014", "parent", **arguments)

    assert first["ok"] is True
    assert second["ok"] is False
    assert second["error"]["code"] == "forbidden"
    assert (
        len(get_store().action_log_path.read_text(encoding="utf-8").splitlines()) == 1
    )


def test_successful_action_count_matches_log_line_count(client: TestClient) -> None:
    post_tool(
        client,
        "reschedule_session",
        "P014",
        "parent",
        session_id="S005",
        new_datetime="2026-12-28T17:30:00+05:30",
    )
    post_tool(
        client,
        "escalate_to_coach",
        "P009",
        "parent",
        student_id="ST009",
        reason="mentor_change",
        summary="Review mentor timing",
    )
    post_tool(
        client,
        "log_feedback",
        "ST010",
        "teen",
        student_id="ST010",
        text="The workshop was too fast.",
    )

    lines = get_store().action_log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    assert [json.loads(line)["tool"] for line in lines] == [
        "reschedule_session",
        "escalate_to_coach",
        "log_feedback",
    ]


def test_reset_restores_mutated_state_and_clears_the_log(
    client: TestClient,
) -> None:
    post_tool(
        client,
        "reschedule_session",
        "P014",
        "parent",
        session_id="S005",
        new_datetime="2026-12-28T17:30:00+05:30",
    )

    response = client.post("/reset")

    assert response.json() == {"ok": True}
    assert get_store().read_state().sessions["S005"].start.isoformat() == (
        "2026-12-29T16:30:00+05:30"
    )
    assert get_store().action_log_path.read_text(encoding="utf-8") == ""


def test_failed_action_log_write_changes_no_state(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = get_store()
    original = store.read_state().sessions["S005"].start.isoformat()

    def fail_log(_entry: dict[str, Any]) -> None:
        raise OSError("disk unavailable")

    monkeypatch.setattr(store, "_append_log", fail_log)
    response = post_tool(
        client,
        "reschedule_session",
        "P014",
        "parent",
        session_id="S005",
        new_datetime="2026-12-28T17:30:00+05:30",
    )

    assert response["ok"] is False
    assert response["error"]["code"] == "invalid_request"
    assert store.read_state().sessions["S005"].start.isoformat() == original
    assert store.action_log_path.read_text(encoding="utf-8") == ""
