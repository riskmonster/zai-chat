"""Deterministic per-page verification for translated blocks.

No LLM involved: numeric conservation, reference-marker preservation,
coverage ratio and block-count alignment are checked with plain set/text
math so results are reproducible and auditable.
"""

import re
from typing import Any

_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_REF_RES = (
    re.compile(r"\[\s*\d+\s*\]"),  # [1] style
    re.compile(r"[\u2460-\u2473]"),  # ①-⑳
    re.compile(r"［\s*\d+\s*］"),  # fullwidth brackets
)
_CIRCLED_RE = re.compile(r"[\u2460-\u2473\u3251-\u325f\u32b1-\u32bf]")

MIN_COVERAGE_RATIO = 0.5
MAX_COVERAGE_RATIO = 3.0

# Sentence-final punctuation a complete clause should end with.
_TERMINAL_PUNCT_RE = re.compile(r"[。！？!?…‥」』）)\]〉》]+$")

# Meta-discourse leaks: boilerplate + explicit "translation" declaration.
# Deliberately narrow (paper-translator v1.4.1 lesson): 「以下に示す」 is
# legitimate academic Japanese and must NOT match.
_META_RES = (
    re.compile(r"^以下[はの]?(訳文|翻訳文|訳は|翻訳結果)"),
    re.compile(r"^【?(訳文|翻訳結果|Translation)】?[:：]?\s*$"),
    re.compile(r"^(here is|here's|below is) (the |a )?translation", re.IGNORECASE),
    re.compile(r"^(以下是|以下为)(译文|翻译|翻譯)"),
)

# Chinese negation cues -> Japanese side must carry some negation marker.
_ZH_NEG_RE = re.compile(r"[不未无非莫勿]\w{0,2}|未能|不能|没有|无明显|否[认定]")
_JA_NEG_RE = re.compile(r"ない|なく|ずに|ません|不可|無い|不[能可良]|未[だ然]|非")

# Simplified-Chinese-only characters: these glyphs never appear in correct
# Japanese output (ja uses 発/見/説/読/車/門/問/間/関/開/対/応/無/為/長/風/
# 竜/鳥/馬/薬/療/腫/護/診…). Shared kanji (医/学/国/会/体/状/症/癌/骨/血…)
# and chars valid in ja (与/和/或/及/于/个/道…) are intentionally excluded.
_ZH_ONLY_CHARS = (
    "药发见说读车门问间关开对应无为长风龙鸟马鸡鸭护诊疗肿务动历处复卖习乐击"
    "书广义乐东丝两严丧"
    "组细织肠胰肾经红碱盐磷钾钠镁锌硒碘氯氧氢氮碳硅汞砷氰苯醇醛酮酯醚酚胺腈烃烷烯炔杂环浓值确实效"
    "贝负贡责贤败货质贩购贯贱贴贵贷贸费贺贼贾贿赁赂赃资赊赋赌赎赏赐赔赖赚赛赞赠赢"
    "辆轮软轰轴轻载辅辑输辕辖辨辩辫边辽达迁过迈运还这进远违连迟选逊递逻遗乡酱释鉴"
    "针钉钓钙钝钞钟钢钥钦钧钩钮钱钳钻铁铃铅铆铜铝铭铲银铸铺链销锁锄锅锈锋锐错锚锡锣锤锦锭键锯锻镀镇镜镰"
    "闪闭闯闲闷闸闹闺闻闽阀阁阂阅阈阐阑阔队阳阴阵阶际陆陈陕陨险陷隶难雏雕虽离电霉霸鞋韦韵"
    "页顶顷项顺须顾顿颁颂预颅领颇颈颊频颓颖颗题颜额颠颤饭饮饰饱饲饴饵饶饷饺饼饿馁馅馆馈馋馒馔"
    "驭驮驯驰驱驳驴驶驷驸驹驻驼驾驿骁骂骄骆骇验骏骑骗骚骛骤髅鬓魇鱿鲁鲍鲑鲜鲤鲨鲫鲸鳃鳄鳅鳍鳖鳗鳝鳞"
    "鸠鸢鸣鸥鸦鸩鸪鸬鸯鸵鸷鸹鸽鸾鸿鹃鹅鹈鹉鹊鹌鹏鹑鹕鹗鹘鹜鹞鹤鹦鹧鹫鹬鹭鹰鹳麸齐齿龄龅龇龈龉龋龚龟"
)
_ZH_RESIDUE_RE = re.compile(f"[{_ZH_ONLY_CHARS}]")
_ZH_RESIDUE_MIN_HITS = 2

_CJK_RE = re.compile(r"[一-鿿]")
_KANA_RE = re.compile(r"[぀-ヿ]")
_UNTRANSLATED_MIN_HAN = 8
# Block types that legitimately keep Chinese/原文 (references, tables kept
# verbatim, running headers) are exempt from residue/untranslated checks.
_RESIDUE_EXEMPT_TYPES = {"ref", "table", "header", "footer", "image", "formula"}

_REPETITION_MIN_CHARS = 60
_REPETITION_MAX_UNIQUE_RATIO = 0.35


def _block_texts(blocks: list[dict[str, Any]] | None) -> list[str]:
    if not blocks:
        return []
    return [
        str(block.get("text", ""))
        for block in blocks
        if block.get("type") != "image"
    ]


def _joined(texts: list[str]) -> str:
    return "\n".join(texts)


def _numbers(text: str) -> set[str]:
    return set(_NUMBER_RE.findall(text))


def _ref_markers(text: str) -> set[str]:
    markers: set[str] = set()
    for pattern in _REF_RES:
        markers.update(match.group(0) for match in pattern.finditer(text))
    markers.update(match.group(0) for match in _CIRCLED_RE.finditer(text))
    return markers


def _norm_ref(marker: str) -> str:
    return re.sub(r"\s+", "", marker)


def _is_truncated(blocks: list[dict[str, Any]] | None) -> bool:
    """Last prose block should end with sentence-final punctuation."""
    for block in reversed(blocks or []):
        if block.get("type") in _RESIDUE_EXEMPT_TYPES:
            continue
        text = str(block.get("text", "")).strip()
        if not text:
            continue
        return _TERMINAL_PUNCT_RE.search(text) is None
    return False


def _meta_leaks(target_texts: list[str]) -> list[str]:
    leaks: list[str] = []
    for text in target_texts:
        stripped = text.strip()
        for pattern in _META_RES:
            if pattern.search(stripped):
                leaks.append(stripped[:60])
                break
    return leaks


def _repetition_ratio(text: str) -> float:
    """Unique 4-gram ratio; degenerate LLM output repeats heavily."""
    compact = re.sub(r"\s+", "", text)
    if len(compact) < _REPETITION_MIN_CHARS:
        return 1.0
    grams = [compact[i : i + 4] for i in range(len(compact) - 3)]
    if not grams:
        return 1.0
    return len(set(grams)) / len(grams)


def _negation_suspect(source_text: str, target_text: str) -> bool:
    """Source has multiple negation cues but target shows none at all."""
    source_hits = len(_ZH_NEG_RE.findall(source_text))
    if source_hits < 2:
        return False
    return _JA_NEG_RE.search(target_text) is None


def _prose_pairs(
    source_blocks: list[dict[str, Any]] | None,
    translated_blocks: list[dict[str, Any]] | None,
) -> list[tuple[str, str, str]]:
    """Aligned (type, source_text, target_text) for non-image blocks."""
    sources = [
        (str(b.get("type", "para")), str(b.get("text", "")))
        for b in (source_blocks or [])
        if b.get("type") != "image"
    ]
    targets = [
        (str(b.get("type", "para")), str(b.get("text", "")))
        for b in (translated_blocks or [])
        if b.get("type") != "image"
    ]
    return [
        (stype, stext, ttext)
        for (stype, stext), (_, ttext) in zip(sources, targets, strict=False)
    ]


def _zh_residue_and_untranslated(
    pairs: list[tuple[str, str, str]],
) -> tuple[list[str], list[str]]:
    """Detect simplified-Chinese residue and untranslated prose blocks."""
    residue: list[str] = []
    untranslated: list[str] = []
    for index, (block_type, source_text, target_text) in enumerate(pairs):
        if block_type in _RESIDUE_EXEMPT_TYPES:
            continue
        hits = len(_ZH_RESIDUE_RE.findall(target_text))
        if hits >= _ZH_RESIDUE_MIN_HITS:
            sample = _ZH_RESIDUE_RE.search(target_text)
            example = sample.group(0) if sample else ""
            residue.append(f"block {index}: {hits}处简体中文字残留（如「{example}」）")
        source_han = len(_CJK_RE.findall(source_text))
        target_han = len(_CJK_RE.findall(target_text))
        if (
            source_han >= _UNTRANSLATED_MIN_HAN
            and target_han >= _UNTRANSLATED_MIN_HAN
            and _KANA_RE.search(target_text) is None
        ):
            untranslated.append(f"block {index}")
    return residue, untranslated


def verify_page(
    source_blocks: list[dict[str, Any]] | None,
    translated_blocks: list[dict[str, Any]] | None,
    *,
    glossary_terms: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return a verify report; ``ok`` is False when hard checks fail."""
    source_texts = _block_texts(source_blocks)
    target_texts = _block_texts(translated_blocks)
    source_joined = _joined(source_texts)
    target_joined = _joined(target_texts)

    source_numbers = _numbers(source_joined)
    target_numbers = _numbers(target_joined)
    missing_numbers = sorted(source_numbers - target_numbers)

    source_refs = {_norm_ref(m) for m in _ref_markers(source_joined)}
    target_refs = {_norm_ref(m) for m in _ref_markers(target_joined)}
    # circled digits normalize differently; compare raw + normalized union
    missing_refs = sorted(source_refs - target_refs)

    source_chars = len(source_joined)
    target_chars = len(target_joined)
    coverage = (target_chars / source_chars) if source_chars else 0.0

    source_count = len(source_texts)
    target_count = len(target_texts)

    flagged_terms: list[str] = []
    for term in glossary_terms or []:
        source_term = term.get("source")
        target_term = term.get("target")
        if not (
            isinstance(source_term, str)
            and source_term
            and source_term in source_joined
            and isinstance(target_term, str)
            and target_term
            and target_term not in target_joined
        ):
            continue
        # Two-character sources are usually generic words (疾病/结构/异常…)
        # that LLM extraction over-collects; only dictionary-anchored pairs
        # are precise enough to flag at that length.
        if len(source_term) < 3 and term.get("origin") != "jmed_dict":
            continue
        flagged_terms.append(source_term)

    truncated = _is_truncated(translated_blocks)
    meta_leaks = _meta_leaks(target_texts)
    repetition_ratio = round(_repetition_ratio(target_joined), 4)
    repetition_degenerate = (
        len(target_joined) >= _REPETITION_MIN_CHARS
        and repetition_ratio < _REPETITION_MAX_UNIQUE_RATIO
    )
    negation_suspect = _negation_suspect(source_joined, target_joined)
    zh_residue, untranslated_blocks = _zh_residue_and_untranslated(
        _prose_pairs(source_blocks, translated_blocks)
    )

    hard_fail = bool(missing_numbers) or bool(missing_refs) or target_count == 0
    needs_review = (
        not hard_fail
        and (
            source_count != target_count
            or not (MIN_COVERAGE_RATIO <= coverage <= MAX_COVERAGE_RATIO)
            or bool(flagged_terms)
            or truncated
            or bool(meta_leaks)
            or repetition_degenerate
            or negation_suspect
            or bool(zh_residue)
            or bool(untranslated_blocks)
        )
    )
    return {
        "ok": not hard_fail,
        "hard_fail": hard_fail,
        "needs_review": needs_review,
        "missing_numbers": missing_numbers,
        "missing_refs": missing_refs,
        "coverage_ratio": round(coverage, 4),
        "source_blocks": source_count,
        "translated_blocks": target_count,
        "flagged_terms": flagged_terms,
        "truncated": truncated,
        "meta_leaks": meta_leaks,
        "repetition_ratio": repetition_ratio,
        "repetition_degenerate": repetition_degenerate,
        "negation_suspect": negation_suspect,
        "zh_residue": zh_residue,
        "untranslated_blocks": untranslated_blocks,
    }
