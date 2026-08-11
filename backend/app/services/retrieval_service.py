from __future__ import annotations

from pathlib import Path

from app.config import EMBEDDING_MODEL, SAMPLE_DATA_DIR, TOP_K
from app.schemas import EvidenceChunk
from app.services.document_processor import find_supported_files, process_file
from app.services.embedding_service import embed_query, embed_texts
from app.services.vector_store import (
    collection_stats,
    delete_source,
    query_collection,
    reset_collection,
    upsert_chunks,
)

# Process one file, remove its previously indexed chunks,
# generate embeddings for its new chunks, and store them in ChromaDB.
def index_file(
    path: Path,
    *,
    service: str | None = None,
    document_type: str | None = None,
) -> int:
    chunks = process_file(path, service=service, document_type=document_type)
    if not chunks:
        return 0

    delete_source(path.name)
    embeddings = embed_texts([chunk.text for chunk in chunks])
    return upsert_chunks(chunks, embeddings)

#  Index all supported files in the sample-data directory.
#  Reuse the existing index unless rebuild=True, in which case
#  the Chroma collection is reset and rebuilt from the files.
def index_sample_knowledge(*, rebuild: bool = False) -> int:
    stats = collection_stats()
    if stats["chunks"] > 0 and not rebuild:
        return stats["chunks"]

    if rebuild:
        reset_collection()

    total = 0
    for path in find_supported_files(SAMPLE_DATA_DIR):
        total += index_file(path)
    return total

#  Retrieve the most relevant evidence chunks for a user query.
#  Embeds the query, searches ChromaDB for nearest chunks,
#  converts cosine distance into a similarity score, and returns
#  the ranked results as EvidenceChunk objects.
def retrieve_evidence(
    query: str,
    *,
    top_k: int | None = None,
    service: str | None = None,
) -> list[EvidenceChunk]:
    n_results = top_k or TOP_K
    query_embedding = embed_query(query)
    raw = query_collection(query_embedding, n_results=n_results, service=service)

    ids = (raw.get("ids") or [[]])[0]
    docs = (raw.get("documents") or [[]])[0]
    metas = (raw.get("metadatas") or [[]])[0]
    distances = (raw.get("distances") or [[]])[0]

    evidence: list[EvidenceChunk] = []
    for index, chunk_id in enumerate(ids):
        meta = metas[index] or {}
        distance = float(distances[index]) if index < len(distances) else 1.0
        # With cosine distance, similarity = 1 - distance.
        score = max(-1.0, min(1.0, 1.0 - distance))
        evidence.append(
            EvidenceChunk(
                evidence_id=f"E{index + 1}",
                chunk_id=str(chunk_id),
                source=str(meta.get("source", "unknown")),
                service=str(meta.get("service", "unknown")),
                document_type=str(meta.get("document_type", "unknown")),
                start_line=int(meta.get("start_line", 1)),
                end_line=int(meta.get("end_line", 1)),
                score=round(score, 4),
                text=str(docs[index] or ""),
            )
        )

    return evidence


def get_knowledge_stats() -> dict:
    stats = collection_stats()
    return {**stats, "embedding_model": EMBEDDING_MODEL}
