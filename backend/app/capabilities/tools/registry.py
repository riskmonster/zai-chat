"""Declarative per-tool configuration under ``config/tools/``.

Tool declarations are grouped into domain subdirectories (``amap/``,
``search/``, ``context7/``, ``design/``, ``profile/``, …); each tool may ship
a ``<name>.yaml`` declaration (endpoint, feature flags and ``${ENV_VAR}``
interpolations) plus an optional ``<name>.local.yaml`` override beside it that
is gitignored and may carry plaintext secrets. ``rules.yaml`` stays at the
top level. Non-local files must not contain literal ``api_key`` values — only
``${...}`` interpolations — so credentials never get committed by accident.

Files hot-reload on mtime changes; a broken file keeps the last good snapshot.
"""

import logging
import os
import re
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

logger = logging.getLogger(__name__)

TOOLS_CONFIG_DIR = Path(__file__).resolve().parents[3] / "config" / "tools"

# Non-tool files sharing the directory (routing rules, etc.) are skipped.
RESERVED_FILE_NAMES = frozenset({"rules.yaml", "rules.local.yaml"})

PLACEHOLDER_PATTERN = re.compile(r"\$\{(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?::-(?P<default>[^}]*))?\}")
SECRET_KEY_PATTERN = re.compile(r"key|secret|token|password", re.IGNORECASE)


class ToolConfigError(Exception):
    pass


class ToolFileConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    tool_id: str = Field(min_length=1, max_length=128)
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class ToolConfig:
    tool_id: str
    enabled: bool
    values: Mapping[str, Any] = field(default_factory=lambda: {})


def _interpolate(value: Any) -> Any:
    if isinstance(value, str):

        def _replace(match: re.Match[str]) -> str:
            name = match.group("name")
            default = match.group("default")
            resolved = os.environ.get(name)
            if resolved is None or resolved == "":
                return default if default is not None else ""
            return resolved

        if PLACEHOLDER_PATTERN.search(value):
            return PLACEHOLDER_PATTERN.sub(_replace, value)
        return value
    if isinstance(value, dict):
        mapping = cast("dict[Any, Any]", value)
        result: dict[str, Any] = {}
        for key, item in mapping.items():
            if isinstance(key, str):
                result[key] = _interpolate(item)
        return result
    if isinstance(value, list):
        items = cast("list[Any]", value)
        return [_interpolate(item) for item in items]
    return value


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(
                cast("dict[str, Any]", merged[key]), cast("dict[str, Any]", value)
            )
        else:
            merged[key] = value
    return merged


def _reject_literal_secrets(raw: Mapping[str, Any], source: str) -> None:
    for key, value in raw.items():
        if not SECRET_KEY_PATTERN.search(key):
            continue
        if isinstance(value, str) and value and not PLACEHOLDER_PATTERN.fullmatch(value):
            raise ToolConfigError(
                f"{source}: {key} must use ${{ENV_VAR}} interpolation; "
                "put plaintext secrets in a *.local.yaml override instead"
            )
        if isinstance(value, dict):
            _reject_literal_secrets(cast("dict[str, Any]", value), source)


def _load_tool_file(path: Path, *, is_local: bool) -> dict[str, Any]:
    try:
        loaded: object = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ToolConfigError(f"{path}: invalid yaml: {error}") from error
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ToolConfigError(f"{path}: top-level yaml must be a mapping")
    mapping = cast("dict[Any, Any]", loaded)
    raw: dict[str, Any] = {}
    for key, value in mapping.items():
        if not isinstance(key, str):
            raise ToolConfigError(f"{path}: non-string yaml key {key!r}")
        raw[key] = value
    if not is_local:
        _reject_literal_secrets(raw, str(path))
    return raw


def _load_tool_configs(directory: Path) -> tuple[ToolConfig, ...]:
    if not directory.is_dir():
        return ()
    configs: dict[str, ToolConfig] = {}
    for path in sorted(directory.rglob("*.yaml")):
        if path.name in RESERVED_FILE_NAMES or path.name.endswith(".local.yaml"):
            continue
        raw = _load_tool_file(path, is_local=False)
        parsed = _parse_tool_config(raw, path)
        local_path = path.with_name(path.stem + ".local.yaml")
        if local_path.exists():
            local_raw = _load_tool_file(local_path, is_local=True)
            raw = _deep_merge(raw, local_raw)
            parsed = _parse_tool_config(raw, path)
        configs[parsed.tool_id] = parsed
    for path in sorted(directory.rglob("*.local.yaml")):
        if path.name in RESERVED_FILE_NAMES:
            continue
        stem = path.name[: -len(".local.yaml")]
        base_path = path.with_name(f"{stem}.yaml")
        if base_path.exists():
            continue
        raw = _load_tool_file(path, is_local=True)
        parsed = _parse_tool_config(raw, path)
        configs[parsed.tool_id] = parsed
    return tuple(configs[key] for key in sorted(configs))


def _parse_tool_config(raw: Mapping[str, Any], path: Path) -> ToolConfig:
    interpolated = {key: _interpolate(value) for key, value in raw.items()}
    try:
        meta = ToolFileConfig.model_validate(interpolated)
    except ValidationError as error:
        raise ToolConfigError(f"{path}: invalid tool config: {error}") from error
    values = {
        key: value
        for key, value in interpolated.items()
        if key not in {"tool_id", "enabled"}
    }
    return ToolConfig(
        tool_id=meta.tool_id,
        enabled=meta.enabled,
        values=values,
    )


class ToolConfigCache:
    """Config cache with mtime hot reload; keeps the last good snapshot."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self._lock = threading.Lock()
        self._stamp: tuple[tuple[str, int, int], ...] | None = None
        self._snapshot: tuple[ToolConfig, ...] | None = None

    def snapshot(self) -> tuple[ToolConfig, ...]:
        with self._lock:
            stamp = self._stamp_of()
            if self._snapshot is not None and self._stamp == stamp:
                return self._snapshot
            try:
                snapshot = _load_tool_configs(self._directory)
            except Exception:
                if self._snapshot is None:
                    raise
                logger.exception(
                    "tool config reload failed, keeping previous: %s",
                    self._directory,
                )
                return self._snapshot
            self._snapshot = snapshot
            self._stamp = stamp
            logger.info(
                "tool config loaded: %s",
                ", ".join(f"{c.tool_id}({'on' if c.enabled else 'off'})" for c in snapshot),
            )
            return snapshot

    def _stamp_of(self) -> tuple[tuple[str, int, int], ...]:
        if not self._directory.is_dir():
            return ()
        stamp: list[tuple[str, int, int]] = []
        for path in sorted(self._directory.rglob("*.yaml")):
            stat = path.stat()
            stamp.append((str(path), stat.st_mtime_ns, stat.st_size))
        return tuple(stamp)


_tool_configs = ToolConfigCache(TOOLS_CONFIG_DIR)


def get_tool_configs() -> tuple[ToolConfig, ...]:
    return _tool_configs.snapshot()


def get_tool_config(tool_id: str) -> ToolConfig | None:
    for config in get_tool_configs():
        if config.tool_id == tool_id:
            return config
    return None
