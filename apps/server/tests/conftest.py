import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def uds_client():
    """Model Uvicorn's explicit AF_UNIX addresses without changing the application."""
    def make_client(app):
        async def proxy(scope, receive, send):
            if scope["type"] == "http":
                scope = dict(scope, client=None, server=None)
            await app(scope, receive, send)

        return TestClient(proxy)

    return make_client
