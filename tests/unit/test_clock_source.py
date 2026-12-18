from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[2] / "app"
FORBIDDEN_CLOCK_CALLS = (
    "datetime.now(",
    "date.today(",
    "time.time(",
    "datetime.utcnow(",
)


def test_application_never_uses_the_system_clock() -> None:
    violations: list[str] = []

    for path in APP_DIR.rglob("*.py"):
        if path.name == "clock.py":
            continue
        source = path.read_text(encoding="utf-8")
        for forbidden in FORBIDDEN_CLOCK_CALLS:
            if forbidden in source:
                violations.append(f"{path.relative_to(APP_DIR)}: {forbidden}")

    assert violations == []
