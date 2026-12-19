"""LLM calls for the document translation pipeline.

Two page-level operations share one module because they share the same
contract: strict JSON block arrays that preserve the source block count and
order so deterministic verification can align source and translation.

- :func:`transcribe_page_image` - vision transcription of a scanned page PNG
  into structured source blocks (verbatim Chinese, no translation);
- :func:`transcribe_document_image` - vision transcription of an uploaded
  document photo into plain text for the chat attachment flow;
- :func:`translate_page_blocks` - zh -> ja translation of one page's blocks
  under a document glossary and seam context.
"""

import json
import logging
import re
from typing import Any, cast

from app.capabilities.llm import (
    LlmChatMessage,
    LlmError,
    LlmImageData,
    UserLlmCredential,
    complete_chat,
)

logger = logging.getLogger(__name__)

_TRANSCRIBE_PROMPT = """你是文献数字化助手。请逐字转录这张扫描页的全部可见文字内容，输出严格 JSON：

{"blocks":[{"type":"title|para|table|ref|caption|header|footer|formula","text":"..."}]}

规则：
- 只转录，不翻译、不摘要、不补写；看不清的字符用 � 占位，不要猜。
- type 取值：title（标题/节标题）、para（正文段落）、table（表格，
  行内用 \\n 分隔、单元格用 | 分隔）、ref（参考文献条目）、
  caption（图表题注）、header/footer（页眉页脚，如期刊名卷期页码）、
  formula（独立成行的数学公式/化学式/LaTeX，原样转录不翻译）。
- 数字、单位、参考文献编号 [1]、DOI、特殊符号必须原样保留。
- 按阅读顺序输出 blocks；不要输出 JSON 以外的任何文字。
"""

_TRANSLATE_PROMPT = """你是中日医学文献翻译助手。将下面的中文 blocks 逐字翻译为日文，输出严格 JSON：

{"blocks":[{"type":"<与输入相同>","text":"<日文译文>"}]}

规则：
- 逐字完整翻译：不增删、不概括、不加译注、不合并不拆分；输出 blocks 数量与顺序必须与输入完全一致。
- 数字、单位、统计量、参考文献编号 [1]、DOI、化学式、基因名等专有符号一律原样保留。
- 表格（type=table）逐单元格翻译，保留 | 分隔与 \\n 行分隔。
- 参考文献（type=ref）译文保留原文献著录信息格式，作者姓名罗马字保留原样。
- header/footer/formula 原样保留，不翻译。
- 否定词（不/未/无/非）必须逐句对应保留：日文须有
  ない/ず/ません/不可/無 等否定表达，丢失否定属严重错误。
- 全文统一「である」学术体，不得混入です/ます敬体；句末用「。」不用半角「.」。
- 不得输出「以下是译文」类元话语、译注或任何 JSON 外说明。
- 元号日期（令和/平成等）必须真实存在，不得虚构日期。
- 使用规范医学日文术语；若提供术语表，命中术语必须使用表中译法。
- 只输出 JSON，不要输出任何解释。
"""

_AUDIT_PROMPT = """你是中日医学翻译审计员。对照中文源 blocks 与日文译文
blocks 做逐块审计，输出严格 JSON：

{"issues":[{"index":<块序号>,"severity":"error|warning",
"kind":"grammar|semantics|terminology|omission|addition",
"detail":"<问题描述与修改建议>"}]}

规则：
- error：语法错误、语义缺失或增改、术语误译、数字/单位/参考文献编号不一致、
  表格单元格错位或丢失、否定词丢失、译文残留简体中文字或整块未翻译（无假名）、
  元号日期不存在、です/ます与である体裁混用。
- warning：语体不当、表达生硬、半角片假名残留、二重助词、可改进但不影响理解。
- 逐块对齐审计（index 与输入 blocks 序号一致）；无问题的块不要列出。
- detail 用中文简述问题并给出修改方向。
- 只输出 JSON，不要输出任何解释。
"""

_PROOFREAD_PROMPT = """你是中日医学翻译校对员。根据源文 blocks、当前译文
blocks 与审计问题清单修正译文，输出严格 JSON：

{"blocks":[{"type":"<与输入相同>","text":"<修正后日文>"}]}
（与翻译任务相同的 blocks 数组格式）

规则：
- 逐块对照源文与问题清单修正：只改被指出的问题，正确内容不得改动。
- 数字、单位、统计量、参考文献编号 [1]、DOI、化学式、基因名等专有符号必须与源文完全一致，不得增删。
- blocks 数量、顺序、type 必须与输入完全一致。
- 只输出 JSON，不要输出任何解释。
"""

_GLOSSARY_PROMPT = """你是医学术语抽取助手。从下面的中文医学文献文本中抽取需要统一译法的
专业术语，输出严格 JSON：

{"terms":[{"source":"<中文术语>","target":"<建议日文译法>","kind":"disease|drug|anatomy|exam|method|other"}]}

规则：
- 只抽取真正的专业术语（病名、药名、解剖部位、检查检验、统计方法、缩写），不抽普通词。
- source 必须是原文中出现过的连续中文字符串，长度至少 2 个字，
  不得输出单字或通用词（的/类/型/病/症等）；
  target 给出规范日文医学术语。
- 同一术语只输出一次；最多输出 {max_terms} 条，按重要性排序。
- 只输出 JSON。
"""

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$")


def extract_json_payload(text: str) -> dict[str, Any]:
    cleaned = _JSON_FENCE_RE.sub("", text.strip())
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        raise LlmError(
            code="MODEL_RESPONSE_INVALID",
            message="模型未返回 JSON 内容",
            retryable=True,
        )
    try:
        parsed = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as error:
        raise LlmError(
            code="MODEL_RESPONSE_INVALID",
            message="模型返回的 JSON 无法解析",
            retryable=True,
        ) from error
    if not isinstance(parsed, dict):
        raise LlmError(
            code="MODEL_RESPONSE_INVALID",
            message="模型返回的 JSON 不是对象",
            retryable=True,
        )
    return cast("dict[str, Any]", parsed)


def normalize_blocks(payload: dict[str, Any]) -> list[dict[str, Any]]:
    raw_blocks = payload.get("blocks")
    if not isinstance(raw_blocks, list) or not raw_blocks:
        raise LlmError(
            code="MODEL_RESPONSE_INVALID",
            message="模型返回缺少 blocks 数组",
            retryable=True,
        )
    blocks: list[dict[str, Any]] = []
    for raw_item in cast("list[Any]", raw_blocks):
        if not isinstance(raw_item, dict):
            continue
        item = cast("dict[str, Any]", raw_item)
        block_type = item.get("type")
        text = item.get("text")
        if not isinstance(block_type, str) or not isinstance(text, str):
            continue
        blocks.append({"type": block_type.strip() or "para", "text": text})
    if not blocks:
        raise LlmError(
            code="MODEL_RESPONSE_INVALID",
            message="模型返回的 blocks 为空",
            retryable=True,
        )
    return blocks


async def transcribe_page_image(
    png: bytes,
    credential: UserLlmCredential,
    *,
    max_tokens: int,
    timeout_seconds: float,
) -> list[dict[str, Any]]:
    messages = [
        LlmChatMessage(role="system", content=_TRANSCRIBE_PROMPT),
        LlmChatMessage(
            role="user",
            content="请转录这一页。",
            images=(LlmImageData(data=png, media_type="image/png"),),
        ),
    ]
    raw = await complete_chat(
        credential,
        messages,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
    )
    return normalize_blocks(extract_json_payload(raw))


async def transcribe_document_image(
    image: bytes,
    media_type: str,
    credential: UserLlmCredential,
    *,
    max_tokens: int,
    timeout_seconds: float,
) -> str:
    """Vision-transcribe an uploaded document photo into plain text.

    Same verbatim contract as :func:`transcribe_page_image`, but returns
    joined plain text for the chat attachment flow (no block structure
    is preserved downstream).
    """
    messages = [
        LlmChatMessage(role="system", content=_TRANSCRIBE_PROMPT),
        LlmChatMessage(
            role="user",
            content="请转录这张图片中的全部文字。",
            images=(LlmImageData(data=image, media_type=media_type),),
        ),
    ]
    raw = await complete_chat(
        credential,
        messages,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
    )
    blocks = normalize_blocks(extract_json_payload(raw))
    text = "\n".join(
        str(block.get("text", "")).strip()
        for block in blocks
        if str(block.get("text", "")).strip()
    )
    if not text:
        raise LlmError(
            code="MODEL_RESPONSE_INVALID",
            message="模型未从图片中转录到文本",
            retryable=True,
        )
    return text


async def translate_page_blocks(
    source_blocks: list[dict[str, Any]],
    credential: UserLlmCredential,
    *,
    glossary_terms: list[dict[str, Any]],
    context_tail: str,
    max_tokens: int,
    timeout_seconds: float,
) -> list[dict[str, Any]]:
    lines: list[str] = []
    for index, block in enumerate(source_blocks):
        lines.append(f"[{index}] type={block.get('type', 'para')}")
        lines.append(str(block.get("text", "")))
    user_parts = ["【待翻译 blocks】", "\n".join(lines)]
    if glossary_terms:
        glossary_lines = [
            f"- {term.get('source', '')} → {term.get('target', '')}"
            for term in glossary_terms
        ]
        if glossary_lines:
            user_parts.append("【术语表（命中必须使用表中译法）】")
            user_parts.append("\n".join(glossary_lines))
    if context_tail:
        user_parts.append("【上一页末尾上下文（仅供衔接，不要翻译它）】")
        user_parts.append(context_tail)
    messages = [
        LlmChatMessage(role="system", content=_TRANSLATE_PROMPT),
        LlmChatMessage(role="user", content="\n\n".join(user_parts)),
    ]
    raw = await complete_chat(
        credential,
        messages,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
    )
    blocks = normalize_blocks(extract_json_payload(raw))
    if len(blocks) != len(source_blocks):
        raise LlmError(
            code="MODEL_RESPONSE_INVALID",
            message=(
                f"译文 blocks 数量不一致：源 {len(source_blocks)} / 译 {len(blocks)}"
            ),
            retryable=True,
        )
    for source, target in zip(source_blocks, blocks, strict=True):
        target["type"] = str(source.get("type", "para"))
    return blocks


def _blocks_prompt_lines(blocks: list[dict[str, Any]]) -> list[str]:
    lines: list[str] = []
    for index, block in enumerate(blocks):
        lines.append(f"[{index}] type={block.get('type', 'para')}")
        lines.append(str(block.get("text", "")))
    return lines


def _require_block_count(blocks: list[dict[str, Any]], expected: int, stage: str) -> None:
    if len(blocks) != expected:
        raise LlmError(
            code="MODEL_RESPONSE_INVALID",
            message=f"{stage} blocks 数量不一致：期望 {expected} / 实际 {len(blocks)}",
            retryable=True,
        )


async def audit_page_blocks(
    source_blocks: list[dict[str, Any]],
    translated_blocks: list[dict[str, Any]],
    credential: UserLlmCredential,
    *,
    glossary_terms: list[dict[str, Any]],
    max_tokens: int,
    timeout_seconds: float,
) -> dict[str, Any]:
    """LLM audit of one page: grammar, semantics, terminology, omission/addition."""
    user_parts = [
        "【源文 blocks（中文）】",
        "\n".join(_blocks_prompt_lines(source_blocks)),
        "【译文 blocks（日文）】",
        "\n".join(_blocks_prompt_lines(translated_blocks)),
    ]
    if glossary_terms:
        glossary_lines = [
            f"- {term.get('source', '')} → {term.get('target', '')}"
            for term in glossary_terms
        ]
        if glossary_lines:
            user_parts.append("【术语表（译文必须使用表中译法）】")
            user_parts.append("\n".join(glossary_lines))
    messages = [
        LlmChatMessage(role="system", content=_AUDIT_PROMPT),
        LlmChatMessage(role="user", content="\n\n".join(user_parts)),
    ]
    raw = await complete_chat(
        credential,
        messages,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
    )
    payload = extract_json_payload(raw)
    raw_issues = payload.get("issues")
    issue_items = (
        cast("list[Any]", raw_issues) if isinstance(raw_issues, list) else []
    )
    normalized: list[dict[str, Any]] = []
    for raw_item in issue_items:
        if not isinstance(raw_item, dict):
            continue
        item = cast("dict[str, Any]", raw_item)
        severity = item.get("severity")
        kind = item.get("kind")
        detail = item.get("detail")
        normalized.append(
            {
                "index": item.get("index") if isinstance(item.get("index"), int) else None,
                "severity": severity if severity in ("error", "warning") else "warning",
                "kind": kind if isinstance(kind, str) else "other",
                "detail": detail if isinstance(detail, str) else "",
            }
        )
    return {"issues": normalized}


async def proofread_page_blocks(
    source_blocks: list[dict[str, Any]],
    translated_blocks: list[dict[str, Any]],
    issues: list[dict[str, Any]],
    credential: UserLlmCredential,
    *,
    max_tokens: int,
    timeout_seconds: float,
) -> list[dict[str, Any]]:
    """LLM proofread pass: fix audit-flagged issues, keep block alignment."""
    issue_lines = [
        f"- [{item.get('index')}] {item.get('kind')}: {item.get('detail')}"
        for item in issues
    ]
    user_parts = [
        "【源文 blocks（中文）】",
        "\n".join(_blocks_prompt_lines(source_blocks)),
        "【当前译文 blocks（日文）】",
        "\n".join(_blocks_prompt_lines(translated_blocks)),
        "【审计问题清单】",
        "\n".join(issue_lines) if issue_lines else "（无）",
    ]
    messages = [
        LlmChatMessage(role="system", content=_PROOFREAD_PROMPT),
        LlmChatMessage(role="user", content="\n\n".join(user_parts)),
    ]
    raw = await complete_chat(
        credential,
        messages,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
    )
    blocks = normalize_blocks(extract_json_payload(raw))
    _require_block_count(blocks, len(source_blocks), "校对")
    for source, target in zip(source_blocks, blocks, strict=True):
        target["type"] = str(source.get("type", "para"))
    return blocks


async def extract_glossary_terms(
    text: str,
    credential: UserLlmCredential,
    *,
    max_terms: int = 200,
    max_tokens: int,
    timeout_seconds: float,
) -> list[dict[str, Any]]:
    prompt = _GLOSSARY_PROMPT.replace("{max_terms}", str(max_terms))
    messages = [
        LlmChatMessage(role="system", content=prompt),
        LlmChatMessage(role="user", content=text[:60_000]),
    ]
    raw = await complete_chat(
        credential,
        messages,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
    )
    payload = extract_json_payload(raw)
    terms = payload.get("terms")
    if not isinstance(terms, list):
        return []
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw_item in cast("list[Any]", terms):
        if not isinstance(raw_item, dict):
            continue
        item = cast("dict[str, Any]", raw_item)
        source = item.get("source")
        target = item.get("target")
        if not isinstance(source, str) or not source.strip():
            continue
        if not isinstance(target, str) or not target.strip():
            continue
        key = source.strip()
        if key in seen:
            continue
        seen.add(key)
        result.append(
            {
                "source": key,
                "target": target.strip(),
                "kind": item.get("kind") if isinstance(item.get("kind"), str) else "other",
            }
        )
        if len(result) >= max_terms:
            break
    return result
