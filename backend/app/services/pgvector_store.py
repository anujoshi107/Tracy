from uuid import UUID

from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from app.models import Document, DocumentChunk, KnowledgeBase
from app.services.document_processor import DocumentChunk as ProcessedChunk

def store_chunks(
    db: Session,
    document_id: UUID,
    chunks: list[ProcessedChunk],
    embeddings: list[list[float]]
) -> int:

    if not chunks:
        raise ValueError("No chunks to store")

    if len(chunks) != len(embeddings):
        raise ValueError("Chunk and embedding counts must match")

    document = db.get(Document, document_id, with_for_update=True)

    if document is None:
        raise ValueError("Document not found")

    db.execute(
        delete(DocumentChunk).where(
            DocumentChunk.document_id == document_id
        )
    )

    records = []

    for index, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        record = DocumentChunk(
            document_id=document_id,
            chunk_index=index,
            content=chunk.text,
            embedding=embedding,
            start_line=chunk.start_line,
            end_line=chunk.end_line
        )

        records.append(record)

    db.add_all(records)

    document.chunk_count = len(records)
    document.status = "indexed"

    db.flush()

    return len(records)

def query_chunks(
    db: Session,
    query_embedding: list[float],
    knowledge_base_id: UUID,
    user_id: UUID,
    n_results: int = 5,
    service: str | None = None
):

    distance = DocumentChunk.embedding.cosine_distance(
        query_embedding
    ).label("distance")

    statement = (
        select(DocumentChunk, Document, distance)
        .join(Document, DocumentChunk.document_id == Document.id)
        .join(KnowledgeBase, Document.knowledge_base_id == KnowledgeBase.id)
        .where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.user_id == user_id,
            Document.status == "indexed"
        )
    )

    if service:
        statement = statement.where(Document.service == service)

    statement = statement.order_by(distance).limit(n_results)

    return db.execute(statement).all()