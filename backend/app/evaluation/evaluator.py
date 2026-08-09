from __future__ import annotations

from statistics import mean

from app.evaluation.test_cases import TEST_CASES
from app.schemas import EvaluationCaseResult, EvaluationMetrics, EvaluationResponse
from app.services.evidence_service import evaluate_evidence


def reciprocal_rank(retrieved_sources: list[str], expected_sources: list[str]) -> float:
    expected = set(expected_sources)
    for rank, source in enumerate(retrieved_sources, start=1):
        if source in expected:
            return 1.0 / rank
    return 0.0


def _source_hit(retrieved_sources: list[str], expected_sources: list[str], k: int) -> bool:
    expected = set(expected_sources)
    return any(source in expected for source in retrieved_sources[:k])


def run_retrieval_evaluation() -> EvaluationResponse:
    # Lazy import keeps lightweight metric/unit tests independent of the embedding stack.
    from app.services.retrieval_service import retrieve_evidence

    results: list[EvaluationCaseResult] = []
    rr_values: list[float] = []
    hit1_values: list[bool] = []
    hit3_values: list[bool] = []
    abstention_values: list[bool] = []

    for case in TEST_CASES:
        evidence = retrieve_evidence(case["question"], top_k=5)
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
