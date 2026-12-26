"""Integration: rag_document.refresh_metadata upserts corpus_* tables."""

from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.db.models.rag_document import (
    CorpusCollection,
    CorpusDiscipline,
    CorpusItem,
    CorpusItemGuideline,
)
from app.db.session import async_session_factory
from app.domains.rag_document import service

pytestmark = pytest.mark.integration

GUIDELINE_META = """\
discipline: 内科学
lang: jp
entries:
  - corpus_path: jp/内科学/guideline/gl2024.pdf
    kind: guideline
    title: 高血圧治療ガイドライン2024
    book_title: gl2024
    attrs:
      society: 日本高血圧学会
      year: 2024
    source_url: https://example.com/gl
    license: society-public
    fetched_at: "2026-12-24"
"""


def _write_registry(root: Path) -> Path:
    domain = root / "domain"
    meta_dir = domain / "jp" / "内科学"
    meta_dir.mkdir(parents=True)
    (meta_dir / "内科学.meta.yaml").write_text(GUIDELINE_META, encoding="utf-8")
    (domain / "index.json").write_text(
        '{"schema_version": 1, "corpus_root": "docs/textbooks", "disciplines": []}\n',
        encoding="utf-8",
    )
    return domain


def _write_corpus(root: Path) -> Path:
    corpus = root / "corpus"
    target = corpus / "jp" / "内科学" / "guideline"
    target.mkdir(parents=True)
    (target / "gl2024.pdf").write_bytes(b"%PDF-1.5 fake")
    return corpus


async def test_refresh_metadata_upserts_and_is_idempotent(tmp_path: Path) -> None:
    domain = _write_registry(tmp_path)
    corpus = _write_corpus(tmp_path)

    async with async_session_factory() as session:
        report = await service.refresh_metadata(
            session, domain_dir=domain, corpus_root=corpus
        )
        assert report.created == 1
        assert report.missing_files == []

        item = await session.scalar(
            select(CorpusItem).where(
                CorpusItem.corpus_path
                == "jp/内科学/guideline/gl2024.pdf"
            )
        )
        assert item is not None
        assert item.title_key
        assert item.book_title == "gl2024"
        assert item.fetched_at is not None

        attrs = await session.scalar(
            select(CorpusItemGuideline).where(CorpusItemGuideline.item_id == item.id)
        )
        assert attrs is not None
        assert attrs.society == "日本高血圧学会"
        assert attrs.year == 2024

        discipline = await session.scalar(
            select(CorpusDiscipline).where(CorpusDiscipline.id == item.discipline_id)
        )
        collection = await session.scalar(
            select(CorpusCollection).where(CorpusCollection.id == item.collection_id)
        )
        assert discipline is not None and discipline.name == "内科学"
        assert collection is not None and collection.key == "guideline-ja"

        # Second run: fully idempotent.
        report2 = await service.refresh_metadata(
            session, domain_dir=domain, corpus_root=corpus
        )
        assert report2.created == 0
        assert report2.updated == 0
        assert report2.unchanged == 1
        total = await session.scalar(select(func.count()).select_from(CorpusItem))
        assert total == 1


async def test_refresh_metadata_reports_missing_and_unclassified(
    tmp_path: Path,
) -> None:
    domain = tmp_path / "domain2"
    meta_dir = domain / "jp" / "内科学"
    meta_dir.mkdir(parents=True)
    (meta_dir / "内科学.meta.yaml").write_text(
        "discipline: 内科学\nlang: jp\nentries:\n"
        "  - corpus_path: jp/内科学/guideline/real2.pdf\n"
        "    kind: guideline\n"
        "    title: 实体文件\n"
        "  - corpus_path: jp/内科学/guideline/ghost2.pdf\n"
        "    kind: guideline\n"
        "    title: 幽灵文件\n",
        encoding="utf-8",
    )
    (domain / "index.json").write_text(
        '{"schema_version": 1, "corpus_root": "docs/textbooks", "disciplines": []}\n',
        encoding="utf-8",
    )
    corpus = tmp_path / "corpus2" / "jp" / "内科学" / "guideline"
    corpus.mkdir(parents=True)
    (corpus / "real2.pdf").write_bytes(b"%PDF-1.5 fake")
    corpus_root = tmp_path / "corpus2"

    async with async_session_factory() as session:
        report = await service.refresh_metadata(
            session,
            domain_dir=domain,
            corpus_root=corpus_root,
            corpus_paths=["jp/内科学/guideline/real2.pdf", "zh/内科学/textbook/x.pdf"],
        )
        assert report.missing_files == ["jp/内科学/guideline/ghost2.pdf"]
        assert report.unclassified == ["zh/内科学/textbook/x.pdf"]
        assert report.created == 1
