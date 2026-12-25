# Tracy — AI Incident Intelligence & Root Cause Analysis Platform

Tracy is a full-stack incident intelligence platform that performs **evidence-grounded Root Cause Analysis (RCA)** over production logs, runbooks, and historical incident reports.

Instead of asking an LLM to guess why a system failed, Tracy first retrieves semantically relevant operational evidence, evaluates whether the evidence is strong enough, and only then generates a structured RCA. If the retrieved context is too weak, the system abstains.

## What Tracy does

```text
Logs / Runbooks / Incident Reports
              |
              v
      Line-aware chunking
              |
              v
   Hugging Face embeddings
              |
              v
   PostgreSQL 17 + pgvector
              ^
              |
       Incident question
              |
              v
   Semantic Top-K retrieval
              |
              v
      Evidence relevance gate
          /           \
      sufficient      weak
          |             |
          v             v
   Grounded Ollama    Abstain
          |
          v
  Pydantic-validated RCA
          |
          +--> Root cause
          +--> Evidence citations
          +--> Remediation
          +--> Preventive actions
```

## Core V1 features

### Real RAG pipeline

- Local **Hugging Face Sentence Transformer** embeddings (`all-MiniLM-L6-v2`, 384-dimensional vectors)
- **PostgreSQL 17 + pgvector** persistent relational and vector storage
- **Clerk authentication** with user-scoped knowledge base isolation
- Cosine-based semantic retrieval
- Top-K evidence selection
- Only retrieved chunks are supplied to the LLM

### Metadata-aware evidence

Every indexed chunk stores metadata including:

- source filename
- service
- document type
- start line
- end line

This lets the UI show traceable citations such as:

```text
E2 · database_pool.md · database · lines 1–18
```

### Evidence relevance gate

Before generation, Tracy evaluates retrieval quality. When the best evidence is below the configured threshold, the platform returns **insufficient evidence** instead of forcing an RCA.

The threshold is configurable with `EVIDENCE_MIN_SCORE` and should be tuned using the controlled benchmark rather than treated as a universal constant.

### Structured RCA output

Ollama receives the exact retrieved evidence and a Pydantic JSON schema. The resulting response is validated into:

- root cause
- evidence IDs
- remediation steps
- preventive actions

Any citation ID not present in the retrieved evidence set is removed before the response reaches the frontend.

### Retrieval evaluation

The project includes **18 controlled incident scenarios** covering database saturation, Redis/authentication failures, Kubernetes OOM events, upstream timeouts, worker memory growth, queue backlogs, historical incidents, and deliberately unsupported questions.

The evaluator reports:

- **Hit@1**
- **Hit@3**
- **Mean Reciprocal Rank (MRR)**
- **Abstention accuracy**
- overall benchmark pass rate

No benchmark percentage should be put on a resume until it has actually been measured on the final setup.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, Axios |
| Backend | Python, FastAPI |
| Validation | Pydantic |
| Embeddings | Hugging Face Sentence Transformers |
| Database & vector store | PostgreSQL 17 + pgvector (SQLAlchemy, Psycopg, Alembic) |
| Authentication | Clerk |
| LLM | Ollama (Mistral) |
| Evaluation | Hit@K, MRR, abstention tests |
| Testing | pytest |
| Infrastructure | Docker, Docker Compose |

## Project structure

```text
Tracy/
├── backend/
│   ├── alembic/
│   ├── app/
│   │   ├── auth.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── main.py
│   │   ├── models/
│   │   ├── schemas.py
│   │   ├── services/
│   │   │   ├── document_processor.py
│   │   │   ├── embedding_service.py
│   │   │   ├── ingestion_service.py
│   │   │   ├── knowledge_base_service.py
│   │   │   ├── knowledge_service.py
│   │   │   ├── pgvector_store.py
│   │   │   ├── retrieval_service.py
│   │   │   ├── storage_paths.py
│   │   │   ├── evidence_service.py
│   │   │   └── analysis_service.py
│   │   ├── evaluation/
│   │   │   ├── evaluator.py
│   │   │   └── test_cases.py
│   │   └── sample_data/
│   │       ├── logs/
│   │       ├── runbooks/
│   │       └── incidents/
│   ├── seed_benchmark.py
│   ├── tests/
│   ├── requirements.txt
│   ├── .dockerignore
│   ├── .env.example
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── AuthScreen.jsx
│   │   │   ├── Sidebar.jsx
│   │   │   ├── IncidentForm.jsx
│   │   │   ├── RcaCard.jsx
│   │   │   ├── RetrievalTable.jsx
│   │   │   ├── EvaluationDashboard.jsx
│   │   │   └── TracyLogo.jsx
│   │   ├── services/api.js
│   │   └── App.jsx
│   ├── .dockerignore
│   ├── .env.example
│   └── Dockerfile
├── .env.example
└── docker-compose.yml
```

## API

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Backend and PostgreSQL health |
| `GET` | `/api/knowledge-bases` | List authenticated user's knowledge bases |
| `POST` | `/api/knowledge-bases` | Create a knowledge base for the authenticated user |
| `GET` | `/api/knowledge/stats` | Indexed chunk/source/service statistics for a knowledge base |
| `POST` | `/api/knowledge/upload` | Upload, chunk, embed, and index operational knowledge |
| `POST` | `/api/knowledge/reindex` | Pending migration (`503`) |
| `POST` | `/api/incidents/analyze` | Retrieve evidence, gate relevance, and generate RCA |
| `GET` | `/api/evaluation/retrieval` | Run Hit@K/MRR/abstention benchmark on a seeded benchmark knowledge base |

FastAPI automatically exposes interactive API documentation at `http://localhost:8000/docs`.

## Local setup

### 1. Start Ollama

Install Ollama separately and make sure the configured model exists locally. The default model is `mistral`.

### 2. Backend

```bash
cd backend
python -m venv .venv
# activate .venv
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

On the first run, Sentence Transformers may download the configured embedding model. Run Alembic migrations (`alembic upgrade head`) against PostgreSQL 17 with the `pgvector` extension enabled, and optionally seed the 14-document controlled benchmark corpus with `python seed_benchmark.py --evaluate` (or pass `--auth-id <clerk_user_id>` to seed it into your account).

### 3. Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Frontend: `http://localhost:5173`

Backend docs: `http://localhost:8000/docs`

## Docker Compose (Recommended)

Tracy runs React (`frontend`), FastAPI (`backend`), Alembic (`migrate`), and PostgreSQL 17 + `pgvector` (`postgres`) together via Docker Compose while keeping Ollama (`mistral`) running on the Windows host.

### Architecture & Startup Sequence

```text
1. postgres (pgvector/pgvector:pg17) ──▶ pg_isready healthy
2. migrate (one-shot alembic upgrade head) ──▶ exits 0
3. backend (FastAPI/Uvicorn, CPU PyTorch + SentenceTransformers) ──▶ /health healthy
4. frontend (Node 22 + Vite dev server) ──▶ localhost:5173 healthy
```

### Prerequisites

- **Docker Desktop** running with Linux containers (`docker compose` v2).
- **Ollama** running on the Windows host with `mistral` pulled (`ollama pull mistral`).
- **Clerk** application configured with Publishable Key, Secret Key, Issuer URL, and `http://localhost:5173` in authorized parties.

### Environment Variables (Never Commit `.env` Files)

1. Root `.env` (copy from `.env.example`):
   - `POSTGRES_USER` (e.g. `tracy`)
   - `POSTGRES_PASSWORD` (database password matching the existing volume)
   - `POSTGRES_DB` (e.g. `tracy`)
2. `backend/.env` (copy from `backend/.env.example`):
   - `DATABASE_URL` (used for local Windows runs; Compose automatically overrides this inside containers to `@postgres:5432`)
   - `CLERK_SECRET_KEY`, `CLERK_ISSUER`, `CLERK_AUTHORIZED_PARTIES`, optional `CLERK_JWT_KEY` / `CLERK_AUDIENCE`, `CLERK_CLOCK_SKEW_MS`
   - `OLLAMA_MODEL`, `OLLAMA_TIMEOUT_SECONDS`, `EMBEDDING_MODEL`, `TOP_K`, `EVIDENCE_MIN_SCORE`
3. `frontend/.env` (copy from `frontend/.env.example`):
   - `VITE_API_URL=http://localhost:8000`
   - `VITE_CLERK_PUBLISHABLE_KEY` (`CLERK_SECRET_KEY` is never exposed to the frontend container)

### Networking

- **Browser → Frontend**: `http://127.0.0.1:5173` (bound to host loopback).
- **Browser → FastAPI**: `http://localhost:8000` (React executes in the browser outside Docker, so `VITE_API_URL` must target `localhost:8000`, not `backend:8000`).
- **Backend / Migrate → PostgreSQL**: internal Docker network via `postgres:5432` (host access stays bound to `127.0.0.1:5432`).
- **Backend → Host Ollama**: `http://host.docker.internal:11434` via `extra_hosts: host.docker.internal:host-gateway`.

### Persistent Storage & Cross-Platform Paths

- `tracy_postgres_data` named volume preserves PostgreSQL 17 + `pgvector` tables, users, knowledge bases, documents, and embeddings.
- `./backend/app/uploads:/app/app/uploads` bind mount shares uploaded files between the Windows host and the backend container.
- `tracy_hf_cache` named volume persists downloaded Hugging Face `all-MiniLM-L6-v2` weights at `/app/.cache/huggingface` across container rebuilds.
- **Storage path compatibility**: Older Windows-ingested `documents.storage_path` rows retain Windows absolute paths (never rewritten destructively), while new ingestions store `APP_DIR`-relative POSIX paths (`uploads/...`, `sample_data/...`). `resolve_storage_path()` resolves both legacy Windows paths and relative/container paths transparently; external paths outside `backend/app` are not automatically mounted inside the container.

### Docker Commands

Build and start the stack:

```bash
docker compose config --quiet
docker compose up --build -d
```

Inspect container health and logs:

```bash
docker compose ps
docker compose logs -f backend
docker compose logs migrate
```

Run the 18-scenario PostgreSQL + pgvector benchmark inside the backend container:

```bash
docker compose exec backend python seed_benchmark.py --evaluate
# Or seed into your specific Clerk account:
docker compose exec backend python seed_benchmark.py --auth-id <clerk_user_id>
```

Stop containers **without deleting data** (never run `docker compose down -v`):

```bash
docker compose stop
# or remove containers while keeping volumes and bind-mounted uploads:
docker compose down
```

### Switching Back to Manual Windows Development

Stop the `backend` and `frontend` containers (keep `postgres` running, or stop everything cleanly with `docker compose stop`), then run Uvicorn and Vite locally:

```bash
docker compose stop backend frontend
```

With `postgres` running on `127.0.0.1:5432`, `backend/.env` uses `localhost:5432` and `http://localhost:11434`, so local `uvicorn app.main:app --reload` and `npm run dev` work without changing `.env`.

## Tests

```bash
# Host
cd backend
pytest

# Inside running backend container
docker compose exec backend pytest -v
```

Frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

## Resume-ready engineering claims supported by V1

Once the application has been run and verified locally, the implementation is designed to support these claims:

- Built a full-stack AI Incident Intelligence platform using **React, FastAPI, and Python** for production root-cause analysis.
- Developed a **RAG pipeline with Hugging Face embeddings and PostgreSQL + pgvector** for semantic retrieval across logs, runbooks, and incident reports.
- Implemented **metadata-aware retrieval with service, source, and line-level citations** for traceable evidence-backed analysis.
- Added an **evidence-relevance gate and structured RCA outputs** for root cause, remediation, and preventive actions.
- Evaluated retrieval using **Hit@K and MRR** on controlled incident scenarios, with **pytest** coverage and a **Dockerized** setup.

## Future improvements

Strong next upgrades are:

- BM25 lexical retrieval
- hybrid BM25 + vector retrieval
- Reciprocal Rank Fusion (RRF)
- cross-encoder reranking
- LangGraph retrieve → evaluate → rewrite → retrieve loop
- incident timeline reconstruction
- richer retrieval observability
- Prometheus / Grafana ingestion
- Slack / Microsoft Teams integration
- OpenTelemetry tracing
- CI/CD and cloud deployment

## Design principle

> **Evidence before answer.**

Tracy should not invent a root cause when the operational knowledge base does not support one.
