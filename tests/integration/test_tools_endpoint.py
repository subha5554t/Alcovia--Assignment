import pytest
from app.registry import TOOL_REGISTRY
from fastapi.testclient import TestClient

EXPECTED_TOOLS = [
    "list_students",
    "get_roadmap",
    "list_sessions",
    "get_progress",
    "search_faqs",
    "reschedule_session",
    "escalate_to_coach",
    "log_feedback",
]


def test_tools_endpoint_lists_all_eight_tools_in_contract_order(
    client: TestClient,
) -> None:
    response = client.get("/tools")

    assert response.status_code == 200
    tools = response.json()["tools"]
    assert [tool["name"] for tool in tools] == EXPECTED_TOOLS


def test_every_tool_has_a_model_facing_description(client: TestClient) -> None:
    tools = client.get("/tools").json()["tools"]

    for tool in tools:
        description = tool["description"]
        assert len(description) > 150
        assert "Use" in description or "use" in description
        assert "forbidden" in description
        assert "not_found" in description
        assert "invalid_request" in description
        assert "needs_clarification" in description


def test_descriptions_use_the_actual_faq_field_name(client: TestClient) -> None:
    tools = {tool["name"]: tool for tool in client.get("/tools").json()["tools"]}

    assert "updated_at" in tools["search_faqs"]["description"]
    assert "last_updated" not in tools["search_faqs"]["description"]


def test_action_descriptions_state_which_roles_may_call_them(
    client: TestClient,
) -> None:
    tools = {tool["name"]: tool for tool in client.get("/tools").json()["tools"]}

    assert "Only a teen or linked parent" in tools["reschedule_session"]["description"]
    assert (
        "30 December 2026 through 3 January 2027"
        in (tools["reschedule_session"]["description"])
    )
    assert "Only a teen or linked parent" in tools["escalate_to_coach"]["description"]
    assert "Any authorized teen" in tools["log_feedback"]["description"]


def test_every_tool_schema_is_strict_and_non_empty(client: TestClient) -> None:
    tools = client.get("/tools").json()["tools"]

    for tool in tools:
        schema = tool["input_schema"]
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False
        assert schema["properties"]
        assert "title" not in schema


def test_registry_schema_is_generated_from_the_dispatcher_argument_model(
    client: TestClient,
) -> None:
    tools = client.get("/tools").json()["tools"]

    for tool in tools:
        definition = TOOL_REGISTRY[tool["name"]]
        expected = definition.args_model.model_json_schema()
        expected.pop("title", None)
        assert tool["input_schema"] == expected


@pytest.mark.parametrize(
    ("tool", "caller_id", "role", "args"),
    [
        ("list_students", "P001", "parent", {}),
        ("get_roadmap", "ST001", "teen", {"student_id": "ST001"}),
        (
            "list_sessions",
            "ST001",
            "teen",
            {"student_id": "ST001"},
        ),
        (
            "get_progress",
            "ST001",
            "teen",
            {"student_id": "ST001"},
        ),
        ("search_faqs", "ST001", "teen", {"query": "refund"}),
        (
            "reschedule_session",
            "P014",
            "parent",
            {
                "session_id": "S005",
                "new_datetime": "2026-12-28T17:30:00+05:30",
            },
        ),
        (
            "escalate_to_coach",
            "P009",
            "parent",
            {
                "student_id": "ST009",
                "reason": "mentor_change",
                "summary": "Review timing",
            },
        ),
        (
            "log_feedback",
            "ST010",
            "teen",
            {"student_id": "ST010", "text": "Too fast"},
        ),
    ],
)
def test_dispatcher_rejects_an_extra_argument_for_every_tool(
    client: TestClient,
    tool: str,
    caller_id: str,
    role: str,
    args: dict,
) -> None:
    response = client.post(
        f"/tools/{tool}",
        json={
            "caller_id": caller_id,
            "role": role,
            "args": {**args, "unexpected": True},
        },
    )

    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert response.json()["error"]["code"] == "invalid_request"


def test_tools_endpoint_contains_no_student_data(client: TestClient) -> None:
    response = client.get("/tools")

    assert "Ishaan Verma" not in response.text
    assert "+91-90000" not in response.text
    assert "Do not share with family" not in response.text
