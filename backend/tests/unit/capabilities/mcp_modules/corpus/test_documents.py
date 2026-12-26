"""Tests for corpus document selection, ranking and rendering."""

from pathlib import Path

import pytest

from app.capabilities.mcp_modules.corpus import registry
from app.capabilities.mcp_modules.corpus.excerpt import excerpt_markdown
from app.capabilities.mcp_modules.corpus.ranking import (
    normalize_lang,
    query_terms,
    select_documents,
    tokenize,
)
from app.capabilities.mcp_modules.corpus.registry import CorpusFile
from app.capabilities.mcp_modules.corpus.render import (
    render_discipline_listing,
    render_documents,
)


def _file(
    corpus_path: str,
    *,
    discipline: str = "内科学",
    lang: str = "ja",
    kind: str = "textbook",
    title: str = "教材",
) -> CorpusFile:
    return CorpusFile(
        corpus_path=corpus_path,
        abs_path=Path("/corpus") / corpus_path,
        discipline=discipline,
        lang=lang,
        kind=kind,
        title=title,
    )


FILES = (
    _file(
        "jp/内科学/textbook/internal-medicine.pdf",
        kind="textbook",
        title="内科学教科書",
    ),
    _file(
        "jp/内科学/guideline/hypertension.pdf",
        kind="guideline",
        title="高血压诊疗指南",
    ),
    _file(
        "zh/内科学/textbook/internal-zh.pdf",
        lang="zh",
        kind="textbook",
        title="内科学",
    ),
    _file(
        "jp/儿科学/textbook/pediatrics.pdf",
        discipline="儿科学",
        kind="textbook",
        title="小児科学",
    ),
)


@pytest.fixture
def fake_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "iter_corpus_files", lambda: FILES)


def test_normalize_lang() -> None:
    assert normalize_lang("zh") == "zh"
    assert normalize_lang("中文") == "zh"
    assert normalize_lang("ja") == "ja"
    assert normalize_lang("jp") == "ja"
    assert normalize_lang("日本語") == "ja"
    assert normalize_lang("en") == "en"
    assert normalize_lang("") is None
    assert normalize_lang("klingon") is None


def test_query_terms_cjk_bigrams() -> None:
    terms = query_terms("高血压诊断")
    assert "高血压诊断" in terms
    assert "高血" in terms and "压诊" in terms


def test_tokenize_preserves_term_frequency() -> None:
    """BM25 input keeps term frequency: repeated terms must repeat, and
    latin tokens must not emit CJK bigrams."""
    tokens = tokenize("高血压 高血压 aspirin")
    assert tokens.count("高血压") == 2
    assert tokens.count("高血") == 2
    assert "aspirin" in tokens
    # Latin tokens never emit CJK bigrams.
    assert "asp" not in tokens and "spi" not in tokens


def test_select_filters_discipline_lang_kind(fake_registry: None) -> None:
    scored, note = select_documents(discipline="内科学", lang="ja", limit=10)
    assert note is None
    paths = [item.corpus_path for item, _ in scored]
    assert paths == [
        "jp/内科学/textbook/internal-medicine.pdf",
        "jp/内科学/guideline/hypertension.pdf",
    ]


def test_select_unknown_discipline(fake_registry: None) -> None:
    scored, note = select_documents(discipline="不存在学科")
    assert scored == []
    assert note is not None and "没有登记" in note


def test_select_invalid_lang(fake_registry: None) -> None:
    scored, note = select_documents(discipline="内科学", lang="klingon")
    assert scored == []
    assert note is not None and "无法识别" in note


def test_select_query_ranking(fake_registry: None) -> None:
    scored, _ = select_documents(
        discipline="内科学", lang="ja", query="高血压", limit=10
    )
    assert scored[0][0].corpus_path.endswith("hypertension.pdf")


def test_select_kind_filter(fake_registry: None) -> None:
    scored, _ = select_documents(discipline="内科学", kind="guideline", limit=10)
    assert [i.corpus_path for i, _ in scored] == [
        "jp/内科学/guideline/hypertension.pdf"
    ]


def test_listing_without_discipline(fake_registry: None) -> None:
    text = render_discipline_listing(lang="ja")
    # lang=ja excludes the zh-layer file: 内科学 has 2 ja files, 儿科学 1.
    assert "| 内科学 | 2 |" in text
    assert "| 儿科学 | 1 |" in text


def test_listing_unknown_discipline(fake_registry: None) -> None:
    text = render_discipline_listing(discipline="不存在")
    assert "没有登记" in text


def test_render_documents_assembles_sections(tmp_path: Path) -> None:
    target = tmp_path / "doc.md"
    target.write_text("# 教材正文\n关键内容", encoding="utf-8")
    item = CorpusFile(
        corpus_path="jp/内科学/textbook/doc.md",
        abs_path=target,
        discipline="内科学",
        lang="ja",
        kind="textbook",
        title="测试教材",
    )
    text = render_documents([(item, 3)], max_chars=8000, max_pages=12)
    assert "### 测试教材" in text
    assert "corpus_path: `jp/内科学/textbook/doc.md`" in text
    assert "关键内容" in text


def test_excerpt_markdown_hit_windows() -> None:
    filler = "背景段落。" * 100
    markdown = f"{filler}高血压的诊断标准是……{filler}尾声"
    terms = query_terms("高血压诊断")
    excerpt = excerpt_markdown(markdown, terms, window=50, max_chars=800)
    assert "高血压的诊断标准" in excerpt
    assert "相关度摘录" in excerpt
    assert len(excerpt) < len(markdown)


def test_excerpt_markdown_no_hit_falls_back_to_head() -> None:
    markdown = "开头内容。" * 200 + "完全不相关的正文"
    excerpt = excerpt_markdown(markdown, ("不存在的词",), max_chars=800)
    assert excerpt.startswith("开头内容")
    assert "无关键词命中" in excerpt


def test_excerpt_markdown_respects_budget() -> None:
    markdown = "甲" * 100 + "关键词" + "乙" * 100 + "关键词" + "丙" * 100
    excerpt = excerpt_markdown(
        markdown, ("关键词",), window=10, max_chars=60
    )
    assert len(excerpt) <= 60 + len("\n\n…\n\n") + 30


def test_render_documents_excerpt_mode(tmp_path: Path) -> None:
    target = tmp_path / "doc.md"
    target.write_text(
        "无关前缀。" * 200 + "关键信息：心力衰竭分期。" + "无关后缀。" * 200,
        encoding="utf-8",
    )
    item = CorpusFile(
        corpus_path="jp/内科学/textbook/doc.md",
        abs_path=target,
        discipline="内科学",
        lang="ja",
        kind="textbook",
        title="测试教材",
    )
    text = render_documents(
        [(item, 1)],
        max_chars=16000,
        max_pages=12,
        excerpt=True,
        query="心力衰竭",
    )
    assert "心力衰竭分期" in text
    assert "相关度摘录" in text
    assert len(text) < 3000


def test_excerpt_markdown_per_term_hit_quota() -> None:
    """A frequent term must not starve later terms' windows: hits are
    capped per term so every query term still contributes windows."""
    markdown = "x" * 600 + "中间" + "y" * 20
    excerpt = excerpt_markdown(markdown, ("x", "y"), window=10, max_chars=400)
    # ``x`` alone would produce 600 hits; the per-term cap leaves budget
    # for ``y`` hits around the tail, whose window covers 「中间」.
    assert "中间" in excerpt


def testregistry_stamp_covers_all_meta_suffixes(tmp_path: Path) -> None:
    """The cache stamp must detect ``.meta.yml``/``.meta.json`` sources too,
    not only ``.meta.yaml`` (loader accepts all three)."""
    zh = tmp_path / "zh" / "内科学"
    jp = tmp_path / "jp" / "内科学"
    zh.mkdir(parents=True)
    jp.mkdir(parents=True)
    (zh / "a.meta.yml").write_text("", encoding="utf-8")
    (jp / "b.meta.json").write_text("{}", encoding="utf-8")
    mtime_ns, count = registry.registry_stamp(tmp_path)
    assert count == 2
    assert mtime_ns > 0


def test_render_documents_reports_parse_failures(tmp_path: Path) -> None:
    """Unsupported suffixes surface as a ``解析跳过`` section, not a crash."""
    target = tmp_path / "blob.bin"
    target.write_bytes(b"\x00\x01")
    item = CorpusFile(
        corpus_path="jp/内科学/other/blob.bin",
        abs_path=target,
        discipline="内科学",
        lang="ja",
        kind="other",
        title="二进制文件",
    )
    text = render_documents([(item, 1)], max_chars=8000, max_pages=12)
    assert "解析跳过" in text
    assert "unsupported suffix" in text


def test_render_documents_budget_exhausted(tmp_path: Path) -> None:
    targets: list[Path] = []
    items: list[CorpusFile] = []
    for i in range(3):
        target = tmp_path / f"doc{i}.md"
        target.write_text("y" * 500, encoding="utf-8")
        targets.append(target)
        items.append(
            CorpusFile(
                corpus_path=f"jp/内科学/textbook/doc{i}.md",
                abs_path=target,
                discipline="内科学",
                lang="ja",
                kind="textbook",
                title=f"教材{i}",
            )
        )
    text = render_documents(
        [(item, 1) for item in items], max_chars=600, max_pages=12
    )
    assert "预算已用完" in text
