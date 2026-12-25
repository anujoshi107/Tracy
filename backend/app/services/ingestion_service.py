
from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import SUPPORTED_EXTENSIONS
from app.models import Document, KnowledgeBase

from app.services.document_processor import process_file
from app.services.embedding_service import embed_texts
from app.services.pgvector_store import store_chunks
from app.services.storage_paths import to_portable_storage_path


def calculate_file_hash(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def ingest_document(
    db: Session,
    *,
    source_path: Path,
    original_filename: str,
    knowledge_base_id: UUID,
    user_id: UUID,
    service: str | None = None,
    document_type: str | None = None,
) -> Document:

    # Step 1: Validate filename and extension.
    filename = Path(original_filename or source_path.name).name

    if not filename:
        raise ValueError("Filename is required")

    suffix = Path(filename).suffix.lower()

    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type: {suffix}"
        )

    # Step 2: Validate the saved file.
    if not source_path.is_file():
        raise ValueError("Uploaded file does not exist")

    file_size = source_path.stat().st_size

    if file_size == 0:
        raise ValueError("Uploaded file is empty")

    # Step 3: Calculate file fingerprint.
    content_hash = calculate_file_hash(source_path)

    # Step 4: Verify knowledge-base ownership and
    # check for an existing document with identical content.
    try:
        knowledge_base = db.scalar(
            select(KnowledgeBase.id).where(
                KnowledgeBase.id == knowledge_base_id,
                KnowledgeBase.user_id == user_id
            )
        )

        if knowledge_base is None:
            raise ValueError(
                "Knowledge base not found or access denied"
            )

        existing_document = db.scalar(
            select(Document.id).where(
                Document.knowledge_base_id == knowledge_base_id,
                Document.content_hash == content_hash
            )
        )

        if existing_document is not None:
            raise ValueError(
                "This document already exists in the knowledge base"
            )

    except Exception:
        db.rollback()
        raise

    # End the read-only transaction before expensive processing.
    db.rollback()

    # Step 5: Extract text and generate chunks.
    chunks = process_file(
        source_path,
        service=service,
        document_type=document_type
    )

    if not chunks:
        raise ValueError("No text chunks were generated")

    # Step 6: Generate embeddings for every chunk.
    embeddings = embed_texts(
        [chunk.text for chunk in chunks]
    )

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Chunk and embedding counts must match"
        )

    if any(len(vector) != 384 for vector in embeddings):
        raise ValueError(
            "Expected 384-dimensional embeddings"
        )

    # Step 7: Create document and store all chunks
    # inside one database transaction.
    try:
        # Verify ownership again before inserting.
        knowledge_base = db.scalar(
            select(KnowledgeBase.id).where(
                KnowledgeBase.id == knowledge_base_id,
                KnowledgeBase.user_id == user_id
            )
        )

        if knowledge_base is None:
            raise ValueError(
                "Knowledge base not found or access denied"
            )

        document = Document(
            knowledge_base_id=knowledge_base_id,
            filename=filename,
            storage_path=to_portable_storage_path(source_path),
            document_type=chunks[0].document_type,
            service=chunks[0].service,
            file_size=file_size,
            content_hash=content_hash,
            chunk_count=0,
            status="processing"
        )

        db.add(document)

        # Insert document and generate its database ID.
        db.flush()

        # Insert chunks and embeddings using pgvector.
        # store_chunks() updates document.chunk_count and document.status='indexed'.
        store_chunks(
            db=db,
            document_id=document.id,
            chunks=chunks,
            embeddings=embeddings
        )

        # Commit document and its chunks together.
        db.commit()

        db.refresh(document)

        return document

    except Exception:
        db.rollback()
        raise
