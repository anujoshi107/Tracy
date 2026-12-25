from pathlib import Path

from app.config import APP_DIR, SAMPLE_DATA_DIR, UPLOAD_DIR
from app.services.storage_paths import (
    resolve_storage_path,
    to_portable_storage_path,
)


def test_to_portable_storage_path_relativizes_uploads_and_samples():
    upload_file = UPLOAD_DIR / "kb-1" / "doc-1" / "payment.log"
    sample_file = SAMPLE_DATA_DIR / "runbooks" / "database_pool.md"

    assert to_portable_storage_path(upload_file) == "uploads/kb-1/doc-1/payment.log"
    assert to_portable_storage_path(sample_file) == "sample_data/runbooks/database_pool.md"


def test_to_portable_storage_path_preserves_external_paths(tmp_path: Path):
    outside = tmp_path / "external.log"
    assert to_portable_storage_path(outside) == str(outside.resolve())


def test_resolve_storage_path_handles_windows_linux_and_relative_paths():
    win_upload = r"C:\Users\anujj\OneDrive\Desktop\Tracy\backend\app\uploads\kb1\abc\payment_test.log"
    win_sample = r"C:\Users\anujj\OneDrive\Desktop\Tracy\backend\app\sample_data\runbooks\database_pool.md"
    linux_upload = "/app/app/uploads/kb1/abc/payment_test.log"
    rel_upload = "uploads/kb1/abc/payment_test.log"

    expected_upload = UPLOAD_DIR / "kb1" / "abc" / "payment_test.log"
    expected_sample = SAMPLE_DATA_DIR / "runbooks" / "database_pool.md"

    assert resolve_storage_path(win_upload) == expected_upload
    assert resolve_storage_path(linux_upload) == expected_upload
    assert resolve_storage_path(rel_upload) == expected_upload
    assert resolve_storage_path(win_sample) == expected_sample
    assert resolve_storage_path("custom/path.txt") == APP_DIR / "custom" / "path.txt"
