import copy
from pathlib import Path

import pytest
from app.errors import Forbidden
from app.models import Role
from app.policy import (
    Caller,
    can_access_student,
    can_escalate,
    can_log_feedback,
    can_reschedule,
    can_view_internal,
    require_access,
    require_escalate_access,
    require_feedback_access,
    require_reschedule_access,
    require_session_access,
    resolve_caller,
    scoped_students,
)
from app.store import Store, StoreState

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture
def state(tmp_path: Path) -> StoreState:
    store = Store(data_dir=DATA_DIR, action_log_path=tmp_path / "actions_log.jsonl")
    return store.read_state()


@pytest.mark.parametrize(
    ("caller_id", "role"),
    [
        ("st001", "teen"),
        ("p001", "parent"),
        ("c01", "coach"),
    ],
)
def test_resolve_caller_accepts_a_genuine_identity(
    state: StoreState, caller_id: str, role: Role
) -> None:
    caller = resolve_caller(state, caller_id, role)

    assert caller == Caller(caller_id=caller_id.upper(), role=role)


@pytest.mark.parametrize(
    ("caller_id", "role"),
    [
        ("UNKNOWN", "teen"),
        ("P001", "coach"),
        ("ST001", "parent"),
        ("C01", "teen"),
    ],
)
def test_resolve_caller_rejects_unknown_or_spoofed_identity(
    state: StoreState, caller_id: str, role: Role
) -> None:
    with pytest.raises(Forbidden, match="identity or role"):
        resolve_caller(state, caller_id, role)


@pytest.mark.parametrize(
    ("caller", "student_id", "expected"),
    [
        (Caller("ST001", "teen"), "ST001", True),
        (Caller("ST001", "teen"), "st002", False),
        (Caller("ST001", "teen"), "ST999", False),
        (Caller("P001", "parent"), "ST001", True),
        (Caller("P001", "parent"), "ST002", False),
        (Caller("P001", "parent"), "ST999", False),
        (Caller("P004", "parent"), "ST005", True),
        (Caller("P004", "parent"), "ST006", True),
        (Caller("P006", "parent"), "ST008", True),
        (Caller("P007", "parent"), "ST008", True),
        (Caller("C01", "coach"), "ST001", True),
        (Caller("C01", "coach"), "ST003", False),
        (Caller("C01", "coach"), "ST999", False),
    ],
)
def test_student_access_matrix(
    state, caller: Caller, student_id: str, expected: bool
) -> None:
    assert can_access_student(state, caller, student_id) is expected


def test_one_sided_parent_link_is_not_enough(state) -> None:
    changed = copy.deepcopy(state)
    changed.parents["P001"].student_ids = ["ST999"]

    assert can_access_student(changed, Caller("P001", "parent"), "ST001") is False


def test_require_access_uses_one_generic_refusal(state) -> None:
    with pytest.raises(Forbidden, match="do not have access"):
        require_access(state, Caller("P001", "parent"), "ST002")
    with pytest.raises(Forbidden, match="do not have access"):
        require_access(state, Caller("P001", "parent"), "ST999")


def test_scoped_students_returns_only_authorized_students_in_source_order(
    state,
) -> None:
    assert [
        student.student_id
        for student in scoped_students(state, Caller("ST001", "teen"))
    ] == ["ST001"]
    assert [
        student.student_id
        for student in scoped_students(state, Caller("P004", "parent"))
    ] == [
        "ST005",
        "ST006",
    ]
    assert [
        student.student_id
        for student in scoped_students(state, Caller("P006", "parent"))
    ] == ["ST008"]
    assert [
        student.student_id for student in scoped_students(state, Caller("C01", "coach"))
    ] == ["ST001", "ST002", "ST005", "ST008", "ST012"]


def test_session_access_requires_the_linked_student(state) -> None:
    assert require_session_access(state, Caller("ST001", "teen"), "s001") == "ST001"
    with pytest.raises(Forbidden, match="do not have access"):
        require_session_access(state, Caller("ST001", "teen"), "S003")
    with pytest.raises(Forbidden, match="do not have access"):
        require_session_access(state, Caller("ST001", "teen"), "S999")


def test_internal_content_is_coach_only() -> None:
    assert can_view_internal(Caller("C01", "coach")) is True
    assert can_view_internal(Caller("ST001", "teen")) is False
    assert can_view_internal(Caller("P001", "parent")) is False


def test_action_roles_follow_the_documented_matrix() -> None:
    assert can_reschedule(Caller("ST001", "teen")) is True
    assert can_reschedule(Caller("P001", "parent")) is True
    assert can_reschedule(Caller("C01", "coach")) is False
    assert can_escalate(Caller("ST001", "teen")) is True
    assert can_escalate(Caller("P001", "parent")) is True
    assert can_escalate(Caller("C01", "coach")) is False
    assert can_log_feedback(Caller("ST001", "teen")) is True
    assert can_log_feedback(Caller("P001", "parent")) is True
    assert can_log_feedback(Caller("C01", "coach")) is True


def test_action_access_requires_both_scope_and_permission(state: StoreState) -> None:
    require_reschedule_access(state, Caller("ST001", "teen"), "ST001")
    require_escalate_access(state, Caller("ST001", "teen"), "ST001")
    require_feedback_access(state, Caller("C01", "coach"), "ST001")

    with pytest.raises(Forbidden, match="cannot reschedule"):
        require_reschedule_access(state, Caller("C01", "coach"), "ST001")
    with pytest.raises(Forbidden, match="cannot escalate"):
        require_escalate_access(state, Caller("C01", "coach"), "ST001")
