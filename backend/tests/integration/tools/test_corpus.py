"""Integration tests for the corpus MCP module over InMemoryTransport."""

import pytest

from app.capabilities.mcp_modules import ensure_mcp_modules, get_mcp_registry
from app.capabilities.tools.local_mcp.client import LocalMcpClient


@pytest.fixture
async def corpus_client() -> LocalMcpClient:
    registry = await ensure_mcp_modules()
    entry = registry.get("corpus")
    assert entry is not None
    return LocalMcpClient(module="corpus", server=entry.mcp)


async def test_module_manifest_registers_tools(corpus_client: LocalMcpClient) -> None:
    registry = get_mcp_registry()
    assert registry.has_tool("corpus", "list_discipline_documents")
    assert registry.has_tool("corpus", "read_corpus_document")
    assert registry.has_tool("corpus", "read_discipline_documents")


async def test_list_documents_returns_markdown(corpus_client: LocalMcpClient) -> None:
    payload = await corpus_client.call_tool(
        "list_discipline_documents", {"discipline": "传染病学", "limit": 5}
    )
    text = payload.text
    assert "语料库文件清单" in text
    assert "传染病学" in text


async def test_read_discipline_wiki_markdown(corpus_client: LocalMcpClient) -> None:
    payload = await corpus_client.call_tool(
        "read_discipline_documents",
        {
            "discipline": "传染病学",
            "kind": "wiki",
            "query": "感染症",
            "limit": 1,
            "max_chars": 4000,
        },
    )
    assert "corpus_path" in payload.text
    assert ".md" in payload.text


async def test_read_discipline_empty_returns_listing(
    corpus_client: LocalMcpClient,
) -> None:
    payload = await corpus_client.call_tool(
        "read_discipline_documents", {"discipline": "", "lang": "ja"}
    )
    assert "学科" in payload.text


async def test_read_single_document(corpus_client: LocalMcpClient) -> None:
    payload = await corpus_client.call_tool(
        "read_corpus_document",
        {
            "corpus_path": "jp/传染病学/wiki/感染症学.md",
            "max_chars": 2000,
        },
    )
    assert "corpus_path" in payload.text
    assert "感染症学" in payload.text


async def test_read_discipline_excerpt_default(corpus_client: LocalMcpClient) -> None:
    """Default excerpt mode returns relevance windows within the note budget."""
    payload = await corpus_client.call_tool(
        "read_discipline_documents",
        {
            "discipline": "传染病学",
            "kind": "wiki",
            "query": "感染症",
            "limit": 1,
            "max_chars": 4000,
        },
    )
    assert len(payload.text) < 3000
    assert "相关度摘录" in payload.text or "无关键词命中" in payload.text


async def test_read_discipline_excerpt_disabled(corpus_client: LocalMcpClient) -> None:
    payload = await corpus_client.call_tool(
        "read_discipline_documents",
        {
            "discipline": "传染病学",
            "kind": "wiki",
            "query": "感染症",
            "limit": 1,
            "max_chars": 4000,
            "excerpt": False,
        },
    )
    assert "相关度摘录" not in payload.text
    assert "corpus_path" in payload.text


async def test_read_discipline_lang_converges_to_japanese(
    corpus_client: LocalMcpClient,
) -> None:
    """lang=日本語 must restrict retrieval to the ja corpus layer."""
    payload = await corpus_client.call_tool(
        "read_discipline_documents",
        {
            "discipline": "内科学",
            "lang": "日本語",
            "limit": 2,
            "max_chars": 4000,
            "max_pages": 3,
        },
    )
    # 内科学 has zh-layer files too; ja filter must exclude them.
    assert "corpus_path: `jp/" in payload.text
    assert "corpus_path: `zh/" not in payload.text
    assert "lang: ja" in payload.text


async def test_read_missing_document(corpus_client: LocalMcpClient) -> None:
    payload = await corpus_client.call_tool(
        "read_corpus_document",
        {"corpus_path": "jp/不存在/none.md"},
    )
    assert "未登记的语料路径" in payload.text


async def test_read_document_rejects_unregistered_path(
    corpus_client: LocalMcpClient,
) -> None:
    """Paths outside the registry (quarantine/derived/work files) are not readable."""
    payload = await corpus_client.call_tool(
        "read_corpus_document",
        {"corpus_path": "_quarantine/japan/tools/README.md"},
    )
    assert "未登记的语料路径" in payload.text


async def test_read_document_rejects_path_traversal(
    corpus_client: LocalMcpClient,
) -> None:
    for corpus_path in ("../pyproject.toml", "jp/../../pyproject.toml", "..\\..\\pyproject.toml"):
        payload = await corpus_client.call_tool(
            "read_corpus_document", {"corpus_path": corpus_path}
        )
        assert "路径越界" in payload.text or "未登记的语料路径" in payload.text, (
            corpus_path,
            payload.text,
        )
