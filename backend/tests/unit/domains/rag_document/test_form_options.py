"""Unit tests for ``options_from`` resolvers backing skill collect forms."""

from pathlib import Path

import pytest

from app.domains.rag_document import form_options
from app.domains.rag_document.catalog import CatalogDiscipline, DocumentSpec


def _spec(
    corpus_path: str,
    *,
    discipline: str = "内科学",
    lang: str = "zh",
    kind: str = "textbook",
    book_title: str = "内科学",
    year: int | None = None,
) -> DocumentSpec:
    return DocumentSpec(
        corpus_path=corpus_path,
        abs_path=Path("/nonexistent") / corpus_path,
        discipline=discipline,
        lang=lang,
        kind=kind,
        book_title=book_title,
        year=year,
    )


def _catalog() -> tuple[CatalogDiscipline, ...]:
    return (
        CatalogDiscipline(
            name="内科学",
            items=(
                _spec("zh/内科学/textbook/a.pdf", lang="zh", book_title="内科学教材"),
                _spec(
                    "jp/内科学/guideline/b.pdf",
                    lang="ja",
                    kind="guideline",
                    book_title="高血压管理指南",
                    year=2019,
                ),
            ),
        ),
        CatalogDiscipline(
            name="儿科学",
            items=(_spec("zh/儿科学/textbook/c.pdf", discipline="儿科学"),),
        ),
    )


@pytest.fixture
def patched_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(form_options.catalog, "corpus_catalog", _catalog)


def test_disciplines_unfiltered_lists_all_groups(patched_catalog: None) -> None:
    assert form_options.resolve_corpus_disciplines({}) == ["内科学", "儿科学"]


def test_disciplines_filtered_by_lang(patched_catalog: None) -> None:
    assert form_options.resolve_corpus_disciplines({"lang": "中文"}) == [
        "内科学",
        "儿科学",
    ]
    assert form_options.resolve_corpus_disciplines({"lang": "日本語"}) == ["内科学"]


def test_documents_filtered_by_discipline_and_lang(patched_catalog: None) -> None:
    assert form_options.resolve_corpus_documents(
        {"lang": "中文", "discipline": "内科学"}
    ) == ["内科学教材（教材）"]
    assert form_options.resolve_corpus_documents(
        {"lang": "日本語", "discipline": "内科学"}
    ) == ["高血压管理指南（指南·2019）"]


def test_documents_requires_discipline(patched_catalog: None) -> None:
    assert form_options.resolve_corpus_documents({"lang": "中文"}) == []
    assert form_options.resolve_corpus_documents({"discipline": "不存在"}) == []


def test_resolve_form_options_dispatches_known_source(patched_catalog: None) -> None:
    assert form_options.resolve_form_options(
        "corpus.disciplines", {"lang": "日本語"}
    ) == ["内科学"]


def test_resolve_form_options_rejects_unknown_source() -> None:
    with pytest.raises(KeyError):
        form_options.resolve_form_options("unknown.source", {})
