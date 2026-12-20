import uuid
from sqlalchemy import Column, Uuid, String, Text
from sqlalchemy import Integer, BigInteger, ForeignKey
from sqlalchemy import DateTime, CheckConstraint, func
from app.database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)

    knowledge_base_id = Column(
        Uuid,
        ForeignKey("knowledge_bases.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    filename = Column(String(255), nullable=False)

    storage_path = Column(Text, nullable=False)

    document_type = Column(String(50))

    service = Column(String(100))

    file_size = Column(BigInteger)

    content_hash = Column(String(64), nullable=False)

    chunk_count = Column(Integer, default=0, nullable=False)

    status = Column(
        String(20),
        server_default="pending",
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'processing', 'indexed', 'failed')",
            name="valid_document_status"
        ),
    )