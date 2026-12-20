import uuid
from sqlalchemy import Column, Uuid, Integer, Text
from sqlalchemy import ForeignKey, UniqueConstraint
from pgvector.sqlalchemy import Vector
from app.database import Base


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)

    document_id = Column(
        Uuid,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    chunk_index = Column(Integer, nullable=False)

    content = Column(Text, nullable=False)

    embedding = Column(Vector(384), nullable=False)

    start_line = Column(Integer)

    end_line = Column(Integer)

    page_number = Column(Integer)

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "chunk_index",
            name="unique_document_chunk"
        ),
    )