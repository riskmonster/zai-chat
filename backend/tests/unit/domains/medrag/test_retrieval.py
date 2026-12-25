"""Med-rag retrieval: tokenizer and BM25 scoring (pure, no DB)."""

from app.domains.medrag.retrieval import (
    ChunkRecord,
    _BM25Index,
    title_anchor_param,
    tokenize,
)


def _record(text: str, *, book: str = "テスト", lang: str = "ja", page: int = 1) -> ChunkRecord:
    return ChunkRecord(
        id="c1",
        document_id="d1",
        book_title=book,
        discipline="内科学",
        lang=lang,
        kind="guideline",
        parent_path="第1章",
        page_no=page,
        content=text,
    )


def test_tokenize_cjk_bigrams_and_latin_words() -> None:
    tokens = tokenize("高血圧の治療 Hypertension 2024")
    assert "hypertension" in tokens
    assert "2024" in tokens
    assert "高血" in tokens
    assert "圧の" in tokens


def test_bm25_prefers_relevant_chunk() -> None:
    records = [
        _record("高血圧の治療には降圧薬を用いる。", book="内科学"),
        _record("糖尿病の診断基準と血糖管理。", book="内科学"),
        _record("Hypertension management guidelines.", book="GL", lang="en"),
    ]
    index = _BM25Index(records)
    hits = index.search(tokenize("高血圧 治療"), top_k=3)
    assert hits
    assert hits[0].chunk.content.startswith("高血圧")


def test_filters_by_lang_and_kind() -> None:
    fillers = [
        _record(f"無関係な内容の文書そのものです。番号{index:03d}", lang="ja")
        for index in range(15)
    ]
    records = [
        _record("高血圧の治療には降圧薬を用いる。", lang="ja"),
        ChunkRecord(
            id="c2",
            document_id="d2",
            book_title="Harrison",
            discipline="内科学",
            lang="en",
            kind="textbook",
            parent_path="",
            page_no=None,
            content="hypertension treatment and management of elevated blood pressure in adults",
        ),
        *fillers,
    ]
    index = _BM25Index(records)
    ja_hits = index.search(tokenize("高血圧"), top_k=5, lang="ja")
    assert ja_hits and all(hit.chunk.lang == "ja" for hit in ja_hits)
    en_hits = index.search(tokenize("hypertension"), top_k=5, lang="en")
    assert en_hits and all(hit.chunk.lang == "en" for hit in en_hits)


def test_title_filter_scopes_to_book() -> None:
    records = [
        _record("高血圧の治療には降圧薬を用いる。", book="高血圧管理治療ガイドライン"),
        _record("高血圧の疫学と危険因子。", book="医学免疫学-第7版"),
        _record("hypertension treatment guidelines", book="Harrison", lang="en"),
    ]
    index = _BM25Index(records)
    hits = index.search(tokenize("高血圧 治療"), top_k=5, title="高血圧")
    assert hits
    assert all("高血圧" in hit.chunk.book_title for hit in hits)
    # case-insensitive substring match
    hits_en = index.search(tokenize("hypertension treatment"), top_k=5, title="harrison")
    assert hits_en and all(hit.chunk.book_title == "Harrison" for hit in hits_en)
    # unmatched title yields nothing
    assert index.search(tokenize("高血圧 治療"), top_k=5, title="存在しない書名") == []


def test_detect_anchors_matches_mentioned_book() -> None:
    records = [
        _record("免疫应答的基本机制。", book="医学免疫学-第7版"),
        _record("高血圧の治療には降圧薬を用いる。", book="高血圧管理治療ガイドライン"),
    ]
    index = _BM25Index(records)
    anchors = index.detect_anchors("医学免疫学 第7版 免疫应答机制是什么")
    assert anchors == ["医学免疫学-第7版"]
    # generic query without a book name does not anchor
    assert index.detect_anchors("高血压的降压药物选择依据") == []


def test_detect_anchors_long_title_partial_mention() -> None:
    records = [
        _record(
            "発症予防に関する推奨。",
            book="日本糖尿病学会_糖尿病診療ガイドライン2024_21_2型糖尿病の発症予防",
        ),
        _record("別の内容。", book="医学免疫学-第7版"),
    ]
    index = _BM25Index(records)
    anchors = index.detect_anchors("糖尿病診療ガイドライン 2型糖尿病の発症予防")
    assert anchors == ["日本糖尿病学会_糖尿病診療ガイドライン2024_21_2型糖尿病の発症予防"]


def test_detect_anchors_single_token_title() -> None:
    records = [_record("ICU 病棟での対応。", book="icu")]
    index = _BM25Index(records)
    assert index.detect_anchors("icu 病棟的护理要点") == ["icu"]
    assert index.detect_anchors("高血压治疗") == []


def test_auto_anchor_scopes_search_to_detected_book() -> None:
    records = [
        _record("免疫应答的基本机制与抗原识别。", book="医学免疫学-第7版"),
        _record("免疫应答の基礎。", book="医学免疫学-第7版"),
        _record("免疫に関する別の文献。", book="NIID/IASR/iasr2025-12"),
    ]
    index = _BM25Index(records)
    # simulate retrieval.search auto-anchor: detected titles -> title_set
    anchors = index.detect_anchors("医学免疫学 免疫应答")
    assert anchors == ["医学免疫学-第7版"]
    title_set = frozenset({"医学免疫学第7版"})
    hits = index.search(tokenize("免疫应答"), top_k=10, title_set=title_set)
    assert hits
    assert all(hit.chunk.book_title == "医学免疫学-第7版" for hit in hits)


def test_title_anchor_param() -> None:
    assert title_anchor_param("高血压", []) is None
    assert (
        title_anchor_param("医学免疫学 免疫应答", ["医学免疫学-第7版"])
        == "医学免疫学-第7版"
    )
    # multiple matches collapse to the book fragment present in the query
    anchor = title_anchor_param(
        "糖尿病診療ガイドライン 治療の目標",
        [
            "日本糖尿病学会_糖尿病診療ガイドライン2024_02_治療の目標と指針",
            "日本糖尿病学会_糖尿病診療ガイドライン2024_14_2_アブストラクトテーブル",
            "日本老年医学会_日本糖尿病学会_高齢者糖尿病診療ガイドライン2023_03_序文",
        ],
    )
    assert anchor == "糖尿病診療ガイドライン"
    # scattered token matches without a contiguous fragment yield no anchor
    assert title_anchor_param("aaa bbb", ["xxxaaa", "bbbzzz"]) is None


def test_empty_query_returns_no_hits() -> None:
    index = _BM25Index([_record("高血圧 治療")])
    assert index.search([], top_k=5) == []


def test_citation_format() -> None:
    record = _record("本文", page=42)
    record = ChunkRecord(
        id=record.id,
        document_id=record.document_id,
        book_title=record.book_title,
        discipline=record.discipline,
        lang=record.lang,
        kind=record.kind,
        parent_path="循環器 > 心不全",
        page_no=42,
        content=record.content,
    )
    citation = record.citation()
    assert "《テスト》" in citation
    assert "循環器 > 心不全" in citation
    assert "P42" in citation
