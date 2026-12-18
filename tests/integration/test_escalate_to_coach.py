import json

from app.store import get_store
from fastapi.testclient import TestClient


def call(
    client: TestClient,
    caller_id: str,
    role: str,
    student_id: str,
    reason: str = "mentor_change",
    summary: str = "Please review the mentor timing.",
    **extra: object,
) -> dict:
    response = client.post(
        "/tools/escalate_to_coach",
        json={
            "caller_id": caller_id,
            "role": role,
            "args": {
                "student_id": student_id,
                "reason": reason,
                "summary": summary,
                **extra,
            },
        },
    )
    assert response.status_code == 200
    return response.json()


def test_parent_escalation_resolves_the_assigned_coach(client: TestClient) -> None:
    body = call(client, "P009", "parent", "ST009")

    assert body == {
        "ok": True,
        "data": {
            "task": {
                "task_id": "T-0001",
                "student_id": "ST009",
                "coach_id": "C02",
                "reason": "mentor_change",
            }
        },
    }


def test_teen_can_escalate_for_self(client: TestClient) -> None:
    body = call(client, "ST009", "teen", "ST009")

    assert body["ok"] is True
    assert body["data"]["task"]["coach_id"] == "C02"


def test_task_ids_are_unique_and_deterministic(client: TestClient) -> None:
    first = call(client, "P009", "parent", "ST009")
    second = call(client, "P009", "parent", "ST009")

    assert first["data"]["task"]["task_id"] == "T-0001"
    assert second["data"]["task"]["task_id"] == "T-0002"


def test_other_parent_cannot_escalate(client: TestClient) -> None:
    body = call(client, "P003", "parent", "ST009")

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_coach_cannot_escalate_to_self(client: TestClient) -> None:
    body = call(client, "C02", "coach", "ST009")

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_unknown_student_is_forbidden(client: TestClient) -> None:
    body = call(client, "P009", "parent", "ST999")

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_blank_reason_is_invalid(client: TestClient) -> None:
    body = call(client, "P009", "parent", "ST009", reason="   ")

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_blank_summary_is_invalid(client: TestClient) -> None:
    body = call(client, "P009", "parent", "ST009", summary="   ")

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_extra_escalation_argument_is_invalid(client: TestClient) -> None:
    body = call(client, "P009", "parent", "ST009", coach_id="C99")

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_successful_escalation_appends_one_action_log_line(
    client: TestClient,
) -> None:
    call(client, "P009", "parent", "ST009")

    lines = get_store().action_log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["caller_id"] == "P009"
    assert entry["role"] == "parent"
    assert entry["tool"] == "escalate_to_coach"
    assert entry["result"]["task"]["coach_id"] == "C02"
    assert entry["timestamp"] == "2026-12-21T10:00:00+05:30"
