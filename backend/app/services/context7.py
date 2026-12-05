from functools import lru_cache
from typing import Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings
from app.schemas.common import to_camel


class Context7UnavailableError(Exception):
    pass


class Context7Model(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="ignore",
    )


class Context7CodeItem(Context7Model):
    code: str
    language: str | None = None


class Context7CodeSnippet(Context7Model):
    library_id: str
    code_title: str
    page_title: str | None = None
    code_list: list[Context7CodeItem] = Field(default_factory=list[Context7CodeItem])


class Context7InfoSnippet(Context7Model):
    library_id: str
    content: str


class Context7SearchResponse(Context7Model):
    code_snippets: list[Context7CodeSnippet] = Field(default_factory=list[Context7CodeSnippet])
    info_snippets: list[Context7InfoSnippet] = Field(default_factory=list[Context7InfoSnippet])


class Context7Client(Protocol):
    async def answer(self, question: str) -> str: ...


class HttpContext7Client:
    async def answer(self, question: str) -> str:
        settings = get_settings()
        headers = {"Accept": "application/json"}
        api_key = settings.context7_api_key.get_secret_value()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        try:
            async with httpx.AsyncClient(
                timeout=settings.context7_timeout_seconds,
            ) as client:
                response = await client.get(
                    f"{settings.context7_base_url.rstrip('/')}/api/v3/search",
                    headers=headers,
                    params={
                        "query": question,
                        "type": "json",
                    },
                )
        except httpx.HTTPError as error:
            raise Context7UnavailableError("Context7 暂时不可用") from error

        if response.status_code == 404:
            return "Context7 未找到与该问题匹配的文档。请补充具体技术栈、库名或版本。"
        if response.status_code in (401, 403, 429):
            raise Context7UnavailableError("Context7 鉴权或额度不可用")
        if response.status_code >= 400:
            raise Context7UnavailableError("Context7 检索失败")

        try:
            search_result = Context7SearchResponse.model_validate(response.json())
        except ValueError as error:
            raise Context7UnavailableError("Context7 返回数据无效") from error
        return format_context7_answer(search_result, settings.context7_max_answer_chars)


def format_context7_answer(search_result: Context7SearchResponse, max_chars: int) -> str:
    sections: list[str] = ["根据 Context7 检索到的文档："]
    sources: list[str] = []

    for info in search_result.info_snippets[:3]:
        content = normalize_snippet(info.content, 900)
        if content:
            sections.append(f"【{info.library_id}】\n{content}")
            sources.append(f"https://context7.com{info.library_id}")

    for snippet in search_result.code_snippets[:2]:
        code_items = [item for item in snippet.code_list if item.code.strip()]
        if not code_items:
            continue
        code_item = code_items[0]
        code = normalize_snippet(code_item.code, 1200)
        language = code_item.language or "text"
        sections.append(f"代码示例：{snippet.code_title} ({language})\n{code}")
        sources.append(f"https://context7.com{snippet.library_id}")

    if len(sections) == 1:
        return "Context7 未找到与该问题匹配的文档。请补充具体技术栈、库名或版本。"

    unique_sources = list(dict.fromkeys(sources))
    if unique_sources:
        sections.append("来源：\n" + "\n".join(unique_sources))

    answer = "\n\n".join(sections)
    return answer if len(answer) <= max_chars else f"{answer[: max_chars - 1]}…"


def normalize_snippet(value: str, limit: int) -> str:
    normalized = " ".join(value.split())
    return normalized if len(normalized) <= limit else f"{normalized[: limit - 1]}…"


@lru_cache
def get_context7_client() -> Context7Client:
    return HttpContext7Client()
