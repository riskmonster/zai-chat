"""Med-rag MCP module — local medical knowledge base tools.

Mounted at ``/mcp/medrag`` by ``app.main`` for remote/external consumers;
the orchestration chain calls the same ``mcp`` instance in-process via
``local_mcp`` tools (``medrag.<tool>`` ids auto-registered by ToolHost).
Tool implementations live in ``operations.py``; this file only adapts them
to the MCP contract.
"""

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from app.capabilities.mcp_modules.medrag import operations

MODULE_NAME = "medrag"

mcp = MCPServer("zai-chat-medrag")


@mcp.tool()
async def search(
    query: str,
    discipline: str | None = None,
    lang: str | None = None,
    kind: str | None = None,
    title: str | None = None,
    top_k: int = 8,
    format: str = "note",
) -> dict[str, object]:
    """检索本地医学知识库(指南/教材/PMDA 文书/NIID 监测资料)。

    Args:
        query: 检索词(中日文均可,BM25 检索)。
        discipline: 学科过滤,如 内科学/外科学/传染病学/药理学。
        lang: 语言过滤 zh/ja/en。
        kind: 类型过滤 textbook/guideline/paper/drug-label/surveillance/wiki。
        title: 教材/文档名过滤(归一化子串匹配 book_title),用于锚定某本教材。
        top_k: 返回条数上限(1-50)。
        format: 输出格式 note(注入提示词用)或 markdown(可直接回给用户)。

    Returns a dict with ``note`` (prompt-ready hit listing) and optional
    ``param_updates.textbook`` — the book anchor auto-detected from the
    query text, for the orchestrator to persist as a conversation param.
    """
    return await operations.search(
        query,
        discipline=discipline,
        lang=lang,
        kind=kind,
        title=title,
        top_k=top_k,
        format=format,
    )


@mcp.tool()
async def read_context(chunk_id: str, window: int = 2) -> str:
    """读取某个命中片段在其文档内的前后相邻块(上下文扩展)。

    Args:
        chunk_id: search 返回的 chunk UUID。
        window: 前后各取多少块(0-10,默认 2)。
    """
    return await operations.read_context(chunk_id, window=window)


@mcp.tool()
async def get_document(
    document_id: str | None = None,
    corpus_path: str | None = None,
    offset: int = 0,
    limit: int = 20,
) -> dict[str, object]:
    """按文档 ID 或语料路径取元数据与分块内容(分页)。

    Args:
        document_id: rag_documents 的 UUID(二选一)。
        corpus_path: 语料相对路径,如 japan/guidelines/内科学/xxx.pdf(二选一)。
        offset: chunk 分页偏移。
        limit: 每页 chunk 数(1-50)。
    """
    return await operations.get_document(
        document_id=document_id,
        corpus_path=corpus_path,
        offset=offset,
        limit=limit,
    )


@mcp.tool()
async def list_documents(
    discipline: str | None = None,
    kind: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, object]:
    """浏览语料库文档列表(学科/类型/状态过滤)。

    Args:
        discipline: 学科名过滤。
        kind: 文档类型过滤。
        status: 摄取状态过滤 pending/parsed/embedded/failed/stale。
        limit: 返回条数(1-200)。
        offset: 分页偏移。
    """
    return await operations.list_documents(
        discipline=discipline, kind=kind, status=status, limit=limit, offset=offset
    )


@mcp.tool()
async def stats() -> dict[str, object]:
    """语料库统计:文档/分块数量按状态、类型、语言、学科分布。"""
    return await operations.stats()


@mcp.tool()
async def read_file_excerpt(
    path: str,
    offset: int = 0,
    max_chars: int = 8000,
) -> str:
    """读取语料库内文本文件的指定片段(md/txt/html;PDF 请用 search)。

    Args:
        path: 相对语料库根的路径,如 japan/wiki/高血圧.md。
        offset: 字符偏移。
        max_chars: 读取长度上限(≤32768)。
    """
    return await operations.read_file_excerpt(
        path, offset=offset, max_chars=max_chars
    )


def create_app() -> Starlette:
    return mcp.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False,
        ),
    )
