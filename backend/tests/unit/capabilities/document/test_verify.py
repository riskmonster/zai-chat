"""Deterministic page verification: numbers, refs, coverage, terms."""

from app.capabilities.document.verify import verify_page


def _blocks(pairs: list[tuple[str, str]]) -> list[dict[str, object]]:
    return [{"type": t, "text": x} for t, x in pairs]


def test_clean_translation_passes() -> None:
    source = _blocks([("para", "血糖値は 126 mg/dL 以上である [1]。")])
    target = _blocks([("para", "血糖値は 126 mg/dL 以上である [1]。")])
    report = verify_page(source, target)
    assert report["ok"] is True
    assert report["hard_fail"] is False
    assert report["needs_review"] is False


def test_missing_number_is_hard_fail() -> None:
    source = _blocks([("para", "収縮期血圧 140 mmHg 以上")])
    target = _blocks([("para", "収縮期血圧 以上")])
    report = verify_page(source, target)
    assert report["ok"] is False
    assert report["hard_fail"] is True
    assert "140" in report["missing_numbers"]


def test_missing_ref_marker_is_hard_fail() -> None:
    source = _blocks([("ref", "[3] Smith J. Lancet. 2020.")])
    target = _blocks([("ref", "Smith J. Lancet. 2020.")])
    report = verify_page(source, target)
    assert report["hard_fail"] is True
    assert report["missing_refs"]


def test_block_count_mismatch_needs_review() -> None:
    source = _blocks([("para", "第一段。"), ("para", "第二段。")])
    target = _blocks([("para", "第一段と第二段。")])
    report = verify_page(source, target)
    assert report["ok"] is True
    assert report["needs_review"] is True


def test_empty_translation_is_hard_fail() -> None:
    source = _blocks([("para", "正文内容。")])
    report = verify_page(source, [])
    assert report["hard_fail"] is True


def test_glossary_term_mismatch_flags_review() -> None:
    source = _blocks([("para", "心房細動患者の抗凝固療法")])
    target = _blocks([("para", "不整脈患者の抗凝固療法")])
    terms = [{"source": "心房細動", "target": "心房細動", "kind": "disease"}]
    report = verify_page(source, target, glossary_terms=terms)
    assert report["needs_review"] is True
    assert "心房細動" in report["flagged_terms"]


def test_glossary_term_present_passes() -> None:
    source = _blocks([("para", "心房細動患者の抗凝固療法")])
    target = _blocks([("para", "心房細動患者の抗凝固療法")])
    terms = [{"source": "心房細動", "target": "心房細動", "kind": "disease"}]
    report = verify_page(source, target, glossary_terms=terms)
    assert report["flagged_terms"] == []


def test_truncated_last_block_needs_review() -> None:
    source = _blocks([("para", "这是一段完整的医学描述文字，用于测试截断检测。")])
    target = _blocks([("para", "これは完全な医学的記述です")])  # no terminal 。
    report = verify_page(source, target)
    assert report["truncated"] is True
    assert report["needs_review"] is True


def test_complete_last_block_not_truncated() -> None:
    source = _blocks([("para", "这是一段完整的医学描述文字，用于测试截断检测。")])
    target = _blocks([("para", "これは完全な医学的記述です。")])
    report = verify_page(source, target)
    assert report["truncated"] is False


def test_meta_discourse_leak_flagged() -> None:
    source = _blocks([("para", "研究結果を示す。")])
    target = _blocks([("para", "以下は訳文です。研究結果を示す。")])
    report = verify_page(source, target)
    assert report["meta_leaks"]
    assert report["needs_review"] is True


def test_legitimate_japanese_not_meta() -> None:
    # 「以下に示す」 is normal academic Japanese, must not be flagged
    source = _blocks([("para", "结果如表所示。")])
    target = _blocks([("para", "結果は以下に示す。")])
    report = verify_page(source, target)
    assert report["meta_leaks"] == []


def test_repetition_degenerate_flagged() -> None:
    source = _blocks([("para", "患者の状態は安定している。検査値も正常範囲内である。")])
    repeated = "患者の状態は安定している。" * 6
    target = _blocks([("para", repeated)])
    report = verify_page(source, target)
    assert report["repetition_degenerate"] is True


def test_negation_loss_flagged() -> None:
    source = _blocks(
        [("para", "患者は発熱せず、咳もなく、呼吸困難も認められなかった。")]
    )
    # source has せず/なく/なかった? those are ja... need zh source:
    source = _blocks(
        [("para", "患者未发热，无咳嗽，无呼吸困难，未见异常。")]
    )
    target = _blocks([("para", "患者は発熱した。咳があり、呼吸困難を認めた。")])
    report = verify_page(source, target)
    assert report["negation_suspect"] is True
    assert report["needs_review"] is True


def test_simplified_chinese_residue_flagged() -> None:
    source = _blocks([("para", "患者接受药物治疗后症状改善。")])
    # 药/疗 are simplified-only glyphs that never appear in correct JA
    target = _blocks([("para", "患者は薬物療法ではなく药物疗法を受けた。")])
    report = verify_page(source, target)
    assert report["zh_residue"]
    assert report["needs_review"] is True


def test_shared_kanji_not_flagged_as_residue() -> None:
    # 医/学/国/会/症/癌 are shared glyphs — must not trigger residue check
    source = _blocks([("para", "医学部の研究チーム。")])
    target = _blocks([("para", "医学部の研究チームである。")])
    report = verify_page(source, target)
    assert report["zh_residue"] == []


def test_untranslated_block_without_kana_flagged() -> None:
    source = _blocks([("para", "患者每日口服二甲双胍500毫克治疗糖尿病。")])
    target = _blocks([("para", "患者每日口服二甲双胍500毫克治疗糖尿病。")])
    report = verify_page(source, target)
    assert report["untranslated_blocks"] == ["block 0"]
    assert report["needs_review"] is True


def test_ref_block_with_chinese_title_exempt() -> None:
    source = _blocks([("ref", "[1] 张三. 中国医学杂志. 2020.")])
    target = _blocks([("ref", "[1] 张三. 中国医学杂志. 2020.")])
    report = verify_page(source, target)
    assert report["zh_residue"] == []
    assert report["untranslated_blocks"] == []


def test_formula_block_exempt_from_checks() -> None:
    source = _blocks([("formula", "E = mc^2")])
    target = _blocks([("formula", "E = mc^2")])
    report = verify_page(source, target)
    assert report["zh_residue"] == []
    assert report["untranslated_blocks"] == []
