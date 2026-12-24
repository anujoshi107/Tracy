from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.environ["DATABASE_URL"]

APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent

SAMPLE_DATA_DIR = APP_DIR / "sample_data"
UPLOAD_DIR = APP_DIR / "uploads"
CHROMA_PATH = Path(os.getenv("CHROMA_PATH", str(BACKEND_DIR / "data" / "chroma")))

COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "tracy_incident_knowledge")
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2",
)

TOP_K = int(os.getenv("TOP_K", "5"))
EVIDENCE_MIN_SCORE = float(os.getenv("EVIDENCE_MIN_SCORE", "0.35"))

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
OLLAMA_TIMEOUT_SECONDS = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120"))


def _parse_csv_env(name: str) -> list[str] | None:
    raw = os.getenv(name, "").strip()
    if not raw:
        return None
    values = [item.strip() for item in raw.split(",") if item.strip()]
    return values or None


CLERK_SECRET_KEY = os.getenv("CLERK_SECRET_KEY", "").strip()
CLERK_JWT_KEY = os.getenv("CLERK_JWT_KEY", "").strip().replace("\\n", "\n") or None
CLERK_ISSUER = os.getenv("CLERK_ISSUER", "").strip().rstrip("/")
CLERK_AUTHORIZED_PARTIES = _parse_csv_env("CLERK_AUTHORIZED_PARTIES")
CLERK_AUDIENCE = _parse_csv_env("CLERK_AUDIENCE")
CLERK_CLOCK_SKEW_MS = int(os.getenv("CLERK_CLOCK_SKEW_MS", "5000"))

SUPPORTED_EXTENSIONS = {".txt", ".log", ".md"}
