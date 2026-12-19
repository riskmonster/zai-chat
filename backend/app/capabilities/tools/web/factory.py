"""Default web search client factory.

Builds the provider chain for ``web.search``: keyed providers (Tavily)
first when configured, the dhole-mcp sidecar (Chinese-engine pool) next,
and the keyless ``ddgs`` backend as the final fallback. ``web.yaml``
tunes the keyless leg; provider credentials stay in their own tool
declarations (``tavily.yaml`` / ``dhole.yaml``).
"""

from collections.abc import Mapping
from typing import Any

from app.capabilities.tools.registry import ToolConfig, get_tool_config
from app.capabilities.tools.tavily.factory import create_tavily_client
from app.capabilities.tools.web.client import ChainSearchClient, SearchClient
from app.capabilities.tools.web.dhole_client import (
    DHOLE_TOOL_ID,
    create_dhole_search_client,
)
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

    dhole_config = get_tool_config(DHOLE_TOOL_ID)
    if dhole_config is not None and dhole_config.enabled:
        providers.append(("dhole", create_dhole_search_client(dhole_config)))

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
