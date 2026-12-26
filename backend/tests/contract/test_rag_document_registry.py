"""Contract: rag_document registry must cover the whole corpus.

The meta.yaml files under app/domains/rag_document/ are the single source of
truth for corpus metadata. Every file discovered by catalog.scan_corpus
must have exactly one registry entry, and index.json must be in sync.
"""

from app.domains.rag_document import catalog, loader


def test_registry_covers_corpus_files() -> None:
    result = loader.scan()
    assert not result.has_errors

    spec_paths = {spec.corpus_path for spec in catalog.scan_corpus()}
    meta_paths = {entry.corpus_path for entry in result.entries}
    assert spec_paths == meta_paths


def test_registry_entries_exist_on_disk() -> None:
    result = loader.scan()
    missing, _present = loader.check_corpus_paths(result.entries, loader.default_corpus_root())
    assert missing == []


def test_index_is_in_sync() -> None:
    result = loader.scan()
    index = loader.load_index()
    issues = [issue for issue in loader.verify_index(index, result) if issue.severity == "error"]
    assert issues == []
