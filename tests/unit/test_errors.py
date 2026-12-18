import pytest
from app.errors import (
    Forbidden,
    InvalidRequest,
    NeedsClarification,
    NotFound,
    ToolError,
    error_payload,
)


@pytest.mark.parametrize(
    ("error_type", "expected_code"),
    [
        (Forbidden, "forbidden"),
        (NotFound, "not_found"),
        (InvalidRequest, "invalid_request"),
        (NeedsClarification, "needs_clarification"),
    ],
)
def test_typed_errors_expose_stable_codes(
    error_type: type[ToolError], expected_code: str
) -> None:
    error = error_type("safe message")

    assert error.code == expected_code
    assert error.message == "safe message"
    assert str(error) == "safe message"


def test_error_payload_uses_the_public_envelope() -> None:
    payload = error_payload(InvalidRequest("bad date"))

    assert payload == {
        "ok": False,
        "error": {"code": "invalid_request", "message": "bad date"},
    }
