"""Root pytest configuration for backend tests.

DATABASE_URL is redirected to a dedicated ``*_test`` database BEFORE any
``app`` module is imported, so the module-level engine/session factory in
``app.db.session`` binds to the test database for the whole session.
"""

import contextlib
import os
import re
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import UUID

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.engine import make_url

_BACKEND_DIR = Path(__file__).resolve().parents[1]


def _resolve_database_url() -> str:
    explicit = os.environ.get("DATABASE_URL")
    if explicit:
        return explicit
    env_file = _BACKEND_DIR / ".env"
    if env_file.is_file():
        match = re.search(
            r"^DATABASE_URL\s*=\s*(.+)$",
            env_file.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        if match is not None:
            return match.group(1).strip().strip('"').strip("'")
    raise RuntimeError("DATABASE_URL is not set and backend/.env has no DATABASE_URL")


def _test_database_url() -> str:
    override = os.environ.get("TEST_DATABASE_URL")
    if override:
        return override
    url = make_url(_resolve_database_url())
    database = url.database or "zai_chat"
    if not database.endswith("_test"):
        database = f"{database}_test"
    # str(URL) masks the password as ***; render explicitly for real connections.
    return url.set(database=database).render_as_string(hide_password=False)


TEST_DATABASE_URL = _test_database_url()
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ.setdefault("APP_ENV", "test")

from app.capabilities.mcp_modules import ensure_mcp_modules  # noqa: E402
from app.capabilities.tools import Context7Tool, DesignReferenceTool, ToolHost  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.events import RunEventBroker, RunEventPublisher  # noqa: E402
from app.core.job_events import JobEventBroker  # noqa: E402
from app.domains.auth.wechat import get_wechat_client  # noqa: E402
from app.domains.chat.generation import (  # noqa: E402
    execute_run,
    executor,
    lifecycle,
    stream,
)
from app.domains.chat.run_dispatch import InlineRunDispatcher  # noqa: E402
from app.main import app  # noqa: E402
from tests.helpers import (  # noqa: E402
    FAKE_CREDENTIAL,
    FakeContext7Client,
    FakeDesignClient,
    FakeWechatSessionClient,
    fake_check_message_content,
    fake_stream_chat_completion,
)


def _build_dispatcher() -> InlineRunDispatcher:
    publisher = RunEventPublisher()
    app.state.context7_client = FakeContext7Client()
    tool_host = ToolHost(
        get_settings(),
        factories={
            "context7.query_docs": lambda _settings, _config: Context7Tool(
                app.state.context7_client
            ),
            "design.search_reference": lambda _settings, _config: DesignReferenceTool(
                FakeDesignClient()
            ),
        },
    )
    app.state.tool_host = tool_host

    async def _execute(run_id: UUID) -> None:
        await execute_run(run_id, tool_host.registry(), publisher)

    return InlineRunDispatcher(_execute)


@pytest_asyncio.fixture
async def client(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[httpx.AsyncClient]:
    app.dependency_overrides[get_wechat_client] = lambda: FakeWechatSessionClient()
    app.state.run_event_broker = RunEventBroker()
    app.state.job_event_broker = JobEventBroker()
    await ensure_mcp_modules()
    app.state.run_dispatcher = _build_dispatcher()
    monkeypatch.setattr(
        executor,
        "platform_default_credential",
        lambda: FAKE_CREDENTIAL,
    )
    monkeypatch.setattr(
        lifecycle,
        "platform_default_credential",
        lambda: FAKE_CREDENTIAL,
    )
    monkeypatch.setattr(
        stream,
        "stream_chat_completion",
        fake_stream_chat_completion,
    )
    monkeypatch.setattr(
        lifecycle,
        "check_message_content",
        fake_check_message_content,
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client
    app.dependency_overrides.clear()
    for attr in (
        "context7_client",
        "tool_host",
        "run_event_broker",
        "job_event_broker",
        "run_dispatcher",
    ):
        with contextlib.suppress(AttributeError):
            delattr(app.state, attr)
