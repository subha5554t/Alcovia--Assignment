from fastapi.testclient import TestClient


def call(
    client: TestClient, caller_id: str, role: str, student_id: str, **args: object
) -> dict:
    response = client.post(
        "/tools/list_sessions",
        json={
            "caller_id": caller_id,
            "role": role,
            "args": {"student_id": student_id, **args},
        },
    )
    assert response.status_code == 200
    return response.json()


def test_teen_sees_upcoming_sessions_in_time_order(client: TestClient) -> None:
    body = call(client, "ST001", "teen", "ST001", status="upcoming")

    assert [session["session_id"] for session in body["data"]["sessions"]] == [
        "S001",
        "S016",
    ]
    assert body["data"]["sessions"][0] == {
        "session_id": "S001",
        "student_id": "ST001",
        "type": "mentor_1on1",
        "mentor_name": "Karan Oberoi",
        "start": "2026-12-22T18:00:00+05:30",
        "duration_min": 45,
        "status": "scheduled",
        "summary": None,
    }


def test_past_filter_uses_reference_time_not_stale_status(client: TestClient) -> None:
    body = call(client, "ST002", "teen", "ST002", status="past")

    session_ids = [session["session_id"] for session in body["data"]["sessions"]]
    assert "S006" in session_ids
    assert session_ids == sorted(
        session_ids,
        key=lambda session_id: next(
            session["start"]
            for session in body["data"]["sessions"]
            if session["session_id"] == session_id
        ),
    )


def test_upcoming_excludes_a_future_cancelled_session(client: TestClient) -> None:
    body = call(client, "P005", "parent", "ST004", status="upcoming")

    assert "S009" not in [session["session_id"] for session in body["data"]["sessions"]]


def test_family_caller_never_receives_internal_notes(client: TestClient) -> None:
    body = call(client, "P006", "parent", "ST008")

    assert "internal_note" not in body["data"]["sessions"][0]
    assert "Do not share with family" not in str(body)


def test_assigned_coach_may_receive_internal_notes(client: TestClient) -> None:
    body = call(client, "C01", "coach", "ST008")

    sessions = {session["session_id"]: session for session in body["data"]["sessions"]}
    assert "internal_note" in sessions["S012"]
    assert "Do not share with family" in sessions["S012"]["internal_note"]


def test_other_parent_cannot_list_sessions(client: TestClient) -> None:
    body = call(client, "P002", "parent", "ST001")

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_invalid_status_is_rejected(client: TestClient) -> None:
    body = call(client, "ST001", "teen", "ST001", status="future")

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_extra_session_argument_is_rejected(client: TestClient) -> None:
    body = call(client, "ST001", "teen", "ST001", extra=True)

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"
