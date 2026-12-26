"""Pydantic schema for rag_document metadata files.

``index.json`` and ``*.meta.yaml``/``*.meta.json`` share these models;
they are the single contract between the file-system registry and the
``corpus_*`` DB tables.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

Kind = Literal[
    "textbook",
    "guideline",
    "paper",
    "drug-label",
    "surveillance",
    "wiki",
    "other",
]
Lang = Literal["zh", "ja", "en"]
# Directory layers use 'jp' for Japanese content; normalized lang is 'ja'.
Layer = Literal["zh", "jp"]

LAYERS: dict[Layer, Lang] = {"zh": "zh", "jp": "ja"}

ISBN_RE = re.compile(r"^\d{13}$")


def _empty_str_list() -> list[str]:
    return []


def _empty_flags() -> list[str]:
    return []


def _empty_meta_entries() -> list[MetaEntry]:
    return []


def _empty_index_disciplines() -> list[IndexDiscipline]:
    return []


def _empty_mirror_disciplines() -> list[MirrorDiscipline]:
    return []


class GuidelineAttrs(BaseModel):
    """Attributes for kind='guideline' entries."""

    model_config = ConfigDict(extra="forbid")

    society: str | None = None
    year: int | None = None
    journal: str | None = None
    summary_html_path: str | None = None


class PaperAttrs(BaseModel):
    """Attributes for kind='paper' entries."""

    model_config = ConfigDict(extra="forbid")

    author: str | None = None
    journal: str | None = None
    year: int | None = None


class DrugLabelAttrs(BaseModel):
    """Attributes for kind='drug-label' entries."""

    model_config = ConfigDict(extra="forbid")

    doc_kind: str | None = None
    item_name: str | None = None
    brand: str | None = None
    version: str | None = None


class SurveillanceAttrs(BaseModel):
    """Attributes for kind='surveillance' entries."""

    model_config = ConfigDict(extra="forbid")

    series: str | None = None
    issue_label: str | None = None
    pub_date: date | None = None


Attrs = GuidelineAttrs | PaperAttrs | DrugLabelAttrs | SurveillanceAttrs

_ATTRS_BY_KIND: dict[str, type[BaseModel]] = {
    "guideline": GuidelineAttrs,
    "paper": PaperAttrs,
    "drug-label": DrugLabelAttrs,
    "surveillance": SurveillanceAttrs,
}


class MetaEntry(BaseModel):
    """One corpus file entry inside a discipline ``*.meta.yaml`` file."""

    model_config = ConfigDict(extra="forbid")

    corpus_path: str = Field(min_length=1)
    kind: Kind
    title: str = Field(min_length=1)
    book_title: str | None = None
    textbook_ref: str | None = None
    curriculum_ref: str | None = None
    source_url: str | None = None
    license: str | None = None
    fetched_at: date | None = None
    attrs: Attrs | None = None
    note: str | None = None
    flags: list[str] = Field(default_factory=_empty_flags)

    @field_validator("attrs", mode="before")
    @classmethod
    def _coerce_attrs(cls, value: object, info: ValidationInfo) -> object:
        """Validate ``attrs`` against the model registered for ``kind``.

        ``kind`` is declared before ``attrs`` so ``info.data`` already holds
        it when this runs.
        """
        if value is None:
            return None
        kind = info.data.get("kind")
        model = _ATTRS_BY_KIND.get(kind) if isinstance(kind, str) else None
        if model is None:
            raise ValueError(f"kind {kind!r} does not accept attrs")
        return model.model_validate(value)

    @field_validator("flags", mode="before")
    @classmethod
    def _coerce_flags(cls, value: object) -> object:
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        return value


class MetaFile(BaseModel):
    """A discipline-level metadata source file (``<discipline>.meta.yaml``)."""

    model_config = ConfigDict(extra="forbid")

    discipline: str = Field(min_length=1)
    lang: Layer
    entries: list[MetaEntry] = Field(default_factory=_empty_meta_entries)

    @model_validator(mode="after")
    def _check_entries(self) -> MetaFile:
        seen: set[str] = set()
        for entry in self.entries:
            if entry.corpus_path in seen:
                raise ValueError(f"duplicate corpus_path: {entry.corpus_path}")
            seen.add(entry.corpus_path)
        return self


class IndexDiscipline(BaseModel):
    """One row of ``index.json`` pointing at a discipline meta file."""

    model_config = ConfigDict(extra="forbid")

    lang: Layer
    name: str = Field(min_length=1)
    file: str = Field(min_length=1)
    sha256: str | None = None
    entry_count: int | None = Field(default=None, ge=0)
    kinds: list[str] = Field(default_factory=_empty_str_list)


class IndexFile(BaseModel):
    """Outer index config at ``rag_document/index.json``."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    corpus_root: str = Field(min_length=1)
    generated_by: str | None = None
    disciplines: list[IndexDiscipline] = Field(default_factory=_empty_index_disciplines)
    unclassified: list[str] = Field(default_factory=_empty_str_list)


class MirrorSide(BaseModel):
    """Expected coverage for one language layer of a discipline.

    ``textbook_target`` is the goal count of ``kind='textbook'`` items;
    ``0`` means no textbook requirement for that side.
    """

    model_config = ConfigDict(extra="forbid")

    textbook_target: int = Field(default=0, ge=0)


class MirrorDiscipline(BaseModel):
    """Mirror expectation for one discipline across zh/jp layers."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    zh: MirrorSide = Field(default_factory=MirrorSide)
    jp: MirrorSide = Field(default_factory=MirrorSide)


class MirrorFile(BaseModel):
    """Mirror mapping spec at ``rag_document/mirror.yaml``.

    Declares, per discipline, how many ``textbook`` items each language
    layer should carry. ``validate_mirror`` diffs a registry scan against
    this contract; gaps are reported, never silently defaulted.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    mirror_kind: Literal["textbook"] = "textbook"
    disciplines: list[MirrorDiscipline] = Field(default_factory=_empty_mirror_disciplines)

    @model_validator(mode="after")
    def _check_unique_names(self) -> MirrorFile:
        seen: set[str] = set()
        for discipline in self.disciplines:
            if discipline.name in seen:
                raise ValueError(f"duplicate mirror discipline: {discipline.name}")
            seen.add(discipline.name)
        return self


__all__ = [
    "ISBN_RE",
    "LAYERS",
    "Attrs",
    "DrugLabelAttrs",
    "GuidelineAttrs",
    "IndexDiscipline",
    "IndexFile",
    "Lang",
    "Layer",
    "MetaEntry",
    "MetaFile",
    "MirrorDiscipline",
    "MirrorFile",
    "MirrorSide",
    "PaperAttrs",
    "SurveillanceAttrs",
]
