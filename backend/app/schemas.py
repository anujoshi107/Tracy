from __future__ import annotations
from datetime import datetime
from uuid import UUID
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class KnowledgeBaseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Knowledge base name cannot be empty")
        return cleaned

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class KnowledgeBaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None = None
    created_at: datetime | None = None


class IncidentRequest(BaseModel):
    knowledge_base_id: UUID
    question: str = Field(min_length=3, max_length=4000)
    service: str | None = None
    top_k: int | None = Field(default=None, ge=1, le=10)


class EvidenceChunk(BaseModel):
    evidence_id: str
    chunk_id: str
    source: str
    service: str
    document_type: str
    start_line: int
    end_line: int
    score: float
    text: str


class EvidenceGateResult(BaseModel): 
    sufficient: bool
    strength: Literal["high", "medium", "low", "insufficient"]
    best_score: float
    average_score: float 
    threshold: float
    reason: str


class RCAReport(BaseModel):
    root_cause: str
    evidence_ids: list[str] = Field(default_factory=list)
    remediation: list[str] = Field(default_factory=list)
    preventive_actions: list[str] = Field(default_factory=list)


class IncidentAnalysisResponse(BaseModel):
    question: str
    abstained: bool
    evidence_gate: EvidenceGateResult
    retrieved_evidence: list[EvidenceChunk]
    report: RCAReport | None = None


class UploadResponse(BaseModel):
    filename: str
    service: str
    document_type: str
    chunks_indexed: int
    status: Literal["indexed"] = "indexed"


class KnowledgeStats(BaseModel):
    knowledge_base_id: UUID
    knowledge_base_name: str
    chunks: int
    sources: int
    services: int
    document_types: dict[str, int]
    embedding_model: str

class EvaluationCaseResult(BaseModel):
    id: str
    question: str
    expected_sources: list[str]
    retrieved_sources: list[str]
    hit_at_1: bool | None
    hit_at_3: bool | None
    reciprocal_rank: float | None
    should_abstain: bool
    abstained: bool
    passed: bool


class EvaluationMetrics(BaseModel):
    answerable_cases: int
    abstention_cases: int
    hit_at_1: float
    hit_at_3: float
    mrr: float
    abstention_accuracy: float
    overall_pass_rate: float


class EvaluationResponse(BaseModel):
    metrics: EvaluationMetrics
    results: list[EvaluationCaseResult]
