"""CiNii Research OpenSearch client (``cir.nii.ac.jp/opensearch/all``).

Requires a free application ID (``CINII_APP_ID``); without it the factory
leaves the tool unconfigured. JSON responses; field shapes vary across the
``all`` index (articles/books/dissertations), so extraction is tolerant and
missing fields degrade to empty strings rather than errors.

Note: cir.nii.ac.jp is unreachable from some networks (CN); the tool reports
``CINII_UNAVAILABLE`` in that case instead of failing the run.
"""

import asyncio
import logging
import re
from typing import Any, cast

import httpx

from app.capabilities.tools.literature.types import (
    LiteratureHit,
    LiteratureSearchError,
    LiteratureSearchResult,
)

logger = logging.getLogger(__name__)

_ENDPOINT = "https://cir.nii.ac.jp/opensearch/all"
_MAX_COUNT = 100
_YEAR_PATTERN = re.compile(r"(19|20)\d{2}")
_RETRYABLE_STATUS_CODES = frozenset({408, 425, 429, 500, 502, 503, 504})


class CiniiClient:
    def __init__(
        self,
        *,
        appid: str,
        endpoint: str | None = None,
        connect_timeout: float = 10.0,
        read_timeout: float = 30.0,
        max_retries: int = 1,
        retry_base_delay: float = 0.3,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not appid.strip():
            raise LiteratureSearchError(
                code="CINII_APPID_MISSING",
                message="CiNii 需要 CINII_APP_ID 才能使用",
                retryable=False,
            )
        self._appid = appid.strip()
        self._endpoint = endpoint or _ENDPOINT
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(
                connect=connect_timeout,
                read=read_timeout,
                write=10.0,
                pool=5.0,
            ),
        )

    async def search(
        self,
        query: str,
        *,
        count: int = 10,
        request_id: str | None = None,
    ) -> LiteratureSearchResult:
        params = {
            "format": "json",
            "appid": self._appid,
            "q": query,
            "count": str(min(count, _MAX_COUNT)),
            "start": "1",
        }
        headers = {"User-Agent": "zai-chat-cinii-client/1.0"}
        if request_id:
            headers["X-Request-Id"] = request_id
        last_error: LiteratureSearchError | None = None
        for attempt in range(self._max_retries + 1):
            try:
                return await self._fetch(params, headers)
            except LiteratureSearchError as error:
                last_error = error
                if not error.retryable or attempt >= self._max_retries:
                    raise
                await asyncio.sleep(self._retry_base_delay * (2**attempt))
        assert last_error is not None
        raise last_error

    async def _fetch(
        self, params: dict[str, str], headers: dict[str, str]
    ) -> LiteratureSearchResult:
        try:
            response = await self._client.get(
                self._endpoint, params=params, headers=headers
            )
        except httpx.HTTPError as error:
            raise LiteratureSearchError(
                code="CINII_UNAVAILABLE",
                message="CiNii 服务暂时不可用",
                retryable=True,
            ) from error
        if response.status_code in _RETRYABLE_STATUS_CODES:
            raise LiteratureSearchError(
                code="CINII_UNAVAILABLE",
                message=f"CiNii 返回 {response.status_code}",
                retryable=True,
                provider_status=response.status_code,
            )
        if response.status_code != 200:
            raise LiteratureSearchError(
                code="CINII_REQUEST_REJECTED",
                message=f"CiNii 拒绝请求（{response.status_code}）",
                retryable=False,
                provider_status=response.status_code,
            )
        try:
            data = cast("dict[str, Any]", response.json())
        except ValueError as error:
            raise LiteratureSearchError(
                code="CINII_BAD_RESPONSE",
                message="CiNii 返回了无法解析的响应",
                retryable=False,
                provider_status=response.status_code,
            ) from error
        return self._parse(data)

    def _parse(self, data: dict[str, Any]) -> LiteratureSearchResult:
        raw_items = data.get("items")
        items = (
            cast("list[object]", raw_items) if isinstance(raw_items, list) else []
        )
        hits = tuple(
            hit
            for item in items
            if isinstance(item, dict)
            for hit in [_parse_item(cast("dict[str, Any]", item))]
            if hit is not None
        )
        total = _first_int(data, "totalResults", "total", "opensearch:totalResults")
        return LiteratureSearchResult(hits=hits, total=total or len(hits))

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()


def _first_int(data: dict[str, Any], *keys: str) -> int:
    for key in keys:
        value = data.get(key)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.isdigit():
            return int(value)
    return 0


def _as_str(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _first_str(item: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = _as_str(item.get(key))
        if value:
            return value
    return ""


def _names(value: object) -> tuple[str, ...]:
    """Normalize CiNii author fields (str | list | dict shapes) to names."""
    names: list[str] = []

    def collect(node: object) -> None:
        if isinstance(node, str):
            text = node.strip()
            if text:
                names.append(text)
        elif isinstance(node, dict):
            mapping = cast("dict[str, Any]", node)
            for key in ("@name", "name", "author"):
                inner = mapping.get(key)
                if isinstance(inner, str) and inner.strip():
                    names.append(inner.strip())
                    return
            for inner in mapping.values():
                collect(inner)
        elif isinstance(node, list):
            for inner in cast("list[object]", node):
                collect(inner)

    collect(value)
    return tuple(dict.fromkeys(names))


def _year_of(item: dict[str, Any]) -> str:
    for key in ("date", "issued", "dcdate", "created"):
        match = _YEAR_PATTERN.search(_first_str(item, key))
        if match:
            return match.group(0)
    return ""


def _parse_item(item: dict[str, Any]) -> LiteratureHit | None:
    title = _first_str(item, "title", "dc:title")
    url = _first_str(item, "link", "@id", "id")
    if not title and not url:
        return None
    authors: tuple[str, ...] = ()
    for key in ("author", "contributor", "creator"):
        found = _names(item.get(key))
        if found:
            authors = found
            break
    snippet = _first_str(item, "description", "summary", "abstract")
    if len(snippet) > 300:
        snippet = snippet[:300].rstrip() + "…"
    return LiteratureHit(
        source="cinii",
        title_ja=title,
        authors=authors,
        journal=_first_str(
            item, "journal", "publication", "dcpublisher", "container-title"
        ),
        year=_year_of(item),
        url=url,
        snippet=snippet,
    )
