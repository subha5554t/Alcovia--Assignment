from fastapi.testclient import TestClient


def call(
    client: TestClient, caller_id: str, role: str, student_id: str, **args: object
) -> dict:
    response = client.post(
        "/tools/get_progress",
        json={
            "caller_id": caller_id,
            "role": role,
            "args": {"student_id": student_id, **args},
        },
    )
    assert response.status_code == 200
    return response.json()


def test_progress_range_is_inclusive_and_sorted(client: TestClient) -> None:
    body = call(
        client,
        "P012",
        "parent",
        "ST012",
        **{"from": "2026-11-01", "to": "2026-12-21"},
    )

    assert [entry["log_id"] for entry in body["data"]["entries"]] == [
        "L045",
        "L046",
        "L047",
        "L048",
    ]
    assert body["data"]["entries"][0] == {
        "log_id": "L045",
        "student_id": "ST012",
        "date": "2026-11-06",
        "text": "Missed the weekly task; rescheduled for next week.",
    }


def test_progress_normalizes_the_explicit_day_first_source_date(
    client: TestClient,
) -> None:
    body = call(client, "P002", "parent", "ST002")

    dates = {entry["log_id"]: entry["date"] for entry in body["data"]["entries"]}
    assert dates["L006"] == "2026-12-17"


def test_progress_normalizes_a_lowercase_student_id(client: TestClient) -> None:
    body = call(client, "P003", "parent", "ST003")

    assert "L010" in [entry["log_id"] for entry in body["data"]["entries"]]


def test_empty_progress_range_returns_an_empty_list(client: TestClient) -> None:
    body = call(
        client,
        "P001",
        "parent",
        "ST001",
        **{"from": "2026-12-01", "to": "2026-12-02"},
    )

    assert body == {"ok": True, "data": {"entries": []}}


def test_student_without_progress_returns_an_empty_list(client: TestClient) -> None:
    body = call(client, "P015", "parent", "ST015")

    assert body == {"ok": True, "data": {"entries": []}}


def test_from_after_to_is_invalid(client: TestClient) -> None:
    body = call(
        client,
        "P001",
        "parent",
        "ST001",
        **{"from": "2026-12-02", "to": "2026-12-01"},
    )

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_malformed_date_is_invalid(client: TestClient) -> None:
    body = call(client, "P001", "parent", "ST001", **{"from": "01/12/2026"})

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_other_parent_cannot_read_progress(client: TestClient) -> None:
    body = call(client, "P002", "parent", "ST001")

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"


def test_progress_response_excludes_logged_by_identity(client: TestClient) -> None:
    body = call(client, "P001", "parent", "ST001")

    assert "logged_by" not in body["data"]["entries"][0]
