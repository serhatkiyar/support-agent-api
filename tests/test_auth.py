from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.database import get_db
from app.main import app


@pytest.fixture
def mock_db_override():
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_session = AsyncMock()
    mock_session.execute.return_value = mock_result

    async def _override():
        yield mock_session

    app.dependency_overrides[get_db] = _override
    yield
    app.dependency_overrides.clear()


async def test_documents_requires_admin_key(mock_db_override):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/documents/")
    assert res.status_code == 401


async def test_documents_rejects_wrong_admin_key(mock_db_override):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/documents/", headers={"X-Admin-Key": "wrong-key"})
    assert res.status_code == 401


async def test_documents_accepts_valid_admin_key(mock_db_override):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get(
            "/documents/", headers={"X-Admin-Key": settings.ADMIN_API_KEY}
        )
    assert res.status_code == 200
    assert res.json() == []
