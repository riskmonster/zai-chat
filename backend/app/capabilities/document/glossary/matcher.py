"""JMED-DICT term index: zh -> ja longest-match scanning.

The dictionary stores one row per (zh, ja) pair; the same Chinese term can map
to several Japanese candidates (10-17% of terms). :class:`TermIndex` keeps
only the highest-``freq`` candidate per zh term — frequency is the dictionary's
own corpus count, the best available disambiguation signal.

Matching uses a character trie scanned left-to-right with longest-match-wins
and non-overlapping consumption, so ``2型糖尿病`` wins over ``糖尿病`` when
both are present.
"""

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class TermIndexEntry:
    source: str
    target: str
    kind: str
    freq: int


class TermIndex:
    """Immutable zh term index built from ``jmed_terms`` rows."""

    def __init__(self, entries: list[TermIndexEntry]) -> None:
        best: dict[str, TermIndexEntry] = {}
        for entry in entries:
            # Single-character Chinese terms (的/类/型…) match everywhere and
            # only produce glossary noise; they are never useful anchors.
            if len(entry.source.strip()) < 2:
                continue
            current = best.get(entry.source)
            if current is None or entry.freq > current.freq:
                best[entry.source] = entry
        self._terms = best
        self._trie: dict[str, Any] = {}
        for source, entry in best.items():
            node = self._trie
            for char in source:
                node = node.setdefault(char, {})
            node[""] = entry

    @classmethod
    def from_sqlite(cls, db_path: str | Path) -> "TermIndex | None":
        path = Path(db_path)
        if not path.is_file():
            return None
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            rows = connection.execute(
                "SELECT zh, ja, category, freq FROM jmed_terms"
            ).fetchall()
        finally:
            connection.close()
        entries = [
            TermIndexEntry(
                source=str(zh),
                target=str(ja),
                kind=str(category),
                freq=int(freq),
            )
            for zh, ja, category, freq in rows
            if zh and ja
        ]
        return cls(entries)

    @classmethod
    def from_entries(cls, entries: list[dict[str, Any]]) -> "TermIndex":
        return cls(
            [
                TermIndexEntry(
                    source=str(item.get("source", "")),
                    target=str(item.get("target", "")),
                    kind=str(item.get("kind", "other")),
                    freq=int(item.get("freq") or 0),
                )
                for item in entries
                if item.get("source") and item.get("target")
            ]
        )

    def match(self, text: str) -> list[TermIndexEntry]:
        """Longest-match non-overlapping zh terms found in ``text``."""
        found: list[TermIndexEntry] = []
        index = 0
        length = len(text)
        while index < length:
            node: dict[str, Any] = self._trie
            best: TermIndexEntry | None = None
            best_end = index
            cursor = index
            while cursor < length:
                child = node.get(text[cursor])
                if child is None:
                    break
                node = child
                cursor += 1
                terminal = node.get("")
                if isinstance(terminal, TermIndexEntry):
                    best = terminal
                    best_end = cursor
            if best is not None:
                found.append(best)
                index = best_end
            else:
                index += 1
        return found
