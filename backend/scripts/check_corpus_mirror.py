"""Mirror validation report between the zh/ and jp/ corpus layers.

The contract lives in ``app/domains/rag_document/mirror.yaml`` (pydantic
schema ``schema.MirrorFile``); this script only renders
``mirror.validate_mirror`` output. Gaps are reported with the ja side
first (``--lang-priority`` can flip it).

Usage (from backend/):
    .venv/Scripts/python.exe scripts/check_corpus_mirror.py [--out PATH]
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.domains.rag_document import loader, mirror, schema  # noqa: E402


def collect(result: loader.ScanResult) -> dict[str, dict[str, dict[str, int]]]:
    """discipline -> layer -> kind -> entry count."""
    matrix: dict[str, dict[str, dict[str, int]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(int))
    )
    for entry in result.entries:
        matrix[entry.discipline][entry.layer][entry.kind] += 1
    return matrix


def render_report(
    matrix: dict[str, dict[str, dict[str, int]]],
    spec: schema.MirrorFile,
    violations: list[mirror.MirrorViolation],
) -> str:
    targets = {
        d.name: {"zh": d.zh.textbook_target, "jp": d.jp.textbook_target}
        for d in spec.disciplines
    }
    names = sorted(set(matrix) | set(targets))

    lines = [
        "# shared_documents 中日镜像校验报告",
        "",
        "契约：`app/domains/rag_document/mirror.yaml`（schema.MirrorFile）。",
        "口径：学科级镜像；`textbook` 为教材镜像项，对等目标见契约列。",
        "缺口排序：日文缺口优先（先以日文为主）。",
        "",
        "| 学科 | zh 教材/目标 | jp 教材/目标 | zh 语料 | jp 语料 | 状态 |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    gap_by_disc: dict[str, list[mirror.MirrorViolation]] = defaultdict(list)
    for v in violations:
        gap_by_disc[v.discipline].append(v)
    for name in names:
        sides = matrix.get(name, {})
        zh_kinds = sides.get("zh", {})
        jp_kinds = sides.get("jp", {})
        zh_books = zh_kinds.get(spec.mirror_kind, 0)
        jp_books = jp_kinds.get(spec.mirror_kind, 0)
        zh_total = sum(zh_kinds.values())
        jp_total = sum(jp_kinds.values())
        tgt = targets.get(name, {"zh": 0, "jp": 0})
        flags: list[str] = []
        if not zh_kinds:
            flags.append("zh层缺失")
        if not jp_kinds:
            flags.append("jp层缺失")
        disc_violations = gap_by_disc.get(name, [])
        has_error = any(v.severity == "error" for v in disc_violations)
        has_gap = any(v.severity == "gap" for v in disc_violations)
        if has_error:
            status = "契约错误"
        elif has_gap:
            status = "缺口：" + "；".join(
                f"{v.layer or '-'} {v.kind or 'layer'}"
                for v in disc_violations
                if v.severity == "gap"
            )
        elif name in targets:
            status = "；".join(flags) if flags else "达标"
        else:
            status = "；".join(flags) if flags else "未建契约"
        lines.append(
            f"| {name} | {zh_books}/{tgt['zh']} | {jp_books}/{tgt['jp']} | "
            f"{zh_total} | {jp_total} | {status} |"
        )

    errors = [v for v in violations if v.severity == "error"]
    gaps = [v for v in violations if v.severity == "gap"]
    ja_gaps = [v for v in gaps if v.layer == "jp" or v.layer is None]
    zh_gaps = [v for v in gaps if v.layer == "zh"]

    lines += ["", "## 校验结果", ""]
    lines.append(f"- error（契约未覆盖学科）: {len(errors)}")
    lines.append(f"- gap（日文侧）: {len(ja_gaps)}")
    lines.append(f"- gap（中文侧）: {len(zh_gaps)}")
    lines.append("")
    for title, items in (("契约错误", errors), ("日文侧缺口", ja_gaps), ("中文侧缺口", zh_gaps)):
        lines.append(f"### {title}")
        lines.append("")
        if not items:
            lines.append("无。")
        for v in items:
            lines.append(f"- {v.message}")
        lines.append("")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=None, help="also write report to PATH")
    args = parser.parse_args()

    result = loader.scan()
    if result.has_errors:
        for issue in result.issues:
            if issue.severity == "error":
                print(f"[registry-error] {issue.path}: {issue.message}", file=sys.stderr)
        raise SystemExit("registry has errors; fix before mirror check")
    spec = mirror.load_mirror()
    violations = mirror.validate_mirror(result, spec)
    matrix = collect(result)
    report = render_report(matrix, spec, violations)
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
        print(f"report written: {args.out}", file=sys.stderr)
    if any(v.severity == "error" for v in violations):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
