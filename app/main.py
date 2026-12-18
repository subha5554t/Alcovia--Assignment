"""FastAPI application entry point."""

from fastapi import FastAPI

app = FastAPI(title="Alcovia Assistant Tools", version="0.1.0")


@app.get("/health")
def health() -> dict[str, bool]:
    """Report that the service is ready to accept tool calls."""
    return {"ok": True}
