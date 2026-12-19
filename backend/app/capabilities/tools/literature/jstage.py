"""J-STAGE WebAPI client (``api.jstage.jst.go.jp/searchapi/do``, service=3).

Free, keyless, returns Atom/OpenSearch/PRISM XML. Documented pitfalls handled
here: HTTP 200 even on error (status lives in ``result/status``), zero hits
still emit one empty ``entry``, ``WARN_*`` statuses are non-fatal while
``ERR_*``/``SYS_ERR_*`` are fatal, and ``ERR_003`` (concurrency limit) is
retryable.

License note: commercial use of the J-STAGE WebAPI requires a prior
application to JST (利用申請書); keep this tool disabled until approved.
"""

import asyncio
import logging
import xml.etree.ElementTree as ET
from collections.abc import Iterator

import httpx
from defusedxml import ElementTree as safe_et
from defusedxml.common import DefusedXmlException

from app.capabilities.tools.literature.types import (
    LiteratureHit,
    LiteratureSearchError,
    LiteratureSearchResult,
)

logger = logging.getLogger(__name__)

_ENDPOINT = "https://api.jstage.jst.go.jp/searchapi/do"
_SERVICE_ARTICLES = "3"
_MAX_COUNT = 100
_RETRYABLE_STATUS_CODES = frozenset({408, 425, 429, 500, 502, 503, 504})
_RETRYABLE_API_CODES = frozenset({"ERR_003"})


class JStageClient:
    def __init__(
        self,
        *,
        endpoint: str | None = None,
        connect_timeout: float = 10.0,
        read_timeout: float = 30.0,
        max_retries: int = 1,
        retry_base_delay: float = 0.3,
        client: httpx.AsyncClient | None = None,
    ) -> None:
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
            "service": _SERVICE_ARTICLES,
            "text": query,
            "count": str(min(count, _MAX_COUNT)),
            "start": "1",
        }
        headers = {"User-Agent": "zai-chat-jstage-client/1.0"}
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
                code="JSTAGE_UNAVAILABLE",
                message="J-STAGE 服务暂时不可用",
                retryable=True,
            ) from error
        if response.status_code in _RETRYABLE_STATUS_CODES:
            raise LiteratureSearchError(
                code="JSTAGE_UNAVAILABLE",
                message=f"J-STAGE 返回 {response.status_code}",
                retryable=True,
                provider_status=response.status_code,
            )
        if response.status_code != 200:
            raise LiteratureSearchError(
                code="JSTAGE_REQUEST_REJECTED",
                message=f"J-STAGE 拒绝请求（{response.status_code}）",
                retryable=False,
                provider_status=response.status_code,
            )
        return self._parse(response.text)

    def _parse(self, xml_text: str) -> LiteratureSearchResult:
        try:
            root = safe_et.fromstring(xml_text)
        except (ET.ParseError, DefusedXmlException) as error:
            raise LiteratureSearchError(
                code="JSTAGE_BAD_RESPONSE",
                message="J-STAGE 返回了无法解析的 XML",
                retryable=False,
            ) from error
        status = ""
        for node in _descendants(root, "status"):
            status = (node.text or "").strip()
            break
        if status.startswith(("ERR_", "SYS_ERR_")):
            raise LiteratureSearchError(
                code=f"JSTAGE_{status}",
                message=f"J-STAGE 检索失败（{status}）",
                retryable=status in _RETRYABLE_API_CODES,
            )
        total = _int_or_zero(_first_descendant_text(root, "totalResults"))
        hits: list[LiteratureHit] = []
        for entry in _children_named(root, "entry"):
            hit = _parse_entry(entry)
            if hit is not None:
                hits.append(hit)
        return LiteratureSearchResult(hits=tuple(hits), total=total)

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _descendants(element: ET.Element, local_name: str) -> Iterator[ET.Element]:
    for node in element.iter():
        if node is not element and _local_name(str(node.tag)) == local_name:
            yield node


def _children_named(element: ET.Element, local_name: str) -> Iterator[ET.Element]:
    for child in element:
        if _local_name(str(child.tag)) == local_name:
            yield child


def _first_descendant_text(element: ET.Element, local_name: str) -> str:
    for node in _descendants(element, local_name):
        text = (node.text or "").strip()
        if text:
            return text
    return ""


def _child_text(parent: ET.Element, local_name: str) -> str:
    for child in parent:
        if _local_name(str(child.tag)) == local_name:
            text = (child.text or "").strip()
            if text:
                return text
    return ""


def _author_names(entry: ET.Element) -> tuple[str, ...]:
    for lang in ("ja", "en"):
        names: list[str] = []
        for author_node in _descendants(entry, "author"):
            for child in author_node:
                if _local_name(str(child.tag)) != lang:
                    continue
                text = _child_text(child, "name")
                if text:
                    names.append(text)
        if names:
            return tuple(names)
    return ()


def _parse_entry(entry: ET.Element) -> LiteratureHit | None:
    title_holder = next(iter(_descendants(entry, "article_title")), None)
    title_ja = _child_text(title_holder, "ja") if title_holder is not None else ""
    title_en = _child_text(title_holder, "en") if title_holder is not None else ""
    if not title_ja and not title_en:
        return None  # zero-hit placeholder entry

    authors = _author_names(entry)

    journal_holder = next(iter(_descendants(entry, "material_title")), None)
    journal = ""
    if journal_holder is not None:
        journal = _child_text(journal_holder, "ja") or _child_text(
            journal_holder, "en"
        )

    doi = _first_descendant_text(entry, "doi")
    year = _first_descendant_text(entry, "pubyear")

    link_holder = next(iter(_descendants(entry, "article_link")), None)
    url = ""
    if link_holder is not None:
        url = _child_text(link_holder, "ja") or _child_text(link_holder, "en")
    if not url:
        for link_node in _descendants(entry, "link"):
            href = link_node.get("href")
            if isinstance(href, str) and href:
                url = href
                break

    return LiteratureHit(
        source="jstage",
        title_ja=title_ja,
        title_en=title_en,
        authors=authors,
        journal=journal,
        year=year,
        doi=doi,
        url=url,
    )


def _int_or_zero(value: str) -> int:
    try:
        return int(value)
    except ValueError:
        return 0
