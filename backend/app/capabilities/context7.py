from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LibraryResolution:
    library_id: str | None
    candidates: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Context7DocsResult:
    library_id: str
    text: str
    truncated: bool
