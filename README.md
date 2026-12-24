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
│   ├── .env.example
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── Sidebar.jsx
│   │   │   ├── IncidentForm.jsx
│   │   │   ├── RcaCard.jsx
│   │   │   ├── RetrievalTable.jsx
│   │   │   └── EvaluationDashboard.jsx
│   │   ├── services/api.js
│   │   └── App.jsx
│   └── Dockerfile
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

## Docker

With Ollama running on the host machine:

```bash
docker compose up --build
```

Docker Compose persists PostgreSQL data and uploaded knowledge using named volumes (`tracy_postgres_data` and `tracy_uploads`).

## Tests

```bash
cd backend
pytest
```

The current unit tests cover line-aware citation metadata, the evidence gate, evaluation ranking math, and Pydantic schema validation.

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
