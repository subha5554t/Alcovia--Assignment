import pytest
from app.store import get_store
from fastapi.testclient import TestClient


def test_malformed_json_stays_inside_the_error_envelope(client: TestClient) -> None:
    response = client.post(
        "/tools/list_students",
        content="{not valid json",
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 200
    assert response.json()["error"]["code"] == "invalid_request"


def test_json_array_body_is_rejected(client: TestClient) -> None:
    response = client.post("/tools/list_students", json=[])

    assert response.status_code == 200
    assert response.json()["error"]["code"] == "invalid_request"


def test_missing_args_object_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/tools/list_students",
        json={"caller_id": "P001", "role": "parent"},
    )

    assert response.json()["error"]["code"] == "invalid_request"


def test_oversized_caller_id_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/tools/list_students",
        json={"caller_id": "P" * 10000, "role": "parent", "args": {}},
    )

    assert response.json()["error"]["code"] == "invalid_request"


def test_too_many_arguments_are_rejected(client: TestClient) -> None:
    args = {f"field_{index}": index for index in range(100)}

    response = client.post(
        "/tools/list_students",
        json={"caller_id": "P001", "role": "parent", "args": args},
    )

    assert response.json()["error"]["code"] == "invalid_request"


def test_wrong_student_id_type_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/tools/get_roadmap",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": 123},
        },
    )

    assert response.json()["error"]["code"] == "invalid_request"


def test_unknown_role_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/tools/list_students",
        json={"caller_id": "P001", "role": "administrator", "args": {}},
    )

    assert response.json()["error"]["code"] == "invalid_request"


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("get_roadmap", {"student_id": "   "}),
        ("list_sessions", {"student_id": ""}),
        ("get_progress", {"student_id": " "}),
        (
            "reschedule_session",
            {"session_id": " ", "new_datetime": "2026-12-28T17:30:00+05:30"},
        ),
        (
            "escalate_to_coach",
            {"student_id": " ", "reason": "help", "summary": "details"},
        ),
        ("log_feedback", {"student_id": " ", "text": "feedback"}),
    ],
)
def test_blank_required_identifier_is_invalid_request(
    client: TestClient,
    tool: str,
    args: dict[str, object],
) -> None:
    response = client.post(
        f"/tools/{tool}",
        json={"caller_id": "ST001", "role": "teen", "args": args},
    )

    assert response.status_code == 200
    assert response.json()["error"]["code"] == "invalid_request"
    assert get_store().action_log_path.read_text(encoding="utf-8") == ""


def test_unicode_id_does_not_match_another_student(client: TestClient) -> None:
    response = client.post(
        "/tools/get_roadmap",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "\uff33\uff34\uff10\uff10\uff11"},
        },
    )

    assert response.json()["error"]["code"] == "forbidden"


def test_unicode_alias_does_not_create_an_escalation(client: TestClient) -> None:
    response = client.post(
        "/tools/escalate_to_coach",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {
                "student_id": "\u017ft001",
                "reason": "help",
                "summary": "details",
            },
        },
    )

    assert response.json()["error"]["code"] == "forbidden"
    assert get_store().read_state().tasks == []
    assert get_store().action_log_path.read_text(encoding="utf-8") == ""


def test_whitespace_around_a_valid_id_is_normalized(client: TestClient) -> None:
    response = client.post(
        "/tools/get_roadmap",
        json={
            "caller_id": " st001 ",
            "role": "teen",
            "args": {"student_id": " st001 "},
        },
    )

    assert response.json()["ok"] is True


def test_sql_like_identifier_is_a_safe_refusal(client: TestClient) -> None:
    response = client.post(
        "/tools/get_roadmap",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "ST001'; DROP TABLE students;--"},
        },
    )

    assert response.json()["error"]["code"] == "forbidden"
    assert "DROP TABLE" not in response.text


def test_json_like_query_is_handled_as_plain_text(client: TestClient) -> None:
    response = client.post(
        "/tools/search_faqs",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"query": '{"$ne": null}'},
        },
    )

    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_oversized_action_text_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/tools/log_feedback",
        json={
            "caller_id": "ST010",
            "role": "teen",
            "args": {"student_id": "ST010", "text": "x" * 100000},
        },
    )

    assert response.json()["error"]["code"] == "invalid_request"


def test_extra_top_level_field_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/tools/list_students",
        json={
            "caller_id": "P001",
            "role": "parent",
            "args": {},
            "debug": True,
        },
    )

    assert response.json()["error"]["code"] == "invalid_request"


def test_unknown_tool_name_is_not_reflected_in_the_response(
    client: TestClient,
) -> None:
    response = client.post(
        "/tools/secret_probe",
        json={"caller_id": "P001", "role": "parent", "args": {}},
    )

    assert response.json()["error"]["code"] == "not_found"
    assert "secret_probe" not in response.text
