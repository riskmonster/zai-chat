"""Default web search client factory.

Builds the provider chain for ``web.search``: keyed providers (currently
Tavily) are tried first when configured, the keyless ``ddgs`` backend is
the always-available fallback. ``web.yaml`` tunes the keyless leg; the
Tavily leg reuses ``config/tools/tavily.yaml`` so credentials stay in one
place.
"""

from collections.abc import Mapping
from typing import Any

from app.capabilities.tools.config import ToolConfig, get_tool_config
from app.capabilities.tools.tavily.factory import create_tavily_client
from app.capabilities.tools.web.client import ChainSearchClient, SearchClient
from app.capabilities.tools.web.keyless_client import DdgsSearchClient

TAVILY_TOOL_ID = "tavily.search_web"


def create_web_search_client(config: ToolConfig | None = None) -> SearchClient:
    values: Mapping[str, Any] = config.values if config is not None else {}
    providers: list[tuple[str, SearchClient]] = []

    tavily_config = get_tool_config(TAVILY_TOOL_ID)
    if tavily_config is not None and tavily_config.enabled:
        api_key = tavily_config.values.get("api_key")
        if isinstance(api_key, str) and api_key:
            providers.append(("tavily", create_tavily_client(tavily_config)))

    backend = values.get("backend")
    providers.append(
        (
            "keyless",
            DdgsSearchClient(
                backend=backend if isinstance(backend, str) and backend else "auto",
                region=_optional_str(values.get("region")),
                safesearch=_optional_str(values.get("safesearch")),
                max_results=_int(values.get("max_results"), 5),
                timeout_seconds=_float(values.get("timeout_seconds"), 20.0),
                max_answer_chars=_int(values.get("max_answer_chars"), 4000),
            ),
        )
    )
    return ChainSearchClient(providers)


def _float(value: object, default: float) -> float:
    return float(value) if isinstance(value, (int, float)) else default


def _int(value: object, default: int) -> int:
    return int(value) if isinstance(value, (int, float)) else default


def _optional_str(value: object) -> str | None:
    return value if isinstance(value, str) and value else None
