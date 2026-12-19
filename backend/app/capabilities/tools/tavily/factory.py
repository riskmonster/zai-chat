"""Web search client factory.

Configuration comes from ``config/tools/search/tavily.yaml`` (with ``*.local.yaml``
overrides); there are no ``Settings`` env fallbacks for this tool — the file
is the single source of truth for endpoint and credentials.
"""

from collections.abc import Mapping
from typing import Any

from app.capabilities.tools.registry import ToolConfig
from app.capabilities.tools.tavily.client import TavilySearchClient
from app.capabilities.tools.tavily.rest_client import HttpTavilyClient

DEFAULT_ENDPOINT = "https://api.tavily.com"


def create_tavily_client(config: ToolConfig | None = None) -> TavilySearchClient:
    values: Mapping[str, Any] = config.values if config is not None else {}
    endpoint = values.get("endpoint")
    api_key = values.get("api_key")
    depth = values.get("search_depth")
    search_depth = depth if isinstance(depth, str) and depth in ("basic", "advanced") else "basic"
    return HttpTavilyClient(
        endpoint=endpoint if isinstance(endpoint, str) and endpoint else DEFAULT_ENDPOINT,
        api_key=api_key if isinstance(api_key, str) else "",
        search_depth=search_depth,
        max_results=_int(values.get("max_results"), 5),
        include_answer=bool(values.get("include_answer", True)),
        connect_timeout=_float(values.get("connect_timeout"), 10.0),
        read_timeout=_float(values.get("read_timeout"), 20.0),
        max_retries=_int(values.get("max_retries"), 1),
        retry_base_delay=_float(values.get("retry_base_delay"), 0.2),
        max_answer_chars=_int(values.get("max_answer_chars"), 4000),
    )


def _float(value: object, default: float) -> float:
    return float(value) if isinstance(value, (int, float)) else default


def _int(value: object, default: int) -> int:
    return int(value) if isinstance(value, (int, float)) else default
