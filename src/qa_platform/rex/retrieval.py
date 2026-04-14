"""Retrieval facade: vector search first, then a small neighbourhood expansion.

Agents call `context()` instead of pulling whole systems through an LLM, which
keeps prompts short (the point of REX: fewer tokens, less wall-clock).
"""

from __future__ import annotations

from qa_platform.rex.store import Document, Hit, RexStore


class Rex:
    def __init__(self, store: RexStore):
        self.store = store

    def search(self, query: str, k: int = 5, kind: str | None = None) -> list[Hit]:
        return self.store.search(query, k=k, kind=kind)

    def neighbours(self, doc_id: str, rel: str | None = None) -> list[Document]:
        docs = (self.store.get(i) for i in self.store.linked(doc_id, rel))
        return [d for d in docs if d is not None]

    def context(self, query: str, k: int = 3, max_chars: int = 2000) -> str:
        """Top hits plus their linked documents, trimmed to a character budget."""
        parts: list[str] = []
        seen: set[str] = set()
        for hit in self.search(query, k=k):
            for doc in [hit.doc, *self.neighbours(hit.doc.id)]:
                if doc.id not in seen:
                    seen.add(doc.id)
                    parts.append(f"[{doc.kind} {doc.id}] {doc.text}")
        return "\n".join(parts)[:max_chars]
