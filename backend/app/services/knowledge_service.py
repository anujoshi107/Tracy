from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.config import EMBEDDING_MODEL

from app.models import (
    KnowledgeBase,
    Document,
    DocumentChunk,
)

from app.schemas import KnowledgeStats


def get_knowledge_stats(
    db: Session,
    *,
    knowledge_base_id: UUID,
    user_id: UUID,
) -> KnowledgeStats:

    # Step 1: Verify knowledge base ownership

    knowledge_base = db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.user_id == user_id
        )
    )

    if knowledge_base is None:
        raise ValueError(
            "Knowledge base not found or access denied"
        )

    # Step 2: Retrieve grouped document and chunk statistics

    statement = (
        select(
            Document.service,
            Document.document_type,
            func.count(func.distinct(Document.id)),
            func.count(DocumentChunk.id),
        )
        .select_from(Document)
        .join(
            KnowledgeBase,
            Document.knowledge_base_id == KnowledgeBase.id
        )
        .outerjoin(
            DocumentChunk,
            DocumentChunk.document_id == Document.id
        )
        .where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.user_id == user_id,
            Document.status == "indexed"
        )
        .group_by(
            Document.service,
            Document.document_type
        )
    )

    results = db.execute(statement).all()

    # Step 3: Calculate final statistics

    total_documents = 0
    total_chunks = 0

    services = set()
    document_types = {}

    for service, document_type, documents, chunks in results:

        total_documents += documents
        total_chunks += chunks

        if service:
            services.add(service)

        resolved_type = document_type or "unknown"

        document_types[resolved_type] = (
            document_types.get(resolved_type, 0)
            + documents
        )

    # Step 4: Return validated statistics

    return KnowledgeStats(
        knowledge_base_id=knowledge_base.id,
        knowledge_base_name=knowledge_base.name,
        chunks=total_chunks,
        sources=total_documents,
        services=len(services),
        document_types=document_types,
        embedding_model=EMBEDDING_MODEL,
    )