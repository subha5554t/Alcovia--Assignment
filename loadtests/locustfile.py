"""Realistic Locust workload for the Alcovia tool service."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from locust import HttpUser, between, events, task
from locust.env import Environment

METRICS_PATH = Path(__file__).resolve().parent / "reports" / "load_metrics.json"


@events.quitting.add_listener
def record_metrics(environment: Environment, **kwargs: object) -> None:
    """Persist final aggregate metrics without relying on Locust's CSV writer."""
    del kwargs
    total = environment.stats.total
    metrics = {
        "requests": total.num_requests,
        "failures": total.num_failures,
        "p95_ms": total.get_response_time_percentile(0.95),
        "p99_ms": total.get_response_time_percentile(0.99),
    }
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")


class AssistantToolUser(HttpUser):
    """Mix common reads, intended refusals, and occasional feedback writes."""

    wait_time = between(0.05, 0.2)

    def call(
        self,
        tool: str,
        caller_id: str,
        role: str,
        args: dict[str, Any],
        expected_ok: bool = True,
    ) -> None:
        with self.client.post(
            f"/tools/{tool}",
            json={"caller_id": caller_id, "role": role, "args": args},
            name=f"/tools/{tool}",
            catch_response=True,
        ) as response:
            body = response.json()
            valid = (
                isinstance(body, dict)
                and body.get("ok") is expected_ok
                and (
                    "data" in body
                    if expected_ok
                    else body.get("error", {}).get("code") == "forbidden"
                )
            )
            if not valid:
                response.failure(f"unexpected envelope: {body}")

    @task(16)
    def list_students(self) -> None:
        self.call("list_students", "P001", "parent", {})

    @task(16)
    def get_roadmap(self) -> None:
        self.call("get_roadmap", "P001", "parent", {"student_id": "ST001"})

    @task(16)
    def list_sessions(self) -> None:
        self.call(
            "list_sessions",
            "P001",
            "parent",
            {"student_id": "ST001", "status": "upcoming"},
        )

    @task(16)
    def get_progress(self) -> None:
        self.call("get_progress", "P001", "parent", {"student_id": "ST001"})

    @task(16)
    def search_faqs(self) -> None:
        self.call("search_faqs", "P001", "parent", {"query": "refund policy"})

    @task(10)
    def forbidden_cross_family_read(self) -> None:
        self.call(
            "get_roadmap",
            "P001",
            "parent",
            {"student_id": "ST003"},
            expected_ok=False,
        )

    @task(10)
    def write_feedback(self) -> None:
        self.call(
            "log_feedback",
            "ST010",
            "teen",
            {"student_id": "ST010", "text": "The workshop moved too quickly."},
        )
