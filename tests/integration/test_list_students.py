from fastapi.testclient import TestClient


def call(client: TestClient, caller_id: str, role: str, **args: object) -> dict:
    response = client.post(
        "/tools/list_students",
        json={"caller_id": caller_id, "role": role, "args": args},
    )
    assert response.status_code == 200
    return response.json()


def test_parent_sees_only_the_linked_student(client: TestClient) -> None:
    body = call(client, "P001", "parent")

    assert body == {
        "ok": True,
        "data": {
            "students": [
                {
                    "student_id": "ST001",
                    "name": "Ishaan Verma",
                    "grade": 8,
                    "coach_id": "C01",
                    "status": "active",
                }
            ]
        },
    }


def test_teen_sees_only_self(client: TestClient) -> None:
    body = call(client, "ST001", "teen")

    assert [student["student_id"] for student in body["data"]["students"]] == ["ST001"]


def test_parent_with_two_children_sees_both(client: TestClient) -> None:
    body = call(client, "P004", "parent")

    assert [student["student_id"] for student in body["data"]["students"]] == [
        "ST005",
        "ST006",
    ]


def test_each_of_two_parents_sees_the_shared_student(client: TestClient) -> None:
    assert call(client, "P006", "parent")["data"]["students"][0]["student_id"] == (
        "ST008"
    )
    assert call(client, "P007", "parent")["data"]["students"][0]["student_id"] == (
        "ST008"
    )


def test_coach_sees_only_assigned_students(client: TestClient) -> None:
    body = call(client, "C01", "coach")

    assert [student["student_id"] for student in body["data"]["students"]] == [
        "ST001",
        "ST002",
        "ST005",
        "ST008",
        "ST012",
    ]


def test_name_filter_is_applied_after_access_scoping(client: TestClient) -> None:
    body = call(client, "P001", "parent", name="Diya Kapoor")

    assert body == {"ok": True, "data": {"students": []}}


def test_name_filter_returns_every_authorized_match(client: TestClient) -> None:
    body = call(client, "P004", "parent", name="Sethi")

    assert [student["student_id"] for student in body["data"]["students"]] == [
        "ST005",
        "ST006",
    ]


def test_name_filter_matches_case_and_whitespace_insensitively(
    client: TestClient,
) -> None:
    body = call(client, "P001", "parent", name="  ishaan  ")

    assert [student["student_id"] for student in body["data"]["students"]] == ["ST001"]


def test_name_filter_collapses_internal_whitespace(client: TestClient) -> None:
    body = call(client, "P011", "parent", name="aarav   khanna")

    assert body == {
        "ok": True,
        "data": {
            "students": [
                {
                    "student_id": "ST011",
                    "name": " aarav khanna",
                    "grade": 11,
                    "coach_id": "C02",
                    "status": "active",
                }
            ]
        },
    }


def test_list_students_never_exposes_phone_numbers(client: TestClient) -> None:
    body = call(client, "P001", "parent")

    assert "phone" not in body["data"]["students"][0]


def test_blank_name_is_invalid(client: TestClient) -> None:
    body = call(client, "P001", "parent", name="   ")

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_extra_argument_is_invalid(client: TestClient) -> None:
    body = call(client, "P001", "parent", unexpected=True)

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_unknown_caller_is_forbidden(client: TestClient) -> None:
    body = call(client, "P999", "parent")

    assert body["ok"] is False
    assert body["error"]["code"] == "forbidden"
