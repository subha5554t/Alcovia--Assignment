"""Cross-platform task runner for the Alcovia service."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import venv
from collections.abc import Callable
from pathlib import Path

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


def load() -> None:
    """Run the headless Locust workload."""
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
        "http://127.0.0.1:8000",
    )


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
