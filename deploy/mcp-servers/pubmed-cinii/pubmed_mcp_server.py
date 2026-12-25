"""
PubMed + CiNii MCP Server

This server implements the Model Context Protocol (MCP) with PubMed and CiNii Research API integration
providing search, abstract retrieval, and full-text capabilities for both English and Japanese literature.
"""

import asyncio
import json
import logging
import os
import time
from typing import Dict, List, Any, Optional
from urllib.parse import quote_plus
import xml.etree.ElementTree as ET

import httpx
import xmltodict
from dotenv import load_dotenv
from fastmcp import FastMCP
from collections import deque

from ris_exporter import RISExporter
from cinii_api import CiNiiClient, CiNiiArticle, article_to_ris as cinii_article_to_ris

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=getattr(logging, os.getenv("LOG_LEVEL", "INFO")))
logger = logging.getLogger(__name__)

# NCBI Configuration
NCBI_API_KEY = os.getenv("NCBI_API_KEY")
NCBI_TOOL_NAME = os.getenv("NCBI_TOOL_NAME", "PubMedMCPServer")
NCBI_EMAIL = os.getenv("NCBI_EMAIL", "pubmed.mcp.server@example.com")
NCBI_BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
PMC_OA_URL = "https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi"
ICITE_API_URL = "https://icite.od.nih.gov/api/pubs"

# CiNii Configuration
CINII_APP_ID = os.getenv("CINII_APP_ID")

# Rate limiting - 10 req/s with API key, 3 req/s without
MAX_REQUESTS_PER_SECOND = 10 if NCBI_API_KEY else 3

class StrictRateLimiter:
    """Strict rate limiter that ensures exact req/s limits"""

    def __init__(self, max_requests: int, window_seconds: int = 1):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = deque()
        self.lock = asyncio.Lock()

    async def acquire(self):
        """Acquire permission to make a request, blocking if necessary"""
        async with self.lock:
            now = time.time()

            while self.requests and self.requests[0] <= now - self.window_seconds:
                self.requests.popleft()

            if len(self.requests) >= self.max_requests:
                sleep_time = (self.requests[0] + self.window_seconds) - now + 0.001
                if sleep_time > 0:
                    logger.debug(f"Rate limit reached, sleeping for {sleep_time:.3f} seconds")
                    await asyncio.sleep(sleep_time)
                    return await self.acquire()

            self.requests.append(now)

rate_limiter = StrictRateLimiter(MAX_REQUESTS_PER_SECOND)

# Server configuration
server_instructions = """
This MCP server provides PubMed/PMC and CiNii Research capabilities with the following tools:

**PubMed Tools (English literature):**
1. search: PubMed queries with MeSH support (1-200 results)
2. fetch: Retrieve abstract for a single PMID
3. fetch_batch: Retrieve abstracts for multiple PMIDs
4. get_full_text: Retrieve full-text content for PMCIDs
5. count: Get result count for a query
6. find_similar_articles: Find similar articles using PubMed's recommendation
7. export_to_ris: Export articles to RIS format
8. get_citation_counts: Get citation counts using NIH iCite API
9. download_pdfs: Download PDF files for PMCIDs

**CiNii Tools (Japanese literature - 日本語文献):**
10. search_japanese: Search CiNii Research for Japanese academic papers
11. export_to_ris_japanese: Export CiNii articles to RIS format

All queries respect API rate limits and usage policies.
"""


class PubMedAPIError(Exception):
    """Custom exception for PubMed API errors"""
    pass


class PubMedClient:
    """Client for interacting with NCBI E-utilities and PMC APIs"""

    def __init__(self):
        self.session = httpx.AsyncClient(timeout=30.0)
        self.common_params = {
            "tool": NCBI_TOOL_NAME,
            "email": NCBI_EMAIL,
        }
        if NCBI_API_KEY:
            self.common_params["api_key"] = NCBI_API_KEY

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.aclose()

    async def _make_request(self, url: str, params: Dict[str, Any], method: str = "GET") -> httpx.Response:
        """Make rate-limited HTTP request"""
        await rate_limiter.acquire()

        params.update(self.common_params)

        try:
            if method == "GET":
                response = await self.session.get(url, params=params)
            else:
                response = await self.session.post(url, data=params)

            if response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", 60))
                logger.warning(f"NCBI rate limit exceeded. Waiting {retry_after} seconds.")
                await asyncio.sleep(retry_after)
                return await self._make_request(url, params, method)

            response.raise_for_status()
            return response

        except httpx.RequestError as e:
            logger.error(f"Request failed: {e}")
            raise PubMedAPIError(f"Network request failed: {e}")

    async def search_pubmed(self, query: str, retmax: int = 100, retstart: int = 0, sort: str = "relevance") -> Dict[str, Any]:
        """Search PubMed using esearch and esummary with PMCID detection"""
        search_params = {
            "db": "pubmed",
            "term": query,
            "retmode": "json",
            "retmax": retmax,
            "retstart": retstart,
            "usehistory": "y",
            "sort": sort
        }

        logger.info(f"Searching PubMed: {query} (sort: {sort})")
        search_response = await self._make_request(f"{NCBI_BASE_URL}/esearch.fcgi", search_params)
        search_data = search_response.json()

        if "esearchresult" not in search_data:
            raise PubMedAPIError("Invalid response from esearch")

        result = search_data["esearchresult"]
        pmids = result.get("idlist", [])
        count = int(result.get("count", 0))

        if not pmids:
            return {"count": count, "items": [], "retmax": retmax, "retstart": retstart}

        summary_params = {
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "json"
        }

        summary_response = await self._make_request(f"{NCBI_BASE_URL}/esummary.fcgi", summary_params)
        summary_data = summary_response.json()

        items = []
        if "result" in summary_data:
            for pmid in pmids:
                if pmid in summary_data["result"]:
                    paper = summary_data["result"][pmid]

                    pmcid = None
                    if "articleids" in paper:
                        for article_id in paper["articleids"]:
                            if article_id.get("idtype") == "pmc":
                                pmcid = article_id.get("value")
                                break

                    item = {
                        "pmid": pmid,
                        "pmcid": pmcid,
                        "title": paper.get("title", "No title available"),
                        "pubdate": paper.get("pubdate", "Unknown"),
                        "journal": paper.get("fulljournalname", paper.get("source", "Unknown journal")),
                        "authors": [author.get("name", "") for author in paper.get("authors", [])],
                        "full_text_available": pmcid is not None
                    }
                    items.append(item)

        return {"count": count, "items": items, "retmax": retmax, "retstart": retstart}

    async def count_search(self, query: str) -> Dict[str, Any]:
        """Get only the count of search results"""
        search_params = {
            "db": "pubmed",
            "term": query,
            "retmode": "json",
            "retmax": 0,
        }

        logger.info(f"Counting results for query: {query}")
        search_response = await self._make_request(f"{NCBI_BASE_URL}/esearch.fcgi", search_params)
        search_data = search_response.json()

        if "esearchresult" not in search_data:
            raise PubMedAPIError("Invalid response from esearch")

        result = search_data["esearchresult"]
        count = int(result.get("count", 0))
        query_translation = result.get("querytranslation", "")

        warning_list = result.get("warninglist", {})
        warnings = []
        if warning_list:
            phrase_ignored = warning_list.get("phraseignored", [])
            quoted_phrase_not_found = warning_list.get("quotedphrasefound", [])
            if phrase_ignored:
                warnings.extend(phrase_ignored)
            if quoted_phrase_not_found:
                warnings.extend(quoted_phrase_not_found)

        return {
            "query": query,
            "count": count,
            "query_translation": query_translation,
            "warnings": warnings
        }

    async def find_similar_articles(self, pmid: str, retmax: int = 20) -> Dict[str, Any]:
        """Find similar articles using metadata-based search"""
        if not pmid or not pmid.strip():
            return {"reference_pmid": pmid, "similar_articles": [], "count": 0, "error": "No PMID provided"}

        if retmax < 1:
            retmax = 1
        elif retmax > 100:
            retmax = 100

        try:
            fetch_params = {
                "db": "pubmed",
                "id": pmid.strip(),
                "retmode": "xml",
                "rettype": "abstract"
            }

            logger.info(f"Getting article metadata for PMID: {pmid}")
            fetch_response = await self._make_request(f"{NCBI_BASE_URL}/efetch.fcgi", fetch_params, method="POST")

            root = ET.fromstring(fetch_response.text)

            mesh_terms = []
            for mesh_heading in root.findall(".//MeshHeading"):
                descriptor = mesh_heading.find("DescriptorName")
                if descriptor is not None:
                    mesh_terms.append(descriptor.text)

            title_elem = root.find(".//ArticleTitle")
            title = title_elem.text if title_elem is not None else ""

            if not mesh_terms and not title:
                return {"reference_pmid": pmid, "similar_articles": [], "count": 0, "error": "Could not extract metadata"}

            search_terms = []
            for mesh_term in mesh_terms[:3]:
                search_terms.append(f'"{mesh_term}"[MeSH Terms]')

            if title:
                title_words = [word.strip('.,;:()[]{}').lower()
                             for word in title.split()
                             if len(word) > 3 and word.lower() not in
                             ['the', 'and', 'for', 'with', 'from', 'that', 'this', 'study', 'analysis']]
                for word in title_words[:2]:
                    search_terms.append(f'"{word}"[Title/Abstract]')

            if not search_terms:
                return {"reference_pmid": pmid, "similar_articles": [], "count": 0, "error": "Could not build search query"}

            search_query = " OR ".join(search_terms)
            search_query += f" NOT {pmid}[PMID]"

            search_params = {
                "db": "pubmed",
                "term": search_query,
                "retmode": "json",
                "retmax": retmax,
                "sort": "relevance",
                "usehistory": "y"
            }

            search_response = await self._make_request(f"{NCBI_BASE_URL}/esearch.fcgi", search_params)
            search_data = search_response.json()

            if "esearchresult" not in search_data:
                return {"reference_pmid": pmid, "similar_articles": [], "count": 0, "error": "Invalid search response"}

            result = search_data["esearchresult"]
            similar_pmids = result.get("idlist", [])

            if not similar_pmids:
                return {"reference_pmid": pmid, "similar_articles": [], "count": 0, "error": "No similar articles found"}

            summary_params = {"db": "pubmed", "id": ",".join(similar_pmids), "retmode": "json"}
            summary_response = await self._make_request(f"{NCBI_BASE_URL}/esummary.fcgi", summary_params)
            summary_data = summary_response.json()

            similar_articles = []
            if "result" in summary_data:
                for pmid_id in similar_pmids:
                    if pmid_id in summary_data["result"]:
                        paper = summary_data["result"][pmid_id]
                        pmcid = None
                        if "articleids" in paper:
                            for article_id in paper["articleids"]:
                                if article_id.get("idtype") == "pmc":
                                    pmcid = article_id.get("value")
                                    break

                        similar_articles.append({
                            "pmid": pmid_id,
                            "pmcid": pmcid,
                            "title": paper.get("title", "No title available"),
                            "authors": [author.get("name", "") for author in paper.get("authors", [])],
                            "journal": paper.get("fulljournalname", paper.get("source", "Unknown journal")),
                            "pubdate": paper.get("pubdate", "Unknown"),
                            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid_id}/",
                            "full_text_available": pmcid is not None
                        })

            return {"reference_pmid": pmid, "similar_articles": similar_articles, "count": len(similar_articles), "error": None}

        except Exception as e:
            logger.error(f"Failed to find similar articles for PMID {pmid}: {e}")
            return {"reference_pmid": pmid, "similar_articles": [], "count": 0, "error": str(e)}

    async def get_abstracts(self, pmids: List[str]) -> List[Dict[str, Any]]:
        """Get abstracts for given PMIDs using efetch"""
        if not pmids:
            return []

        fetch_params = {
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "xml",
            "rettype": "abstract"
        }

        logger.info(f"Fetching abstracts for {len(pmids)} PMIDs")
        response = await self._make_request(f"{NCBI_BASE_URL}/efetch.fcgi", fetch_params, method="POST")

        try:
            root = ET.fromstring(response.text)
            items = []

            for article in root.findall(".//PubmedArticle"):
                pmid_elem = article.find(".//MedlineCitation/PMID")
                if pmid_elem is None:
                    continue

                pmid = pmid_elem.text
                title_elem = article.find(".//Article/ArticleTitle")
                title = title_elem.text if title_elem is not None else "No title available"

                abstract_texts = []
                for abstract_elem in article.findall(".//Abstract/AbstractText"):
                    label = abstract_elem.get("Label")
                    text = abstract_elem.text or ""
                    if label:
                        abstract_texts.append(f"{label}: {text}")
                    else:
                        abstract_texts.append(text)

                abstract = "\n".join(abstract_texts) if abstract_texts else "No abstract available"

                journal_elem = article.find(".//Journal/Title")
                journal = journal_elem.text if journal_elem is not None else "Unknown journal"

                year_elem = article.find(".//PubDate/Year")
                year = year_elem.text if year_elem is not None else "Unknown"

                authors = []
                for author_elem in article.findall(".//AuthorList/Author"):
                    forename = author_elem.find("ForeName")
                    lastname = author_elem.find("LastName")
                    if forename is not None and lastname is not None:
                        authors.append(f"{forename.text} {lastname.text}")

                doi = None
                for article_id in article.findall(".//ArticleId"):
                    if article_id.get("IdType") == "doi":
                        doi = article_id.text
                        break

                items.append({
                    "pmid": pmid,
                    "title": title,
                    "abstract": abstract,
                    "journal": journal,
                    "year": year,
                    "authors": authors,
                    "doi": doi
                })

            return items

        except ET.ParseError as e:
            logger.error(f"XML parsing error: {e}")
            raise PubMedAPIError(f"Failed to parse XML response: {e}")

    def _parse_jats_body(self, jats_xml: str) -> Dict[str, Any]:
        """Parse JATS XML to extract body text content only"""
        try:
            if not jats_xml or "does not allow downloading" in jats_xml:
                return {"body_text": None, "sections": [], "error": "Full text not available"}

            root = ET.fromstring(jats_xml)
            article = root.find('.//article')
            if article is None:
                body = root.find('.//body')
            else:
                body = article.find('.//body')

            if body is None:
                return {"body_text": None, "sections": [], "error": "No body element found"}

            def extract_text_from_element(element):
                text_parts = []
                if element.text:
                    text_parts.append(element.text.strip())
                for child in element:
                    text_parts.extend(extract_text_from_element(child))
                    if child.tail:
                        text_parts.append(child.tail.strip())
                return [t for t in text_parts if t]

            sections = []
            for sec in body.findall('./sec'):
                title_elem = sec.find('./title')
                title = title_elem.text.strip() if title_elem is not None and title_elem.text else "Untitled Section"

                paragraphs = sec.findall('./p')
                section_text_parts = []
                for p in paragraphs:
                    p_text = extract_text_from_element(p)
                    if p_text:
                        section_text_parts.append(" ".join(p_text))

                for subsec in sec.findall('.//sec'):
                    subsec_title = subsec.find('./title')
                    if subsec_title is not None and subsec_title.text:
                        section_text_parts.append(f"\n{subsec_title.text.strip()}:")
                    for p in subsec.findall('./p'):
                        p_text = extract_text_from_element(p)
                        if p_text:
                            section_text_parts.append(" ".join(p_text))

                section_text = "\n\n".join(section_text_parts)
                if section_text:
                    sections.append({"title": title, "text": section_text})

            all_body_text = extract_text_from_element(body)
            full_body_text = " ".join(all_body_text)

            return {"body_text": full_body_text, "sections": sections, "error": None}

        except ET.ParseError as e:
            return {"body_text": None, "sections": [], "error": f"XML parsing error: {str(e)}"}
        except Exception as e:
            return {"body_text": None, "sections": [], "error": f"Error parsing JATS XML: {str(e)}"}

    async def get_full_text(self, pmcid: str) -> Dict[str, Any]:
        """Get full text for a single PMCID"""
        if not pmcid:
            return {"pmcid": None, "sections": [], "parsing_error": None, "pdf_url": None, "status": "error", "error": "No PMCID provided"}

        clean_pmcid = pmcid.replace("PMC", "") if pmcid.startswith("PMC") else pmcid
        full_pmcid = f"PMC{clean_pmcid}"

        try:
            fetch_params = {"db": "pmc", "id": full_pmcid, "retmode": "xml"}
            logger.info(f"Fetching full text for {full_pmcid}")
            xml_response = await self._make_request(f"{NCBI_BASE_URL}/efetch.fcgi", fetch_params, method="POST")

            jats_xml = xml_response.text
            parsed_body = self._parse_jats_body(jats_xml)

            pdf_url = None
            try:
                oa_params = {"id": full_pmcid}
                oa_response = await self._make_request(PMC_OA_URL, oa_params)
                oa_data = xmltodict.parse(oa_response.text)

                if "OA" in oa_data and "records" in oa_data["OA"]:
                    record = oa_data["OA"]["records"].get("record")
                    if record:
                        links = record.get("link", [])
                        if not isinstance(links, list):
                            links = [links]
                        for link in links:
                            if link.get("@format") == "pdf":
                                pdf_url = link.get("@href")
                                break
            except Exception as e:
                logger.warning(f"Could not fetch OA info for {full_pmcid}: {e}")

            return {"pmcid": full_pmcid, "sections": parsed_body["sections"], "parsing_error": parsed_body["error"], "pdf_url": pdf_url, "status": "success"}

        except Exception as e:
            logger.error(f"Failed to fetch full text for {full_pmcid}: {e}")
            return {"pmcid": full_pmcid, "sections": [], "parsing_error": None, "pdf_url": None, "status": "error", "error": str(e)}

    async def get_citation_counts(self, pmids: List[str]) -> List[Dict[str, Any]]:
        """Get citation counts for PMIDs using NIH iCite API"""
        if not pmids:
            return []

        pmids_str = ",".join(pmids[:1000])

        try:
            logger.info(f"Fetching citation counts for {len(pmids[:1000])} PMIDs from iCite")
            response = await self.session.get(ICITE_API_URL, params={"pmids": pmids_str, "format": "json"}, timeout=30.0)
            response.raise_for_status()
            data = response.json()

            results = []
            for item in data.get("data", []):
                pmid = str(item.get("pmid", ""))
                citation_count = item.get("citation_count")
                result = {"pmid": pmid}
                if citation_count is not None:
                    result["citation_count"] = citation_count
                else:
                    result["citation_count"] = None
                    result["note"] = "Citation data not available"
                results.append(result)

            return results

        except Exception as e:
            logger.error(f"Failed to fetch citation counts: {e}")
            return [{"pmid": pmid, "citation_count": None, "error": str(e)} for pmid in pmids]

    async def download_pdfs_batch(self, pmcids: List[str], output_dir: str = ".") -> List[Dict[str, Any]]:
        """Download PDFs for multiple PMCIDs"""
        if not pmcids:
            return []

        os.makedirs(output_dir, exist_ok=True)
        results = []

        for pmcid in pmcids:
            clean_pmcid = pmcid.replace("PMC", "") if pmcid.startswith("PMC") else pmcid
            full_pmcid = f"PMC{clean_pmcid}"

            result = {"pmcid": full_pmcid, "status": "pending", "file_path": None, "error": None}

            try:
                oa_params = {"id": full_pmcid}
                oa_response = await self._make_request(PMC_OA_URL, oa_params)
                oa_data = xmltodict.parse(oa_response.text)

                pdf_url = None
                if "OA" in oa_data and "records" in oa_data["OA"]:
                    record = oa_data["OA"]["records"].get("record")
                    if record:
                        links = record.get("link", [])
                        if not isinstance(links, list):
                            links = [links]
                        for link in links:
                            if link.get("@format") == "pdf":
                                pdf_url = link.get("@href")
                                break

                if not pdf_url:
                    result["status"] = "no_pdf"
                    result["error"] = "PDF not available"
                    results.append(result)
                    continue

                if pdf_url.startswith("ftp://ftp.ncbi.nlm.nih.gov/"):
                    pdf_url = pdf_url.replace("ftp://ftp.ncbi.nlm.nih.gov/", "https://ftp.ncbi.nlm.nih.gov/")

                pdf_response = await self.session.get(pdf_url, follow_redirects=True, timeout=60.0)
                pdf_response.raise_for_status()

                content_type = pdf_response.headers.get("content-type", "")
                if "pdf" not in content_type.lower():
                    result["status"] = "error"
                    result["error"] = f"Response is not PDF (content-type: {content_type})"
                    results.append(result)
                    continue

                file_path = os.path.join(output_dir, f"{full_pmcid}.pdf")
                with open(file_path, "wb") as f:
                    f.write(pdf_response.content)

                result["status"] = "success"
                result["file_path"] = file_path
                result["file_size"] = len(pdf_response.content)
                results.append(result)

            except Exception as e:
                result["status"] = "error"
                result["error"] = str(e)
                results.append(result)

        return results


def create_server() -> FastMCP:
    """Create and configure the MCP server"""

    logger.info(f"Initializing PubMed + CiNii MCP Server")
    if NCBI_API_KEY:
        logger.info("✅ NCBI API key configured - using 10 requests/second rate limit")
    else:
        logger.warning("⚠️  No NCBI API key - using 3 requests/second rate limit")

    if CINII_APP_ID:
        logger.info("✅ CiNii APP ID configured - Japanese literature search enabled")
    else:
        logger.warning("⚠️  No CiNii APP ID - Japanese literature search disabled")

    mcp = FastMCP(name="PubMed + CiNii MCP Server", instructions=server_instructions)

    # ==================== PubMed Tools ====================

    @mcp.tool()
    async def search(query: str, retmax: int = 50, sort: str = "relevance") -> str:
        """
        Search PubMed database with MeSH support and sorting options.

        Args:
            query: Search query string. Supports MeSH terms (e.g., "asthma[mh] AND adult[mh]")
            retmax: Maximum number of results to return (default: 50, max: 200)
            sort: Sort order - "relevance" for Best Match, "pub_date" for Most Recent

        Returns:
            JSON string containing search results with paper metadata
        """
        if not query or not query.strip():
            return json.dumps({"results": []})

        if retmax < 1:
            retmax = 1
        elif retmax > 200:
            retmax = 200

        if sort not in ["relevance", "pub_date"]:
            raise ValueError(f"Invalid sort parameter: {sort}")

        async with PubMedClient() as client:
            try:
                results = await client.search_pubmed(query, retmax=retmax, retstart=0, sort=sort)

                search_results = []
                for item in results['items']:
                    result_item = {
                        "id": item['pmid'],
                        "title": item['title'],
                        "url": f"https://pubmed.ncbi.nlm.nih.gov/{item['pmid']}/"
                    }
                    if item.get('pmcid'):
                        result_item['pmcid'] = item['pmcid']
                        result_item['full_text_available'] = True
                    else:
                        result_item['full_text_available'] = False
                    search_results.append(result_item)

                return json.dumps({"results": search_results})

            except Exception as e:
                logger.error(f"Search failed: {e}")
                raise ValueError(f"Search failed: {str(e)}")

    @mcp.tool()
    async def fetch(id: str) -> str:
        """
        Retrieve abstract for a single PMID.

        Args:
            id: Single PubMed ID (PMID) as string

        Returns:
            JSON string containing document with id, title, text, url, and metadata
        """
        if not id or not id.strip():
            raise ValueError("Single document ID is required")

        pmid = id.strip()
        if ',' in pmid or '[' in pmid or ']' in pmid:
            raise ValueError("fetch tool accepts only a single PMID. Use fetch_batch for multiple PMIDs.")

        async with PubMedClient() as client:
            try:
                abstracts = await client.get_abstracts([pmid])

                if not abstracts:
                    raise ValueError(f"No abstract found for PMID: {pmid}")

                abstract_data = abstracts[0]
                document = {
                    "id": pmid,
                    "title": abstract_data.get("title", "No title available"),
                    "text": abstract_data.get("abstract", "No abstract available"),
                    "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                    "metadata": {
                        "journal": abstract_data.get("journal", "Unknown journal"),
                        "year": abstract_data.get("year", "Unknown"),
                        "authors": abstract_data.get("authors", [])
                    }
                }

                return json.dumps(document)

            except Exception as e:
                logger.error(f"Abstract retrieval failed for PMID {pmid}: {e}")
                raise ValueError(f"Abstract retrieval failed: {str(e)}")

    @mcp.tool()
    async def fetch_batch(pmids: List[str]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Retrieve abstracts for multiple PMIDs in a single batch request.

        Args:
            pmids: List of PubMed IDs (PMIDs) as strings

        Returns:
            Dictionary with 'items' containing abstract data for each PMID
        """
        if not pmids:
            return {"items": []}

        unique_pmids = list(set(str(pmid).strip() for pmid in pmids if str(pmid).strip()))

        if not unique_pmids:
            return {"items": []}

        async with PubMedClient() as client:
            try:
                abstracts = await client.get_abstracts(unique_pmids)
                return {"items": abstracts}
            except Exception as e:
                logger.error(f"Batch abstract retrieval failed: {e}")
                raise ValueError(f"Batch abstract retrieval failed: {str(e)}")

    @mcp.tool()
    async def get_full_text(pmcid: str) -> Dict[str, Any]:
        """
        Retrieve full text content for a single PMCID.

        Args:
            pmcid: PMC ID (with or without 'PMC' prefix)

        Returns:
            Dictionary with sections array containing title and text
        """
        if not pmcid:
            return {"pmcid": None, "sections": [], "parsing_error": "No PMCID provided", "pdf_url": None, "status": "error"}

        clean_pmcid = str(pmcid).strip()

        async with PubMedClient() as client:
            try:
                result = await client.get_full_text(clean_pmcid)
                return result
            except Exception as e:
                logger.error(f"Full text retrieval failed for {clean_pmcid}: {e}")
                return {"pmcid": clean_pmcid, "sections": [], "parsing_error": None, "pdf_url": None, "status": "error", "error": str(e)}

    @mcp.tool()
    async def find_similar_articles(pmid: str, retmax: int = 20) -> Dict[str, Any]:
        """
        Find similar articles for a given PMID.

        Args:
            pmid: PubMed ID of the reference article
            retmax: Maximum number of similar articles (default: 20, max: 100)

        Returns:
            Dictionary containing similar articles with metadata
        """
        if not pmid or not pmid.strip():
            return {"reference_pmid": None, "similar_articles": [], "count": 0, "error": "No PMID provided"}

        clean_pmid = pmid.strip()
        if not clean_pmid.isdigit():
            return {"reference_pmid": clean_pmid, "similar_articles": [], "count": 0, "error": "Invalid PMID format"}

        if retmax < 1:
            retmax = 1
        elif retmax > 100:
            retmax = 100

        async with PubMedClient() as client:
            try:
                result = await client.find_similar_articles(clean_pmid, retmax)
                return result
            except Exception as e:
                logger.error(f"Similar articles search failed for PMID {clean_pmid}: {e}")
                return {"reference_pmid": clean_pmid, "similar_articles": [], "count": 0, "error": str(e)}

    @mcp.tool()
    async def count(query: str) -> str:
        """
        Get the count of search results for query optimization.

        Args:
            query: Search query string

        Returns:
            JSON string containing query, count, query_translation, and warnings
        """
        if not query or not query.strip():
            return json.dumps({"query": query, "count": 0, "query_translation": "", "warnings": []})

        async with PubMedClient() as client:
            try:
                result = await client.count_search(query)
                return json.dumps(result)
            except Exception as e:
                logger.error(f"Count search failed: {e}")
                raise ValueError(f"Count search failed: {str(e)}")

    @mcp.tool()
    async def export_to_ris(pmids: List[str]) -> str:
        """
        Export PubMed articles to RIS format for citation managers.

        Args:
            pmids: List of PubMed IDs (PMIDs) as strings

        Returns:
            RIS formatted text for EndNote/Zotero/Mendeley import
        """
        if not pmids:
            return "Error: No PMIDs provided"

        unique_pmids = list(set(str(pmid).strip() for pmid in pmids if str(pmid).strip()))

        if not unique_pmids:
            return "Error: No valid PMIDs provided"

        async with PubMedClient() as client:
            try:
                abstracts = await client.get_abstracts(unique_pmids)

                if not abstracts:
                    return f"Error: Could not retrieve data for PMIDs: {', '.join(unique_pmids)}"

                ris_text = RISExporter.export_multiple_to_ris(abstracts)

                header = (
                    f"📄 RIS Export Complete ({len(abstracts)} articles)\n\n"
                    "⚠️ IMPORTANT: This RIS file contains minimal metadata.\n"
                    "Please use your citation manager to retrieve complete information from PubMed.\n\n"
                    "```ris\n"
                )
                footer = "```\n\n✅ Ready for import into EndNote/Zotero/Mendeley"

                return f"{header}{ris_text}{footer}"

            except Exception as e:
                logger.error(f"RIS export failed: {e}")
                return f"Error: RIS export failed - {str(e)}"

    @mcp.tool()
    async def get_citation_counts(pmids: List[str]) -> Dict[str, Any]:
        """
        Get citation counts for PMIDs using NIH iCite API.

        Args:
            pmids: List of PubMed IDs (max 1000 per request)

        Returns:
            Dictionary with items array containing pmid and citation_count
        """
        if not pmids:
            return {"items": []}

        unique_pmids = list(set(str(pmid).strip() for pmid in pmids if str(pmid).strip()))

        if not unique_pmids:
            return {"items": []}

        async with PubMedClient() as client:
            try:
                results = await client.get_citation_counts(unique_pmids)
                return {"items": results}
            except Exception as e:
                logger.error(f"Citation count retrieval failed: {e}")
                raise ValueError(f"Citation count retrieval failed: {str(e)}")

    @mcp.tool()
    async def download_pdfs(pmcids: List[str], output_dir: str = "pdfs") -> Dict[str, Any]:
        """
        Download PDF files for multiple PMCIDs.

        Args:
            pmcids: List of PMC IDs (with or without 'PMC' prefix)
            output_dir: Directory to save PDF files (default: "pdfs")

        Returns:
            Dictionary with download status for each PMCID
        """
        if not pmcids:
            return {"items": [], "summary": {"total": 0, "success": 0, "failed": 0, "no_pdf": 0}}

        unique_pmcids = list(set(str(pmcid).strip() for pmcid in pmcids if str(pmcid).strip()))

        if not unique_pmcids:
            return {"items": [], "summary": {"total": 0, "success": 0, "failed": 0, "no_pdf": 0}}

        async with PubMedClient() as client:
            try:
                results = await client.download_pdfs_batch(unique_pmcids, output_dir)
                summary = {
                    "total": len(results),
                    "success": sum(1 for r in results if r["status"] == "success"),
                    "failed": sum(1 for r in results if r["status"] == "error"),
                    "no_pdf": sum(1 for r in results if r["status"] == "no_pdf")
                }
                return {"items": results, "summary": summary}
            except Exception as e:
                logger.error(f"PDF download batch failed: {e}")
                raise ValueError(f"PDF download batch failed: {str(e)}")

    # ==================== CiNii Tools (Japanese Literature) ====================

    @mcp.tool()
    async def search_japanese(
        query: Optional[str] = None,
        title: Optional[str] = None,
        creator: Optional[str] = None,
        affiliation: Optional[str] = None,
        publication_title: Optional[str] = None,
        from_year: Optional[str] = None,
        until_year: Optional[str] = None,
        has_full_text: Optional[bool] = None,
        count: int = 20,
        sortorder: int = 4,
        search_type: str = "articles"
    ) -> str:
        """
        Search CiNii Research for Japanese academic papers (日本語論文検索).

        Args:
            query: Free text search (フリーワード検索)
            title: Search by title (タイトル検索)
            creator: Search by author name (著者名検索)
            affiliation: Search by affiliation (所属機関検索)
            publication_title: Search by journal name (刊行物名検索)
            from_year: Start year YYYY format (検索開始年)
            until_year: End year YYYY format (検索終了年)
            has_full_text: Only papers with full text links (本文リンクありのみ)
            count: Number of results 1-200 (取得件数、デフォルト20)
            sortorder: Sort order - 0:newest, 1:oldest, 4:relevance(default), 10:citation count
            search_type: Type - all, articles, books, dissertations, data, projects

        Returns:
            JSON string containing search results with abstracts
        """
        if not CINII_APP_ID:
            return json.dumps({
                "error": "CiNii APP ID is not configured. Please set CINII_APP_ID environment variable.",
                "results": []
            })

        try:
            client = CiNiiClient(CINII_APP_ID)
            result = await client.search(
                query=query,
                title=title,
                creator=creator,
                affiliation=affiliation,
                publication_title=publication_title,
                from_year=from_year,
                until_year=until_year,
                has_full_text=has_full_text,
                count=count,
                sortorder=sortorder,
                search_type=search_type
            )

            # Convert to JSON-serializable format
            items = []
            for article in result.items:
                item = {
                    "crid": article.crid,
                    "title": article.title,
                    "creators": article.creators,
                    "publication_name": article.publication_name,
                    "volume": article.volume,
                    "number": article.number,
                    "pages": article.pages,
                    "publication_date": article.publication_date,
                    "abstract": article.abstract,
                    "doi": article.doi,
                    "url": article.url
                }
                if article.full_text_links:
                    item["full_text_links"] = article.full_text_links
                items.append(item)

            return json.dumps({
                "total_results": result.total_results,
                "start_index": result.start_index,
                "items_per_page": result.items_per_page,
                "items": items
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"CiNii search failed: {e}")
            return json.dumps({"error": str(e), "results": []}, ensure_ascii=False)

    @mcp.tool()
    async def export_to_ris_japanese(crids: List[str]) -> str:
        """
        Export CiNii articles to RIS format (日本語論文のRISエクスポート).

        This exports Japanese academic papers from CiNii Research to RIS format
        for citation managers like EndNote, Zotero, and Mendeley.

        Args:
            crids: List of CiNii Research IDs (CRIDs) - max 50 recommended

        Returns:
            RIS formatted text for citation manager import
        """
        if not CINII_APP_ID:
            return "Error: CiNii APP ID is not configured. Please set CINII_APP_ID environment variable."

        if not crids:
            return "Error: No CRIDs provided"

        if len(crids) > 50:
            return "Error: Maximum 50 CRIDs per request"

        try:
            client = CiNiiClient(CINII_APP_ID)
            ris_entries = []

            for i, crid_input in enumerate(crids):
                # Search by CRID to get article data
                # CiNii doesn't have direct CRID fetch, so we search with the CRID
                import re
                crid_match = re.search(r'(\d+)', crid_input)
                if not crid_match:
                    ris_entries.append(f"TY  - GEN\nN1  - Invalid CRID format: {crid_input}\nER  - ")
                    continue

                crid = crid_match.group(1)

                try:
                    # Use title search with empty to get by URL pattern won't work
                    # We need to construct the article manually from search results
                    # For now, create a minimal RIS entry with the CRID
                    result = await client.search(query=crid, count=1)

                    if result.items:
                        article = result.items[0]
                        ris = cinii_article_to_ris(article)
                        ris_entries.append(ris)
                    else:
                        ris_entries.append(f"TY  - GEN\nN1  - Article not found for CRID: {crid}\nER  - ")

                except Exception as e:
                    ris_entries.append(f"TY  - GEN\nN1  - Error fetching CRID {crid}: {str(e)}\nER  - ")

                # Rate limiting
                if i < len(crids) - 1:
                    await asyncio.sleep(0.15)

            ris_text = "\n\n".join(ris_entries)

            header = (
                f"📄 CiNii RIS Export Complete ({len(crids)} articles)\n\n"
                "⚠️ 注意: このRISファイルには基本的なメタデータが含まれています。\n"
                "Please use your citation manager to import.\n\n"
                "```ris\n"
            )
            footer = "```\n\n✅ Ready for import into EndNote/Zotero/Mendeley"

            return f"{header}{ris_text}{footer}"

        except Exception as e:
            logger.error(f"CiNii RIS export failed: {e}")
            return f"Error: CiNii RIS export failed - {str(e)}"

    return mcp


def main():
    """Main function to start the MCP server"""
    try:
        server = create_server()

        host = os.getenv("HOST", "0.0.0.0")
        port = int(os.getenv("PORT", 8000))

        logger.info(f"Starting PubMed + CiNii MCP server on {host}:{port}")
        logger.info("Server will be accessible via streamable-HTTP transport at /mcp/")

        server.run(transport="streamable-http", host=host, port=port)

    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.error(f"Server error: {e}")
        raise


if __name__ == "__main__":
    main()
