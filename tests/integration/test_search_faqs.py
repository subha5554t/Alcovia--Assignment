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
        ("when can I change my mentor", "F010"),
        ("when does a refund happen", "F018"),
        ("how long is the programme", "F001"),
        ("student programme duration", "F001"),
        ("who is Alcovia for", "F001"),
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


@pytest.mark.parametrize(
    ("query", "expected_ids"),
    [
        ("mentor session time", ["F004"]),
        ("workshop schedule", ["F009"]),
        ("student session duration", ["F004"]),
        ("how long does a mentor change take", ["F010"]),
        ("duration of a mentor change", ["F010"]),
        ("how long can the programme be paused", ["F011"]),
        ("coach progress tracking", ["F013"]),
        ("when can I change my mentor", ["F010"]),
        ("how many sessions can I reschedule", ["F017", "F002"]),
        ("sessions per month", ["F017", "F002"]),
        ("session limit", ["F017", "F002"]),
        ("how long before coach replies", ["F006"]),
        ("student mentor change duration", ["F010"]),
        ("student refund duration", ["F018", "F003"]),
        ("when do I get my certificate", ["F023"]),
        ("when is WhatsApp support available", ["F022"]),
        ("when does the app link arrive", ["F008"]),
        ("mentor session timing", ["F004"]),
        ("coach response time", ["F006"]),
        ("how long do I have to get a refund", ["F018", "F003"]),
        ("how much notice do I need to reschedule", ["F017", "F002"]),
        ("who can see student data", ["F019"]),
        ("how many times can programme be paused", ["F011"]),
        ("when is progress updated", ["F013"]),
        ("can I pay quarterly", ["F014"]),
        ("how many workshops per month", ["F009"]),
        ("reschedule policy", ["F017", "F002"]),
        ("how many minutes is a mentor session", ["F004"]),
        ("how many minutes is a coach check-in", ["F004"]),
        ("how many days do I have to get a refund", ["F018", "F003"]),
        ("how many days until I can get a refund", ["F018", "F003"]),
        ("how many workshops are there each month", ["F009"]),
        ("who can view student data", ["F019"]),
        ("who has access to student data", ["F019"]),
        ("which students can see my data", ["F019"]),
        ("reschedule rules", ["F017", "F002"]),
        ("refund rules", ["F018", "F003"]),
        ("when is the refund deadline", ["F018", "F003"]),
        ("support schedule", ["F022"]),
        ("programme pause count", ["F011"]),
        ("session reschedule count", ["F017", "F002"]),
        ("how often can programme be paused", ["F011"]),
        ("how often do parents get a progress report", ["F007"]),
        ("how frequently can programme be paused", ["F011"]),
        ("frequency of programme pauses", ["F011"]),
        ("how frequently do parents get progress reports", ["F007"]),
        ("how often are progress reports sent", ["F007"]),
        ("how often is progress updated", ["F013"]),
        ("how often do parents get their progress report", ["F007"]),
        ("how long should I wait for a refund", ["F018", "F003"]),
        ("how many days should I wait for a refund", ["F018", "F003"]),
        ("how long should a mentor change take", ["F010"]),
        ("how long do I need to wait for a coach reply", ["F006"]),
        ("annual programme pause", ["F011"]),
        ("yearly programme pause", ["F011"]),
        ("how often is the progress report received", ["F007"]),
        ("frequent progress updates", ["F013"]),
        ("how many days is the refund period", ["F018", "F003"]),
        ("how many years does the programme last", ["F001"]),
        ("how many years is the programme", ["F001"]),
        ("coach deadline", ["F006"]),
        ("reschedule deadline", ["F017", "F002"]),
        ("how many reschedules can I make per month", ["F017", "F002"]),
        ("how long before I can reschedule", ["F017", "F002"]),
        ("how long does changing my mentor take", ["F010"]),
        ("mentor change deadline", ["F010"]),
        ("how long is a check-in", ["F004"]),
        ("how many times do parents get progress reports", ["F007"]),
        ("how often can I pay", ["F014"]),
        ("can a student reschedule my session", ["F017", "F002"]),
        ("can a parent reschedule my session", ["F017", "F002"]),
        ("can a coach log progress", ["F013"]),
        ("can a parent receive progress reports", ["F007"]),
        ("what data can parents see", ["F019"]),
        ("can a mentor see student data", ["F019"]),
        ("what is the refund period", ["F018", "F003"]),
        ("how many programme pauses", ["F011"]),
        ("maximum sessions per month", ["F017", "F002"]),
        ("what is the reschedule notice period", ["F017", "F002"]),
    ],
)
def test_contextual_query_returns_only_the_directly_supporting_faq(
    client: TestClient,
    query: str,
    expected_ids: list[str],
) -> None:
    body = call(client, "ST001", "teen", query)

    assert [result["faq_id"] for result in body["data"]["results"]] == expected_ids


@pytest.mark.parametrize(
    ("query", "expected_ids"),
    [
        ("How much time is the programme?", ["F001"]),
        ("How much time is a coach check-in?", ["F004"]),
        ("How many reschedules can I make?", ["F017", "F002"]),
        ("How many times can I reschedule per month?", ["F017", "F002"]),
        ("Does a missed session count?", ["F005"]),
        ("Who do I ask to change my mentor?", ["F010"]),
        ("Who receives a certificate?", ["F023"]),
        ("What is a personal roadmap?", ["F012"]),
        ("Which parents receive progress reports?", ["F007"]),
        ("After every check-in, how often is progress updated?", ["F013"]),
        ("Time taken to change my mentor", ["F010"]),
        ("How many workshops are there?", ["F009"]),
        ("How many reschedules are allowed?", ["F017", "F002"]),
        ("How many times can I reschedule?", ["F017", "F002"]),
        ("Programme pause limit", ["F011"]),
        ("Who gets a certificate?", ["F023"]),
        ("When can I pay?", ["F014"]),
        ("When are payments made?", ["F014"]),
        ("How often is progress logged?", ["F013"]),
        ("Can a parent contact their coach?", ["F006"]),
    ],
)
def test_source_backed_natural_paraphrases_are_retrieved(
    client: TestClient,
    query: str,
    expected_ids: list[str],
) -> None:
    body = call(client, "ST001", "teen", query)

    assert [result["faq_id"] for result in body["data"]["results"]] == expected_ids


@pytest.mark.parametrize(
    "query",
    [
        "Does a coach reschedule a session?",
        "Does a student log progress?",
        "Does a student receive a progress report?",
        "How much time does rescheduling take?",
        "Can I see the data of my coach?",
        "Can I access the data of my mentor?",
        "Who can see the data of my coach?",
        "How often is progress updated on the roadmap?",
        "Are milestones updated after each check-in?",
        "Is the roadmap updated after each check-in?",
        "Can I make a change to my coach?",
        "Can a student make a change to my coach?",
        "Who can see parent data?",
        "Can I see parent data?",
        "Can parents update progress?",
        "Can I change coaches?",
        "Can I change my mentors?",
        "Who has sent the progress report?",
        "How long does a refund take?",
        "How long does it take to get a refund?",
    ],
)
def test_contradictory_or_unsupported_paraphrases_return_no_guess(
    client: TestClient,
    query: str,
) -> None:
    body = call(client, "ST001", "teen", query)

    assert body == {"ok": True, "data": {"results": []}}


@pytest.mark.parametrize(
    ("query", "expected_ids"),
    [
        ("Maximum retention discount", ["F020"]),
        ("How many working days to resolve escalation", ["F021"]),
        ("Who can offer a retention discount?", ["F020"]),
    ],
)
def test_coach_can_retrieve_source_backed_internal_paraphrases(
    client: TestClient,
    query: str,
    expected_ids: list[str],
) -> None:
    body = call(client, "C01", "coach", query)

    assert [result["faq_id"] for result in body["data"]["results"]] == expected_ids


def test_coach_role_does_not_override_internal_faq_actor_rules(
    client: TestClient,
) -> None:
    body = call(client, "C01", "coach", "Can a parent offer a retention discount?")

    assert body == {"ok": True, "data": {"results": []}}


def test_query_with_no_supported_answer_returns_no_similar_looking_faq(
    client: TestClient,
) -> None:
    body = call(client, "ST001", "teen", "cancel session")

    assert body == {"ok": True, "data": {"results": []}}


@pytest.mark.parametrize(
    "query",
    [
        "how many students",
        "how many times per month",
        "how many per month",
        "how many sessions",
    ],
)
def test_count_query_for_an_unsupported_subject_returns_no_guess(
    client: TestClient,
    query: str,
) -> None:
    body = call(client, "ST001", "teen", query)

    assert body == {"ok": True, "data": {"results": []}}


@pytest.mark.parametrize(
    "query",
    [
        "mentor schedule",
        "when is my mentor session",
        "when do I get my roadmap",
        "when do I get my coach",
        "when is my session",
        "session schedule",
        "session timing",
        "student session schedule",
        "certificate workshop schedule",
        "mentor session roadmap duration",
        "can I cancel a mentor session",
        "who is my mentor",
        "escalation working days",
        "mentor timing",
        "duration",
        "length",
        "how long",
        "long",
        "how often is the programme",
        "minutes",
        "days",
        "how many minutes",
        "how many years",
        "mentor time",
        "mentor duration",
        "mentor length",
        "deadline",
        "can I see my coach",
        "who can see coach data",
        "who can see a mentor",
        "who sent student data",
        "who sent the progress report",
        "how often is the roadmap sent",
        "who should wait for a mentor",
        "duration for a student",
        "how often are milestones updated",
        "how often is the roadmap updated",
        "can a coach reschedule my session",
        "can a student log progress",
        "can a student receive progress reports",
        "how often do students get progress reports",
        "can I change my coach",
        "can a mentor change my mentor",
        "how long does a reschedule take",
        "how long does a session reschedule take",
        "can a student see coach data",
        "can a student access mentor data",
        "how many students can reschedule sessions",
        "how many students can pause the programme",
        "how many students can attend workshops",
        "how many students can see my data",
        "how long can student data be visible",
        "when can student data be visible",
        "how often is student data visible",
        "what exams",
        "which exams",
        "who can pause the programme",
        "mentor privacy",
        "coach privacy",
    ],
)
def test_schedule_query_without_a_source_answer_returns_no_guess(
    client: TestClient,
    query: str,
) -> None:
    body = call(client, "ST001", "teen", query)

    assert body == {"ok": True, "data": {"results": []}}


@pytest.mark.parametrize(
    ("query", "expected_ids"),
    [
        ("how many hours to acknowledge escalation", ["F021"]),
        ("how long to resolve an escalation", ["F021"]),
    ],
)
def test_coach_can_retrieve_internal_escalation_duration_faqs(
    client: TestClient,
    query: str,
    expected_ids: list[str],
) -> None:
    body = call(client, "C01", "coach", query)

    assert [result["faq_id"] for result in body["data"]["results"]] == expected_ids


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
