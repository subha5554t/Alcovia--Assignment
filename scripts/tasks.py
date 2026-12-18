"""Cross-platform task runner for the Alcovia service."""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import venv
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
VENV_DIR = ROOT / ".venv"
RUN_TARGETS = ("app", "tests", "loadtests")


def _venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def _python() -> Path:
    return _venv_python() if _venv_python().exists() else Path(sys.executable)


def _run(command: list[str]) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def _module(module: str, *arguments: str) -> None:
    _run([str(_python()), "-m", module, *arguments])


def install() -> None:
    """Create a local environment and install all locked dependencies."""
    if not VENV_DIR.exists():
        print(f"Creating virtual environment at {VENV_DIR}", flush=True)
        venv.EnvBuilder(with_pip=True, clear=False).create(VENV_DIR)
    _run([str(_venv_python()), "-m", "pip", "install", "--upgrade", "pip"])
    _run(
        [
            str(_venv_python()),
            "-m",
            "pip",
            "install",
            "-r",
            str(ROOT / "requirements-dev.txt"),
        ]
    )


def run() -> None:
    """Start the HTTP service with one worker."""
    _module(
        "uvicorn",
        "app.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--workers",
        "1",
    )


def test() -> None:
    """Run the test suite without coverage enforcement."""
    _module("pytest", "-q")


def lint() -> None:
    """Run static lint checks."""
    _module("ruff", "check", ".")


def format_code() -> None:
    """Format all supported Python files."""
    _module("ruff", "format", ".")


def typecheck() -> None:
    """Type-check the application package."""
    _module("mypy", "app")


def compile_code() -> None:
    """Compile application, test, and load-test Python files."""
    existing = [
        str(ROOT / target) for target in RUN_TARGETS if (ROOT / target).exists()
    ]
    _run([str(_python()), "-m", "compileall", "-q", *existing])


def smoke() -> None:
    """Run the real-server smoke test."""
    _run([str(_python()), str(ROOT / "tests" / "smoke_test.py")])


def _free_port() -> int:
    """Return an available localhost port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))
        return int(server.getsockname()[1])


def _http_json(
    url: str,
    *,
    method: str = "GET",
    timeout: float = 5.0,
) -> tuple[int, dict[str, Any]]:
    """Call a local JSON endpoint and return its status and decoded body."""
    data = b"{}" if method == "POST" else None
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def _wait_until_ready(process: subprocess.Popen[bytes], base_url: str) -> None:
    """Wait until the load-test server reports healthy."""
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("the load-test server exited during startup")
        try:
            status, body = _http_json(f"{base_url}/health", timeout=1)
            if status == 200 and body == {"ok": True}:
                return
        except (OSError, urllib.error.URLError, json.JSONDecodeError):
            pass
        time.sleep(0.1)
    raise RuntimeError("the load-test server did not become ready")


def _reset_and_check(base_url: str) -> None:
    """Reset service state and verify that the service remains healthy."""
    status, body = _http_json(f"{base_url}/reset", method="POST")
    if status != 200 or body != {"ok": True}:
        raise RuntimeError(f"post-load reset failed: {body}")
    status, body = _http_json(f"{base_url}/health")
    if status != 200 or body != {"ok": True}:
        raise RuntimeError(f"post-load health check failed: {body}")


def _check_load_targets(metrics_path: Path) -> None:
    """Require zero failures and the documented latency targets."""
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    failures = int(metrics["failures"])
    p95 = float(metrics["p95_ms"])
    p99 = float(metrics["p99_ms"])
    if failures != 0:
        raise RuntimeError(f"load test produced {failures} unexpected failures")
    if p95 >= 200:
        raise RuntimeError(f"load-test p95 was {p95:.2f} ms; expected below 200 ms")
    if p99 >= 500:
        raise RuntimeError(f"load-test p99 was {p99:.2f} ms; expected below 500 ms")
    print(
        f"load targets passed: failures={failures}, p95={p95:.2f} ms, p99={p99:.2f} ms"
    )


def load() -> None:
    """Run the headless Locust workload against a disposable local server."""
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    report_dir = ROOT / "loadtests" / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = report_dir / "load_metrics.json"
    server = subprocess.Popen(
        [
            str(_python()),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--workers",
            "1",
            "--log-level",
            "warning",
        ],
        cwd=ROOT,
    )
    try:
        _wait_until_ready(server, base_url)
        _reset_and_check(base_url)
        metrics_path.unlink(missing_ok=True)
        try:
            _module(
                "locust",
                "-f",
                str(ROOT / "loadtests" / "locustfile.py"),
                "--headless",
                "--users",
                "50",
                "--spawn-rate",
                "10",
                "--run-time",
                "60s",
                "--host",
                base_url,
                "--only-summary",
                "--loglevel",
                "WARNING",
            )
        finally:
            _reset_and_check(base_url)
        _check_load_targets(metrics_path)
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)


def check() -> None:
    """Run every required quality gate in order."""
    _module("ruff", "format", "--check", ".")
    _module("ruff", "check", ".")
    _module("mypy", "app")
    compile_code()
    _module(
        "pytest",
        "-q",
        "--cov=app",
        "--cov-report=term-missing",
        "--cov-fail-under=90",
    )


def _commands() -> dict[str, Callable[[], None]]:
    return {
        "install": install,
        "run": run,
        "test": test,
        "lint": lint,
        "format": format_code,
        "typecheck": typecheck,
        "compile": compile_code,
        "smoke": smoke,
        "load": load,
        "check": check,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=sorted(_commands()))
    args = parser.parse_args()
    _commands()[args.command]()


if __name__ == "__main__":
    main()
