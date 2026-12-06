import hashlib
import json
import pytest
from rag.indexer import COLLECTION_NAME, DocumentIndexer
from rag.retriever import DocumentRetriever, IndexRequired, RetrievalUnavailable
from test_provenance import register


class LocalEmbedding:
    def __call__(self, input):
        return [[float(len(text) % 13), 1.0, 0.5] for text in input]
    def name(self):
        return "deterministic-test-only"
    def embed_query(self, input):
        return self(input)
    def is_legacy(self):
        return True


@pytest.fixture
def rig(tmp_path, no_network):
    docs = tmp_path / "documents"
    docs.mkdir()
    source = docs / "source.md"
    source.write_text("Neutral source for testing.")
    catalog = tmp_path / "catalog.json"
    catalog.write_text('{"schema_version":1,"sources":[]}')
    kwargs = dict(db_dir=tmp_path / "index", docs_dir=docs, catalog_path=catalog,
                  repository_root=tmp_path, embedding_function=LocalEmbedding())
    return source, catalog, DocumentIndexer(**kwargs), DocumentRetriever(**kwargs)


@pytest.mark.parametrize("client_class", [DocumentIndexer, DocumentRetriever])
@pytest.mark.parametrize(("key", "value"), [
    ("CHROMA_API_IMPL", "chromadb.api.fastapi.FastAPI"),
    ("CHROMA_API_IMPL", "chromadb.api.async_fastapi.AsyncFastAPI"),
    ("CHROMA_API_IMPL", "example.UnknownBackend"),
    ("CHROMA_SERVER_HOST", "localhost"),
    ("CHROMA_SERVER_HTTP_PORT", "8000"),
])
def test_remote_configuration_refused_before_client(client_class, key, value, tmp_path, monkeypatch, no_network):
    monkeypatch.setenv(key, value)
    monkeypatch.setattr("rag.indexer.chromadb.PersistentClient",
                        lambda **kwargs: pytest.fail("Chroma client opened before configuration check"))
    with pytest.raises(ValueError, match="embedded ChromaDB"):
        client_class(db_dir=tmp_path / "index")
    assert not (tmp_path / "index").exists()


def test_remote_configuration_from_dotenv(tmp_path, monkeypatch, no_network):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("CHROMA_API_IMPL=chromadb.api.fastapi.FastAPI\n")
    monkeypatch.setattr("rag.indexer.chromadb.PersistentClient",
                        lambda **kwargs: pytest.fail("Chroma client opened before configuration check"))
    with pytest.raises(ValueError, match="embedded ChromaDB"):
        DocumentIndexer(db_dir=tmp_path / "index")


def test_reopen_embedded_index(rig):
    source, catalog, indexer, retriever = rig
    root = source.parent.parent
    register(source, catalog, root)
    assert indexer.index_directory()["indexed_units"] == 1
    indexer.client.close()
    retriever.client.close()

    reopened = DocumentRetriever(db_dir=root / "index", docs_dir=source.parent,
                                 catalog_path=catalog, repository_root=root,
                                 embedding_function=LocalEmbedding())
    try:
        card, = reopened.search("neutral", reviewed_only=True)
        assert card.content == source.read_text().strip()
    finally:
        reopened.client.close()


def test_missing_legacy_only_and_valid_empty(rig):
    source, catalog, indexer, retriever = rig
    indexer.client.create_collection("field_docs", embedding_function=LocalEmbedding()).add(
        ids=["obsolete-water"], documents=["Obsolete authority"], metadatas=[{"authority_level": "official_regulation"}])
    with pytest.raises(IndexRequired):
        retriever.search("water")
    source.unlink()
    assert indexer.index_directory()["indexed_units"] == 0
    assert retriever.search("water") == []
    assert indexer.client.get_collection("field_docs").count() == 1


def test_provenance_round_trip_uses_current_bytes_not_cached_text(rig):
    source, catalog, indexer, retriever = rig
    register(source, catalog, source.parent.parent)
    indexer.index_directory()
    col = indexer.client.get_collection(COLLECTION_NAME, embedding_function=LocalEmbedding())
    col.update(ids=["source.md#page=0"], documents=["FORGED STORED AUTHORITY"])
    card, = retriever.search("neutral", reviewed_only=True)
    assert card.content == source.read_text()
    serialized = card.to_dict()
    assert serialized["metadata"]["provenance"]["review_status"] == "reviewed"
    assert "applicability requires human review" in serialized["metadata"]["provenance_label"]
    assert serialized["metadata"]["provenance"]["content_sha256"] == json.loads(catalog.read_text())["sources"][0]["content_sha256"]


@pytest.mark.parametrize("mutation", ["removed", "modified", "renamed", "revoked", "review_changed", "unit", "path", "hash", "metadata", "traversal"])
def test_stale_candidates_never_return(rig, mutation):
    source, catalog, indexer, retriever = rig
    register(source, catalog, source.parent.parent)
    indexer.index_directory()
    col = indexer.client.get_collection(COLLECTION_NAME, embedding_function=LocalEmbedding())
    if mutation == "removed":
        source.unlink()
    elif mutation == "modified":
        source.write_text("Changed source")
    elif mutation == "renamed":
        source.rename(source.with_name("other.md"))
    elif mutation == "revoked":
        catalog.write_text('{"schema_version":1,"sources":[]}')
    elif mutation == "review_changed":
        register(source, catalog, source.parent.parent, review_id="replacement-review")
    elif mutation == "unit":
        data = col.get(include=["metadatas"])
        col.delete(ids=["source.md#page=0"])
        col.add(ids=["source.md#page=9"], documents=["stale"], metadatas=data["metadatas"])
    else:
        field, value = {
            "path": ("relative_path", "missing.md"), "hash": ("content_sha256", "0" * 64),
            "metadata": ("provenance", "{}"), "traversal": ("relative_path", "../source.md")
        }[mutation]
        col.update(ids=["source.md#page=0"], metadatas=[{field: value}])
    assert retriever.search("neutral") == []


def test_replacement_rebuild_removes_units_and_usable_from_existing_retriever(rig):
    source, catalog, indexer, retriever = rig
    indexer.index_directory()
    assert len(retriever.search("neutral")) == 1
    source.unlink()
    indexer.index_directory()
    assert retriever.search("neutral") == []
    assert indexer.client.get_collection(COLLECTION_NAME).count() == 0


def test_partial_or_failed_build_and_catalog_failure_are_unavailable(rig):
    source, catalog, indexer, retriever = rig
    source.write_text("---\ninvalid: [\n---\nbody")
    with pytest.raises(Exception):
        indexer.index_directory()
    with pytest.raises(RetrievalUnavailable, match="incomplete"):
        retriever.search("neutral")
    source.write_text("Neutral")
    indexer.index_directory()
    catalog.write_text("invalid")
    with pytest.raises(RetrievalUnavailable):
        retriever.search("neutral")


def test_unreviewed_lookup_is_labelled_and_excluded_from_review(rig):
    source, catalog, indexer, retriever = rig
    source.write_text("---\nsource_kind: external_source\nreview_status: reviewed\nauthority_level: official_regulation\n---\nNeutral")
    indexer.index_directory()
    card, = retriever.search("neutral")
    assert card.metadata.provenance.review_status == "unreviewed"
    assert retriever.search("neutral", reviewed_only=True) == []
    with pytest.raises(RetrievalUnavailable):
        retriever.validate_card(card)


def test_pdf_units_keep_current_hash_page_and_review(rig):
    from reportlab.pdfgen import canvas
    source, catalog, indexer, retriever = rig
    source.unlink()
    pdf = source.with_suffix(".pdf")
    writer = canvas.Canvas(str(pdf))
    for page in range(2):
        writer.drawString(50, 700, f"Neutral source page {page + 1}")
        writer.showPage()
    writer.save()
    review = register(pdf, catalog, pdf.parent.parent)
    assert indexer.index_directory()["indexed_units"] == 2
    cards = retriever.search("neutral", n_results=2, reviewed_only=True)
    assert {card.metadata.page: card.content for card in cards} == {
        1: "Neutral source page 1",
        2: "Neutral source page 2",
    }
    expected_hash = hashlib.sha256(pdf.read_bytes()).hexdigest()
    for card in cards:
        assert card.metadata.provenance.content_sha256 == expected_hash
        assert card.metadata.provenance.review_id == review["review_id"]
        assert card.metadata.provenance.review_status == "reviewed"

    replacement = canvas.Canvas(str(pdf))
    replacement.drawString(50, 700, "Replacement document")
    replacement.showPage()
    replacement.save()
    assert retriever.search("neutral", n_results=2, reviewed_only=True) == []


def test_rebuild_during_query_fails_closed(rig, monkeypatch):
    source, catalog, indexer, retriever = rig
    indexer.index_directory()
    collection = retriever._collection()
    query = collection.query
    def rebuild(**kwargs):
        result = query(**kwargs)
        indexer.index_directory()
        return result
    monkeypatch.setattr(collection, "query", rebuild)
    get_collection = retriever._collection
    calls = []
    def first_old_then_current():
        calls.append(True)
        return collection if len(calls) == 1 else get_collection()
    monkeypatch.setattr(retriever, "_collection", first_old_then_current)
    with pytest.raises(RetrievalUnavailable, match="changed"):
        retriever.search("neutral")
