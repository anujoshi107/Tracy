from __future__ import annotations

from pathlib import Path, PurePosixPath

from app.config import APP_DIR, SAMPLE_DATA_DIR, UPLOAD_DIR


def to_portable_storage_path(source_path: Path) -> str:
    """Store paths relative to APP_DIR when inside app storage for OS portability."""
    resolved = source_path.resolve()
    app_root = APP_DIR.resolve()
    try:
        return resolved.relative_to(app_root).as_posix()
    except ValueError:
        return str(resolved)


def resolve_storage_path(stored_path: str) -> Path:
    """Resolve legacy Windows, legacy container, or relative storage_path strings."""
    normalized = stored_path.strip().replace("\\", "/")
    if not normalized:
        raise ValueError("Empty storage_path")

    lower = normalized.lower()
    for marker, base_dir in (("/uploads/", UPLOAD_DIR), ("/sample_data/", SAMPLE_DATA_DIR)):
        idx = lower.find(marker)
        if idx != -1:
            suffix = normalized[idx + len(marker) :].lstrip("/")
            if suffix:
                return base_dir / PurePosixPath(suffix)

    for prefix, base_dir in (("uploads/", UPLOAD_DIR), ("sample_data/", SAMPLE_DATA_DIR)):
        if lower.startswith(prefix):
            suffix = normalized[len(prefix) :].lstrip("/")
            if suffix:
                return base_dir / PurePosixPath(suffix)

    candidate = Path(stored_path)
    if candidate.is_absolute():
        return candidate
    return APP_DIR / PurePosixPath(normalized)
