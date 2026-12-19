from pathlib import Path

import pytest

from app.capabilities.tools.registry import ToolConfigCache, ToolConfigError


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def test_snapshot_interpolates_env_and_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TOOL_TEST_KEY", "secret-value")
    monkeypatch.delenv("TOOL_TEST_MISSING", raising=False)
    _write(
        tmp_path / "demo.yaml",
        "tool_id: demo.tool\n"
        "endpoint: https://example.test/${TOOL_TEST_KEY}\n"
        "fallback: ${TOOL_TEST_MISSING:-fallback}\n"
        "empty: ${TOOL_TEST_MISSING}\n",
    )
    configs = ToolConfigCache(tmp_path).snapshot()
    assert len(configs) == 1
    values = configs[0].values
    assert values["endpoint"] == "https://example.test/secret-value"
    assert values["fallback"] == "fallback"
    assert values["empty"] == ""


def test_snapshot_merges_local_override(tmp_path: Path) -> None:
    _write(
        tmp_path / "demo.yaml",
        "tool_id: demo.tool\nenabled: true\nnested:\n  x: 1\n  y: 2\n",
    )
    _write(tmp_path / "demo.local.yaml", "api_key: local-secret\nnested:\n  y: 3\n")
    configs = ToolConfigCache(tmp_path).snapshot()
    assert len(configs) == 1
    values = configs[0].values
    assert values["api_key"] == "local-secret"
    assert values["nested"] == {"x": 1, "y": 3}


def test_snapshot_interpolates_enabled_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(
        tmp_path / "demo.yaml",
        "tool_id: demo.tool\nenabled: ${DEMO_TOOL_ENABLED:-true}\n",
    )
    monkeypatch.setenv("DEMO_TOOL_ENABLED", "false")
    configs = ToolConfigCache(tmp_path).snapshot()
    assert configs[0].enabled is False
    monkeypatch.delenv("DEMO_TOOL_ENABLED")
    assert ToolConfigCache(tmp_path).snapshot()[0].enabled is True


def test_snapshot_skips_reserved_rules_file(tmp_path: Path) -> None:
    _write(tmp_path / "rules.yaml", "version: 1\nrules: []\n")
    _write(tmp_path / "rules.local.yaml", "api_key: nope\n")
    assert ToolConfigCache(tmp_path).snapshot() == ()


def test_snapshot_rejects_literal_secret_in_tracked_file(tmp_path: Path) -> None:
    _write(tmp_path / "demo.yaml", "tool_id: demo.tool\napi_key: plaintext\n")
    with pytest.raises(ToolConfigError, match="interpolation"):
        ToolConfigCache(tmp_path).snapshot()


def test_snapshot_keeps_previous_on_broken_reload(tmp_path: Path) -> None:
    path = tmp_path / "demo.yaml"
    _write(path, "tool_id: demo.tool\nendpoint: https://ok.test\n")
    cache = ToolConfigCache(tmp_path)
    first = cache.snapshot()
    assert first[0].values["endpoint"] == "https://ok.test"
    path.write_text("tool_id: [broken\n", encoding="utf-8")
    second = cache.snapshot()
    assert second == first
