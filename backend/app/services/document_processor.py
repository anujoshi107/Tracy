# Tracy's document processor reads supported operational files, infers document and service metadata, 
# performs line-aware chunking with overlap, preserves source line ranges for citations, and 
# produces stable DocumentChunk records that are then passed to the embedding and indexing pipeline

from __future__ import annotations
import hashlib
from dataclasses import dataclass
from pathlib import Path
from app.config import SUPPORTED_EXTENSIONS


@dataclass(frozen=True)
class DocumentChunk:
    chunk_id: str
    text: str
    source: str
    service: str
    document_type: str
    start_line: int
    end_line: int

    def metadata(self) -> dict[str, str | int]:
        return {
            "source": self.source,
            "service": self.service,
            "document_type": self.document_type,
            "start_line": self.start_line,
            "end_line": self.end_line,
        }

## Is this file a log, runbook, or historical incident?
def infer_document_type(path: Path) -> str:
    parts = {part.lower() for part in path.parts}
    name = path.name.lower()

    if "runbooks" in parts or "runbook" in name:
        return "runbook"
    if "incidents" in parts or name.startswith("inc-") or "incident" in name:
        return "incident_report"
    return "log"

## Which service does this document belong to?
def infer_service(path: Path) -> str:
    name = path.stem.lower().replace("_", "-")
    rules = [
        (("payment", "checkout"), "payment"),
        (("auth", "jwt", "redis"), "auth"),
        (("database", "db-pool", "dbpool"), "database"),
        (("kubernetes", "k8s", "pod"), "platform"),
        (("gateway",), "api-gateway"),
        (("catalog",), "catalog"),
        (("order", "queue"), "orders"),
    ]
    for needles, service in rules:
        if any(needle in name for needle in needles):
            return service
    return "unknown"

## Create a stable, mostly unique chunk identifier using the file name, line range, and a fingerprint of the chunk's content.
def _chunk_id(source: str, start_line: int, end_line: int, text: str) -> str:
    digest = hashlib.sha1(
        f"{source}:{start_line}:{end_line}:{text}".encode("utf-8")
    ).hexdigest()[:16]
    return f"{Path(source).stem}-{start_line}-{end_line}-{digest}"

## This function is doing document chunking: it takes one long string, splits it into smaller pieces while respecting line boundaries,
## adds overlap between chunks, and returns a list of DocumentChunk objects.
def chunk_text(
    text: str,
    *,
    source: str,
    service: str,
    document_type: str,
    max_chars: int = 1400,
    overlap_lines: int = 3,
) -> list[DocumentChunk]:
    """Create line-aware chunks so every re trieval result can be cited by line range."""
    lines = text.splitlines()
    if not lines:
        return []

    chunks: list[DocumentChunk] = []
    start_idx = 0

    while start_idx < len(lines):
        end_idx = start_idx
        current: list[str] = []
        current_chars = 0

        while end_idx < len(lines):
            line = lines[end_idx]
            extra = len(line) + 1
            if current and current_chars + extra > max_chars:
                break
            current.append(line)
            current_chars += extra
            end_idx += 1

        if not current:
            current = [lines[start_idx][:max_chars]]
            end_idx = start_idx + 1

        chunk_text_value = "\n".join(current).strip()
        if chunk_text_value:
            start_line = start_idx + 1
            end_line = end_idx
            chunks.append(
                DocumentChunk(
                    chunk_id=_chunk_id(source, start_line, end_line, chunk_text_value),
                    text=chunk_text_value,
                    source=source,
                    service=service,
                    document_type=document_type,
                    start_line=start_line,
                    end_line=end_line,
                )
            )

        if end_idx >= len(lines):
            break

        next_start = max(end_idx - overlap_lines, start_idx + 1)
        start_idx = next_start

    return chunks

## Take one file, validate it, read it, determine its metadata, 
# choose appropriate chunking settings, then convert it into DocumentChunk objects.
def process_file(
    path: Path,
    *,
    service: str | None = None,
    document_type: str | None = None,
) -> list[DocumentChunk]:
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {path.suffix}")

    text = path.read_text(encoding="utf-8", errors="ignore")
    resolved_type = document_type or infer_document_type(path)
    resolved_service = service or infer_service(path)

    max_chars = 1100 if resolved_type == "log" else 1500
    overlap = 3 if resolved_type == "log" else 4

    return chunk_text(
        text,
        source=path.name,
        service=resolved_service,
        document_type=resolved_type,
        max_chars=max_chars,
        overlap_lines=overlap,
    )


def find_supported_files(directory: Path) -> list[Path]:
    if not directory.exists():
        return []
    return sorted(
        path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )
