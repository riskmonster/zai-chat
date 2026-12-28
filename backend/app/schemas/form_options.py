from typing import Any

from pydantic import Field

from app.schemas.common import CamelModel


class FormOptionsRequest(CamelModel):
    """Lazy option resolution for one ``options_from`` source.

    ``selections`` carries the ancestor picks made inside a cascade picker
    (level key → chosen option string); resolvers read the keys they need.
    """

    source: str = Field(min_length=1, max_length=64)
    selections: dict[str, Any] = Field(default_factory=dict)


class FormOptionsOut(CamelModel):
    options: list[str]
