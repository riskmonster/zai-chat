"""Med-rag chunking: heading skeleton, section packing, parent paths."""

from app.domains.medrag.chunking import PageBlock, chunk_blocks


def test_heading_splits_sections_and_parent_path() -> None:
    blocks = [
        PageBlock(page_no=1, text="序論\nこれは前書きです。"),
        PageBlock(
            page_no=2,
            text="第1章 循環器\n心不全の定義と分類について述べる。",
        ),
        PageBlock(
            page_no=3,
            text="# 治療\n利尿薬とACE阻害薬が第一選択となる。",
        ),
    ]
    chunks = chunk_blocks(blocks, chunk_chars=500)
    paths = [chunk.parent_path for chunk in chunks]
    assert "第1章 循環器" in paths
    assert "治療" in paths
    by_path = {chunk.parent_path: chunk for chunk in chunks}
    assert "心不全" in by_path["第1章 循環器"].content
    assert by_path["第1章 循環器"].page_no == 2


def test_long_section_packs_into_multiple_chunks() -> None:
    lines = "\n".join(f"これはテスト文です。{index:03d}" for index in range(200))
    blocks = [PageBlock(page_no=1, text=lines)]
    chunks = chunk_blocks(blocks, chunk_chars=300)
    assert len(chunks) > 1
    assert all(len(chunk.content) <= 400 for chunk in chunks)
    assert all(chunk.parent_path == "" for chunk in chunks)


def test_empty_and_whitespace_blocks_produce_no_chunks() -> None:
    assert chunk_blocks([PageBlock(page_no=1, text="   \n  ")]) == []
    assert chunk_blocks([]) == []


def test_meta_is_propagated_to_drafts() -> None:
    blocks = [PageBlock(page_no=1, text="第1章 テスト\n本文です。")]
    chunks = chunk_blocks(blocks, meta={"discipline": "内科学", "lang": "ja"})
    assert chunks
    assert all(chunk.meta["discipline"] == "内科学" for chunk in chunks)
