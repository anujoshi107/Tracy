# Tracy V1 Upgrade Map

This file maps the five resume claims to the code that makes each claim true.

## 1. Full-stack React + FastAPI + Python incident RCA

Backend:
- `backend/app/main.py`
- `backend/app/schemas.py`
- `backend/app/services/analysis_service.py`

Frontend:
- `frontend/src/App.jsx`
- `frontend/src/components/IncidentForm.jsx`
- `frontend/src/components/RcaCard.jsx`
- `frontend/src/services/api.js`

## 2. Real RAG with Hugging Face embeddings + PostgreSQL/pgvector

- `backend/app/services/document_processor.py` — line-aware chunking
- `backend/app/services/embedding_service.py` — local Sentence Transformer embeddings
- `backend/app/services/pgvector_store.py` — PostgreSQL 17 + pgvector cosine vector store
- `backend/app/services/ingestion_service.py` — SHA-256 deduplicated ingestion pipeline
- `backend/app/services/retrieval_service.py` — user-scoped Top-K semantic retrieval

The original whole-file keyword matcher is no longer used.

## 3. Metadata-aware retrieval + citations

- `DocumentChunk.metadata()` stores source, service, type, start line, end line.
- `EvidenceChunk` exposes those fields through the API.
- `RetrievalTable.jsx` renders the retrieval trace.
- `RcaCard.jsx` resolves returned evidence IDs to source/line citations.

## 4. Evidence gate + structured RCA

- `backend/app/services/evidence_service.py` — configurable relevance threshold and evidence strength
- `backend/app/services/analysis_service.py` — sends only retrieved evidence to Ollama
- `backend/app/schemas.py` — Pydantic `RCAReport` schema

If evidence is weak, `/api/incidents/analyze` returns `abstained=true` and does not call the LLM.

## 5. Hit@K / MRR + pytest + Docker

Evaluation:
- `backend/app/evaluation/test_cases.py` — 18 controlled cases
- `backend/app/evaluation/evaluator.py` — Hit@1, Hit@3, MRR, abstention accuracy

Tests:
- `backend/tests/`

Docker:
- `backend/Dockerfile`
- `frontend/Dockerfile`
- `docker-compose.yml`

## What still needs empirical tuning

Do not claim benchmark percentages yet. Run the real embedding model and benchmark locally, then tune:

- `EVIDENCE_MIN_SCORE`
- `TOP_K`
- chunk size / overlap

Only report measured values after the final benchmark run.
