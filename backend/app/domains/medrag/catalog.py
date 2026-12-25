"""Corpus catalog: scan docs/textbooks into document specs.

The corpus root defaults to the repository ``docs/textbooks`` directory and is
overridable via ``MEDRAG_CORPUS_ROOT``. Scanning is declarative: directory
conventions + small lookup tables decide discipline/lang/kind, so manifests
stay the source of truth for titles and provenance where they exist.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

from app.core.config import BACKEND_DIR, get_settings

logger = logging.getLogger(__name__)

DEFAULT_CORPUS_ROOT = BACKEND_DIR.parent / "docs" / "textbooks"

# Discipline names mirror guidelines/<discipline>/ directory names.
DISCIPLINES = frozenset(
    {
        "内科学",
        "外科学",
        "妇产科学",
        "儿科学",
        "传染病学",
        "急诊医学",
        "精神病学",
        "眼科学",
        "口腔科学",
        "皮肤病学",
        "老年医学",
        "全科医学",
        "医学影像学",
        "核医学",
        "医学心理学",
        "药理学",
        "预防医学",
        "基础医学",
        "其他",
    }
)

# japan/books/*.pdf stem -> discipline (titles are romanized filenames).
BOOK_DISCIPLINE: dict[str, str] = {
    "atlas1": "基础医学",
    "ctzhenduanxue": "医学影像学",
    "icu": "急诊医学",
    "immunology": "基础医学",
    "neikejibingjianbiezhenduanxue": "内科学",
    "neikejizhenxue": "内科学",
    "pathology": "基础医学",
    "pharmacotherapeutics": "药理学",
    "psychiastry": "精神病学",
    "xindiantu1": "内科学",
    "xray": "医学影像学",
}

# japan/wiki/*.md stem -> discipline.
WIKI_DISCIPLINE: dict[str, str] = {
    "リウマチ学": "内科学",
    "免疫学": "基础医学",
    "公衆衛生": "预防医学",
    "内分泌学": "内科学",
    "内科学": "内科学",
    "分子生物学": "基础医学",
    "医学": "其他",
    "医学物理学": "医学影像学",
    "医用画像": "医学影像学",
    "医療倫理": "其他",
    "口腔外科": "口腔科学",
    "口腔外科学": "口腔科学",
    "呼吸器学": "内科学",
    "外科学": "外科学",
    "婦人科学": "妇产科学",
    "小児科学": "儿科学",
    "循環器学": "内科学",
    "感染症学": "传染病学",
    "放射線医学": "医学影像学",
    "救急医学": "急诊医学",
    "有機化学": "基础医学",
    "消化器学": "内科学",
    "生化学": "基础医学",
    "生理学": "基础医学",
    "産婦人科学": "妇产科学",
    "産科学": "妇产科学",
    "疫学": "预防医学",
    "病態生理学": "基础医学",
    "病理学": "基础医学",
    "発生学": "基础医学",
}

_ZH_TEXTBOOK_DIRS = ("医学免疫学-第7版",)

_SKIP_DIR_NAMES = frozenset({"tools", "_work", "__pycache__"})


@dataclass(frozen=True, slots=True)
class DocumentSpec:
    """A corpus file discovered by scanning, before DB persistence."""

    corpus_path: str  # posix-style path relative to corpus root
    abs_path: Path
    discipline: str
    lang: str  # zh | ja | en
    kind: str  # textbook | guideline | paper | drug-label | surveillance | wiki | other
    book_title: str
    edition: str | None = None
    semester: int | None = None
    course: str | None = None
    source_url: str | None = None
    license: str | None = None

    @property
    def suffix(self) -> str:
        return self.abs_path.suffix.lower()


def corpus_root() -> Path:
    configured = get_settings().medrag_corpus_root.strip()
    root = Path(configured) if configured else DEFAULT_CORPUS_ROOT
    return root.resolve()


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def content_hash(path: Path) -> str:
    return _sha256_file(path)


def _discipline_or_other(value: str) -> str:
    return value if value in DISCIPLINES else "其他"


def _iter_files(root: Path, *parts: str) -> list[Path]:
    base = root.joinpath(*parts)
    if not base.is_dir():
        return []
    return sorted(
        path
        for path in base.rglob("*")
        if path.is_file()
        and path.suffix.lower() in {".pdf", ".html", ".htm", ".md", ".txt"}
        and not path.name.lower().startswith("readme")
        and not any(part in _SKIP_DIR_NAMES for part in path.parts)
    )


def _guideline_specs(root: Path) -> list[DocumentSpec]:
    specs: list[DocumentSpec] = []
    guidelines_dir = root / "japan" / "guidelines"
    if not guidelines_dir.is_dir():
        return specs
    for pdf in sorted(guidelines_dir.rglob("*.pdf")):
        rel = pdf.relative_to(guidelines_dir)
        discipline = _discipline_or_other(rel.parts[0])
        specs.append(
            DocumentSpec(
                corpus_path=_rel(root, pdf),
                abs_path=pdf,
                discipline=discipline,
                lang="ja",
                kind="guideline",
                book_title=pdf.stem,
                license="society-public",
            )
        )
    return specs


def _literature_specs(root: Path) -> list[DocumentSpec]:
    specs: list[DocumentSpec] = []
    lit = root / "japan" / "literature"
    if not lit.is_dir():
        return specs

    niid = lit / "niid"
    niid_kinds = {
        "IDWR": "surveillance",
        "IASR": "surveillance",
        "ガイドライン": "guideline",
        "感染症の話": "surveillance",
    }
    for subdir, kind in niid_kinds.items():
        for path in _iter_files(niid, subdir):
            specs.append(
                DocumentSpec(
                    corpus_path=_rel(root, path),
                    abs_path=path,
                    discipline="传染病学",
                    lang="ja",
                    kind=kind,
                    book_title=f"NIID/{subdir}/{path.stem}",
                    license="government-public",
                )
            )

    pmda = lit / "pmda"
    for path in _iter_files(pmda):
        # Skip top-level scripts/manifests; only doc subtrees carry PDFs.
        if path.parent == pmda or path.parent.name == "__pycache__":
            continue
        specs.append(
            DocumentSpec(
                corpus_path=_rel(root, path),
                abs_path=path,
                discipline="药理学",
                lang="ja",
                kind="drug-label",
                book_title=path.stem,
                license="government-public",
            )
        )

    ir_db = lit / "ir-db"
    for path in _iter_files(ir_db):
        discipline = _discipline_or_other(path.parent.name)
        specs.append(
            DocumentSpec(
                corpus_path=_rel(root, path),
                abs_path=path,
                discipline=discipline,
                lang="ja",
                kind="paper",
                book_title=path.stem,
                license="journal-public",
            )
        )
    return specs


def _books_specs(root: Path) -> list[DocumentSpec]:
    specs: list[DocumentSpec] = []
    books = root / "japan" / "books"
    for path in _iter_files(books):
        specs.append(
            DocumentSpec(
                corpus_path=_rel(root, path),
                abs_path=path,
                discipline=_discipline_or_other(BOOK_DISCIPLINE.get(path.stem, "其他")),
                lang="ja",
                kind="textbook",
                book_title=path.stem,
                license="paid-book",
            )
        )

    wiki = root / "japan" / "wiki"
    for path in _iter_files(wiki):
        specs.append(
            DocumentSpec(
                corpus_path=_rel(root, path),
                abs_path=path,
                discipline=_discipline_or_other(WIKI_DISCIPLINE.get(path.stem, "其他")),
                lang="ja",
                kind="wiki",
                book_title=f"日文维基/{path.stem}",
                license="cc-by-sa",
            )
        )
    return specs


def _zh_specs(root: Path) -> list[DocumentSpec]:
    specs: list[DocumentSpec] = []
    for dirname in _ZH_TEXTBOOK_DIRS:
        base = root / dirname
        for path in _iter_files(base):
            specs.append(
                DocumentSpec(
                    corpus_path=_rel(root, path),
                    abs_path=path,
                    discipline="基础医学",
                    lang="zh",
                    kind="textbook",
                    book_title=dirname,
                    license="personal-study",
                )
            )
    return specs


def scan_corpus(root: Path | None = None) -> list[DocumentSpec]:
    """Return every ingestible corpus file under the corpus root."""
    base = (root or corpus_root()).resolve()
    if not base.is_dir():
        logger.warning("medrag corpus root missing: %s", base)
        return []
    specs = (
        _guideline_specs(base)
        + _literature_specs(base)
        + _books_specs(base)
        + _zh_specs(base)
    )
    seen: set[str] = set()
    unique: list[DocumentSpec] = []
    for spec in specs:
        if spec.corpus_path in seen:
            continue
        seen.add(spec.corpus_path)
        unique.append(spec)
    logger.info("medrag corpus scan: %d documents under %s", len(unique), base)
    return unique
