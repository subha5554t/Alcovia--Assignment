"""Pydantic models for source data and persisted action records."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

Role = Literal["teen", "parent", "coach"]
SessionStatus = Literal["scheduled", "completed", "cancelled"]
SessionType = Literal["mentor_1on1"]
MilestoneStatus = Literal["done", "in_progress", "not_started"]
FaqAudience = Literal["all", "internal"]


def normalize_identifier(value: str) -> str:
    """Normalize ASCII identifiers without folding Unicode lookalikes."""
    stripped = value.strip()
    return stripped.upper() if stripped.isascii() else stripped


class SourceModel(BaseModel):
    """Base model for the provided JSON records."""

    model_config = ConfigDict(extra="forbid")


class MetaData(SourceModel):
    now: datetime
    timezone: str
    note: str

    @field_validator("now")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("now must include a timezone offset")
        return value


class Student(SourceModel):
    student_id: str
    name: str
    grade: int
    coach_id: str
    parent_ids: list[str]
    status: Literal["active", "paused"]
    joined_on: date
    phone: str

    @field_validator("student_id", "coach_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)

    @field_validator("parent_ids")
    @classmethod
    def normalize_ids(cls, values: list[str]) -> list[str]:
        return [normalize_identifier(value) for value in values]


class Parent(SourceModel):
    parent_id: str
    name: str
    student_ids: list[str]
    phone: str
    email: str

    @field_validator("parent_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)

    @field_validator("student_ids")
    @classmethod
    def normalize_ids(cls, values: list[str]) -> list[str]:
        return [normalize_identifier(value) for value in values]


class Coach(SourceModel):
    coach_id: str
    name: str
    email: str
    student_ids: list[str]

    @field_validator("coach_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)

    @field_validator("student_ids")
    @classmethod
    def normalize_ids(cls, values: list[str]) -> list[str]:
        return [normalize_identifier(value) for value in values]


class Milestone(SourceModel):
    milestone_id: str
    title: str
    status: MilestoneStatus
    due_date: date

    @field_validator("milestone_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)


class Goal(SourceModel):
    goal_id: str
    title: str
    milestones: list[Milestone]

    @field_validator("goal_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)


class Roadmap(SourceModel):
    student_id: str
    updated_at: date
    goals: list[Goal]

    @field_validator("student_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)


class Session(SourceModel):
    session_id: str
    student_id: str
    mentor_id: str
    mentor_name: str
    type: SessionType
    start: datetime
    duration_min: int
    status: SessionStatus
    internal_note: str | None
    summary_for_family: str | None

    @field_validator("session_id", "student_id", "mentor_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)

    @field_validator("start")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("session start must include a timezone offset")
        return value


class ProgressLog(SourceModel):
    log_id: str
    student_id: str
    date: str
    text: str
    logged_by: str

    @field_validator("log_id", "student_id", "logged_by")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)


class Faq(SourceModel):
    faq_id: str
    question: str
    answer: str
    category: str
    updated_at: date
    audience: FaqAudience

    @field_validator("faq_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)


class EscalationTask(SourceModel):
    task_id: str
    student_id: str
    coach_id: str
    reason: str
    summary: str

    @field_validator("task_id", "student_id", "coach_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)


class FeedbackRecord(SourceModel):
    feedback_id: str
    student_id: str
    text: str

    @field_validator("feedback_id", "student_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return normalize_identifier(value)
