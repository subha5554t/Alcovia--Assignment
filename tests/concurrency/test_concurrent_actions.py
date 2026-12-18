import json
import threading
from concurrent.futures import ThreadPoolExecutor

from app.store import get_store
from fastapi.testclient import TestClient


def test_concurrent_identical_reschedules_have_exactly_one_winner(
    client: TestClient,
) -> None:
    barrier = threading.Barrier(8)

    def reschedule() -> dict:
        barrier.wait()
        response = client.post(
            "/tools/reschedule_session",
            json={
                "caller_id": "P014",
                "role": "parent",
                "args": {
                    "session_id": "S005",
                    "new_datetime": "2026-12-28T17:30:00+05:30",
                },
            },
        )
        assert response.status_code == 200
        return response.json()

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(lambda _index: reschedule(), range(8)))

    assert sum(result["ok"] for result in results) == 1
    assert sum(not result["ok"] for result in results) == 7
    store = get_store()
    assert store.read_state().sessions["S005"].start.isoformat() == (
        "2026-12-28T17:30:00+05:30"
    )
    assert len(store.action_log_path.read_text(encoding="utf-8").splitlines()) == 1


def test_concurrent_escalations_receive_unique_ids_and_matching_logs(
    client: TestClient,
) -> None:
    barrier = threading.Barrier(6)

    def escalate(index: int) -> dict:
        barrier.wait()
        response = client.post(
            "/tools/escalate_to_coach",
            json={
                "caller_id": "P009",
                "role": "parent",
                "args": {
                    "student_id": "ST009",
                    "reason": "support",
                    "summary": f"Request {index}",
                },
            },
        )
        assert response.status_code == 200
        return response.json()

    with ThreadPoolExecutor(max_workers=6) as executor:
        results = list(executor.map(escalate, range(6)))

    assert all(result["ok"] for result in results)
    task_ids = [result["data"]["task"]["task_id"] for result in results]
    assert sorted(task_ids) == [f"T-{index:04d}" for index in range(1, 7)]
    store = get_store()
    assert len(store.read_state().tasks) == 6
    lines = store.action_log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 6
    logged_ids = [json.loads(line)["result"]["task"]["task_id"] for line in lines]
    assert sorted(logged_ids) == sorted(task_ids)


def test_concurrent_feedback_records_are_unique_and_complete(
    client: TestClient,
) -> None:
    barrier = threading.Barrier(5)

    def feedback(index: int) -> dict:
        barrier.wait()
        response = client.post(
            "/tools/log_feedback",
            json={
                "caller_id": "ST010",
                "role": "teen",
                "args": {"student_id": "ST010", "text": f"Feedback {index}"},
            },
        )
        assert response.status_code == 200
        return response.json()

    with ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(feedback, range(5)))

    assert all(result["ok"] for result in results)
    feedback_ids = [result["data"]["feedback"]["feedback_id"] for result in results]
    assert sorted(feedback_ids) == [f"FB-{index:04d}" for index in range(1, 6)]
    store = get_store()
    assert len(store.read_state().feedback) == 5
    assert len(store.action_log_path.read_text(encoding="utf-8").splitlines()) == 5
