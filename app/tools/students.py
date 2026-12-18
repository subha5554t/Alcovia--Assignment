"""The list_students tool."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from app.policy import Caller, scoped_students
from app.registry import ToolDefinition
from app.store import Store
from app.tools.descriptions import ERROR_RECOVERY
from app.tools.validation import parse_args


class ListStudentsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    name: StrictStr | None = Field(default=None, max_length=100)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("name cannot be blank")
        return stripped


def _normalized_name(value: str) -> str:
    """Collapse whitespace and case for matching while preserving source output."""
    return " ".join(value.split()).casefold()


def list_students(store: Store, caller: Caller, args: dict[str, Any]) -> dict[str, Any]:
    """List only students visible to the caller."""
    parsed = parse_args(ListStudentsArgs, args)
    students = scoped_students(store.read_state(), caller)
    if parsed.name is not None:
        query = _normalized_name(parsed.name)
        students = [
            student for student in students if query in _normalized_name(student.name)
        ]
    return {
        "students": [
            {
                "student_id": student.student_id,
                "name": student.name,
                "grade": student.grade,
                "coach_id": student.coach_id,
                "status": student.status,
            }
            for student in students
        ]
    }


TOOL = ToolDefinition(
    name="list_students",
    description=(
        "List the students the authenticated caller can act for. Use this first when "
        "the correct student_id is unknown or when the user asks which students they "
        "can access. Do not use it to bypass student-scoped access. Pass an optional "
        "partial name to filter; matching is case-insensitive and occurs after access "
        "scoping. The result may contain multiple students; ask the user to choose if "
        "several match. " + ERROR_RECOVERY
    ),
    args_model=ListStudentsArgs,
    handler=list_students,
)
