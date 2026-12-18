"""Shared guidance appended to every model-facing tool description."""

ERROR_RECOVERY = (
    "Error recovery: forbidden means the target is outside the caller's scope or "
    "the requested action is not permitted or safe, so do not retry or request "
    "another student's data; not_found means the requested authorized record does not "
    "exist, so do not invent one; invalid_request means the arguments must be "
    "corrected; needs_clarification means ask the user for a precise value and never "
    "guess."
)
