from collections.abc import AsyncIterator

import httpx
import pytest_asyncio

from app.api.deps import get_context7_client
from app.main import app
from app.services.run_events import RunEventBroker
from app.services.wechat import WechatSession, get_wechat_client


class FakeWechatSessionClient:
    async def exchange_code(self, code: str) -> WechatSession:
        if not code.startswith("code:"):
            raise RuntimeError("unexpected test code")
        return WechatSession(openid=code.removeprefix("code:"), unionid=None)


class FakeContext7Client:
    async def answer(
        self,
        question: str,
        request_id: str | None = None,
        *,
        bypass_cache: bool = False,
    ) -> str:
        _ = request_id
        _ = bypass_cache
        return f"Context7 answer for: {question}"

    async def close(self) -> None:
        return


@pytest_asyncio.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    app.dependency_overrides[get_wechat_client] = lambda: FakeWechatSessionClient()
    app.dependency_overrides[get_context7_client] = lambda: FakeContext7Client()
    app.state.context7_client = FakeContext7Client()
    app.state.run_event_broker = RunEventBroker()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client
    app.dependency_overrides.clear()
    del app.state.context7_client
    del app.state.run_event_broker
