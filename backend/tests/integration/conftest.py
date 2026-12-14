"""Integration fixtures: dedicated test database lifecycle (session-scoped)."""

from collections.abc import AsyncIterator

import pytest_asyncio

from tests.db_lifecycle import prepare_database


@pytest_asyncio.fixture(scope="session", autouse=True)
async def prepare_test_database() -> AsyncIterator[None]:
    """Ensure the test database exists, is migrated, and starts empty."""
    await prepare_database()
    yield
