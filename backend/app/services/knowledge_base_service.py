from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import KnowledgeBase


def list_knowledge_bases(
    db: Session,
    *,
    user_id: UUID,
) -> list[KnowledgeBase]:
    """Return all knowledge bases owned by the given internal user UUID."""
    statement = (
        select(KnowledgeBase)
        .where(KnowledgeBase.user_id == user_id)
        .order_by(KnowledgeBase.created_at.desc(), KnowledgeBase.name.asc())
    )
    return list(db.scalars(statement).all())


def create_knowledge_base(
    db: Session,
    *,
    user_id: UUID,
    name: str,
    description: str | None = None,
) -> KnowledgeBase:
    """Create a knowledge base scoped to the given internal user UUID."""
    cleaned_name = name.strip()
    if not cleaned_name:
        raise ValueError("Knowledge base name cannot be empty")

    cleaned_description = description.strip() if description and description.strip() else None

    knowledge_base = KnowledgeBase(
        user_id=user_id,
        name=cleaned_name,
        description=cleaned_description,
    )
    db.add(knowledge_base)
    try:
        db.commit()
        db.refresh(knowledge_base)
        return knowledge_base
    except Exception:
        db.rollback()
        raise


def get_owned_knowledge_base(
    db: Session,
    *,
    knowledge_base_id: UUID,
    user_id: UUID,
) -> KnowledgeBase | None:
    """Return the knowledge base only if it exists and belongs to user_id."""
    return db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.user_id == user_id,
        )
    )
