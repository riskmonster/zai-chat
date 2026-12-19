"""Design reference client factory.

Configuration comes from ``config/tools/design/search-reference.yaml`` (with ``*.local.yaml``
overrides); there are no ``Settings`` env fallbacks for this tool — the file
is the single source of truth for endpoint and credentials.
"""

from collections.abc import Mapping
from typing import Any

from app.capabilities.tools.design.client import DesignReferenceClient
from app.capabilities.tools.design.mcp_client import McpDesignClient
from app.capabilities.tools.registry import ToolConfig

DEFAULT_ENDPOINT = "https://21st.dev/api/mcp/readonly"


def create_design_client(config: ToolConfig | None = None) -> DesignReferenceClient:
    values: Mapping[str, Any] = config.values if config is not None else {}
    endpoint = values.get("endpoint")
    api_key = values.get("api_key")
    return McpDesignClient(
        endpoint=endpoint if isinstance(endpoint, str) and endpoint else DEFAULT_ENDPOINT,
        api_key=api_key if isinstance(api_key, str) else "",
        connect_timeout=_float(values.get("connect_timeout"), 10.0),
        read_timeout=_float(values.get("read_timeout"), 20.0),
        write_timeout=_float(values.get("write_timeout"), 10.0),
        pool_timeout=_float(values.get("pool_timeout"), 5.0),
        max_connections=_int(values.get("max_connections"), 4),
        max_keepalive_connections=_int(values.get("max_keepalive_connections"), 2),
        max_retries=_int(values.get("max_retries"), 1),
        retry_base_delay=_float(values.get("retry_base_delay"), 0.2),
        max_answer_chars=_int(values.get("max_answer_chars"), 4000),
    )


def _float(value: object, default: float) -> float:
    return float(value) if isinstance(value, (int, float)) else default


def _int(value: object, default: int) -> int:
    return int(value) if isinstance(value, (int, float)) else default
