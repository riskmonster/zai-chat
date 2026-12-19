"""Literature tools: J-STAGE XML parsing, CiNii JSON parsing, tool invoke."""

from collections.abc import Mapping
from uuid import uuid4

import httpx
import pytest

from app.capabilities.tools.base import ToolContext
from app.capabilities.tools.literature.cinii import CiniiClient
from app.capabilities.tools.literature.jstage import JStageClient
from app.capabilities.tools.literature.tool import LiteratureSearchTool
from app.capabilities.tools.literature.types import (
    LiteratureHit,
    LiteratureSearchError,
    LiteratureSearchResult,
)

_JSTAGE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:prism="http://prismstandard.org/namespaces/basic/2.0/"
      xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">
  <result><status>WARN_002</status><message>WARN_002</message></result>
  <opensearch:totalResults>138219</opensearch:totalResults>
  <entry>
    <article_title>
      <en><![CDATA[The Current Status of Diabetes Nursing]]></en>
      <ja><![CDATA[糖尿病看護の現状]]></ja>
    </article_title>
    <article_link>
      <en>https://www.jstage.jst.go.jp/article/x/1/1/_article</en>
      <ja>https://www.jstage.jst.go.jp/article/x/1/1/_article/-char/ja/</ja>
    </article_link>
    <author><ja><name><![CDATA[正木 治恵]]></name></ja></author>
    <material_title><ja><![CDATA[文化看護学会誌]]></ja></material_title>
    <pubyear>2015</pubyear>
    <prism:doi>10.24658/bunkakango.7.1_1_22</prism:doi>
  </entry>
</feed>
"""

_JSTAGE_EMPTY_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">
  <result><status>ERR_001</status><message>ERR_001</message></result>
  <opensearch:totalResults></opensearch:totalResults>
  <entry><article_title><en/><ja/></article_title></entry>
</feed>
"""


def _jstage_client(handler_body: str) -> JStageClient:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, text=handler_body)
    )
    return JStageClient(
        client=httpx.AsyncClient(transport=transport), max_retries=0
    )


async def test_jstage_search_parses_atom_entries() -> None:
    client = _jstage_client(_JSTAGE_XML)
    result = await client.search("糖尿病", count=5)
    assert result.total == 138219
    assert len(result.hits) == 1
    hit = result.hits[0]
    assert hit.source == "jstage"
    assert hit.title_ja == "糖尿病看護の現状"
    assert hit.title_en == "The Current Status of Diabetes Nursing"
    assert hit.authors == ("正木 治恵",)
    assert hit.journal == "文化看護学会誌"
    assert hit.year == "2015"
    assert hit.doi == "10.24658/bunkakango.7.1_1_22"
    assert hit.url.endswith("/_article/-char/ja/")
    await client.close()


async def test_jstage_zero_hit_error_status_raises() -> None:
    client = _jstage_client(_JSTAGE_EMPTY_XML)
    with pytest.raises(LiteratureSearchError) as error:
        await client.search("存在しない語", count=5)
    assert error.value.code == "JSTAGE_ERR_001"
    await client.close()


_JSTAGE_OK_WITH_EMPTY_ENTRY_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">
  <opensearch:totalResults>1</opensearch:totalResults>
  <entry>
    <article_title><en/><ja/></article_title>
  </entry>
</feed>
"""


async def test_jstage_empty_entry_without_error_is_skipped() -> None:
    client = _jstage_client(_JSTAGE_OK_WITH_EMPTY_ENTRY_XML)
    result = await client.search("x", count=1)
    assert result.hits == ()
    assert result.total == 1
    await client.close()


_CINII_JSON = {
    "items": [
        {
            "title": "糖尿病の食事療法に関する研究",
            "link": "https://cir.nii.ac.jp/crid/123",
            "author": [{"@name": "山田 太郎"}, {"@name": "鈴木 花子"}],
            "date": "2020-05-01",
            "description": "本研究は糖尿病患者の食事療法について検討した。",
            "journal": "日本糖尿病学会誌",
        },
        {"unrelated": True},
    ],
    "totalResults": "42",
}


def _cinii_client(payload: Mapping[str, object]) -> CiniiClient:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json=payload)
    )
    return CiniiClient(
        appid="test-appid",
        client=httpx.AsyncClient(transport=transport),
        max_retries=0,
    )


async def test_cinii_search_parses_items() -> None:
    client = _cinii_client(_CINII_JSON)
    result = await client.search("糖尿病", count=5)
    assert result.total == 42
    assert len(result.hits) == 1
    hit = result.hits[0]
    assert hit.source == "cinii"
    assert hit.title_ja == "糖尿病の食事療法に関する研究"
    assert hit.authors == ("山田 太郎", "鈴木 花子")
    assert hit.year == "2020"
    assert hit.journal == "日本糖尿病学会誌"
    assert "食事療法" in hit.snippet
    await client.close()


async def test_cinii_requires_appid() -> None:
    with pytest.raises(LiteratureSearchError) as error:
        CiniiClient(appid="  ")
    assert error.value.code == "CINII_APPID_MISSING"


def _ctx() -> ToolContext:
    return ToolContext(
        run_id=uuid4(),
        assistant_message_id=uuid4(),
        user_id=uuid4(),
        question="糖尿病の最新研究",
        skill_id="translate",
        sub_skill_id=None,
        params={},
        request_id="req-test",
    )


class _FakeClient:
    def __init__(self, result: LiteratureSearchResult) -> None:
        self._result = result
        self.queries: list[str] = []

    async def search(
        self, query: str, *, count: int, request_id: str | None = None
    ) -> LiteratureSearchResult:
        self.queries.append(query)
        return self._result

    async def close(self) -> None:
        return None


async def test_tool_invoke_formats_note() -> None:
    hit = LiteratureHit(
        source="jstage",
        title_ja="糖尿病看護の現状",
        title_en="Status of Diabetes Nursing",
        authors=("正木 治恵",),
        journal="文化看護学会誌",
        year="2015",
        doi="10.1/x",
        url="https://example.com/a",
    )
    client = _FakeClient(LiteratureSearchResult(hits=(hit,), total=1))
    tool = LiteratureSearchTool(
        tool_id="literature.search_jstage",
        source_label="J-STAGE",
        client=client,
    )
    result = await tool.invoke(_ctx(), {"query": "糖尿病", "count": 5})
    assert result.status == "succeeded"
    assert result.summary == {"hits": 1, "total": 1}
    assert result.note is not None
    assert "糖尿病看護の現状" in result.note
    assert "10.1/x" in result.note
    assert client.queries == ["糖尿病"]


async def test_tool_invoke_falls_back_to_question_and_maps_error() -> None:
    class _Failing:
        async def search(
            self, query: str, *, count: int, request_id: str | None = None
        ) -> LiteratureSearchResult:
            raise LiteratureSearchError(
                code="JSTAGE_ERR_003", message="x", retryable=True
            )

        async def close(self) -> None:
            return None

    tool = LiteratureSearchTool(
        tool_id="literature.search_jstage",
        source_label="J-STAGE",
        client=_Failing(),
    )
    result = await tool.invoke(_ctx(), {})
    assert result.status == "failed"
    assert result.error_code == "JSTAGE_ERR_003"
