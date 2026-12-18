from collections.abc import Iterator

import pytest
from app.main import app
from app.store import get_store
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def reset_service_state() -> Iterator[None]:
    """Give every test a pristine dataset and action log."""
    get_store().reset()
    yield


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Provide an HTTP client for application tests."""
    with TestClient(app) as test_client:
        yield test_client
