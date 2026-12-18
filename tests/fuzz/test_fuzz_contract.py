from typing import Any

import pytest
from app.main import app
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

JSON_VALUES = st.recursive(
    st.none()
    | st.booleans()
    | st.integers(min_value=-(10**12), max_value=10**12)
    | st.text(max_size=200),
    lambda children: (
        st.lists(children, max_size=4)
        | st.dictionaries(st.text(max_size=24), children, max_size=4)
    ),
    max_leaves=8,
)


def assert_envelope(response: Any) -> None:
    assert response.status_code == 200
    body = response.json()
    assert set(body) in ({"ok", "data"}, {"ok", "error"})
    assert body["ok"] is True or body["ok"] is False
    if body["ok"] is False:
        assert body["error"]["code"] in {
            "forbidden",
            "not_found",
            "invalid_request",
            "needs_clarification",
        }


@settings(max_examples=100, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(body=JSON_VALUES)
def test_arbitrary_json_body_never_produces_an_unhandled_error(
    body: Any,
) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/tools/list_students",
            content=json_dumps(body),
            headers={"content-type": "application/json"},
        )
    assert_envelope(response)


@pytest.mark.parametrize(
    ("tool", "caller_id", "role"),
    [
        ("list_students", "P001", "parent"),
        ("get_roadmap", "ST001", "teen"),
        ("list_sessions", "ST001", "teen"),
        ("get_progress", "ST001", "teen"),
        ("search_faqs", "ST001", "teen"),
        ("reschedule_session", "P014", "parent"),
        ("escalate_to_coach", "P009", "parent"),
        ("log_feedback", "ST010", "teen"),
    ],
)
@settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(unexpected=JSON_VALUES)
def test_arbitrary_tool_arguments_never_produce_an_unhandled_error(
    tool: str, caller_id: str, role: str, unexpected: Any
) -> None:
    with TestClient(app) as client:
        response = client.post(
            f"/tools/{tool}",
            json={
                "caller_id": caller_id,
                "role": role,
                "args": {"unexpected": unexpected},
            },
        )
    assert_envelope(response)
    assert response.json()["ok"] is False


def json_dumps(value: Any) -> str:
    """Serialize a generated JSON value without allowing non-standard floats."""
    import json

    return json.dumps(value, allow_nan=False)
