"""Deterministic Japanese text normalization and validation.

Python-native equivalent of the deterministic checks provided by mojilab's
``mcp-ja-text`` tools, scoped to what a zh->ja medical translation pipeline
needs:

- :func:`normalize_blocks` - strip invisible characters and fold half-width
  katakana runs into full-width katakana (safe, lossless for JA output);
- :func:`check_text` - validate era (wareki) dates actually exist and flag
  residual format anomalies.

No LLM, no network, no external service. Grammar/fluency stays with the LLM
audit stage; this module only handles decidable format rules.
"""

import re
import unicodedata
from typing import Any

# Zero-width / invisible characters that survive PDF text extraction and
# break exact matching downstream. ZWJ (U+200D) is kept for emoji sequences.
_INVISIBLE_RE = re.compile(r"[​‌⁠﻿­]")

# Half-width katakana block (U+FF61-U+FF9F) incl. voiced marks and ｰ.
_HANKAKU_KANA_RE = re.compile(r"[｡-ﾟ]+")

# Wareki dates: 令和7年 / 令和元年5月1日 / 平成31年4月30日 etc.
_WAREKI_RE = re.compile(
    r"(明治|大正|昭和|平成|令和)(元|\d{1,2})年"
    r"(?:(\d{1,2})月(?:(\d{1,2})日)?)?"
)

# Adjacent identical particles (がが/をを/にに/でで) — textlint
# no-doubled-joshi equivalent. は/も/の/と/へ are excluded: they legitimately
# appear doubled inside common words (とともに, ふともも, はは…).
_DOUBLED_JOSHI_RE = re.compile(r"([がをにで])\1")

# ASCII control characters other than \n and \t.
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Sentence-final half-width period right after kana/kanji (。 expected in JA).
_ASCII_PERIOD_RE = re.compile(r"[぀-ヿ一-鿿]\.(?=\s|$)", re.MULTILINE)

# Register mixing: polite (です/ます) vs plain (である) markers. Academic JA
# output should pick one consistently; both present in volume => warning.
_POLITE_RE = re.compile(r"です|ます|ました|ません|ましょう|でしょう")
_PLAIN_RE = re.compile(r"である|であった|だが|であろう")

# era -> (start_ymd, end_ymd|None); 元年 == year 1.
_ERA_BOUNDS: dict[str, tuple[tuple[int, int, int], tuple[int, int, int] | None]] = {
    "明治": ((1868, 1, 25), (1912, 7, 30)),
    "大正": ((1912, 7, 30), (1926, 12, 25)),
    "昭和": ((1926, 12, 25), (1989, 1, 7)),
    "平成": ((1989, 1, 8), (2019, 4, 30)),
    "令和": ((2019, 5, 1), None),
}

_MAX_ERA_YEAR = {"明治": 45, "大正": 15, "昭和": 64, "平成": 31, "令和": 99}


def _fold_hankaku_kana(text: str) -> str:
    """NFKC-fold runs of half-width katakana into full-width katakana."""
    return _HANKAKU_KANA_RE.sub(
        lambda match: unicodedata.normalize("NFKC", match.group(0)), text
    )


def normalize_text(text: str) -> tuple[str, list[str]]:
    """Return ``(normalized_text, change_log)`` for one string."""
    changes: list[str] = []
    result = _INVISIBLE_RE.sub("", text)
    if result != text:
        changes.append("stripped invisible characters")
    folded = _fold_hankaku_kana(result)
    if folded != result:
        changes.append("folded half-width katakana to full-width")
    composed = unicodedata.normalize("NFC", folded)
    if composed != folded:
        changes.append("recomposed NFD characters to NFC")
        folded = composed
    return folded, changes


def normalize_blocks(
    blocks: list[dict[str, Any]] | None,
) -> tuple[list[dict[str, Any]], int]:
    """Normalize ``text`` of every block in place; return (blocks, changed_count)."""
    if not blocks:
        return [], 0
    changed = 0
    for block in blocks:
        text = block.get("text")
        if not isinstance(text, str):
            continue
        normalized, changes = normalize_text(text)
        if changes:
            block["text"] = normalized
            block["normalized"] = changes
            changed += 1
    return blocks, changed


def _wareki_issue(match: re.Match[str]) -> dict[str, Any] | None:
    era, year_raw, month_raw, day_raw = match.groups()
    year = 1 if year_raw == "元" else int(year_raw)
    start, end = _ERA_BOUNDS[era]
    if year < 1 or year > _MAX_ERA_YEAR[era]:
        return {
            "kind": "date",
            "severity": "error",
            "detail": f"元号日期不存在：{match.group(0)}",
        }
    gregorian_year = _ERA_GREGORIAN_YEAR[era] + year - 1
    month = int(month_raw) if month_raw else None
    day = int(day_raw) if day_raw else None
    if month is None:
        # 年のみ: 元号の開始年〜終了年の範囲内か
        if gregorian_year < start[0] or (end is not None and gregorian_year > end[0]):
            return {
                "kind": "date",
                "severity": "error",
                "detail": f"元号日期不存在：{match.group(0)}",
            }
        return None
    # 年月(日): omit day -> compare as day 1 (month overlapping the era counts)
    candidate = (gregorian_year, month, day if day is not None else 1)
    if candidate < start or (end is not None and candidate > end):
        return {
            "kind": "date",
            "severity": "error",
            "detail": f"元号日期不存在：{match.group(0)}",
        }
    return None


# era -> Gregorian year of its first year (元年).
_ERA_GREGORIAN_YEAR = {
    "明治": 1868,
    "大正": 1912,
    "昭和": 1926,
    "平成": 1989,
    "令和": 2019,
}


def check_text(text: str) -> list[dict[str, Any]]:
    """Return format/date issues for one Japanese text; empty means clean."""
    issues: list[dict[str, Any]] = []
    for match in _WAREKI_RE.finditer(text):
        issue = _wareki_issue(match)
        if issue is not None:
            issues.append(issue)
    if _INVISIBLE_RE.search(text):
        issues.append(
            {
                "kind": "format",
                "severity": "warning",
                "detail": "译文残留不可见字符（零宽空格/BOM 等）",
            }
        )
    if _HANKAKU_KANA_RE.search(text):
        issues.append(
            {
                "kind": "format",
                "severity": "warning",
                "detail": "译文残留半角片假名",
            }
        )
    if unicodedata.normalize("NFC", text) != text:
        issues.append(
            {
                "kind": "format",
                "severity": "warning",
                "detail": "译文含 NFD 分解字符（濁点/半濁点分离）",
            }
        )
    if _CONTROL_RE.search(text):
        issues.append(
            {
                "kind": "format",
                "severity": "warning",
                "detail": "译文含 ASCII 控制字符",
            }
        )
    if _DOUBLED_JOSHI_RE.search(text):
        issues.append(
            {
                "kind": "grammar",
                "severity": "warning",
                "detail": "疑似二重助词（同一助词连续重复）",
            }
        )
    if _ASCII_PERIOD_RE.search(text):
        issues.append(
            {
                "kind": "format",
                "severity": "warning",
                "detail": "日文句末使用半角句号 .（应为 。）",
            }
        )
    return issues


def check_blocks(blocks: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Aggregate :func:`check_text` issues across block texts.

    Also performs document-level checks that need the joined text, such as
    です/ます vs である register mixing.
    """
    issues: list[dict[str, Any]] = []
    joined_parts: list[str] = []
    for block in blocks or []:
        text = block.get("text")
        if isinstance(text, str):
            joined_parts.append(text)
            issues.extend(check_text(text))
    joined = "\n".join(joined_parts)
    polite = len(_POLITE_RE.findall(joined))
    plain = len(_PLAIN_RE.findall(joined))
    if polite >= 2 and plain >= 2:
        issues.append(
            {
                "kind": "grammar",
                "severity": "warning",
                "detail": (
                    f"敬体(です/ます {polite}处)与常体(である {plain}处)混在，"
                    "学术译文应统一体裁"
                ),
            }
        )
    return issues
