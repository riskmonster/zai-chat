from collections.abc import AsyncIterator

import httpx
import pytest_asyncio

from app.main import app
from app.services.context7 import get_context7_client
from app.services.wechat import WechatSession, get_wechat_client


class FakeWechatSessionClient:
    async def exchange_code(self, code: str) -> WechatSession:
        if not code.startswith("code:"):
            raise RuntimeError("unexpected test code")
        return WechatSession(openid=code.removeprefix("code:"), unionid=None)


class FakeContext7Client:
    async def answer(self, question: str) -> str:
        return f"Context7 answer for: {question}"


@pytest_asyncio.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    app.dependency_overrides[get_wechat_client] = lambda: FakeWechatSessionClient()
    app.dependency_overrides[get_context7_client] = lambda: FakeContext7Client()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client
    app.dependency_overrides.clear()
