
from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.config import TOP_K
from app.schemas import EvidenceChunk

from app.services.embedding_service import embed_query
from app.services.pgvector_store import query_chunks


def retrieve_evidence(
    db: Session,
    query: str,
    *,
    knowledge_base_id: UUID,
    user_id: UUID,
    top_k: int | None = None,
    service: str | None = None,
) -> list[EvidenceChunk]:

    # Step 1: Validate the query.
    if not query.strip():
        raise ValueError("Query cannot be empty")

    # Step 2: Determine how many chunks to retrieve.
    n_results = TOP_K if top_k is None else top_k

    if n_results < 1:
        raise ValueError("top_k must be at least 1")

    # Step 3: Generate embedding for the user's question.
    query_embedding = embed_query(query)

    # Step 4: Retrieve relevant chunks from PostgreSQL.
    results = query_chunks(
        db=db,
        query_embedding=query_embedding,
        knowledge_base_id=knowledge_base_id,
        user_id=user_id,
        n_results=n_results,
        service=service
    )

    # Step 5: Convert database results into EvidenceChunk objects.
    evidence: list[EvidenceChunk] = []

    for index, (chunk, document, distance) in enumerate(results):

        # Convert cosine distance into similarity score.
        score = max(
            -1.0,
            min(1.0, 1.0 - float(distance))
        )

        evidence_chunk = EvidenceChunk(
            evidence_id=f"E{index + 1}",
            chunk_id=str(chunk.id),
            source=document.filename,
            service=document.service or "unknown",
            document_type=document.document_type or "unknown",
            start_line=int(chunk.start_line or 1),
            end_line=int(chunk.end_line or chunk.start_line or 1),
            score=round(score, 4),
            text=chunk.content
        )

        evidence.append(evidence_chunk)

    # Step 6: Return ranked evidence to the caller.
    return evidence
