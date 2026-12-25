"""
CiNii Research API クライアント
日本の学術論文データベース CiNii Research との連携を提供
"""

import os
import asyncio
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import httpx


@dataclass
class CiNiiArticle:
    """CiNii論文データ"""
    crid: str
    title: str
    creators: List[str]
    publication_name: Optional[str] = None
    volume: Optional[str] = None
    number: Optional[str] = None
    pages: Optional[str] = None
    publication_date: Optional[str] = None
    abstract: Optional[str] = None
    abstract_license_flag: Optional[str] = None
    doi: Optional[str] = None
    url: str = ""
    full_text_links: Optional[List[Dict[str, str]]] = None


@dataclass
class CiNiiSearchResult:
    """CiNii検索結果"""
    total_results: int
    start_index: int
    items_per_page: int
    items: List[CiNiiArticle]


class CiNiiClient:
    """CiNii Research API クライアント"""

    BASE_URL = "https://cir.nii.ac.jp"

    def __init__(self, app_id: Optional[str] = None):
        self.app_id = app_id or os.getenv("CINII_APP_ID")
        if not self.app_id:
            raise ValueError(
                "CINII_APP_ID が設定されていません。\n"
                "CiNii API のアプリケーションIDを取得して設定してください。\n"
                "取得方法: https://support.nii.ac.jp/ja/cinii/api/developer"
            )

    def _extract_crid(self, url: str) -> str:
        """URLからCRIDを抽出"""
        import re
        match = re.search(r'crid/(\d+)', url)
        if match:
            return match.group(1)
        if url.isdigit():
            return url
        raise ValueError(f"無効なCRID形式: {url}")

    def _extract_string_value(self, value: Any) -> Optional[str]:
        """文字列またはオブジェクトから文字列値を抽出"""
        if value is None:
            return None
        if isinstance(value, str):
            return value
        if isinstance(value, list):
            # 日本語を優先
            for item in value:
                if isinstance(item, dict) and item.get("@language") == "ja":
                    return item.get("@value")
            # なければ最初の値
            if value and isinstance(value[0], dict):
                return value[0].get("@value")
            if value and isinstance(value[0], str):
                return value[0]
        if isinstance(value, dict) and "@value" in value:
            return value["@value"]
        return None

    def _extract_title(self, article: Dict[str, Any]) -> str:
        """タイトルを抽出"""
        # 検索結果の場合
        if "title" in article and isinstance(article["title"], str):
            return article["title"]
        # 個別取得の場合
        dc_title = self._extract_string_value(article.get("dc:title"))
        if dc_title:
            return dc_title
        return ""

    def _normalize_creators(self, creator: Any) -> List[str]:
        """著者情報を配列に正規化"""
        if creator is None:
            return []
        if isinstance(creator, str):
            return [creator]
        if isinstance(creator, list):
            result = []
            for c in creator:
                if isinstance(c, str):
                    result.append(c)
                elif isinstance(c, dict):
                    name = c.get("name") or c.get("@value") or c.get("@id", "")
                    if name:
                        result.append(name)
            return result
        return []

    def _extract_abstract(self, article: Dict[str, Any]) -> Optional[str]:
        """抄録を抽出"""
        desc = self._extract_string_value(article.get("description"))
        if desc:
            return desc
        dc_desc = self._extract_string_value(article.get("dc:description"))
        if dc_desc:
            return dc_desc
        return None

    def _extract_publication_name(self, article: Dict[str, Any]) -> Optional[str]:
        """刊行物名を抽出"""
        if article.get("prism:publicationName"):
            return article["prism:publicationName"]
        is_part_of = article.get("dc:isPartOf")
        if is_part_of:
            if isinstance(is_part_of, str):
                return is_part_of
            if isinstance(is_part_of, dict):
                return is_part_of.get("name") or is_part_of.get("prism:publicationName")
        return None

    def _extract_doi(self, identifiers: Any) -> Optional[str]:
        """DOIを抽出"""
        if identifiers is None:
            return None
        if isinstance(identifiers, str):
            if identifiers.startswith("10."):
                return identifiers
            return None
        if isinstance(identifiers, list):
            for item in identifiers:
                if isinstance(item, dict) and item.get("@type", "").lower() == "doi":
                    return item.get("@value")
        return None

    def _format_pages(self, start: Optional[str], end: Optional[str]) -> Optional[str]:
        """ページ情報をフォーマット"""
        if not start and not end:
            return None
        if start and end:
            return f"{start}-{end}"
        return start or end

    def _transform_article(self, article: Dict[str, Any]) -> CiNiiArticle:
        """APIレスポンスをCiNiiArticleに変換"""
        crid = self._extract_crid(article.get("@id", ""))

        url = article.get("@id", "")
        if url.endswith(".json"):
            url = url.replace(".json", "")

        # 本文リンクを抽出
        full_text_links = []
        dc_source = article.get("dc:source", [])
        if isinstance(dc_source, list):
            for source in dc_source:
                if isinstance(source, dict) and source.get("@id"):
                    full_text_links.append({
                        "url": source["@id"],
                        "source": source.get("dc:title", "不明")
                    })

        return CiNiiArticle(
            crid=crid,
            title=self._extract_title(article),
            creators=self._normalize_creators(article.get("dc:creator")),
            publication_name=self._extract_publication_name(article),
            volume=article.get("prism:volume"),
            number=article.get("prism:number"),
            pages=self._format_pages(
                article.get("prism:startingPage"),
                article.get("prism:endingPage")
            ),
            publication_date=article.get("prism:publicationDate") or article.get("dc:date"),
            abstract=self._extract_abstract(article),
            abstract_license_flag=article.get("abstractLicenseFlag"),
            doi=self._extract_doi(article.get("dc:identifier")),
            url=url,
            full_text_links=full_text_links if full_text_links else None
        )

    async def search(
        self,
        query: Optional[str] = None,
        title: Optional[str] = None,
        creator: Optional[str] = None,
        affiliation: Optional[str] = None,
        publication_title: Optional[str] = None,
        issn: Optional[str] = None,
        from_year: Optional[str] = None,
        until_year: Optional[str] = None,
        has_full_text: Optional[bool] = None,
        count: int = 20,
        start: int = 1,
        sortorder: int = 4,
        search_type: str = "articles"
    ) -> CiNiiSearchResult:
        """
        CiNii Researchで論文を検索

        Args:
            query: フリーワード検索
            title: タイトル検索
            creator: 著者名検索
            affiliation: 所属機関検索
            publication_title: 刊行物名検索
            issn: ISSN検索
            from_year: 検索開始年（YYYY形式）
            until_year: 検索終了年（YYYY形式）
            has_full_text: 本文リンクありのみ
            count: 取得件数（1-200）
            start: 開始位置
            sortorder: ソート順（0:新しい順, 1:古い順, 4:関連度順, 10:被引用数順）
            search_type: 検索種別（all, articles, books, dissertations, data, projects）

        Returns:
            CiNiiSearchResult: 検索結果
        """
        # 少なくとも1つの検索条件が必要
        if not any([query, title, creator, publication_title]):
            raise ValueError(
                "検索条件を少なくとも1つ指定してください（query, title, creator, publication_title のいずれか）"
            )

        params = {
            "appid": self.app_id,
            "format": "json",
            "lang": "ja",
            "count": str(min(max(1, count), 200)),
            "start": str(max(1, start)),
            "sortorder": str(sortorder),
        }

        if query:
            params["q"] = query
        if title:
            params["title"] = title
        if creator:
            params["creator"] = creator
        if affiliation:
            params["affiliation"] = affiliation
        if publication_title:
            params["publicationTitle"] = publication_title
        if issn:
            params["issn"] = issn
        if from_year:
            params["from"] = from_year
        if until_year:
            params["until"] = until_year
        if has_full_text is not None:
            params["hasLinkToFullText"] = str(has_full_text).lower()

        url = f"{self.BASE_URL}/opensearch/{search_type}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

        items = [self._transform_article(item) for item in data.get("items", [])]

        return CiNiiSearchResult(
            total_results=data.get("opensearch:totalResults", 0),
            start_index=data.get("opensearch:startIndex", 1),
            items_per_page=data.get("opensearch:itemsPerPage", len(items)),
            items=items
        )


def article_to_ris(article: CiNiiArticle) -> str:
    """CiNiiArticleをRIS形式に変換"""
    lines = ["TY  - JOUR"]

    if article.title:
        lines.append(f"TI  - {article.title}")

    for author in article.creators:
        lines.append(f"AU  - {author}")

    if article.publication_date:
        year = article.publication_date[:4]
        lines.append(f"PY  - {year}")

    if article.publication_name:
        lines.append(f"JO  - {article.publication_name}")

    if article.volume:
        lines.append(f"VL  - {article.volume}")

    if article.number:
        lines.append(f"IS  - {article.number}")

    if article.pages:
        parts = article.pages.split("-")
        if len(parts) >= 1 and parts[0]:
            lines.append(f"SP  - {parts[0]}")
        if len(parts) >= 2 and parts[1]:
            lines.append(f"EP  - {parts[1]}")

    if article.doi:
        lines.append(f"DO  - {article.doi}")

    if article.abstract:
        lines.append(f"AB  - {article.abstract}")

    lines.append(f"UR  - {article.url}")
    lines.append("ER  - ")

    return "\n".join(lines)


async def delay(ms: int):
    """遅延関数（レート制限対策）"""
    await asyncio.sleep(ms / 1000)
