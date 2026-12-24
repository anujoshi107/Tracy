#                     TEST_CASE
#                         ↓
#                retrieve top 5
#                         ↓
#                 EvidenceChunks
#                         ↓
#                evaluate_evidence
#                         ↓
#         ┌───────────────┴───────────────┐
#         │                               │
#  ANSWERABLE CASE                 ABSTENTION CASE
#         │                               │
#         ↓                               ↓
#  compare source names            check gate.sufficient
#         │                               │
#         ├─ Hit@1                        └─ should be False
#         ├─ Hit@3
#         └─ Reciprocal Rank
#         │
#         ↓
# pass = Hit@3 AND
#        gate.sufficient
#         │
#         └──────────────┐
#                        ↓
#               EvaluationCaseResult
#                        ↓
#                  repeat all cases
#                        ↓
#           calculate overall averages
#                        ↓
#                EvaluationMetrics
#                        ↓
#                EvaluationResponse


from __future__ import annotations

from statistics import mean
from uuid import UUID

from sqlalchemy.orm import Session

from app.evaluation.test_cases import TEST_CASES
from app.schemas import EvaluationCaseResult, EvaluationMetrics, EvaluationResponse
from app.services.evidence_service import evaluate_evidence
from app.services.knowledge_base_service import get_owned_knowledge_base


def reciprocal_rank(retrieved_sources: list[str], expected_sources: list[str]) -> float:
    # Calculate the reciprocal rank of the first relevant retrieved source.
    # Returns 1/rank for the first expected source found in the ranked results,
    # or 0.0 if no expected source is retrieved.
    expected = set(expected_sources)
    for rank, source in enumerate(retrieved_sources, start=1):
        if source in expected:
            return 1.0 / rank
    return 0.0


def _source_hit(retrieved_sources: list[str], expected_sources: list[str], k: int) -> bool:
    # Check whether at least one expected source appears within the top K
    # retrieved results. Used to calculate metrics such as Hit@1 and Hit@3.
    expected = set(expected_sources)
    return any(source in expected for source in retrieved_sources[:k])


def run_retrieval_evaluation(
    db: Session,
    *,
    knowledge_base_id: UUID,
    user_id: UUID,
    top_k: int = 5,
) -> EvaluationResponse:
    # Run all controlled retrieval test cases against a user-owned PostgreSQL
    # knowledge base and evaluate the pgvector RAG retriever.
    # For answerable questions, calculates Hit@1, Hit@3, and reciprocal rank.
    # For unsupported questions, checks whether the evidence gate correctly
    # abstains. Returns individual case results and overall evaluation metrics.
    from app.services.retrieval_service import retrieve_evidence

    knowledge_base = get_owned_knowledge_base(
        db=db,
        knowledge_base_id=knowledge_base_id,
        user_id=user_id,
    )
    if knowledge_base is None:
        db.rollback()
        raise ValueError("Knowledge base not found or access denied")

    db.rollback()

    results: list[EvaluationCaseResult] = []
    rr_values: list[float] = []
    hit1_values: list[bool] = []
    hit3_values: list[bool] = []
    abstention_values: list[bool] = []

    try:
        for case in TEST_CASES:
            evidence = retrieve_evidence(
                db=db,
                query=case["question"],
                knowledge_base_id=knowledge_base_id,
                user_id=user_id,
                top_k=top_k,
            )
            gate = evaluate_evidence(evidence)
            sources = [item.source for item in evidence]
            should_abstain = bool(case.get("should_abstain", False))

            if should_abstain:
                passed = not gate.sufficient
                abstention_values.append(passed)
                result = EvaluationCaseResult(
                    id=case["id"],
                    question=case["question"],
                    expected_sources=[],
                    retrieved_sources=sources,
                    hit_at_1=None,
                    hit_at_3=None,
                    reciprocal_rank=None,
                    should_abstain=True,
                    abstained=not gate.sufficient,
                    passed=passed,
                )
            else:
                hit1 = _source_hit(sources, case["expected_sources"], 1)
                hit3 = _source_hit(sources, case["expected_sources"], 3)
                rr = reciprocal_rank(sources, case["expected_sources"])
                hit1_values.append(hit1)
                hit3_values.append(hit3)
                rr_values.append(rr)
                result = EvaluationCaseResult(
                    id=case["id"],
                    question=case["question"],
                    expected_sources=case["expected_sources"],
                    retrieved_sources=sources,
                    hit_at_1=hit1,
                    hit_at_3=hit3,
                    reciprocal_rank=round(rr, 4),
                    should_abstain=False,
                    abstained=not gate.sufficient,
                    passed=hit3 and gate.sufficient,
                )
            results.append(result)
    finally:
        # Close any read-only transaction opened during evaluation.
        db.rollback()

    pass_rate = mean([result.passed for result in results]) if results else 0.0
    metrics = EvaluationMetrics(
        answerable_cases=len(hit1_values),
        abstention_cases=len(abstention_values),
        hit_at_1=round(mean(hit1_values), 4) if hit1_values else 0.0,
        hit_at_3=round(mean(hit3_values), 4) if hit3_values else 0.0,
        mrr=round(mean(rr_values), 4) if rr_values else 0.0,
        abstention_accuracy=round(mean(abstention_values), 4) if abstention_values else 0.0,
        overall_pass_rate=round(pass_rate, 4),
    )
    return EvaluationResponse(metrics=metrics, results=results)
