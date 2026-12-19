"""JMED-DICT TermIndex: longest-match scanning and freq disambiguation."""

from app.capabilities.document.glossary.matcher import TermIndex, TermIndexEntry


def _index() -> TermIndex:
    return TermIndex(
        [
            TermIndexEntry("糖尿病", "糖尿病", "disease", 10535),
            TermIndexEntry("2型糖尿病", "2型糖尿病", "disease", 4200),
            TermIndexEntry("糖尿病", "糖尿", "disease", 0),  # lower freq, ignored
            TermIndexEntry("二甲双胍", "メトホルミン", "drug", 247),
            TermIndexEntry("心房细动", "心房細動", "disease", 980),
        ]
    )


def test_exact_match() -> None:
    hits = _index().match("患者は2型糖尿病と診断された")
    sources = [h.source for h in hits]
    # longest match wins: 2型糖尿病 consumed, 糖尿病 alone not reported
    assert sources == ["2型糖尿病"]


def test_shorter_term_matches_when_long_absent() -> None:
    hits = _index().match("糖尿病の治療について")
    assert [h.source for h in hits] == ["糖尿病"]
    assert hits[0].target == "糖尿病"  # highest freq candidate


def test_multiple_terms_in_text() -> None:
    hits = _index().match("二甲双胍で心房细动を治療")
    assert {h.source for h in hits} == {"二甲双胍", "心房细动"}
    by_source = {h.source: h.target for h in hits}
    assert by_source["二甲双胍"] == "メトホルミン"
    assert by_source["心房细动"] == "心房細動"


def test_no_match_returns_empty() -> None:
    assert _index().match("今日はいい天気ですね") == []


def test_non_overlapping_consumption() -> None:
    # 2型糖尿病 consumes through 病; a following 病 alone must not rematch
    hits = _index().match("2型糖尿病")
    assert len(hits) == 1
    assert hits[0].source == "2型糖尿病"
