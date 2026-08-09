import json

from app.schemas import EvidenceChunk
from app.services import analysis_service


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {
            "response": json.dumps(
                {
                    "root_cause": "Database connection pool exhaustion",
                    "evidence_ids": ["E1", "E99"],
                    "remediation": ["Inspect long-running queries"],
                    "preventive_actions": ["Alert on pool saturation"],
                }
            )
        }


def test_structured_output_filters_unknown_citation(monkeypatch):
    monkeypatch.setattr(analysis_service.requests, "post", lambda *args, **kwargs: FakeResponse())
    evidence = [
        EvidenceChunk(
            evidence_id="E1",
            chunk_id="c1",
            source="database.log",
            service="database",
            document_type="log",
            start_line=10,
            end_line=20,
            score=0.8,
            text="database connection pool exhausted",
        )
    ]

    report = analysis_service.analyze_incident("Why is checkout failing?", evidence)

    assert report.root_cause == "Database connection pool exhaustion"
    assert report.evidence_ids == ["E1"]
