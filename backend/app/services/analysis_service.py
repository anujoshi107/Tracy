from __future__ import annotations

import json

import requests
from pydantic import ValidationError

from app.config import OLLAMA_MODEL, OLLAMA_TIMEOUT_SECONDS, OLLAMA_URL
from app.schemas import EvidenceChunk, RCAReport

 
class LLMAnalysisError(RuntimeError):
    pass
    # Convert retrieved EvidenceChunk objects into one formatted text block
    # containing evidence IDs, source metadata, line ranges, and chunk text
    # so the information can be inserted into the LLM prompt.

def _build_context(evidence: list[EvidenceChunk]) -> str:
    sections = []
    for item in evidence:
        sections.append(
            "\n".join(
                [
                    f"[{item.evidence_id}]",
                    f"source={item.source}",
                    f"service={item.service}",
                    f"type={item.document_type}",
                    f"lines={item.start_line}-{item.end_line}",
                    item.text,
                ]
            )
        )
    return "\n\n---\n\n".join(sections)


def analyze_incident(question: str, evidence: list[EvidenceChunk]) -> RCAReport:
    # Generate a structured root-cause analysis from retrieved evidence.
    # Builds an evidence-grounded prompt, sends it to the configured Ollama
    # model, validates the returned JSON against the RCAReport schema,
    # converts LLM/request failures into LLMAnalysisError, and removes any
    # evidence IDs that were not actually present in the retrieved evidence.
    if not evidence:
        raise ValueError("analyze_incident requires retrieved evidence")

    valid_evidence_ids = {item.evidence_id for item in evidence}
    schema = RCAReport.model_json_schema()
    prompt = f"""
You are Tracy, an incident Root Cause Analysis assistant.

Use ONLY the operational evidence supplied below. Do not use outside facts to invent a diagnosis.
Every evidence reference must be one of these IDs: {sorted(valid_evidence_ids)}.
If the evidence supports multiple possibilities, state the most strongly supported cause and keep the wording cautious.
Keep remediation and prevention concrete and concise.

INCIDENT QUESTION:
{question}

RETRIEVED EVIDENCE:
{_build_context(evidence)}

Return a JSON object matching this schema exactly:
{json.dumps(schema)}
""".strip()

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "format": schema,
                "options": {"temperature": 0},
            },
            timeout=OLLAMA_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        raw_output = response.json().get("response", "")
        report = RCAReport.model_validate_json(raw_output)
    except (requests.RequestException, KeyError, ValueError, ValidationError) as exc:
        raise LLMAnalysisError(f"Structured RCA generation failed: {exc}") from exc

    # Prevent fabricated citation identifiers from leaking into the response.
    report.evidence_ids = [
        evidence_id
        for evidence_id in report.evidence_ids
        if evidence_id in valid_evidence_ids
    ]
    return report
