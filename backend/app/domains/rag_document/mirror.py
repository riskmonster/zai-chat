"""Mirror validation between the zh/ and jp/ corpus layers.

``mirror.yaml`` (schema: ``schema.MirrorFile``) is the declarative contract:
per discipline it records the target ``textbook`` count for each layer.
``validate_mirror`` diffs a registry ``ScanResult`` against that contract
and returns structured violations — deficits and missing layers are gaps
to fill, undeclared disciplines are errors.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml

from app.domains.rag_document import schema
from app.domains.rag_document.loader import DOMAIN_DIR, ScanResult

MIRROR_FILE = "mirror.yaml"
Severity = Literal["error", "gap"]


@dataclass(frozen=True, slots=True)
class MirrorViolation:
    """One mirror-contract violation found by ``validate_mirror``."""

    severity: Severity
    discipline: str
    layer: str | None
    kind: str | None
    expected: int | None
    actual: int | None
    message: str


def load_mirror(domain_dir: Path = DOMAIN_DIR) -> schema.MirrorFile:
    """Read and validate ``mirror.yaml`` from the registry root."""
    path = domain_dir / MIRROR_FILE
    data: object = yaml.safe_load(path.read_text(encoding="utf-8"))
    return schema.MirrorFile.model_validate(data)


def validate_mirror(result: ScanResult, mirror: schema.MirrorFile) -> list[MirrorViolation]:
    """Diff scan entries against the mirror contract.

    Violations:
    - ``error``: a scanned discipline is not declared in ``mirror.yaml``.
    - ``gap``: a declared discipline lacks entries on a whole layer.
    - ``gap``: ``textbook`` count on a layer is below ``textbook_target``.
    """
    textbook_kind = mirror.mirror_kind
    actual: dict[str, dict[str, dict[str, int]]] = {}
    for entry in result.entries:
        per_kind = actual.setdefault(entry.discipline, {}).setdefault(entry.layer, {})
        per_kind[entry.kind] = per_kind.get(entry.kind, 0) + 1

    declared = {d.name: d for d in mirror.disciplines}
    violations: list[MirrorViolation] = []

    for discipline in actual:
        if discipline not in declared:
            violations.append(
                MirrorViolation(
                    "error",
                    discipline,
                    None,
                    None,
                    None,
                    None,
                    f"discipline {discipline!r} missing from mirror.yaml",
                )
            )

    for spec in mirror.disciplines:
        layers = actual.get(spec.name, {})
        for layer_name, side in (("zh", spec.zh), ("jp", spec.jp)):
            kind_counts = layers.get(layer_name, {})
            if not kind_counts:
                violations.append(
                    MirrorViolation(
                        "gap",
                        spec.name,
                        layer_name,
                        None,
                        None,
                        0,
                        f"{spec.name}: {layer_name} layer has no corpus entries",
                    )
                )
                continue
            count = kind_counts.get(textbook_kind, 0)
            if count < side.textbook_target:
                violations.append(
                    MirrorViolation(
                        "gap",
                        spec.name,
                        layer_name,
                        textbook_kind,
                        side.textbook_target,
                        count,
                        f"{spec.name}/{layer_name}: {textbook_kind} "
                        f"{count} < target {side.textbook_target}",
                    )
                )
    return violations


def summarize(violations: list[MirrorViolation]) -> dict[str, int]:
    """Count violations by severity and layer for reporting."""
    summary = {"error": 0, "gap": 0}
    for violation in violations:
        summary[violation.severity] += 1
    return summary


__all__ = [
    "MIRROR_FILE",
    "MirrorViolation",
    "Severity",
    "load_mirror",
    "summarize",
    "validate_mirror",
]
