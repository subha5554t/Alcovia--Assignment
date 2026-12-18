from app.registry import TOOL_REGISTRY, ToolDefinition
from fastapi.testclient import TestClient


def test_unknown_tool_returns_not_found_envelope(client: TestClient) -> None:
    response = client.post(
        "/tools/unknown_tool",
        json={"caller_id": "P001", "role": "parent", "args": {}},
    )

    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert response.json()["error"]["code"] == "not_found"


def test_malformed_body_returns_invalid_request_envelope(client: TestClient) -> None:
    response = client.post("/tools/list_students", json={"caller_id": "P001"})

    assert response.status_code == 200
    assert response.json() == {
        "ok": False,
        "error": {
            "code": "invalid_request",
            "message": "The request body is invalid.",
        },
    }


def test_extra_envelope_field_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/tools/list_students",
        json={
            "caller_id": "P001",
            "role": "parent",
            "args": {},
            "unexpected": True,
        },
    )

    assert response.status_code == 200
    assert response.json()["error"]["code"] == "invalid_request"


def test_wrong_caller_id_type_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/tools/list_students",
        json={"caller_id": 1, "role": "parent", "args": {}},
    )

    assert response.status_code == 200
    assert response.json()["error"]["code"] == "invalid_request"


def test_role_spoofing_returns_forbidden(client: TestClient, monkeypatch) -> None:
    monkeypatch.setitem(
        TOOL_REGISTRY,
        "role_test",
        ToolDefinition(
            name="role_test",
            description="test",
            input_schema={"type": "object"},
            handler=lambda _store, _caller, _args: {},
        ),
    )
    response = client.post(
        "/tools/role_test",
        json={"caller_id": "P001", "role": "coach", "args": {}},
    )

    assert response.status_code == 200
    assert response.json() == {
        "ok": False,
        "error": {
            "code": "forbidden",
            "message": "The caller identity or role is not authorized.",
        },
    }


def test_reset_returns_ok(client: TestClient) -> None:
    response = client.post("/reset")

    assert response.status_code == 200
    assert response.json() == {"ok": True}
