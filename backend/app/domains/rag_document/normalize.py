"""Shared key-normalization helpers for rag_document metadata.

Single implementation for the whole backend: ``title_key``/``course_key``
must stay byte-identical with ``docs/njmu/clinical-zh-taught/tools/
build_textbook_catalog.py`` — contract tests diff the two outputs.
"""

from __future__ import annotations

import re
import unicodedata


def norm(text: str) -> str:
    """Normalize a name for fuzzy matching (NFKC + strip separators)."""
    t = unicodedata.normalize("NFKC", text)
    t = t.replace("《", "").replace("》", "").replace("（", "(").replace("）", ")")
    t = re.sub(r"[\s\-—_:：,，、。·/／]+", "", t)
    return t.lower()


def course_key(text: str) -> str:
    """Aggressive course key: strip parenthesized markers and digits."""
    t = norm(text)
    t = re.sub(r"\([^)]*\)", "", t)
    t = re.sub(r"\d+", "", t)
    return t


def title_key(text: str) -> str:
    """Bibliographic key for textbooks/documents: norm() of the title."""
    return norm(text)
