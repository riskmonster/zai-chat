"""Corpus MCP module.

Exposes the local medical corpus (``backend/shared_documents`` + the
``rag_document`` file-system registry) to the tool orchestration layer.
Tools resolve discipline/lang/kind filters, rank candidate files and parse
them to markdown on demand (pdf -> pymupdf4llm, html -> markdownify,
text passthrough). Mounted at ``/mcp/corpus`` for remote consumers; the
orchestration chain calls it in-process via ``local_mcp`` tools
``corpus.list_discipline_documents`` / ``corpus.read_corpus_document`` /
``corpus.read_discipline_documents``.
"""

import asyncio
import logging
import posixpath

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from app.domains.rag_document import catalog

from . import ranking, registry, render
from .parsers import UnsupportedFormatError

logger = logging.getLogger(__name__)

MODULE_NAME = "corpus"

mcp = MCPServer("zai-chat-corpus")


@mcp.tool()
async def list_discipline_documents(
    discipline: str = "",
    lang: str = "",
    kind: str = "",
    query: str = "",
    limit: int = 50,
) -> str:
    """列出语料库中匹配的文件清单(仅元数据,不解析正文)。

    Args:
        discipline: 学科名(如 传染病学/内科学);留空时返回全部学科计数。
        lang: 语言层,支持 zh/ja/en 或 中文/日本語/英文;留空不限。
        kind: 语料类型 textbook/guideline/paper/drug-label/surveillance/wiki;留空不限。
        query: 标题/文件名关键词,提升相关度排序。
        limit: 最多返回条数(默认 50)。
    """
    return render.render_discipline_listing(
        discipline=discipline,
        lang=lang,
        kind=kind,
        query=query,
        limit=limit,
    )


@mcp.tool()
async def read_corpus_document(
    corpus_path: str,
    max_chars: int = 8000,
    max_pages: int = 12,
    start_page: int = 1,
) -> str:
    """按 corpus_path 读取单个语料文件并转为 markdown。

    Args:
        corpus_path: 语料库相对路径(如 jp/传染病学/textbook/xxx.pdf),
            可先用 list_discipline_documents 获取;必须是注册表登记路径。
        max_chars: 返回内容字符上限(默认 8000)。
        max_pages: PDF 最多解析页数(默认 12)。
        start_page: PDF 起始页码,1 基(默认 1,从首页起);用于原文分段续读。
            非 PDF 文件忽略此参数。
    """
    rel = posixpath.normpath(
        corpus_path.strip().replace("\\", "/").lstrip("/")
    )
    if rel in {"", "."}:
        return "corpus_path 不能为空"
    root = catalog.corpus_root()
    resolved = (root / rel).resolve()
    if not resolved.is_relative_to(root):
        return f"路径越界: {rel}"
    if rel not in registry.registered_corpus_paths():
        return f"未登记的语料路径: {rel}"
    if not resolved.is_file():
        return f"文件不存在: {rel}"
    try:
        markdown, meta = await asyncio.to_thread(
            render.parse_abs_path,
            resolved,
            max_chars=max_chars,
            max_pages=max_pages,
            start_page=start_page,
        )
    except UnsupportedFormatError as exc:
        return str(exc)
    except Exception:
        logger.exception("corpus document parse failed: %s", rel)
        return f"{rel}: 解析失败"
    item = registry.find_corpus_file(rel)
    if item is not None:
        return f"{render.document_header(item, meta)}\n\n{markdown}"
    header = (
        f"### {resolved.stem}\n"
        f"- corpus_path: `{rel}`\n"
        f"- suffix: {meta.get('suffix')}"
    )
    if meta.get("suffix") == ".pdf":
        header += f" / pages: {meta.get('parsed_pages')}/{meta.get('total_pages')}"
    return f"{header}\n\n{markdown}"


@mcp.tool()
async def read_discipline_documents(
    discipline: str = "",
    lang: str = "",
    kind: str = "",
    query: str = "",
    limit: int = 3,
    max_chars: int = 16000,
    max_pages: int = 12,
    excerpt: bool = True,
) -> str:
    """按学科检索语料库:筛选候选文件 → 逐个解析为 markdown → 汇总返回。

    适合文献问答:先用 query(用户问题)对标题/文件名做相关度排序,
    取前 limit 个文件解析正文;discipline 为空时返回学科清单供选择。
    excerpt=True(默认)时只返回与 query 相关的窗口摘录,总长度受控;
    excerpt=False 返回各文件正文前段,适合教材原文回取等需更完整内容的场景。

    Args:
        discipline: 学科名(必填语义;留空返回学科清单)。
        lang: 语言层 zh/ja/en 或 中文/日本語/英文;lang=日本語 时只用日文语料。
        kind: 语料类型过滤;留空不限。
        query: 用户问题原文,用于相关度排序与摘录定位。
        limit: 最多解析文件数(默认 3,上限 20)。
        max_chars: 全部返回内容的总字符预算(默认 16000;excerpt 模式上限 2400)。
        max_pages: 每个 PDF 最多解析页数(默认 12)。
        excerpt: True 返回相关度摘录(默认);False 返回正文前段。
    """
    if not discipline.strip():
        return render.render_discipline_listing(lang=lang, limit=100)
    scored, note = ranking.select_documents(
        discipline=discipline,
        lang=lang,
        kind=kind,
        query=query,
        limit=limit,
    )
    if note:
        return note
    return await asyncio.to_thread(
        render.render_documents,
        scored,
        max_chars=max_chars,
        max_pages=max_pages,
        excerpt=excerpt,
        query=query,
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
