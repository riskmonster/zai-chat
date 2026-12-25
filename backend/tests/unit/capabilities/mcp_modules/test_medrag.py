"""Med-rag MCP module: operations formatting, file-read guard, MCP surface."""

from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from mcp.client._memory import InMemoryTransport

from app.capabilities.mcp_modules.medrag import operations, server
from app.domains.medrag import catalog
from app.domains.medrag.retrieval import ChunkRecord, ScoredChunk


def _hit(content: str = "高血圧には降圧薬") -> ScoredChunk:
    return ScoredChunk(
        chunk=ChunkRecord(
            id="c1",
            document_id="d1",
            book_title="内科学 第12版",
            discipline="内科学",
            lang="ja",
            kind="guideline",
            parent_path="循環器 > 高血圧",
            page_no=123,
            content=content,
        ),
        score=9.5,
    )


class _FakeSession:
    async def __aenter__(self) -> "_FakeSession":
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None


async def _no_anchors(*args: Any, **kwargs: Any) -> list[str]:
    return []


def _patch_session(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        operations, "async_session_factory", lambda: _FakeSession()
    )
    monkeypatch.setattr(
        operations.retrieval, "detect_title_anchors", _no_anchors
    )


# ---------------------------------------------------------------------------
# note formatting
# ---------------------------------------------------------------------------


def test_format_hits_note_truncates() -> None:
    note = operations.format_hits_note([_hit("あ" * 2000)], max_chars=500)
    assert len(note) <= 520
    assert "已截断" in note


def test_format_hits_note_citation() -> None:
    note = operations.format_hits_note([_hit()])
    assert "med-rag" in note
    assert "《内科学 第12版》" in note
    assert "P123" in note


def test_format_hits_markdown_structure() -> None:
    note = operations.format_hits_markdown([_hit()])
    assert note.startswith("## 《内科学 第12版》")
    assert "P123" in note
    assert "降圧薬" in note
    assert "【med-rag" not in note


def test_format_hits_markdown_truncates() -> None:
    note = operations.format_hits_markdown([_hit("あ" * 3000)], max_chars=500)
    assert len(note) <= 520
    assert "已截断" in note


# ---------------------------------------------------------------------------
# operations.search
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_search_no_hits_returns_info_note(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fake_search(*args: Any, **kwargs: Any) -> list[ScoredChunk]:
        return []

    _patch_session(monkeypatch)
    monkeypatch.setattr(operations.service, "search_chunks", _fake_search)
    result = await operations.search("存在しない語")
    assert "无相关命中" in result["note"]
    assert "param_updates" not in result


@pytest.mark.asyncio
async def test_search_hits_format_note(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fake_search(*args: Any, **kwargs: Any) -> list[ScoredChunk]:
        return [_hit()]

    _patch_session(monkeypatch)
    monkeypatch.setattr(operations.service, "search_chunks", _fake_search)
    result = await operations.search("高血圧 治療")
    assert "《内科学 第12版》" in result["note"]
    assert "P123" in result["note"]


@pytest.mark.asyncio
async def test_search_auto_anchor_emits_param_updates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fake_search(*args: Any, **kwargs: Any) -> list[ScoredChunk]:
        return [_hit()]

    async def _fake_anchors(*args: Any, **kwargs: Any) -> list[str]:
        return ["内科学 第12版"]

    _patch_session(monkeypatch)
    monkeypatch.setattr(operations.service, "search_chunks", _fake_search)
    monkeypatch.setattr(
        operations.retrieval, "detect_title_anchors", _fake_anchors
    )
    result = await operations.search("内科学 第12版 高血圧")
    assert result["param_updates"] == {"textbook": "内科学 第12版"}
    assert "已按输入自动锚定" in result["note"]


@pytest.mark.asyncio
async def test_search_markdown_format_renders_standalone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fake_search(*args: Any, **kwargs: Any) -> list[ScoredChunk]:
        return [_hit()]

    _patch_session(monkeypatch)
    monkeypatch.setattr(operations.service, "search_chunks", _fake_search)
    result = await operations.search("高血圧", format="markdown")
    note = result["note"]
    assert isinstance(note, str)
    assert "## 《内科学 第12版》" in note
    assert "【med-rag" not in note


@pytest.mark.asyncio
async def test_search_markdown_format_no_hits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fake_search(*args: Any, **kwargs: Any) -> list[ScoredChunk]:
        return []

    _patch_session(monkeypatch)
    monkeypatch.setattr(operations.service, "search_chunks", _fake_search)
    result = await operations.search("存在しない語", format="markdown")
    assert "未命中" in result["note"]


@pytest.mark.asyncio
async def test_search_rejects_unknown_format() -> None:
    with pytest.raises(ValueError, match="unsupported search format"):
        await operations.search("q", format="xml")


# ---------------------------------------------------------------------------
# operations.read_file_excerpt
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_read_file_excerpt_rejects_traversal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(catalog, "corpus_root", lambda: tmp_path)
    note = await operations.read_file_excerpt("../secret.txt")
    assert "路径越界" in note


@pytest.mark.asyncio
async def test_read_file_excerpt_rejects_binary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(catalog, "corpus_root", lambda: tmp_path)
    (tmp_path / "doc.pdf").write_bytes(b"%PDF-1.4")
    note = await operations.read_file_excerpt("doc.pdf")
    assert "仅支持" in note


@pytest.mark.asyncio
async def test_read_file_excerpt_reads_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(catalog, "corpus_root", lambda: tmp_path)
    (tmp_path / "note.md").write_text("あいうえお", encoding="utf-8")
    note = await operations.read_file_excerpt("note.md", max_chars=3)
    assert "あいう" in note
    assert "offset=0" in note


# ---------------------------------------------------------------------------
# MCP surface via in-memory transport
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_mcp_lists_all_tools() -> None:
    async with Client(InMemoryTransport(server.mcp)) as client:
        tools = await client.list_tools()
    names = {tool.name for tool in tools.tools}
    assert names == {
        "search",
        "read_context",
        "get_document",
        "list_documents",
        "stats",
        "read_file_excerpt",
    }


@pytest.mark.asyncio
async def test_mcp_search_tool_roundtrip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fake_search(*args: Any, **kwargs: Any) -> dict[str, object]:
        return {"note": "【med-rag 本地知识库命中】\n■ fake"}

    monkeypatch.setattr(operations, "search", _fake_search)
    async with Client(InMemoryTransport(server.mcp)) as client:
        result = await client.call_tool("search", {"query": "高血圧"})
    text = "".join(
        block.text for block in result.content if hasattr(block, "text")
    )
    assert "med-rag" in text


@pytest.mark.asyncio
async def test_mcp_read_file_excerpt_roundtrip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(catalog, "corpus_root", lambda: tmp_path)
    (tmp_path / "a.md").write_text("hello world", encoding="utf-8")
    async with Client(InMemoryTransport(server.mcp)) as client:
        result = await client.call_tool(
            "read_file_excerpt", {"path": "a.md", "max_chars": 5}
        )
    text = "".join(
        block.text for block in result.content if hasattr(block, "text")
    )
    assert "hello" in text
