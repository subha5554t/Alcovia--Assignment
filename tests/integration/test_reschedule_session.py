import pytest
from app.store import get_store
from fastapi.testclient import TestClient


def call(
    client: TestClient,
    caller_id: str,
    role: str,
    session_id: str,
    new_datetime: str,
    **extra: object,
) -> dict:
    response = client.post(
        "/tools/reschedule_session",
        json={
            "caller_id": caller_id,
            "role": role,
            "args": {
                "session_id": session_id,
                "new_datetime": new_datetime,
                **extra,
            },
        },
    )
    assert response.status_code == 200
    return response.json()


def test_parent_can_reschedule_a_visible_upcoming_session(
    client: TestClient,
) -> None:
    body = call(
        client,
        "P014",
        "parent",
        "S005",
        "2026-12-28T17:30:00+05:30",
    )

    assert body == {
        "ok": True,
        "data": {
            "session": {
                "session_id": "S005",
                "student_id": "ST014",
                "type": "mentor_1on1",
                "mentor_name": "Nikhil Desai",
                "start": "2026-12-28T17:30:00+05:30",
                "duration_min": 45,
                "status": "scheduled",
                "summary": None,
            }
        },
    }


def test_utc_input_is_canonicalized_to_ist(client: TestClient) -> None:
    body = call(
        client,
        "P001",
        "parent",
        "S001",
        "2026-12-23T13:00:00Z",
    )

    assert body["data"]["session"]["start"] == "2026-12-23T18:30:00+05:30"


def test_other_parent_cannot_reschedule(client: TestClient) -> None:
    body = call(
        client,
        "P001",
        "parent",
        "S005",
        "2026-12-28T17:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_unknown_session_uses_the_generic_forbidden_response(
    client: TestClient,
) -> None:
    body = call(
        client,
        "P014",
        "parent",
        "S999",
        "2026-12-28T17:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_assigned_coach_cannot_reschedule(client: TestClient) -> None:
    body = call(
        client,
        "C02",
        "coach",
        "S003",
        "2026-12-28T17:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_past_session_cannot_be_rescheduled(client: TestClient) -> None:
    body = call(
        client,
        "P002",
        "parent",
        "S006",
        "2026-12-28T17:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_completed_session_cannot_be_rescheduled(client: TestClient) -> None:
    body = call(
        client,
        "P010",
        "parent",
        "S008",
        "2026-12-28T17:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_cancelled_session_cannot_be_rescheduled(client: TestClient) -> None:
    body = call(
        client,
        "P005",
        "parent",
        "S009",
        "2026-12-28T17:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_invalid_datetime_is_invalid_request(client: TestClient) -> None:
    body = call(client, "P014", "parent", "S005", "next Tuesday")

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_timezone_less_datetime_is_invalid_request(client: TestClient) -> None:
    body = call(client, "P014", "parent", "S005", "2026-12-28T17:30:00")

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_new_datetime_in_the_past_is_refused(client: TestClient) -> None:
    body = call(
        client,
        "P014",
        "parent",
        "S005",
        "2026-12-20T17:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_same_datetime_is_refused(client: TestClient) -> None:
    body = call(
        client,
        "P014",
        "parent",
        "S005",
        "2026-12-29T16:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


@pytest.mark.parametrize(
    "new_datetime",
    [
        "2026-12-30T17:30:00+05:30",
        "2027-01-03T17:30:00+05:30",
    ],
)
def test_winter_break_reschedule_is_refused(
    client: TestClient,
    new_datetime: str,
) -> None:
    before = get_store().read_state().sessions["S005"].start

    body = call(client, "P014", "parent", "S005", new_datetime)

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"
    assert get_store().read_state().sessions["S005"].start == before
    assert get_store().action_log_path.read_text(encoding="utf-8") == ""


def test_the_day_after_winter_break_can_be_scheduled(client: TestClient) -> None:
    body = call(
        client,
        "P014",
        "parent",
        "S005",
        "2027-01-04T17:30:00+05:30",
    )

    assert body["ok"] is True
    assert body["data"]["session"]["start"] == "2027-01-04T17:30:00+05:30"


@pytest.mark.parametrize(
    "new_datetime",
    [
        "9999-12-31T23:59:00+00:00",
        "9999-12-31T23:59:00+05:30",
    ],
)
def test_extreme_datetime_is_invalid_and_changes_nothing(
    client: TestClient,
    new_datetime: str,
) -> None:
    before = get_store().read_state().sessions["S005"].start

    body = call(client, "P014", "parent", "S005", new_datetime)

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"
    assert get_store().read_state().sessions["S005"].start == before
    assert get_store().action_log_path.read_text(encoding="utf-8") == ""


def test_fractional_seconds_are_preserved(client: TestClient) -> None:
    body = call(
        client,
        "P014",
        "parent",
        "S005",
        "2026-12-28T17:30:00.500000+05:30",
    )

    assert body["ok"] is True
    assert body["data"]["session"]["start"] == ("2026-12-28T17:30:00.500000+05:30")


def test_unicode_alias_does_not_reschedule_a_session(client: TestClient) -> None:
    before = get_store().read_state().sessions["S005"].start

    body = call(
        client,
        "P014",
        "parent",
        "\u017f005",
        "2026-12-28T17:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"
    assert get_store().read_state().sessions["S005"].start == before
    assert get_store().action_log_path.read_text(encoding="utf-8") == ""


def test_conflict_with_another_student_session_is_refused(
    client: TestClient,
) -> None:
    body = call(
        client,
        "P001",
        "parent",
        "S001",
        "2027-01-05T17:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_conflict_with_another_mentor_session_is_refused(
    client: TestClient,
) -> None:
    body = call(
        client,
        "P004",
        "parent",
        "S003",
        "2026-12-25T18:00:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_paused_student_session_is_refused(client: TestClient) -> None:
    body = call(
        client,
        "P013",
        "parent",
        "S061",
        "2026-12-28T17:30:00+05:30",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_extra_reschedule_argument_is_invalid(client: TestClient) -> None:
    body = call(
        client,
        "P014",
        "parent",
        "S005",
        "2026-12-28T17:30:00+05:30",
        reason="test",
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"
