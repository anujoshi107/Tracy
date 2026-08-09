from app.schemas import EvidenceChunk
from app.services.evidence_service import evaluate_evidence


def evidence(score: float) -> EvidenceChunk:
    return EvidenceChunk(
        evidence_id="E1",
        chunk_id="chunk-1",
        source="database.log",
        service="database",
        document_type="log",
        start_line=1,
        end_line=5,
        score=score,
        text="database connection pool exhausted",
    )


def test_gate_abstains_on_weak_context():
    result = evaluate_evidence([evidence(0.18)], threshold=0.35)
    assert result.sufficient is False
    assert result.strength == "insufficient"


def test_gate_passes_relevant_context():
    result = evaluate_evidence([evidence(0.61)], threshold=0.35)
    assert result.sufficient is True
