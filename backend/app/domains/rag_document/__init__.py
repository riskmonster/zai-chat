"""Corpus metadata sub-domain.

File-system backed metadata registry under ``zh/``/``jp/`` discipline folders,
driven by the outer ``index.json``. This domain is the single producer of
structured corpus metadata; ``corpus_*`` tables mirror it for queries, and
``catalog`` resolves registered paths to files on disk.
"""

from app.domains.rag_document import catalog, loader, normalize, schema

__all__ = ["catalog", "loader", "normalize", "schema"]
