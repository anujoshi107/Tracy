from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.config import (
    COLLECTION_NAME,
    EMBEDDING_MODEL,
    SAMPLE_DATA_DIR,
    SUPPORTED_EXTENSIONS,
    UPLOAD_DIR,
)
from app.evaluation.evaluator import run_retrieval_evaluation
from app.schemas import (
    EvaluationResponse,
    IncidentAnalysisResponse,
    IncidentRequest,
    KnowledgeStats,
    UploadResponse,
)
from app.services.analysis_service import LLMAnalysisError, analyze_incident
from app.services.evidence_service import evaluate_evidence
from app.services.retrieval_service import (
    get_knowledge_stats,
    index_file,
    index_sample_knowledge,
    retrieve_evidence,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    index_sample_knowledge(rebuild=False)
    yield


app = FastAPI(
    title="Tracy — AI Incident Intelligence",
    description="Evidence-grounded root cause analysis with semantic RAG.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "name": "Tracy",
        "message": "AI Incident Intelligence backend is running",
        "docs": "/docs",
    }


@app.get("/health")
def health():
    stats = get_knowledge_stats()
    return {
        "status": "healthy",
        "indexed_chunks": stats["chunks"],
        "embedding_model": EMBEDDING_MODEL,
    }


@app.get("/api/knowledge/stats", response_model=KnowledgeStats)
def knowledge_stats():
    stats = get_knowledge_stats()
    return KnowledgeStats(**stats, collection=COLLECTION_NAME)


@app.post("/api/knowledge/reindex", response_model=KnowledgeStats)
def reindex_knowledge():
    index_sample_knowledge(rebuild=True)
    stats = get_knowledge_stats()
    return KnowledgeStats(**stats, collection=COLLECTION_NAME)


@app.post("/api/knowledge/upload", response_model=UploadResponse)
async def upload_knowledge(
    file: UploadFile = File(...),
    service: str | None = Form(default=None),
    document_type: str | None = Form(default=None),
):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only .txt, .log, and .md files are supported")

    safe_name = Path(file.filename or "upload.txt").name
    path = UPLOAD_DIR / safe_name
    path.write_bytes(await file.read())

    try:
        chunks = index_file(path, service=service, document_type=document_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Resolve metadata using the first indexed chunk through a lightweight retrieval-independent pass.
    from app.services.document_processor import process_file

    processed = process_file(path, service=service, document_type=document_type)
    resolved_service = processed[0].service if processed else (service or "unknown")
    resolved_type = processed[0].document_type if processed else (document_type or "log")

    return UploadResponse(
        filename=safe_name,
        service=resolved_service,
        document_type=resolved_type,
        chunks_indexed=chunks,
    )


@app.post("/api/incidents/analyze", response_model=IncidentAnalysisResponse)
def incident_analysis(request: IncidentRequest):
    evidence = retrieve_evidence(
        request.question,
        top_k=request.top_k,
        service=request.service,
    )
    gate = evaluate_evidence(evidence)

    if not gate.sufficient:
        return IncidentAnalysisResponse(
            question=request.question,
            abstained=True,
            evidence_gate=gate,
            retrieved_evidence=evidence,
            report=None,
        )

    try:
        report = analyze_incident(request.question, evidence)
    except LLMAnalysisError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return IncidentAnalysisResponse(
        question=request.question,
        abstained=False,
        evidence_gate=gate,
        retrieved_evidence=evidence,
        report=report,
    )


@app.get("/api/evaluation/retrieval", response_model=EvaluationResponse)
def evaluate_retrieval():
    return run_retrieval_evaluation()


# Compatibility aliases for the original UI/API while migrating to the cleaner V2 routes.
@app.post("/incident-intelligence", response_model=IncidentAnalysisResponse, include_in_schema=False)
def legacy_incident_analysis(request: IncidentRequest):
    return incident_analysis(request)


@app.get("/evaluate", response_model=EvaluationResponse, include_in_schema=False)
def legacy_evaluate():
    return evaluate_retrieval()
