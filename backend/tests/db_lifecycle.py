"""Shared test-database lifecycle helpers for integration/contract fixtures.

Assumes ``tests/conftest.py`` has already repointed ``DATABASE_URL`` to the
``*_test`` database before any ``app`` module was imported.
"""

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import make_url

from tests.conftest import TEST_DATABASE_URL

_BACKEND_DIR = Path(__file__).resolve().parents[1]


async def ensure_database() -> None:
    """Create the test database if missing (connects to the ``postgres`` db)."""
    import asyncpg

    asyncpg_any: Any = asyncpg
    url = make_url(TEST_DATABASE_URL)
    database = url.database
    assert database is not None
    admin_url = url.set(database="postgres")
    plain = admin_url.render_as_string(hide_password=False).replace(
        "postgresql+asyncpg://", "postgresql://"
    )
    conn: Any = await asyncpg_any.connect(plain)
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", database)
        if not exists:
            await conn.execute(f'CREATE DATABASE "{database}"')
    finally:
        await conn.close()


async def migrate_database() -> None:
    """Run ``alembic upgrade head`` against the test database once."""
    env = dict(os.environ)
    env["DATABASE_URL"] = TEST_DATABASE_URL
    result = await asyncio.to_thread(
        subprocess.run,
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=_BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"alembic upgrade head failed:\n{result.stderr}\n{result.stdout}")


async def truncate_all_tables() -> None:
    """Empty every public table except alembic_version for a clean slate."""
    from app.db.session import async_session_factory

    async with async_session_factory() as session, session.begin():
        result = await session.execute(
            text(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public' "
                "AND tablename != 'alembic_version'"
            )
        )
        tables = [row[0] for row in result]
        if tables:
            quoted = ", ".join(f'"{name}"' for name in tables)
            await session.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))


async def prepare_database() -> None:
    """Full one-shot preparation: create → migrate → truncate."""
    await ensure_database()
    await migrate_database()
    await truncate_all_tables()
