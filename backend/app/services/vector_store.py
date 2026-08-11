from __future__ import annotations

from functools import lru_cache

import chromadb

from app.config import CHROMA_PATH, COLLECTION_NAME
from app.services.document_processor import DocumentChunk

# This creates a Chroma client whose database persists on disk at that location.
@lru_cache(maxsize=1)
def get_client():
    CHROMA_PATH.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_PATH))

#  Get or create the Chroma collection used to store document chunks,
#  using HNSW with cosine distance for vector search.
@lru_cache(maxsize=1)
def get_collection():
    client = get_client()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        configuration={"hnsw": {"space": "cosine"}}, 
    )

# Delete the existing Chroma collection and recreate an empty one.
def reset_collection():
    client = get_client()
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    get_collection.cache_clear()
    return get_collection()

#  Store or update document chunks in ChromaDB together with their
# embeddings, text, IDs, and metadata.
def upsert_chunks(chunks: list[DocumentChunk], embeddings: list[list[float]]) -> int:
    if not chunks:
        return 0
    if len(chunks) != len(embeddings):
        raise ValueError("Chunk and embedding counts must match")

    collection = get_collection()
    collection.upsert(
        ids=[chunk.chunk_id for chunk in chunks],
        embeddings=embeddings,
        documents=[chunk.text for chunk in chunks],
        metadatas=[chunk.metadata() for chunk in chunks],
    )
    return len(chunks)


def delete_source(source: str) -> None:
    get_collection().delete(where={"source": source})

# Search ChromaDB for the chunks closest to a query embedding.
# Chroma ranks results using cosine distance (lower distance = better match).
# An optional service filter can restrict the search to one service.
def query_collection(
    query_embedding: list[float],
    *,
    n_results: int,
    service: str | None = None,
):
    collection = get_collection()
    if collection.count() == 0:
        return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

    kwargs = {
        "query_embeddings": [query_embedding],
        "n_results": min(n_results, collection.count()),
        "include": ["documents", "metadatas", "distances"],
    }
    if service:
        kwargs["where"] = {"service": service}

    return collection.query(**kwargs)

# Return summary statistics about the Chroma collection,
# including chunk, source, service, and document-type counts.
def collection_stats() -> dict:
    collection = get_collection()
    count = collection.count()
    if count == 0:
        return {"chunks": 0, "sources": 0, "services": 0, "document_types": {}}

    data = collection.get(include=["metadatas"])
    metadatas = data.get("metadatas") or []
    sources = {meta.get("source", "unknown") for meta in metadatas if meta}
    services = {meta.get("service", "unknown") for meta in metadatas if meta}
    type_counts: dict[str, int] = {}
    for meta in metadatas:
        if not meta:
            continue
        doc_type = str(meta.get("document_type", "unknown"))
        type_counts[doc_type] = type_counts.get(doc_type, 0) + 1

    return {
        "chunks": count,
        "sources": len(sources),
        "services": len(services),
        "document_types": type_counts,
    }
