"""Central authorization and visibility policy for every tool."""

from __future__ import annotations

from dataclasses import dataclass

from app.errors import Forbidden
from app.models import Faq, Role, Student, normalize_identifier
from app.store import StoreState

IDENTITY_FORBIDDEN_MESSAGE = "The caller identity or role is not authorized."
RESOURCE_FORBIDDEN_MESSAGE = (
    "You do not have access to the requested student or record."
)


@dataclass(frozen=True)
class Caller:
    """A resolved authenticated caller."""

    caller_id: str
    role: Role


def resolve_caller(state: StoreState, caller_id: str, role: Role) -> Caller:
    """Resolve an identity and verify that the supplied role is genuine."""
    normalized_id = normalize_identifier(caller_id)
    identity_exists = (
        (role == "teen" and normalized_id in state.students)
        or (role == "parent" and normalized_id in state.parents)
        or (role == "coach" and normalized_id in state.coaches)
    )
    if not identity_exists:
        raise Forbidden(IDENTITY_FORBIDDEN_MESSAGE)
    return Caller(caller_id=normalized_id, role=role)


def can_access_student(state: StoreState, caller: Caller, student_id: str) -> bool:
    """Return whether the caller is linked to the student in both source files."""
    normalized_student_id = normalize_identifier(student_id)
    student = state.students.get(normalized_student_id)
    if student is None:
        return False
    if caller.role == "teen":
        return caller.caller_id == normalized_student_id
    if caller.role == "parent":
        parent = state.parents.get(caller.caller_id)
        return (
            parent is not None
            and normalized_student_id in parent.student_ids
            and caller.caller_id in student.parent_ids
        )
    coach = state.coaches.get(caller.caller_id)
    return (
        coach is not None
        and normalized_student_id in coach.student_ids
        and student.coach_id == caller.caller_id
    )


def require_access(state: StoreState, caller: Caller, student_id: str) -> None:
    """Raise one generic refusal for unknown and unauthorized student IDs."""
    if not can_access_student(state, caller, student_id):
        raise Forbidden(RESOURCE_FORBIDDEN_MESSAGE)


def scoped_students(state: StoreState, caller: Caller) -> list[Student]:
    """Return authorized students in stable source order."""
    return [
        student
        for student in state.students.values()
        if can_access_student(state, caller, student.student_id)
    ]


def require_session_access(state: StoreState, caller: Caller, session_id: str) -> str:
    """Require a visible session and return its student ID."""
    normalized_session_id = normalize_identifier(session_id)
    session = state.sessions.get(normalized_session_id)
    if session is None:
        raise Forbidden(RESOURCE_FORBIDDEN_MESSAGE)
    require_access(state, caller, session.student_id)
    return session.student_id


def can_view_internal(caller: Caller) -> bool:
    """Return whether the caller may see coach-only operational content."""
    return caller.role == "coach"


def visible_faqs(state: StoreState, caller: Caller) -> list[Faq]:
    """Return FAQs allowed for the caller's audience."""
    return [
        faq for faq in state.faqs if faq.audience == "all" or can_view_internal(caller)
    ]


def can_reschedule(caller: Caller) -> bool:
    """Return whether the caller role may reschedule a family session."""
    return caller.role in {"teen", "parent"}


def can_escalate(caller: Caller) -> bool:
    """Return whether the caller role may create a coach task."""
    return caller.role in {"teen", "parent"}


def can_log_feedback(caller: Caller) -> bool:
    """Return whether the caller role may submit feedback."""
    return caller.role in {"teen", "parent", "coach"}


def require_reschedule_access(
    state: StoreState, caller: Caller, student_id: str
) -> None:
    """Require student access and reschedule permission."""
    require_access(state, caller, student_id)
    if not can_reschedule(caller):
        raise Forbidden("This role cannot reschedule sessions.")


def require_escalate_access(state: StoreState, caller: Caller, student_id: str) -> None:
    """Require student access and escalation permission."""
    require_access(state, caller, student_id)
    if not can_escalate(caller):
        raise Forbidden("This role cannot escalate to a coach.")


def require_feedback_access(state: StoreState, caller: Caller, student_id: str) -> None:
    """Require student access; every valid role may submit feedback."""
    require_access(state, caller, student_id)
