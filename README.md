# Tracy — AI Incident Intelligence & Root Cause Analysis

Tracy is a full-stack, evidence-grounded prototype for **incident Root Cause Analysis (RCA)** over operational logs, runbooks, and historical post-mortems.

Instead of asking an LLM to speculate on why a system failed, Tracy retrieves semantically relevant evidence from **PostgreSQL 17 + pgvector**, evaluates whether the evidence clears a relevance gate, and only then synthesizes a structured RCA with line-level citations. If the evidence is too weak, Tracy abstains.

> **Status:** Evidence-grounded full-stack prototype (not a production-deployed system).

---

## Architecture

```text
React + Vite (Browser, localhost:5173)
  │  Clerk session JWT (Authorization: Bearer <token>)
  ▼
FastAPI + Uvicorn (Docker, localhost:8000)
  ├── Clerk JWT verification (RS256/ES256, iss, azp, exp, sub)
  ├── User-scoped Knowledge Base authorization
  ├── Ingestion pipeline (line-aware chunking + SHA-256 dedup + 384-d embeddings)
  ├── Evidence retrieval (Top-K cosine similarity via pgvector)
  ├── Evidence relevance gate (EVIDENCE_MIN_SCORE = 0.35)
  ├── Structured RCA synthesis (Pydantic schema + citation filtering)
  │
  ├──► PostgreSQL 17 + pgvector (Docker, postgres:5432)
  │      users ─► knowledge_bases ─► documents ─► document_chunks (Vector(384))
  │
  └──► Ollama / Mistral (Windows host, host.docker.internal:11434)
```

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite 8, Axios, Clerk (`@clerk/react`) |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic v2 |
| Authentication | Clerk (`clerk-backend-api`, verified session JWTs) |
| Database & Vector Store | PostgreSQL 17 + pgvector (SQLAlchemy, Psycopg 3, Alembic) |
| Embeddings | Sentence Transformers (`all-MiniLM-L6-v2`, 384 dimensions) |
| LLM | Locally hosted Mistral via Ollama |
| Evaluation | 18-scenario retrieval benchmark (Hit@1, Hit@3, MRR, abstention accuracy) |
| Testing | pytest, ESLint, Vite production build |
| Containerization | Docker & Docker Compose |

---

## Core Capabilities

1. **Knowledge Ingestion & Deduplication**
   - Supports `.log`, `.txt`, and `.md` files (up to 20 MB per upload).
   - Infers `service` and `document_type` metadata when not explicitly provided.
   - Line-aware overlapping chunking preserves `start_line` and `end_line` for citations.
   - SHA-256 content hashing prevents duplicate indexing inside the same knowledge base.
   - New uploads store OS-portable relative paths (`uploads/...`, `sample_data/...`), while `storage_paths.py` transparently resolves legacy Windows and container paths.

2. **Clerk Authentication & Multi-User Isolation**
   - All private API endpoints require a verified Clerk session JWT (`Authorization: Bearer <token>`).
   - Tokens are verified with `clerk-backend-api` (signature, allowed algorithms, `exp`, `nbf`, `iat`, `sub`, optional `aud`/`azp`) plus explicit `iss == CLERK_ISSUER` validation.
   - Internal PostgreSQL UUID primary keys stay decoupled from Clerk IDs (`users.auth_id`).
   - First-time users are synchronized via Clerk's Backend API (verified primary email required; no automatic account linking by email).
   - Every private operation verifies `knowledge_bases.user_id == current_user.id` **before** file I/O, embedding generation, or LLM calls. Unauthorized knowledge base lookups return `404`.

3. **Semantic Retrieval, Evidence Gate & Grounded RCA**
   - Encodes queries with `all-MiniLM-L6-v2` (384-d normalized vectors) and queries `document_chunks` using pgvector cosine distance.
   - Evaluates `best_score` against `EVIDENCE_MIN_SCORE` (`0.35` by default) and classifies strength (`high`, `medium`, `low`, `insufficient`).
   - If evidence is insufficient, returns `abstained: true` without invoking Mistral.
   - If sufficient, prompts Ollama/Mistral with **only** the retrieved chunks and validates JSON output against `RCAReport`, stripping any fabricated citation IDs.

---

## Project Structure

```text
Tracy/
├── backend/
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 36bdb697caaa_create_initial_tracy_tables.py
│   ├── app/
│   │   ├── auth.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── main.py
│   │   ├── schemas.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── user.py
│   │   │   ├── knowledge_base.py
│   │   │   ├── document.py
│   │   │   └── document_chunk.py
│   │   ├── services/
│   │   │   ├── analysis_service.py
│   │   │   ├── document_processor.py
│   │   │   ├── embedding_service.py
│   │   │   ├── evidence_service.py
│   │   │   ├── ingestion_service.py
│   │   │   ├── knowledge_base_service.py
│   │   │   ├── knowledge_service.py
│   │   │   ├── pgvector_store.py
│   │   │   ├── retrieval_service.py
│   │   │   └── storage_paths.py
│   │   ├── evaluation/
│   │   │   ├── evaluator.py
│   │   │   └── test_cases.py
│   │   ├── sample_data/
│   │   │   ├── incidents/
│   │   │   ├── logs/
│   │   │   └── runbooks/
│   │   └── uploads/
│   ├── scripts/
│   │   └── check_pgvector.py
│   ├── tests/
│   ├── seed_benchmark.py
│   ├── alembic.ini
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── .dockerignore
│   ├── .env.example
│   └── Dockerfile
├── frontend/
│   ├── public/
│   │   └── favicon.svg
│   ├── src/
│   │   ├── components/
│   │   │   ├── AuthScreen.jsx
│   │   │   ├── EvaluationDashboard.jsx
│   │   │   ├── IncidentForm.jsx
│   │   │   ├── RcaCard.jsx
│   │   │   ├── RetrievalTable.jsx
│   │   │   ├── Sidebar.jsx
│   │   │   └── TracyLogo.jsx
│   │   ├── services/
│   │   │   └── api.js
│   │   ├── App.css
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   ├── .dockerignore
│   ├── .env.example
│   ├── eslint.config.js
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.js
│   └── Dockerfile
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

---

## API Reference

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| `GET` | `/` | Public | Basic service metadata |
| `GET` | `/health` | Public | Backend and PostgreSQL connectivity check |
| `GET` | `/api/knowledge-bases` | Clerk JWT | List authenticated user's knowledge bases |
| `POST` | `/api/knowledge-bases` | Clerk JWT | Create a knowledge base for the current user |
| `GET` | `/api/knowledge/stats?knowledge_base_id=<uuid>` | Clerk JWT | Indexed chunk, source, and service stats |
| `POST` | `/api/knowledge/upload` | Clerk JWT | Upload (multipart form), chunk, embed, and index a file |
| `POST` | `/api/incidents/analyze` | Clerk JWT | Retrieve evidence, apply gate, and generate structured RCA |
| `GET` | `/api/evaluation/retrieval?knowledge_base_id=<uuid>` | Clerk JWT | Run the 18-scenario benchmark on a complete seeded KB |

Interactive Swagger UI is exposed at `http://localhost:8000/docs`.

---

## Environment Configuration

Never commit real `.env` files or secrets. Copy the templates and fill in your values:

1. **Root `.env`** (from `.env.example`) — Docker Compose PostgreSQL settings:
   - `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
2. **`backend/.env`** (from `backend/.env.example`):
   - `DATABASE_URL` (used for local host runs; Compose overrides it internally to `@postgres:5432`)
   - `OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT_SECONDS`
   - `EMBEDDING_MODEL`, `TOP_K`, `EVIDENCE_MIN_SCORE`
   - `CLERK_SECRET_KEY`, `CLERK_ISSUER`, `CLERK_AUTHORIZED_PARTIES`, `CLERK_CLOCK_SKEW_MS`
   - Optional: `CLERK_JWT_KEY` (networkless PEM verification), `CLERK_AUDIENCE`
3. **`frontend/.env`** (from `frontend/.env.example`):
   - `VITE_API_URL=http://localhost:8000` (must target the host port because React runs in the browser)
   - `VITE_CLERK_PUBLISHABLE_KEY` (`CLERK_SECRET_KEY` is never exposed to the frontend)

---

## Running with Docker Compose (Recommended)

### Prerequisites

- **Docker Desktop** (Linux containers, Compose v2)
- **Ollama** running on the Windows host with `mistral` installed (`ollama pull mistral`)
- **Clerk** application configured with `http://localhost:5173` in authorized parties

### Startup Sequence

```text
1. postgres (pgvector/pgvector:pg17)  ──► pg_isready healthy
2. migrate  (alembic upgrade head)    ──► exits 0
3. backend  (FastAPI/Uvicorn, CPU PyTorch) ──► /health healthy
4. frontend (Node 22 + Vite dev server)    ──► localhost:5173 healthy
```

### Commands

```powershell
# Validate config, build images, and start all services
docker compose config --quiet
docker compose up --build -d

# Check status and logs
docker compose ps
docker compose logs -f backend

# Restart services
docker compose restart

# Stop safely without deleting volumes or uploaded files (never run down -v)
docker compose stop
```

### Persistent Storage

- `tracy_postgres_data` — PostgreSQL 17 + pgvector database volume.
- `./backend/app/uploads:/app/app/uploads` — bind mount sharing uploaded files between Windows host and backend container.
- `tracy_hf_cache` — cached Hugging Face `all-MiniLM-L6-v2` weights at `/app/.cache/huggingface`.

---

## Local Development (Without Backend/Frontend Containers)

Keep PostgreSQL running (`docker compose up -d postgres`), stop only `backend` and `frontend` containers if running, then run both locally:

```powershell
# Backend
cd backend
.\.venv\Scripts\activate
alembic upgrade head
uvicorn app.main:app --reload

# Frontend (new terminal)
cd frontend
npm run dev
```

To verify PostgreSQL pgvector storage, cosine retrieval, and user isolation without persisting data:

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.check_pgvector
```

---

## Controlled Retrieval Benchmark

The benchmark evaluates **18 scenarios** (14 answerable, 4 abstention) across the 14 bundled files in `backend/app/sample_data/` (`all-MiniLM-L6-v2`, `top_k=5`, `EVIDENCE_MIN_SCORE=0.35`).

```powershell
# Seed isolated benchmark corpus and run evaluation inside Docker
docker compose exec backend python seed_benchmark.py --evaluate

# Seed the benchmark corpus into your own Clerk account to run from the UI
docker compose exec backend python seed_benchmark.py --auth-id <your_clerk_user_id>
```

### Measured PostgreSQL + pgvector Results

| Metric | Score |
|---|---:|
| Answerable cases | 14 |
| Abstention cases | 4 |
| Hit@1 | **85.7%** (`0.8571`) |
| Hit@3 | **100.0%** (`1.0000`) |
| MRR | **0.9167** |
| Abstention accuracy | **75.0%** (`0.7500`) |
| Overall pass rate | **94.4%** (`0.9444`, 17/18) |

*Note: Abstention case `R15` ("Which TLS certificate expired on the public load balancer?") scores `0.3683` against `EVIDENCE_MIN_SCORE=0.35` and is intentionally left un-tuned to reflect the actual threshold behavior.*

---

## Testing

```powershell
# Backend unit, auth, authorization, and storage-path tests (container)
docker compose exec backend pytest -v

# Backend tests (local venv)
cd backend
pytest -v

# Frontend lint and production build
cd frontend
npm run lint
npm run build
```

---

## Current Limitations & Future Improvements

- **Prototype scope:** Frontend runs Vite's dev server in Docker rather than an Nginx static production bundle.
- **No reindex endpoint:** Legacy `POST /api/knowledge/reindex` was removed; corpus seeding is handled explicitly via `seed_benchmark.py` and document uploads.
- **Threshold calibration:** Pure cosine similarity with a single `0.35` threshold can allow borderline out-of-domain queries (`R15`).
- **Next engineering upgrades:** Hybrid BM25 + pgvector retrieval with Reciprocal Rank Fusion (RRF), cross-encoder reranking, multi-step retrieval refinement, CI/CD pipelines, and OpenTelemetry observability.

---

## Design Principle

> **Evidence before answer.**

Tracy abstains whenever retrieved operational context does not support a grounded root cause hypothesis.
