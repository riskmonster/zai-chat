"""Deterministic Japanese normalization/validation (mojilab-equivalent)."""

from typing import Any

from app.capabilities.document import ja_verify


def test_normalize_strips_invisible_characters() -> None:
    text = "患者​は​毎日​服薬する\ufeff"
    normalized, changes = ja_verify.normalize_text(text)
    assert normalized == "患者は毎日服薬する"
    assert changes == ["stripped invisible characters"]


def test_normalize_folds_halfwidth_katakana() -> None:
    text = "ﾒﾄﾎﾙﾐﾝを投与"
    normalized, changes = ja_verify.normalize_text(text)
    assert normalized == "メトホルミンを投与"
    assert "folded half-width katakana to full-width" in changes


def test_normalize_folds_voiced_marks() -> None:
    text = "ｶﾞｲﾄﾞﾗｲﾝ"
    normalized, _ = ja_verify.normalize_text(text)
    assert normalized == "ガイドライン"


def test_normalize_keeps_zwj_and_fullwidth() -> None:
    text = "家族👨‍👩‍👧‍👦（全角括弧）１２３"
    normalized, changes = ja_verify.normalize_text(text)
    assert normalized == text
    assert changes == []


def test_normalize_blocks_reports_changed_count() -> None:
    blocks: list[dict[str, Any]] = [
        {"type": "para", "text": "正常な文"},
        {"type": "para", "text": "ﾊﾝｶｸｶﾀｶﾅ"},
    ]
    result, changed = ja_verify.normalize_blocks(blocks)
    assert changed == 1
    assert result[1]["text"] == "ハンカクカタカナ"
    assert result[1]["normalized"] == ["folded half-width katakana to full-width"]


def test_check_text_valid_wareki_dates() -> None:
    for text in [
        "令和7年5月1日に受診",
        "令和元年5月1日から施行",
        "平成31年4月30日まで有効",
        "昭和64年1月7日が最終日",
        "大正15年12月25日",
        "平成30年（2018年）のデータ",
    ]:
        assert ja_verify.check_text(text) == [], text


def test_check_text_invalid_wareki_dates() -> None:
    invalid = [
        "令和元年1月1日",  # 令和 starts 2019-05-01
        "平成31年5月1日",  # 平成 ended 2019-04-30
        "平成32年1月",  # year beyond era
        "昭和64年1月15日",  # 昭和64年 ended 1989-01-07
        "昭和65年",  # year beyond era
        "明治46年",  # year beyond era
        "令和0年",  # regex requires 1-2 digits; 元|\d{1,2} won't match 0年? 0 is \d → year=0 <1
    ]
    for text in invalid:
        issues = ja_verify.check_text(text)
        assert any(i["kind"] == "date" and i["severity"] == "error" for i in issues), text


def test_check_text_flags_residual_invisible_and_hankaku() -> None:
    issues = ja_verify.check_text("残留​ゼロ幅とﾊﾝｶｸ")
    kinds = {issue["kind"] for issue in issues}
    assert kinds == {"format"}
    assert all(issue["severity"] == "warning" for issue in issues)


def test_check_blocks_aggregates() -> None:
    blocks: list[dict[str, Any]] = [
        {"type": "para", "text": "正常"},
        {"type": "para", "text": "平成32年の記録"},
        {"type": "image", "text": "ignored?"},
    ]
    issues = ja_verify.check_blocks(blocks)
    assert len(issues) == 1
    assert issues[0]["kind"] == "date"


def test_check_text_flags_doubled_joshi() -> None:
    issues = ja_verify.check_text("患者がが入院した。")
    assert any(i["kind"] == "grammar" for i in issues)


def test_check_text_allows_particle_inside_words() -> None:
    # とともに / ふともも contain とと/もも but are legitimate words
    assert ja_verify.check_text("治療とともに寛解し、ふとももの筋力が回復した。") == []


def test_check_text_flags_ascii_period() -> None:
    issues = ja_verify.check_text("結果は良好である.\n次の文")
    assert any(i["kind"] == "format" and "半角句号" in i["detail"] for i in issues)


def test_check_text_flags_control_characters() -> None:
    issues = ja_verify.check_text("正常\x07な文")
    assert any("控制字符" in i["detail"] for i in issues)


def test_check_blocks_flags_register_mixing() -> None:
    blocks: list[dict[str, Any]] = [
        {"type": "para", "text": "これはです。あれもです。"},
        {"type": "para", "text": "結果である。考察である。"},
    ]
    issues = ja_verify.check_blocks(blocks)
    assert any("体裁" in i["detail"] or "混在" in i["detail"] for i in issues)


def test_normalize_recomposes_nfd() -> None:
    nfd_text = "か\u3099き\u3099"  # が/ぎ in NFD
    normalized, changes = ja_verify.normalize_text(nfd_text)
    assert normalized == "がぎ"
    assert "recomposed NFD" in changes[0] or any("NFD" in c for c in changes)
