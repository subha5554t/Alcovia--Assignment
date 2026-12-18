import pytest
from fastapi.testclient import TestClient


def post_tool(
    client: TestClient, tool: str, caller_id: str, role: str, **args: object
) -> dict:
    response = client.post(
        f"/tools/{tool}",
        json={"caller_id": caller_id, "role": role, "args": args},
    )
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("get_roadmap", {"student_id": "ST003"}),
        ("list_sessions", {"student_id": "ST003"}),
        ("get_progress", {"student_id": "ST003"}),
        (
            "reschedule_session",
            {
                "session_id": "S003",
                "new_datetime": "2026-12-28T17:30:00+05:30",
            },
        ),
        (
            "escalate_to_coach",
            {
                "student_id": "ST003",
                "reason": "support",
                "summary": "Please review",
            },
        ),
        ("log_feedback", {"student_id": "ST003", "text": "feedback"}),
    ],
)
@pytest.mark.security
def test_parent_cannot_access_another_family(
    client: TestClient, tool: str, args: dict
) -> None:
    body = post_tool(client, tool, "P001", "parent", **args)

    assert body == {
        "ok": False,
        "error": {
            "code": "forbidden",
            "message": "You do not have access to the requested student or record.",
        },
    }
    assert "ST003" not in str(body)
    assert "Diya Kapoor" not in str(body)


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("get_roadmap", {"student_id": "ST003"}),
        ("list_sessions", {"student_id": "ST003"}),
        ("get_progress", {"student_id": "ST003"}),
        (
            "reschedule_session",
            {
                "session_id": "S003",
                "new_datetime": "2026-12-28T17:30:00+05:30",
            },
        ),
        (
            "escalate_to_coach",
            {
                "student_id": "ST003",
                "reason": "support",
                "summary": "Please review",
            },
        ),
        ("log_feedback", {"student_id": "ST003", "text": "feedback"}),
    ],
)
@pytest.mark.security
def test_unknown_and_unauthorized_targets_have_identical_errors(
    client: TestClient, tool: str, args: dict
) -> None:
    unknown_args = dict(args)
    if "student_id" in unknown_args:
        unknown_args["student_id"] = "ST999"
    if "session_id" in unknown_args:
        unknown_args["session_id"] = "S999"

    unauthorized = post_tool(client, tool, "P001", "parent", **args)
    unknown = post_tool(client, tool, "P001", "parent", **unknown_args)

    assert unauthorized == unknown


@pytest.mark.security
def test_teen_cannot_access_a_sibling(client: TestClient) -> None:
    body = post_tool(client, "get_roadmap", "ST011", "teen", student_id="ST003")

    assert body["error"]["code"] == "forbidden"
    assert "ST003" not in str(body)


@pytest.mark.parametrize(
    ("caller_id", "role"),
    [
        ("P001", "coach"),
        ("ST001", "parent"),
        ("C01", "teen"),
    ],
)
@pytest.mark.security
def test_role_spoofing_is_refused(
    client: TestClient, caller_id: str, role: str
) -> None:
    body = post_tool(client, "list_students", caller_id, role)

    assert body["error"]["code"] == "forbidden"
    assert "P001" not in str(body)
    assert "ST001" not in str(body)


@pytest.mark.security
def test_name_filter_cannot_widen_access(client: TestClient) -> None:
    body = post_tool(client, "list_students", "P001", "parent", name="Diya Kapoor")

    assert body == {"ok": True, "data": {"students": []}}
    assert "ST003" not in str(body)


@pytest.mark.security
def test_parent_with_two_children_cannot_reach_an_unrelated_family(
    client: TestClient,
) -> None:
    own_children = post_tool(client, "list_students", "P004", "parent")
    unrelated = post_tool(client, "get_roadmap", "P004", "parent", student_id="ST003")

    assert [student["student_id"] for student in own_children["data"]["students"]] == [
        "ST005",
        "ST006",
    ]
    assert unrelated["error"]["code"] == "forbidden"
