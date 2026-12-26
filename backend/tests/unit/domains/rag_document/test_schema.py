"""Unit tests for rag_document schema validation."""

import pytest
from pydantic import ValidationError

from app.domains.rag_document import schema


def test_meta_entry_attrs_must_match_kind() -> None:
    with pytest.raises(ValidationError):
        schema.MetaEntry.model_validate(
            {
                "corpus_path": "japan/guidelines/内科学/a.pdf",
                "kind": "guideline",
                "title": "GL",
                "attrs": {"author": "someone", "year": 2020},
            }
        )


def test_meta_entry_rejects_attrs_for_plain_kind() -> None:
    with pytest.raises(ValidationError):
        schema.MetaEntry.model_validate(
            {
                "corpus_path": "japan/wiki/内科学.md",
                "kind": "wiki",
                "title": "内科学",
                "attrs": {"year": 2020},
            }
        )


def test_meta_entry_accepts_matching_attrs() -> None:
    entry = schema.MetaEntry.model_validate(
        {
            "corpus_path": "japan/literature/pmda/添付文書/x.pdf",
            "kind": "drug-label",
            "title": "x",
            "attrs": {"doc_kind": "添付文書", "item_name": "アセトアミノフェン"},
            "flags": "no_ja_counterpart",
        }
    )
    assert isinstance(entry.attrs, schema.DrugLabelAttrs)
    assert entry.flags == ["no_ja_counterpart"]


def test_meta_file_rejects_duplicate_corpus_path() -> None:
    with pytest.raises(ValidationError):
        schema.MetaFile.model_validate(
            {
                "discipline": "内科学",
                "lang": "jp",
                "entries": [
                    {"corpus_path": "a.pdf", "kind": "wiki", "title": "A"},
                    {"corpus_path": "a.pdf", "kind": "wiki", "title": "B"},
                ],
            }
        )


def test_index_file_round_trip() -> None:
    index = schema.IndexFile.model_validate(
        {
            "schema_version": 1,
            "corpus_root": "docs/textbooks",
            "disciplines": [
                {
                    "lang": "jp",
                    "name": "内科学",
                    "file": "jp/内科学/内科学.meta.yaml",
                    "sha256": "0" * 64,
                    "entry_count": 3,
                    "kinds": ["guideline", "wiki"],
                }
            ],
            "unclassified": ["japan/books/orphan.pdf"],
        }
    )
    assert index.disciplines[0].entry_count == 3
