import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
READ_TOOLS = {
    "list_students",
    "get_roadmap",
    "list_sessions",
    "get_progress",
    "search_faqs",
}


def sample_calls() -> list[dict]:
    return json.loads((DATA_DIR / "sample_calls.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "sample",
    [sample for sample in sample_calls() if sample["tool"] in READ_TOOLS],
    ids=lambda item: item["tool"],
)
def test_read_sample_call_replays_the_expected_response(
    client: TestClient, sample: dict
) -> None:
    response = client.post(f"/tools/{sample['tool']}", json=sample["request"])

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    if sample["tool"] == "search_faqs":
        expected = sample["response"]["data"]["results"][0]
        assert body["data"]["results"][0] == expected
        assert all(
            set(result) == {"faq_id", "question", "answer", "updated_at"}
            for result in body["data"]["results"]
        )
    else:
        assert body == sample["response"]
