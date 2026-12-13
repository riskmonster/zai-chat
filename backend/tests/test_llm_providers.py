import os
import time
from pathlib import Path

import pytest

from app.services.llm.providers import ProviderCatalogCache, load_provider_catalog

VALID_YAML = """
providers:
  - id: deepseek
    name: DeepSeek
    default_base_url: https://api.deepseek.com/v1
    default_model: deepseek-chat
    requires_base_url: false
    docs_url: https://api-docs.deepseek.com
  - id: custom
    name: 鑷畾涔?
    default_base_url: null
    default_model: null
    requires_base_url: true
    docs_url: ""
"""


def write_catalog(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "providers.yaml"
    path.write_text(content, encoding="utf-8")
    return path


def testload_provider_catalog_parses_specs(tmp_path: Path) -> None:
    path = write_catalog(tmp_path, VALID_YAML)
    specs = load_provider_catalog(path)
    assert [spec.provider_id for spec in specs] == ["deepseek", "custom"]
    deepseek = specs[0]
    assert deepseek.name == "DeepSeek"
    assert deepseek.default_base_url == "https://api.deepseek.com/v1"
    assert deepseek.default_model == "deepseek-chat"
    assert deepseek.requires_base_url is False
    custom = specs[1]
    assert custom.requires_base_url is True
    assert custom.default_base_url is None


def testload_provider_catalog_rejects_duplicate_id(tmp_path: Path) -> None:
    path = write_catalog(
        tmp_path,
        VALID_YAML
        + """
  - id: deepseek
    name: Dup
    requires_base_url: false
""",
    )
    with pytest.raises(ValueError, match="duplicate provider id"):
        load_provider_catalog(path)


def testload_provider_catalog_rejects_insecure_base_url(tmp_path: Path) -> None:
    path = write_catalog(
        tmp_path,
        """
providers:
  - id: evil
    name: Evil
    default_base_url: http://insecure.example.com/v1
    requires_base_url: false
""",
    )
    with pytest.raises(ValueError):
        load_provider_catalog(path)


def testload_provider_catalog_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_provider_catalog(tmp_path / "missing.yaml")


def test_catalog_cache_hot_reloads_on_change(tmp_path: Path) -> None:
    path = write_catalog(tmp_path, VALID_YAML)
    cache = ProviderCatalogCache(path)
    assert [s.provider_id for s in cache.specs()] == ["deepseek", "custom"]

    path.write_text(
        """
providers:
  - id: openai
    name: OpenAI
    default_base_url: https://api.openai.com/v1
    default_model: gpt-4o-mini
    requires_base_url: false
""",
        encoding="utf-8",
    )
    # Ensure the mtime stamp changes even if the size stays identical
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    time.sleep(0.01)

    specs = cache.specs()
    assert [s.provider_id for s in specs] == ["openai"]
    assert cache.get("openai") is not None
    assert cache.get("deepseek") is None


def test_catalog_cache_keeps_previous_on_invalid_reload(tmp_path: Path) -> None:
    path = write_catalog(tmp_path, VALID_YAML)
    cache = ProviderCatalogCache(path)
    assert len(cache.specs()) == 2

    path.write_text("providers: [", encoding="utf-8")
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))

    specs = cache.specs()
    assert [s.provider_id for s in specs] == ["deepseek", "custom"]
