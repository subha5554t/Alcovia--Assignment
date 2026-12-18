"""FastAPI application entry point and safe error mapping."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import router
from app.errors import InvalidRequest, ToolError, error_payload

logger = logging.getLogger(__name__)

app = FastAPI(title="Alcovia Assistant Tools", version="0.1.0")
app.include_router(router)


@app.exception_handler(ToolError)
async def handle_tool_error(_request: Request, error: ToolError) -> JSONResponse:
    """Map known tool errors to the public HTTP 200 error envelope."""
    return JSONResponse(status_code=200, content=error_payload(error))


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    _request: Request, _error: RequestValidationError
) -> JSONResponse:
    """Map malformed requests to a stable error envelope."""
    error = InvalidRequest("The request body is invalid.")
    return JSONResponse(status_code=200, content=error_payload(error))


@app.exception_handler(Exception)
async def handle_unexpected_error(_request: Request, error: Exception) -> JSONResponse:
    """Return a safe generic response without request data or a stack trace."""
    logger.error("Unhandled service error: %s", type(error).__name__)
    safe_error = InvalidRequest("The request could not be processed.")
    return JSONResponse(status_code=200, content=error_payload(safe_error))
