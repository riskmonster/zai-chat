import logging
import threading
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

logger = logging.getLogger(__name__)

CATALOG_PATH = Path(__file__).resolve().parents[3] / "config" / "llm_providers.yaml"


@dataclass(frozen=True, slots=True)
class LlmProviderSpec:
    provider_id: str
    name: str
    default_base_url: str | None
    default_model: str | None
    requires_base_url: bool
    managed_key: bool
    docs_url: str


class ProviderEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    name: str = Field(min_length=1, max_length=64)
    default_base_url: str | None = None
    default_model: str | None = None
    requires_base_url: bool = False
    managed_key: bool = False
    docs_url: str = ""

    @field_validator("default_base_url")
    @classmethod
    def validate_base_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().rstrip("/") or None
        if normalized is not None and not normalized.startswith("https://"):
            raise ValueError("default_base_url must be an https URL")
        return normalized


class ProviderCatalogFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    providers: list[ProviderEntry] = Field(min_length=1)


def load_provider_catalog(path: Path) -> tuple[LlmProviderSpec, ...]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    catalog = ProviderCatalogFile.model_validate(raw)
    seen: set[str] = set()
    specs: list[LlmProviderSpec] = []
    for entry in catalog.providers:
        if entry.id in seen:
            raise ValueError(f"duplicate provider id: {entry.id}")
        seen.add(entry.id)
        specs.append(
            LlmProviderSpec(
                provider_id=entry.id,
                name=entry.name,
                default_base_url=entry.default_base_url,
                default_model=entry.default_model,
                requires_base_url=entry.requires_base_url,
                managed_key=entry.managed_key,
                docs_url=entry.docs_url,
            )
        )
    return tuple(specs)


class ProviderCatalogCache:
    """Catalog cache with mtime hot reload; keeps the last good catalog on failure."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._stamp: tuple[int, int] | None = None
        self._specs: tuple[LlmProviderSpec, ...] | None = None
        self._index: dict[str, LlmProviderSpec] = {}

    def specs(self) -> tuple[LlmProviderSpec, ...]:
        with self._lock:
            try:
                stat = self._path.stat()
            except OSError:
                if self._specs is None:
                    raise
                logger.exception(
                    "llm provider catalog unreadable, keeping previous: %s", self._path
                )
                return self._specs
            stamp = (stat.st_mtime_ns, stat.st_size)
            if self._specs is not None and self._stamp == stamp:
                return self._specs
            try:
                specs = load_provider_catalog(self._path)
            except Exception:
                if self._specs is None:
                    raise
                logger.exception(
                    "llm provider catalog reload failed, keeping previous catalog: %s",
                    self._path,
                )
                return self._specs
            self._specs = specs
            self._stamp = stamp
            self._index = {spec.provider_id: spec for spec in specs}
            logger.info("llm provider catalog loaded: %d providers", len(specs))
            return specs

    def get(self, provider_id: str) -> LlmProviderSpec | None:
        self.specs()
        with self._lock:
            return self._index.get(provider_id)


_catalog = ProviderCatalogCache(CATALOG_PATH)


def get_provider_spec(provider_id: str) -> LlmProviderSpec | None:
    return _catalog.get(provider_id)


def list_provider_specs() -> tuple[LlmProviderSpec, ...]:
    return _catalog.specs()


def resolve_api_base(spec: LlmProviderSpec, api_base: str | None) -> str:
    base = (api_base or "").strip() or (spec.default_base_url or "")
    return base.rstrip("/")


def resolve_model(spec: LlmProviderSpec, model: str) -> str:
    value = model.strip()
    return value or (spec.default_model or "")
