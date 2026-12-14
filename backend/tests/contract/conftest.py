"""Contract fixtures: contract tests may hit the API, so they need the same
session-scoped test database preparation as integration tests."""

from collections.abc import AsyncIterator

import pytest_asyncio

from tests.db_lifecycle import prepare_database


@pytest_asyncio.fixture(scope="session", autouse=True)
async def prepare_test_database() -> AsyncIterator[None]:
    await prepare_database()
    yield
