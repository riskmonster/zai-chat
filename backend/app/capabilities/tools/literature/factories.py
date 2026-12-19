"""Factories for ``literature.*`` tool declarations.

Each factory reads its ``config/tools/literature/<name>.yaml`` values; missing
credentials raise so ``ToolHost`` marks the tool unconfigured instead of
failing runs.
"""

from typing import cast

from app.capabilities.tools.literature.cinii import CiniiClient
from app.capabilities.tools.literature.jstage import JStageClient
from app.capabilities.tools.literature.tool import LiteratureSearchTool
from app.capabilities.tools.literature.types import LiteratureSearchClient
from app.capabilities.tools.registry import ToolConfig


def _str(values: dict[str, object], key: str, default: str = "") -> str:
    value = values.get(key)
    return value if isinstance(value, str) else default


def _float(values: dict[str, object], key: str, default: float) -> float:
    value = values.get(key)
    return float(value) if isinstance(value, (int, float)) else default


def _int(values: dict[str, object], key: str, default: int) -> int:
    value = values.get(key)
    return int(value) if isinstance(value, int) else default


def create_jstage_tool(config: ToolConfig | None) -> LiteratureSearchTool:
    if config is None:
        raise ValueError("literature.search_jstage requires a tool config")
    values = dict(config.values)
    client = JStageClient(
        endpoint=_str(values, "endpoint") or None,
        connect_timeout=_float(values, "connect_timeout", 10.0),
        read_timeout=_float(values, "read_timeout", 30.0),
        max_retries=_int(values, "max_retries", 1),
    )
    return LiteratureSearchTool(
        tool_id=config.tool_id,
        source_label="J-STAGE",
        client=cast(LiteratureSearchClient, client),
        timeout_seconds=_float(values, "timeout_seconds", 45.0),
        max_chars=_int(values, "max_chars", 6000),
    )


def create_cinii_tool(config: ToolConfig | None) -> LiteratureSearchTool:
    if config is None:
        raise ValueError("literature.search_cinii requires a tool config")
    values = dict(config.values)
    client = CiniiClient(
        appid=_str(values, "appid"),
        endpoint=_str(values, "endpoint") or None,
        connect_timeout=_float(values, "connect_timeout", 10.0),
        read_timeout=_float(values, "read_timeout", 30.0),
        max_retries=_int(values, "max_retries", 1),
    )
    return LiteratureSearchTool(
        tool_id=config.tool_id,
        source_label="CiNii Research",
        client=cast(LiteratureSearchClient, client),
        timeout_seconds=_float(values, "timeout_seconds", 45.0),
        max_chars=_int(values, "max_chars", 6000),
    )
