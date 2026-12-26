"""Shared pytest fixtures using an isolated temp SQLite database and disabled background simulator."""

import os
import tempfile

# Configure isolated test environment BEFORE importing app modules
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp_db.name}"
os.environ["DATABASE_SYNC_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["REDIS_URL"] = ""  # Force deterministic in-memory fallback in unit tests
os.environ["DEMO_SIMULATOR_ENABLED"] = "false"
os.environ["RUN_COMMENTARY_WORKER"] = "false"
os.environ["AI_PROVIDER"] = "mock"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-at-least-32-characters-long"
os.environ["ADMIN_EMAIL"] = "admin@krikbuzz.test"
os.environ["ADMIN_PASSWORD"] = "AdminPass123!"
os.environ["ADMIN_NAME"] = "Test Admin"

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.core.redis_client import redis_manager
from app.database.base import Base
from app.database.session import AsyncSessionLocal, engine
from app.main import app
from app.services.auth_service import seed_admin_user
from app.services.ball_service import ensure_demo_match


@pytest_asyncio.fixture(autouse=True)
async def clean_db():
    """Reset database schema and in-memory rate limits before every test."""
    redis_manager.reset_memory_limits()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        await seed_admin_user(db)
        await ensure_demo_match(db)
    yield


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def sync_client():
    with TestClient(app) as tc:
        yield tc


@pytest_asyncio.fixture
async def db_session():
    async with AsyncSessionLocal() as session:
        yield session
