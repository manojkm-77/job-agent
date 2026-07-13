"""Shared pytest fixtures."""
from __future__ import annotations

import pytest_asyncio

from jobagent.database import session as db_session


@pytest_asyncio.fixture
async def db():
    """Provide an isolated in-memory SQLite database per test.

    Resets the engine/sessionmaker module globals so each test gets a fresh,
    fully-created schema, and disposes it afterwards.
    """
    # Force a fresh in-memory engine independent of .env DATABASE_URL.
    await db_session.dispose_db()
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    db_session._engine = engine
    db_session._sessionmaker = async_sessionmaker(
        bind=engine, expire_on_commit=False
    )
    await db_session.init_db()
    try:
        yield db_session
    finally:
        await db_session.dispose_db()
