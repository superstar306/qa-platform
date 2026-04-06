"""SQLite-backed vector store and ticket <-> test-case <-> CI-failure link store."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from typing import Any

from qa_platform.rex.embedder import Embedder, cosine


@dataclass(frozen=True)
class Document:
    id: str
    kind: str  # test_case | ticket | pull_request | ci_failure
    text: str
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Hit:
    doc: Document
    score: float


class RexStore:
    def __init__(self, path: str, embedder: Embedder):
        self.embedder = embedder
        self.db = sqlite3.connect(path)
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS docs (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, text TEXT NOT NULL,
                meta TEXT NOT NULL, vec TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS links (
                src TEXT NOT NULL, dst TEXT NOT NULL, rel TEXT NOT NULL,
                PRIMARY KEY (src, dst, rel));
            """
        )

    def upsert(self, doc: Document) -> None:
        vec = self.embedder.embed(doc.text)
        self.db.execute(
            "INSERT OR REPLACE INTO docs VALUES (?,?,?,?,?)",
            (doc.id, doc.kind, doc.text, json.dumps(doc.meta), json.dumps(vec)),
        )
        self.db.commit()

    def get(self, doc_id: str) -> Document | None:
        row = self.db.execute(
            "SELECT id, kind, text, meta FROM docs WHERE id=?", (doc_id,)
        ).fetchone()
        return Document(row[0], row[1], row[2], json.loads(row[3])) if row else None

    def count(self, kind: str | None = None) -> int:
        if kind:
            return self.db.execute("SELECT COUNT(*) FROM docs WHERE kind=?", (kind,)).fetchone()[0]
        return self.db.execute("SELECT COUNT(*) FROM docs").fetchone()[0]

    def search(self, query: str, k: int = 5, kind: str | None = None) -> list[Hit]:
        qvec = self.embedder.embed(query)
        sql = "SELECT id, kind, text, meta, vec FROM docs"
        args: tuple[str, ...] = ()
        if kind:
            sql += " WHERE kind=?"
            args = (kind,)
        hits = [
            Hit(Document(r[0], r[1], r[2], json.loads(r[3])), cosine(qvec, json.loads(r[4])))
            for r in self.db.execute(sql, args)
        ]
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:k]

    def link(self, src: str, dst: str, rel: str) -> None:
        self.db.execute("INSERT OR IGNORE INTO links VALUES (?,?,?)", (src, dst, rel))
        self.db.commit()

    def linked(self, node: str, rel: str | None = None) -> list[str]:
        """Neighbours of `node` in either direction, optionally filtered by relation."""
        sql = "SELECT dst FROM links WHERE src=?{r} UNION SELECT src FROM links WHERE dst=?{r}"
        if rel:
            rows = self.db.execute(sql.format(r=" AND rel=?"), (node, rel, node, rel))
        else:
            rows = self.db.execute(sql.format(r=""), (node, node))
        return sorted(r[0] for r in rows)
