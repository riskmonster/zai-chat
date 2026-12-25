"""Tests for the MCP module registry scan/allowlist behavior."""

import pytest

from app.capabilities.mcp_modules import build_module_registry
from app.core.config import get_settings


def test_build_module_registry_scans_and_sorts() -> None:
    registry = build_module_registry()
    names = [entry.name for entry in registry.entries()]
    assert names == sorted(names)
    assert "medrag" in names
    assert "profile" in names


def test_mcp_modules_allowlist(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MCP_MODULES", "profile")
    get_settings.cache_clear()
    try:
        registry = build_module_registry()
        assert [entry.name for entry in registry.entries()] == ["profile"]
    finally:
        get_settings.cache_clear()


def test_mcp_modules_allowlist_empty_means_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MCP_MODULES", "")
    get_settings.cache_clear()
    try:
        registry = build_module_registry()
        names = {entry.name for entry in registry.entries()}
        assert {"medrag", "profile"} <= names
    finally:
        get_settings.cache_clear()
