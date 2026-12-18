from fastapi.testclient import TestClient


def call(client: TestClient, caller_id: str, role: str, student_id: str) -> dict:
    response = client.post(
        "/tools/get_roadmap",
        json={
            "caller_id": caller_id,
            "role": role,
            "args": {"student_id": student_id},
        },
    )
    assert response.status_code == 200
    return response.json()


def test_teen_can_read_their_roadmap(client: TestClient) -> None:
    body = call(client, "ST001", "teen", "ST001")

    assert body["ok"] is True
    assert body["data"]["student_id"] == "ST001"
    assert body["data"]["updated_at"] == "2026-12-01"
    assert body["data"]["goals"][0]["goal_id"] == "ST001-G1"
    assert body["data"]["goals"][0]["milestones"][0] == {
        "milestone_id": "ST001-G1-M1",
        "title": "Shortlist three career paths",
        "status": "done",
        "due_date": "2026-10-24",
    }


def test_linked_parent_can_read_the_roadmap(client: TestClient) -> None:
    body = call(client, "P001", "parent", "ST001")

    assert body["ok"] is True


def test_assigned_coach_can_read_the_roadmap(client: TestClient) -> None:
    body = call(client, "C01", "coach", "ST001")

    assert body["ok"] is True


def test_other_parent_cannot_read_a_roadmap(client: TestClient) -> None:
    body = call(client, "P002", "parent", "ST001")

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"
    assert "Ishaan" not in body["error"]["message"]


def test_missing_roadmap_is_not_found_for_an_authorized_student(
    client: TestClient,
) -> None:
    body = call(client, "P015", "parent", "ST015")

    assert body["ok"] is False
    assert body["error"]["code"] == "not_found"


def test_unknown_student_uses_the_generic_forbidden_response(
    client: TestClient,
) -> None:
    body = call(client, "P001", "parent", "ST999")

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_missing_student_id_is_invalid(client: TestClient) -> None:
    response = client.post(
        "/tools/get_roadmap",
        json={"caller_id": "ST001", "role": "teen", "args": {}},
    )

    assert response.json()["error"]["code"] == "invalid_request"
