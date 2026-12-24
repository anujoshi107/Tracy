from __future__ import annotations
from pathlib import Path
from uuid import uuid4
import logging
from app.services.knowledge_service import get_knowledge_stats

from app.config import SUPPORTED_EXTENSIONS

from app.dev_context import (
    DevelopmentContext,
    get_dev_context,
)
from app.services.retrieval_service import retrieve_evidence
from app.services.evidence_service import evaluate_evidence
from app.services.analysis_service import (
    analyze_incident,
    LLMAnalysisError,
)

from app.services.ingestion_service import ingest_document

from contextlib import asynccontextmanager
logger = logging.getLogger(__name__)

MAX_UPLOAD_SIZE = 20 * 1024 * 1024

from fastapi import (
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
    Depends,
)

from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.config import (
    EMBEDDING_MODEL,
    UPLOAD_DIR,
)

from app.database import get_db

from app.schemas import (
    EvaluationResponse,
    IncidentAnalysisResponse,
    IncidentRequest,
    KnowledgeStats,
    UploadResponse,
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


# Knowledge statistics endpoint

@app.get(
    "/api/knowledge/stats",
    response_model=KnowledgeStats,
)
def knowledge_stats(
    db: Session = Depends(get_db),
    context: DevelopmentContext = Depends(get_dev_context),
):

    try:
        return get_knowledge_stats(
            db=db,
            knowledge_base_id=context.knowledge_base_id,
            user_id=context.user_id,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc

    except SQLAlchemyError as exc:

        logger.exception("Knowledge statistics failed")

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve knowledge statistics"
        ) from exc

# Knowledge reindexing endpoint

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
    file: UploadFile = File(...),
    service: str | None = Form(default=None),
    document_type: str | None = Form(default=None),
    db: Session = Depends(get_db),
    context: DevelopmentContext = Depends(get_dev_context),
):

    # Step 1: Validate filename and extension

    filename = Path(
        (file.filename or "").replace("\\", "/")
    ).name

    if not filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is required"
        )

    if Path(filename).suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type"
        )

    # Step 2: Create a unique upload directory

    upload_directory = (
        UPLOAD_DIR
        / str(context.knowledge_base_id)
        / uuid4().hex
    )

    path = upload_directory / filename

    # Step 3: Save the uploaded file

    size = 0

    try:
        upload_directory.mkdir(
            parents=True,
            exist_ok=False
        )

        with path.open("xb") as destination:

            while block := file.file.read(1024 * 1024):

                size += len(block)

                if size > MAX_UPLOAD_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="File exceeds upload size limit"
                    )

                destination.write(block)

    except HTTPException:
        path.unlink(missing_ok=True)
        raise

    except OSError as exc:
        path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail="Unable to save uploaded file"
        ) from exc

    finally:
        file.file.close()

    # Step 4: Call ingestion service

    try:
        document = ingest_document(
            db=db,
            source_path=path,
            original_filename=filename,
            knowledge_base_id=context.knowledge_base_id,
            user_id=context.user_id,
            service=service,
            document_type=document_type,
        )

    except ValueError as exc:

        path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        logger.exception("Document ingestion failed")

        raise HTTPException(
            status_code=500,
            detail="Document ingestion failed"
        ) from exc

    # Step 5: Return response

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
    context: DevelopmentContext = Depends(get_dev_context),
):

    # Step 1: Retrieve relevant evidence from PostgreSQL

    try:
        evidence = retrieve_evidence(
            db=db,
            query=request.question,
            knowledge_base_id=context.knowledge_base_id,
            user_id=context.user_id,
            top_k=request.top_k,
            service=request.service,
        )

        # End the read-only transaction before LLM processing

        db.rollback()

    except ValueError as exc:

        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except SQLAlchemyError as exc:

        db.rollback()
        logger.exception("Evidence retrieval failed")

        raise HTTPException(
            status_code=503,
            detail="Database retrieval failed"
        ) from exc

    # Step 2: Evaluate evidence relevance

    gate = evaluate_evidence(evidence)

    # Step 3: Abstain if evidence is insufficient

    if not gate.sufficient:

        return IncidentAnalysisResponse(
            question=request.question,
            abstained=True,
            evidence_gate=gate,
            retrieved_evidence=evidence,
            report=None,
        )

    # Step 4: Generate the RCA using Mistral

    try:
        report = analyze_incident(
            request.question,
            evidence
        )

    except LLMAnalysisError as exc:

        logger.exception("RCA generation failed")

        raise HTTPException(
            status_code=503,
            detail=str(exc)
        ) from exc

    # Step 5: Return the complete analysis

    return IncidentAnalysisResponse(
        question=request.question,
        abstained=False,
        evidence_gate=gate,
        retrieved_evidence=evidence,
        report=report,
    )

# Retrieval evaluation endpoint

@app.get(
    "/api/evaluation/retrieval",
    response_model=EvaluationResponse,
)
def evaluate_retrieval():
    migration_pending()


# Legacy API compatibility endpoints

@app.post(
    "/incident-intelligence",
    response_model=IncidentAnalysisResponse,
    include_in_schema=False,
)
def legacy_incident_analysis(
    request: IncidentRequest,
    db: Session = Depends(get_db),
    context: DevelopmentContext = Depends(get_dev_context),
):
    return incident_analysis(
        request=request,
        db=db,
        context=context,
    )


@app.get(
    "/evaluate",
    response_model=EvaluationResponse,
    include_in_schema=False,
)
def legacy_evaluate():
    return evaluate_retrieval()