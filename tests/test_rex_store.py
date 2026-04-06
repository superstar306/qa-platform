import pytest

from qa_platform.rex.embedder import HashingEmbedder
from qa_platform.rex.store import Document, RexStore


@pytest.fixture
def store():
    return RexStore(":memory:", HashingEmbedder())


def test_embedding_is_deterministic_and_normalised():
    e = HashingEmbedder()
    a = e.embed("create npd user via enrol endpoint")
    assert a == e.embed("create npd user via enrol endpoint")
    assert sum(v * v for v in a) == pytest.approx(1.0)


def test_search_ranks_relevant_first(store):
    store.upsert(Document("tc1", "test_case", "create NPD user through enrol endpoint"))
    store.upsert(Document("tc2", "test_case", "download invoice pdf from billing page"))
    hits = store.search("how to create an NPD user", k=2)
    assert hits[0].doc.id == "tc1"


def test_search_filters_by_kind(store):
    store.upsert(Document("tc1", "test_case", "login smoke"))
    store.upsert(Document("QA-1", "ticket", "login smoke"))
    assert [h.doc.id for h in store.search("login", kind="ticket")] == ["QA-1"]


def test_upsert_replaces(store):
    store.upsert(Document("a", "ticket", "old"))
    store.upsert(Document("a", "ticket", "new", {"x": 1}))
    assert store.count() == 1 and store.get("a").text == "new"


def test_links_are_bidirectional_and_idempotent(store):
    store.link("QA-1", "tc1", "covers")
    store.link("QA-1", "tc1", "covers")
    store.link("tc1", "fail-9", "failed_as")
    assert store.linked("tc1") == ["QA-1", "fail-9"]
    assert store.linked("tc1", "covers") == ["QA-1"]
