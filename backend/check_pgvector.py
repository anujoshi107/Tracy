import uuid
import hashlib

from app.database import SessionLocal
from app.models import User, KnowledgeBase, Document
from app.config import SAMPLE_DATA_DIR

from app.services.document_processor import process_file
from app.services.embedding_service import embed_texts, embed_query
from app.services.pgvector_store import store_chunks, query_chunks

db = SessionLocal()

try:
    user = User(
        email=f"{uuid.uuid4()}@example.com",
        auth_id=str(uuid.uuid4())
    )

    db.add(user)
    db.flush()

    knowledge_base = KnowledgeBase(
        user_id=user.id,
        name="Test Knowledge Base"
    )

    db.add(knowledge_base)
    db.flush()

    paths = [
        SAMPLE_DATA_DIR / "logs" / "payment_api.log",
        SAMPLE_DATA_DIR / "runbooks" / "database_pool.md"
    ]

    for path in paths:
        chunks = process_file(path)

        document = Document(
            knowledge_base_id=knowledge_base.id,
            filename=path.name,
            storage_path=str(path),
            document_type=chunks[0].document_type,
            service=chunks[0].service,
            file_size=path.stat().st_size,
            content_hash=hashlib.sha256(path.read_bytes()).hexdigest()
        )

        db.add(document)
        db.flush()

        embeddings = embed_texts(
            [chunk.text for chunk in chunks]
        )

        count = store_chunks(
            db, document.id, chunks, embeddings
        )

        print(f"{path.name}: {count} chunks stored")
        print(f"Embedding dimensions: {len(embeddings[0])}")

    question = "Why is the payment API returning 503 errors?"

    query_embedding = embed_query(question)

    results = query_chunks(
        db=db,
        query_embedding=query_embedding,
        knowledge_base_id=knowledge_base.id,
        user_id=user.id,
        n_results=5
    )

    print("\nQuestion:", question)

    assert results, "No chunks retrieved"

    for chunk, document, distance in results:
        print("\nSource:", document.filename)
        print("Similarity:", round(1 - distance, 4))
        print("Content:", chunk.content)

    unauthorized_results = query_chunks(
        db=db,
        query_embedding=query_embedding,
        knowledge_base_id=knowledge_base.id,
        user_id=uuid.uuid4()
    )

    assert not unauthorized_results
    print("\nUser isolation test passed")

finally:
    db.rollback()
    db.close()