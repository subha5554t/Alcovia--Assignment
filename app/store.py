"""In-memory data store with deterministic reset and atomic action logging."""

from __future__ import annotations

import copy
import json
import os
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from app.clock import ReferenceClock
from app.models import (
    Coach,
    EscalationTask,
    Faq,
    FeedbackRecord,
    Parent,
    ProgressLog,
    Roadmap,
    Session,
    Student,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
ACTION_LOG_PATH = ROOT_DIR / "actions_log.jsonl"

ModelT = TypeVar("ModelT", bound=BaseModel)


class DataIntegrityError(RuntimeError):
    """Raised when source records cannot be loaded without guessing."""


@dataclass
class StoreState:
    """All mutable and indexed source data used by the service."""

    students: dict[str, Student]
    parents: dict[str, Parent]
    coaches: dict[str, Coach]
    roadmaps: dict[str, Roadmap]
    sessions: dict[str, Session]
    progress_logs: list[ProgressLog]
    faqs: list[Faq]
    tasks: list[EscalationTask] = field(default_factory=list)
    feedback: list[FeedbackRecord] = field(default_factory=list)
    next_task_number: int = 1
    next_feedback_number: int = 1


class Store:
    """Own source data, mutation state, and the append-only action log."""

    def __init__(
        self,
        data_dir: Path = DATA_DIR,
        action_log_path: Path = ACTION_LOG_PATH,
        clock: ReferenceClock | None = None,
    ) -> None:
        self._data_dir = data_dir
        self._action_log_path = action_log_path
        self._clock = clock or ReferenceClock(data_dir / "meta.json")
        self._lock = threading.RLock()
        self._state = self._load_state()

    @property
    def action_log_path(self) -> Path:
        """Return the path of the runtime action log."""
        return self._action_log_path

    def now(self) -> datetime:
        """Return the fixed reference time used for business decisions."""
        return self._clock.now()

    def read_state(self) -> StoreState:
        """Return the current state under the store lock."""
        with self._lock:
            return self._state

    def reset(self) -> None:
        """Restore pristine source data and clear the action log."""
        pristine = self._load_state()
        with self._lock:
            self._clear_action_log()
            self._state = pristine

    def apply_action(
        self,
        *,
        caller_id: str,
        role: str,
        tool: str,
        args: dict[str, Any],
        mutation: Callable[[StoreState], dict[str, Any]],
    ) -> dict[str, Any]:
        """Apply one action and append its log record as a single locked unit."""
        with self._lock:
            draft = copy.deepcopy(self._state)
            result = mutation(draft)
            log_entry = {
                "caller_id": caller_id,
                "role": role,
                "tool": tool,
                "args": args,
                "result": result,
                "timestamp": self._clock.now().isoformat(),
            }
            self._append_log(log_entry)
            self._state = draft
            return result

    def _load_state(self) -> StoreState:
        students = self._index_unique(
            self._load_models("students.json", Student), "student_id"
        )
        parents = self._index_unique(
            self._load_models("parents.json", Parent), "parent_id"
        )
        coaches = self._index_unique(
            self._load_models("coaches.json", Coach), "coach_id"
        )
        roadmaps = self._index_unique(
            self._load_models("roadmaps.json", Roadmap), "student_id"
        )
        sessions = self._index_sessions(
            self._load_models("sessions.json", Session), "session_id"
        )
        progress_logs = self._load_models("progress_logs.json", ProgressLog)
        self._require_unique(progress_logs, "log_id")
        faqs = self._load_models("faqs.json", Faq)
        self._require_unique(faqs, "faq_id")
        return StoreState(
            students=students,
            parents=parents,
            coaches=coaches,
            roadmaps=roadmaps,
            sessions=sessions,
            progress_logs=progress_logs,
            faqs=faqs,
        )

    def _load_models(self, filename: str, model: type[ModelT]) -> list[ModelT]:
        path = self._data_dir / filename
        raw_records = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw_records, list):
            raise DataIntegrityError(f"{filename} must contain a JSON array")
        return [model.model_validate(record) for record in raw_records]

    def _index_unique(self, records: list[ModelT], key: str) -> dict[str, ModelT]:
        indexed: dict[str, ModelT] = {}
        for record in records:
            identifier = str(getattr(record, key))
            if identifier in indexed:
                raise DataIntegrityError(f"duplicate {key}: {identifier}")
            indexed[identifier] = record
        return indexed

    def _index_sessions(self, records: list[Session], key: str) -> dict[str, Session]:
        indexed: dict[str, Session] = {}
        for record in records:
            identifier = getattr(record, key)
            existing = indexed.get(identifier)
            if existing is None:
                indexed[identifier] = record
                continue
            if existing.model_dump(mode="json") != record.model_dump(mode="json"):
                raise DataIntegrityError(f"conflicting duplicate {key}: {identifier}")
        return indexed

    def _require_unique(self, records: list[ModelT], key: str) -> None:
        identifiers = [str(getattr(record, key)) for record in records]
        if len(identifiers) != len(set(identifiers)):
            raise DataIntegrityError(f"duplicate {key}")

    def _clear_action_log(self) -> None:
        self._action_log_path.parent.mkdir(parents=True, exist_ok=True)
        self._action_log_path.write_text("", encoding="utf-8")

    def _append_log(self, entry: dict[str, Any]) -> None:
        line = json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n"
        self._action_log_path.parent.mkdir(parents=True, exist_ok=True)
        previous_size = (
            self._action_log_path.stat().st_size
            if self._action_log_path.exists()
            else 0
        )
        try:
            with self._action_log_path.open("a", encoding="utf-8", newline="\n") as log:
                log.write(line)
                log.flush()
                os.fsync(log.fileno())
        except OSError:
            try:
                with self._action_log_path.open("r+b") as log:
                    log.truncate(previous_size)
            except OSError as rollback_error:
                raise RuntimeError(
                    "could not roll back a failed action log append"
                ) from rollback_error
            raise


@lru_cache(maxsize=1)
def get_store() -> Store:
    """Return the process-wide store used by the HTTP application."""
    return Store()
