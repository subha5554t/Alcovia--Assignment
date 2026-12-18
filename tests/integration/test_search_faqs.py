import pytest
from fastapi.testclient import TestClient


def call(client: TestClient, caller_id: str, role: str, query: str) -> dict:
    response = client.post(
        "/tools/search_faqs",
        json={"caller_id": caller_id, "role": role, "args": {"query": query}},
    )
    assert response.status_code == 200
    return response.json()


def test_best_faq_match_comes_first(client: TestClient) -> None:
    body = call(client, "ST004", "teen", "how long is a mentor session")

    assert body["ok"] is True
    assert body["data"]["results"][0] == {
        "faq_id": "F004",
        "question": "How long is a mentor session?",
        "answer": (
            "A one-on-one mentor session is 45 minutes. Coach check-ins are 30 minutes."
        ),
        "updated_at": "2026-02-11",
    }


def test_teen_cannot_receive_internal_faqs(client: TestClient) -> None:
    body = call(client, "ST001", "teen", "retention discount coach")

    assert body == {"ok": True, "data": {"results": []}}


def test_parent_cannot_receive_internal_faqs(client: TestClient) -> None:
    body = call(client, "P001", "parent", "retention discount coach")

    assert body == {"ok": True, "data": {"results": []}}


def test_coach_can_receive_internal_faqs(client: TestClient) -> None:
    body = call(client, "C01", "coach", "retention discount coach")

    assert body["data"]["results"][0]["faq_id"] == "F020"


@pytest.mark.parametrize(
    ("query", "expected_id"),
    [
        ("what is the programme", "F001"),
        ("session duration", "F004"),
        ("program", "F001"),
        ("Alcovia", "F001"),
        ("change my mentor", "F010"),
        ("winter break", "F016"),
        ("student data protection", "F019"),
        ("progress tracking", "F013"),
        ("payment options", "F014"),
        ("workshop times", "F009"),
        ("miss a session", "F005"),
    ],
)
def test_most_specific_faq_comes_first(
    client: TestClient, query: str, expected_id: str
) -> None:
    body = call(client, "ST001", "teen", query)

    assert body["data"]["results"][0]["faq_id"] == expected_id


def test_query_with_no_supported_answer_returns_no_similar_looking_faq(
    client: TestClient,
) -> None:
    body = call(client, "ST001", "teen", "cancel session")

    assert body == {"ok": True, "data": {"results": []}}


def test_conflicting_refund_answers_are_newest_first(client: TestClient) -> None:
    body = call(client, "ST001", "teen", "refund policy")

    assert [result["faq_id"] for result in body["data"]["results"][:2]] == [
        "F018",
        "F003",
    ]


def test_no_match_returns_an_honest_empty_result(client: TestClient) -> None:
    body = call(client, "ST001", "teen", "quantum telescope calibration")

    assert body == {"ok": True, "data": {"results": []}}


def test_blank_query_is_invalid(client: TestClient) -> None:
    body = call(client, "ST001", "teen", "   ")

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_query_without_meaningful_terms_is_invalid(client: TestClient) -> None:
    body = call(client, "ST001", "teen", "how is the")

    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_extra_faq_argument_is_invalid(client: TestClient) -> None:
    response = client.post(
        "/tools/search_faqs",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"query": "refund", "limit": 5},
        },
    )

    assert response.json()["error"]["code"] == "invalid_request"
