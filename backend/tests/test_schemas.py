from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas import IncidentRequest, RCAReport


def test_incident_request_validation():
    with pytest.raises(ValidationError):
        IncidentRequest(knowledge_base_id=uuid4(), question="x")

    with pytest.raises(ValidationError):
        IncidentRequest(question="Valid question without knowledge base id")


def test_structured_rca_schema():
    report = RCAReport(
        root_cause="Database connection pool exhaustion",
        evidence_ids=["E1"],
        remediation=["Inspect unreleased connections"],
        preventive_actions=["Alert on pool saturation"],
    )
    assert report.evidence_ids == ["E1"]
