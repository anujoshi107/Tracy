from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import (
    EMBEDDING_MODEL,
    SUPPORTED_EXTENSIONS,
    UPLOAD_DIR,
)
from app.database import get_db
from app.models import Document, KnowledgeBase, User
from app.schemas import (
    EvaluationResponse,
    IncidentAnalysisResponse,
    IncidentRequest,
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeStats,
    UploadResponse,
)
from app.services.analysis_service import (
    LLMAnalysisError,
    analyze_incident,
)
from app.services.evidence_service import evaluate_evidence
from app.evaluation.evaluator import run_retrieval_evaluation
from app.evaluation.test_cases import TEST_CASES
from app.services.ingestion_service import ingest_document
from app.services.knowledge_base_service import (
    create_knowledge_base,
    get_owned_knowledge_base,
    list_knowledge_bases,
)
from app.services.knowledge_service import get_knowledge_stats
from app.services.retrieval_service import retrieve_evidence

logger = logging.getLogger(__name__)

MAX_UPLOAD_SIZE = 20 * 1024 * 1024


def _require_owned_knowledge_base(
    db: Session,
    *,
    knowledge_base_id: UUID,
    user_id: UUID,
):
    knowledge_base = get_owned_knowledge_base(
        db=db,
        knowledge_base_id=knowledge_base_id,
        user_id=user_id,
    )
    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge base not found or access denied",
        )
    return knowledge_base


def _cleanup_empty_upload_dir(upload_directory: Path) -> None:
    try:
        upload_directory.rmdir()
    except OSError:
        pass


_REQUIRED_BENCHMARK_SOURCES: frozenset[str] = frozenset(
    source
    for case in TEST_CASES
    for source in case.get("expected_sources", [])
)


def _validate_benchmark_corpus(
    db: Session,
    *,
    knowledge_base_id: UUID,
    user_id: UUID,
) -> None:
    """Reject empty, incomplete, or unrelated KBs before running the benchmark."""
    indexed_sources = set(
        db.scalars(
            select(Document.filename)
            .join(KnowledgeBase, Document.knowledge_base_id == KnowledgeBase.id)
            .where(
                KnowledgeBase.id == knowledge_base_id,
                KnowledgeBase.user_id == user_id,
                Document.status == "indexed",
                Document.chunk_count > 0,
            )
            .distinct()
        ).all()
    )
    missing_sources = sorted(_REQUIRED_BENCHMARK_SOURCES - indexed_sources)
    if missing_sources:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Knowledge base does not contain the complete benchmark dataset. "
                f"Missing indexed source(s): {', '.join(missing_sources)}"
            ),
        )


# Application startup and shutdown

@asynccontextmanager
async def lifespan(_: FastAPI):
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    yield


# Initialize FastAPI application

app = FastAPI(
    title="Tracy — AI Incident Intelligence",
    description="Evidence-grounded root cause analysis with semantic RAG.",
    version="2.0.0",
    lifespan=lifespan,
)


# Configure CORS

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Temporary helper for endpoints undergoing migration

def migration_pending():
    raise HTTPException(
        status_code=503,
        detail="PostgreSQL integration for this endpoint is pending."
    )


# Root endpoint

@app.get("/")
def home():
    return {
        "name": "Tracy",
        "message": "AI Incident Intelligence backend is running",
        "docs": "/docs",
    }


# Backend and PostgreSQL health check

@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
            "embedding_model": EMBEDDING_MODEL,
        }

    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable",
        ) from exc


# Knowledge base management endpoints (user-scoped)

@app.get(
    "/api/knowledge-bases",
    response_model=list[KnowledgeBaseResponse],
)
def get_knowledge_bases(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return list_knowledge_bases(db=db, user_id=current_user.id)
    except SQLAlchemyError as exc:
        logger.exception("Listing knowledge bases failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve knowledge bases",
        ) from exc


@app.post(
    "/api/knowledge-bases",
    response_model=KnowledgeBaseResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_knowledge_base(
    payload: KnowledgeBaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_knowledge_base(
            db=db,
            user_id=current_user.id,
            name=payload.name,
            description=payload.description,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Creating knowledge base failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to create knowledge base",
        ) from exc


# Knowledge statistics endpoint

@app.get(
    "/api/knowledge/stats",
    response_model=KnowledgeStats,
)
def knowledge_stats(
    knowledge_base_id: UUID = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return get_knowledge_stats(
            db=db,
            knowledge_base_id=knowledge_base_id,
            user_id=current_user.id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except SQLAlchemyError as exc:
        logger.exception("Knowledge statistics failed")

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve knowledge statistics",
        ) from exc


# Knowledge reindexing endpoint (remains disabled until migrated)

@app.post(
    "/api/knowledge/reindex",
    response_model=KnowledgeStats,
)
def reindex_knowledge():
    migration_pending()


# Document upload endpoint

@app.post(
    "/api/knowledge/upload",
    response_model=UploadResponse,
)
def upload_knowledge(
    knowledge_base_id: UUID = Form(...),
    file: UploadFile = File(...),
    service: str | None = Form(default=None),
    document_type: str | None = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_user_id = current_user.id

    # Step 1: Validate filename and extension
    filename = Path(
        (file.filename or "").replace("\\", "/")
    ).name

    if not filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is required",
        )

    if Path(filename).suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type",
        )

    # Step 2: Authorize knowledge base ownership before writing files or embedding
    try:
        knowledge_base = _require_owned_knowledge_base(
            db=db,
            knowledge_base_id=knowledge_base_id,
            user_id=owner_user_id,
        )
        kb_id = knowledge_base.id
        db.rollback()
    except HTTPException:
        db.rollback()
        file.file.close()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        file.file.close()
        logger.exception("Knowledge base authorization check failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to verify knowledge base access",
        ) from exc

    # Step 3: Create a unique upload directory
    upload_directory = (
        UPLOAD_DIR
        / str(kb_id)
        / uuid4().hex
    )

    path = upload_directory / filename

    # Step 4: Save the uploaded file
    size = 0

    try:
        upload_directory.mkdir(
            parents=True,
            exist_ok=False,
        )

        with path.open("xb") as destination:
            while block := file.file.read(1024 * 1024):
                size += len(block)

                if size > MAX_UPLOAD_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="File exceeds upload size limit",
                    )

                destination.write(block)

    except HTTPException:
        path.unlink(missing_ok=True)
        _cleanup_empty_upload_dir(upload_directory)
        raise

    except OSError as exc:
        path.unlink(missing_ok=True)
        _cleanup_empty_upload_dir(upload_directory)

        raise HTTPException(
            status_code=500,
            detail="Unable to save uploaded file",
        ) from exc

    finally:
        file.file.close()

    # Step 5: Call ingestion service
    try:
        document = ingest_document(
            db=db,
            source_path=path,
            original_filename=filename,
            knowledge_base_id=kb_id,
            user_id=owner_user_id,
            service=service,
            document_type=document_type,
        )

    except ValueError as exc:
        path.unlink(missing_ok=True)
        _cleanup_empty_upload_dir(upload_directory)
        message = str(exc)
        status_code = 404 if message == "Knowledge base not found or access denied" else 400

        raise HTTPException(
            status_code=status_code,
            detail=message,
        ) from exc

    except Exception as exc:
        logger.exception("Document ingestion failed")

        raise HTTPException(
            status_code=500,
            detail="Document ingestion failed",
        ) from exc

    # Step 6: Return response
    return UploadResponse(
        filename=document.filename,
        service=document.service or "unknown",
        document_type=document.document_type or "unknown",
        chunks_indexed=document.chunk_count,
    )


# Incident analysis endpoint

@app.post(
    "/api/incidents/analyze",
    response_model=IncidentAnalysisResponse,
)
def incident_analysis(
    request: IncidentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_user_id = current_user.id

    # Step 1: Authorize knowledge base ownership before embedding or LLM calls
    try:
        knowledge_base = _require_owned_knowledge_base(
            db=db,
            knowledge_base_id=request.knowledge_base_id,
            user_id=owner_user_id,
        )
        kb_id = knowledge_base.id
        db.rollback()
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Knowledge base authorization check failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to verify knowledge base access",
        ) from exc

    # Step 2: Retrieve relevant evidence from PostgreSQL
    try:
        evidence = retrieve_evidence(
            db=db,
            query=request.question,
            knowledge_base_id=kb_id,
            user_id=owner_user_id,
            top_k=request.top_k,
            service=request.service,
        )

        # End the read-only transaction before LLM processing
        db.rollback()

    except ValueError as exc:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Evidence retrieval failed")

        raise HTTPException(
            status_code=503,
            detail="Database retrieval failed",
        ) from exc

    # Step 3: Evaluate evidence relevance
    gate = evaluate_evidence(evidence)

    # Step 4: Abstain if evidence is insufficient
    if not gate.sufficient:
        return IncidentAnalysisResponse(
            question=request.question,
            abstained=True,
            evidence_gate=gate,
            retrieved_evidence=evidence,
            report=None,
        )

    # Step 5: Generate the RCA using Mistral
    try:
        report = analyze_incident(
            request.question,
            evidence,
        )

    except LLMAnalysisError as exc:
        logger.exception("RCA generation failed")

        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    # Step 6: Return the complete analysis
    return IncidentAnalysisResponse(
        question=request.question,
        abstained=False,
        evidence_gate=gate,
        retrieved_evidence=evidence,
        report=report,
    )


# Retrieval evaluation endpoint (user-scoped, PostgreSQL + pgvector)

@app.get(
    "/api/evaluation/retrieval",
    response_model=EvaluationResponse,
)
def evaluate_retrieval(
    knowledge_base_id: UUID = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_user_id = current_user.id

    # Step 1: Authorize ownership and verify benchmark corpus completeness
    # before loading embeddings or running the 18 retrieval queries
    try:
        knowledge_base = _require_owned_knowledge_base(
            db=db,
            knowledge_base_id=knowledge_base_id,
            user_id=owner_user_id,
        )
        kb_id = knowledge_base.id
        _validate_benchmark_corpus(
            db=db,
            knowledge_base_id=kb_id,
            user_id=owner_user_id,
        )
        db.rollback()
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Knowledge base authorization check failed")
        raise HTTPException(
            status_code=503,
            detail="Unable to verify knowledge base access",
        ) from exc

    # Step 2: Execute the controlled 18-scenario retrieval benchmark
    try:
        return run_retrieval_evaluation(
            db=db,
            knowledge_base_id=kb_id,
            user_id=owner_user_id,
        )
    except ValueError as exc:
        db.rollback()
        message = str(exc)
        status_code = 404 if message == "Knowledge base not found or access denied" else 400
        raise HTTPException(
            status_code=status_code,
            detail=message,
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Retrieval evaluation failed")
        raise HTTPException(
            status_code=503,
            detail="Retrieval evaluation failed",
        ) from exc


# Legacy API compatibility endpoints

@app.post(
    "/incident-intelligence",
    response_model=IncidentAnalysisResponse,
    include_in_schema=False,
)
def legacy_incident_analysis(
    request: IncidentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return incident_analysis(
        request=request,
        db=db,
        current_user=current_user,
    )


@app.get(
    "/evaluate",
    response_model=EvaluationResponse,
    include_in_schema=False,
)
def legacy_evaluate(
    knowledge_base_id: UUID = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return evaluate_retrieval(
        knowledge_base_id=knowledge_base_id,
        db=db,
        current_user=current_user,
    )
