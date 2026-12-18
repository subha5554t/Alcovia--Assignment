"""Real-process smoke test for every public endpoint and tool."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = ""


def free_port() -> int:
    """Return an available localhost port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))
        return int(server.getsockname()[1])


def request(
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    timeout: float = 5.0,
) -> tuple[int, dict[str, Any]]:
    """Call the local service and decode its JSON response."""
    data = None if body is None else json.dumps(body).encode("utf-8")
    request_object = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        method=method,
        headers={"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request_object, timeout=timeout) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def wait_until_ready(process: subprocess.Popen[bytes]) -> None:
    """Wait for the real server to report healthy."""
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("the smoke-test server exited during startup")
        try:
            status, body = request("GET", "/health", timeout=1)
            if status == 200 and body == {"ok": True}:
                return
        except (OSError, urllib.error.URLError, json.JSONDecodeError):
            pass
        time.sleep(0.1)
    raise RuntimeError("the smoke-test server did not become ready")


def call_tool(tool: str, caller_id: str, role: str, **args: Any) -> None:
    """Call one tool and require a successful envelope."""
    status, body = request(
        "POST",
        f"/tools/{tool}",
        {
            "caller_id": caller_id,
            "role": role,
            "args": args,
        },
    )
    if status != 200 or body.get("ok") is not True or "data" not in body:
        raise RuntimeError(f"smoke call failed for {tool}: {body}")


def main() -> None:
    """Boot the service and exercise every endpoint."""
    global BASE_URL
    port = free_port()
    BASE_URL = f"http://127.0.0.1:{port}"
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--workers",
            "1",
        ],
        cwd=ROOT,
    )
    try:
        wait_until_ready(process)
        status, health = request("GET", "/health")
        if status != 200 or health != {"ok": True}:
            raise RuntimeError(f"health check failed: {health}")
        status, tools = request("GET", "/tools")
        if status != 200 or len(tools.get("tools", [])) != 8:
            raise RuntimeError(f"tool discovery failed: {tools}")

        call_tool("list_students", "P001", "parent")
        call_tool("get_roadmap", "ST001", "teen", student_id="ST001")
        call_tool(
            "list_sessions",
            "ST001",
            "teen",
            student_id="ST001",
            status="upcoming",
        )
        call_tool("get_progress", "P001", "parent", student_id="ST001")
        call_tool("search_faqs", "ST001", "teen", query="mentor session")
        call_tool(
            "reschedule_session",
            "P014",
            "parent",
            session_id="S005",
            new_datetime="2026-12-28T17:30:00+05:30",
        )
        call_tool(
            "escalate_to_coach",
            "P009",
            "parent",
            student_id="ST009",
            reason="mentor_change",
            summary="Review mentor timing",
        )
        call_tool(
            "log_feedback",
            "ST010",
            "teen",
            student_id="ST010",
            text="The workshop was too fast.",
        )
        status, reset = request("POST", "/reset")
        if status != 200 or reset != {"ok": True}:
            raise RuntimeError(f"reset failed: {reset}")
        status, final_health = request("GET", "/health")
        if status != 200 or final_health != {"ok": True}:
            raise RuntimeError(f"final health check failed: {final_health}")
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
    print("smoke test passed: health, tools, 8 tools, reset")


if __name__ == "__main__":
    main()
