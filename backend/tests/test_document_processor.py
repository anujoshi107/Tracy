from pathlib import Path

from app.services.document_processor import process_file


def test_line_aware_chunks_include_citation_metadata(tmp_path: Path):
    path = tmp_path / "payment_service.log"
    path.write_text("\n".join(f"line {i}" for i in range(1, 260)), encoding="utf-8")

    chunks = process_file(path, service="payment", document_type="log")

    assert len(chunks) >= 2
    assert chunks[0].source == "payment_service.log"
    assert chunks[0].service == "payment"
    assert chunks[0].start_line == 1
    assert chunks[0].end_line >= chunks[0].start_line
    assert chunks[1].start_line <= chunks[0].end_line
