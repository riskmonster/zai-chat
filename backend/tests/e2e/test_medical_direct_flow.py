"""E2E: translate-medical local knowledge-base direct-return matrix.

Black-box acceptance for the ``direct: true`` invoke path: excerpt-intent
requests must return medrag markdown hits without any LLM call (SSE shows
meta -> tool -> done, no delta), while normal Q&A keeps the LLM path.

Requires the live stack (mock wechat :8010, backend :8000, worker) and
``RUN_E2E=1``.
"""

import asyncio
from typing import Any
from uuid import uuid4

import httpx
import pytest

from tests.e2e.conftest import e2e_login

pytestmark = pytest.mark.e2e

E2E_TIMEOUT = 120.0


async def _create_conversation(
    client: httpx.AsyncClient, headers: dict[str, str]
) -> str:
    response = await client.post(
        "/api/v1/conversations",
        headers=headers,
        json={"title": f"e2e-medical-{uuid4().hex[:8]}"},
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]["id"]


async def _send_message(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    conversation_id: str,
    text: str,
    *,
    skill_id: str = "translate",
    sub_skill_id: str = "translate-medical",
    params: dict[str, Any] | None = None,
) -> str:
    body: dict[str, Any] = {
        "clientMessageId": str(uuid4()),
        "content": {"type": "text", "text": text},
        "stream": True,
        "skillId": skill_id,
        "subSkillId": sub_skill_id,
    }
    if params is not None:
        body["params"] = params
    response = await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=headers,
        json=body,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]["runId"]


async def _wait_run(
    client: httpx.AsyncClient, headers: dict[str, str], run_id: str
) -> str:
    deadline = asyncio.get_event_loop().time() + E2E_TIMEOUT
    while asyncio.get_event_loop().time() < deadline:
        run = await client.get(f"/api/v1/runs/{run_id}", headers=headers)
        assert run.status_code == 200, run.text
        status = run.json()["data"]["status"]
        if status in ("completed", "failed", "cancelled"):
            return status
        await asyncio.sleep(1)
    raise AssertionError(f"run {run_id} did not finish within {E2E_TIMEOUT}s")


async def _assistant_text(
    client: httpx.AsyncClient, headers: dict[str, str], conversation_id: str
) -> str:
    page = await client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=headers,
        params={"limit": 50},
    )
    assert page.status_code == 200, page.text
    items = page.json()["data"]["items"]
    assert items, "no messages in conversation"
    for item in reversed(items):
        if item.get("role") == "assistant":
            content = item.get("content") or {}
            return str((content.get("result") or {}).get("text") or "")
    raise AssertionError("no assistant message in conversation")


async def _sse_event_types(
    client: httpx.AsyncClient, headers: dict[str, str], run_id: str
) -> list[str]:
    async with client.stream(
        "GET", f"/api/v1/runs/{run_id}/events", headers=headers
    ) as stream:
        assert stream.status_code == 200
        raw = (await stream.aread()).decode()
    return [
        line.split("event:")[1].split()[0]
        for line in raw.splitlines()
        if line.startswith("event:")
    ]


async def _exchange(
    client: httpx.AsyncClient,
) -> tuple[dict[str, str], str]:
    auth = await e2e_login(client, f"e2e-med-{uuid4().hex}")
    headers = {"Authorization": f"Bearer {auth['accessToken']}"}
    return headers, auth["user"]["id"]


async def test_direct_excerpt_keyword_returns_markdown_without_llm(
    e2e_client: httpx.AsyncClient,
) -> None:
    """书名+「原文」关键词 → direct markdown, SSE 无 delta。"""
    headers, _ = await _exchange(e2e_client)
    conv = await _create_conversation(e2e_client, headers)

    run_id = await _send_message(
        e2e_client,
        headers,
        conv,
        "うつ病診療ガイドライン2025第1.1版の原文を見せて",
    )
    assert await _wait_run(e2e_client, headers, run_id) == "completed"

    event_types = await _sse_event_types(e2e_client, headers, run_id)
    assert "delta" not in event_types
    assert "tool" in event_types

    text = await _assistant_text(e2e_client, headers, conv)
    assert "日本うつ病学会_うつ病診療ガイドライン2025第1.1版" in text
    assert "## 《" in text
    assert "P" in text  # 页码引用


async def test_direct_excerpt_sticky_anchor_same_book(
    e2e_client: httpx.AsyncClient,
) -> None:
    """同会话第二轮不带书名 → sticky 锚定沿用上一轮教材。"""
    headers, _ = await _exchange(e2e_client)
    conv = await _create_conversation(e2e_client, headers)

    run_id = await _send_message(
        e2e_client,
        headers,
        conv,
        "J-SSCG2024敗血症診療ガイドライン2024の原文を見せて",
    )
    assert await _wait_run(e2e_client, headers, run_id) == "completed"
    first = await _assistant_text(e2e_client, headers, conv)
    assert "J-SSCG2024" in first or "敗血症" in first

    run_id = await _send_message(
        e2e_client,
        headers,
        conv,
        "推奨の強さについての原文をもう一度",
    )
    assert await _wait_run(e2e_client, headers, run_id) == "completed"
    second = await _assistant_text(e2e_client, headers, conv)
    # sticky: 仍锚定敗血症ガイドライン, 而不是全库
    assert "敗血症" in second or "J-SSCG" in second


async def test_direct_excerpt_switch_book_reanchors(
    e2e_client: httpx.AsyncClient,
) -> None:
    """同会话点名另一书 → 自动换锚。"""
    headers, _ = await _exchange(e2e_client)
    conv = await _create_conversation(e2e_client, headers)

    run_id = await _send_message(
        e2e_client,
        headers,
        conv,
        "うつ病診療ガイドライン2025第1.1版の原文を見せて",
    )
    assert await _wait_run(e2e_client, headers, run_id) == "completed"

    run_id = await _send_message(
        e2e_client,
        headers,
        conv,
        "J-SSCG2024敗血症診療ガイドライン2024の原文を見せて",
    )
    assert await _wait_run(e2e_client, headers, run_id) == "completed"
    text = await _assistant_text(e2e_client, headers, conv)
    assert "敗血症" in text or "J-SSCG" in text
    assert "うつ病" not in text.split("##")[0] or "敗血症" in text


async def test_direct_excerpt_no_hit_returns_notice(
    e2e_client: httpx.AsyncClient,
) -> None:
    """摘录意图(param 通道)但库内零命中 → 直接返回未命中提示(不走 LLM)。"""
    headers, _ = await _exchange(e2e_client)
    conv = await _create_conversation(e2e_client, headers)

    # 纯乱码 query 在 10 万 chunk 语料中零命中(BM25 MIN_SCORE 过滤)。
    run_id = await _send_message(
        e2e_client,
        headers,
        conv,
        "qzxjkvbnm asdfghjkl zxcvbnm",
        params={"medrag_excerpt": True},
    )
    assert await _wait_run(e2e_client, headers, run_id) == "completed"

    event_types = await _sse_event_types(e2e_client, headers, run_id)
    assert "delta" not in event_types

    text = await _assistant_text(e2e_client, headers, conv)
    assert "未命中" in text or "无相关命中" in text


async def test_direct_excerpt_param_channel(
    e2e_client: httpx.AsyncClient,
) -> None:
    """params.medrag_excerpt=true 且无关键词 → 同样走 direct。"""
    headers, _ = await _exchange(e2e_client)
    conv = await _create_conversation(e2e_client, headers)

    run_id = await _send_message(
        e2e_client,
        headers,
        conv,
        "高血圧の治療について教えて",
        params={"medrag_excerpt": True},
    )
    assert await _wait_run(e2e_client, headers, run_id) == "completed"

    event_types = await _sse_event_types(e2e_client, headers, run_id)
    assert "delta" not in event_types

    text = await _assistant_text(e2e_client, headers, conv)
    assert "## 《" in text or "未命中" in text


async def test_qa_path_uses_llm_with_medrag_note(
    e2e_client: httpx.AsyncClient,
) -> None:
    """普通问答(无摘录关键词)→ LLM 路径, SSE 有 delta。"""
    headers, _ = await _exchange(e2e_client)
    conv = await _create_conversation(e2e_client, headers)

    run_id = await _send_message(
        e2e_client,
        headers,
        conv,
        "高血圧の治療薬にはどのような種類がありますか",
    )
    status = await _wait_run(e2e_client, headers, run_id)
    assert status == "completed"

    event_types = await _sse_event_types(e2e_client, headers, run_id)
    assert "delta" in event_types
    assert "tool" in event_types  # medrag.search 仍注入上下文

    text = await _assistant_text(e2e_client, headers, conv)
    assert len(text) > 50


async def test_translation_keyword_excluded_from_direct(
    e2e_client: httpx.AsyncClient,
) -> None:
    """含「翻訳」+ 原文 → 不 direct, 走 LLM 路径(提示词层拒绝/引导)。"""
    headers, _ = await _exchange(e2e_client)
    conv = await _create_conversation(e2e_client, headers)

    run_id = await _send_message(
        e2e_client,
        headers,
        conv,
        "この文章を中国語に翻訳して",
    )
    status = await _wait_run(e2e_client, headers, run_id)
    assert status == "completed"

    event_types = await _sse_event_types(e2e_client, headers, run_id)
    assert "delta" in event_types  # LLM 参与


async def test_direct_rule_scoped_to_translate_medical(
    e2e_client: httpx.AsyncClient,
) -> None:
    """其他技能 + 原文关键词 → 不触发 direct(规则限定 translate-medical)。"""
    headers, _ = await _exchange(e2e_client)
    conv = await _create_conversation(e2e_client, headers)

    run_id = await _send_message(
        e2e_client,
        headers,
        conv,
        "帮我找一下原文资料",
        skill_id="chat",
        sub_skill_id="chat-qa",
    )
    status = await _wait_run(e2e_client, headers, run_id)
    assert status == "completed"

    event_types = await _sse_event_types(e2e_client, headers, run_id)
    # chat-qa 无 medrag 工具白名单, 且 direct 规则限定 translate-medical
    assert "delta" in event_types
