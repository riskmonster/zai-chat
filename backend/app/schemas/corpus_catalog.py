from pydantic import Field

from app.domains.rag_document.catalog import CatalogDiscipline
from app.schemas.common import CamelModel


class CorpusCatalogItemOut(CamelModel):
    kind: str
    title: str
    lang: str
    corpus_path: str
    year: int | None = None
    society: str | None = None
    journal: str | None = None


def _empty_catalog_items() -> list[CorpusCatalogItemOut]:
    return []


class CorpusCatalogDisciplineOut(CamelModel):
    name: str
    items: list[CorpusCatalogItemOut] = Field(default_factory=_empty_catalog_items)


def _empty_catalog_disciplines() -> list[CorpusCatalogDisciplineOut]:
    return []


class CorpusCatalogOut(CamelModel):
    disciplines: list[CorpusCatalogDisciplineOut] = Field(
        default_factory=_empty_catalog_disciplines
    )


def catalog_to_out(disciplines: tuple[CatalogDiscipline, ...]) -> CorpusCatalogOut:
    """Project domain ``CatalogDiscipline`` records into the API envelope."""
    return CorpusCatalogOut(
        disciplines=[
            CorpusCatalogDisciplineOut(
                name=group.name,
                items=[
                    CorpusCatalogItemOut(
                        kind=spec.kind,
                        title=spec.book_title,
                        lang=spec.lang,
                        corpus_path=spec.corpus_path,
                        year=spec.year,
                        society=spec.society,
                        journal=spec.journal,
                    )
                    for spec in group.items
                ],
            )
            for group in disciplines
        ]
    )
