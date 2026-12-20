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

SUPPORTED_EXTENSIONS = {".txt", ".log", ".md"}
