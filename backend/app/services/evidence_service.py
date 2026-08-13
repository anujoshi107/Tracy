# evaluate_evidence() examines the retrieval scores, checks whether the best evidence passes a minimum threshold, 
# measures support among the top three results,and classifies the evidence as high, medium, low,
# or insufficient before the RCA is allowed to proceed.

from __future__ import annotations

from statistics import mean

from app.config import EVIDENCE_MIN_SCORE
from app.schemas import EvidenceChunk, EvidenceGateResult


def evaluate_evidence(
    evidence: list[EvidenceChunk],
    *,
    threshold: float = EVIDENCE_MIN_SCORE,
) -> EvidenceGateResult:
    if not evidence:
        return EvidenceGateResult(
            sufficient=False,
            strength="insufficient",
            best_score=0.0,
            average_score=0.0,
            threshold=threshold,
            reason="No evidence chunks were retrieved.",
        )

    scores = [item.score for item in evidence]
    best = max(scores)
    avg = mean(scores[: min(3, len(scores))])
    sufficient = best >= threshold

    if not sufficient:
        strength = "insufficient"
        reason = "The strongest retrieved evidence is below the configured relevance threshold."
    elif best >= 0.65 and avg >= 0.50:
        strength = "high"
        reason = "Multiple retrieved chunks strongly support the incident query."
    elif best >= 0.50:
        strength = "medium"
        reason = "Retrieved evidence is relevant enough to support a grounded analysis."
    else:
        strength = "low"
        reason = "Evidence passed the minimum threshold but should be interpreted cautiously."

    return EvidenceGateResult(
        sufficient=sufficient,
        strength=strength,
        best_score=round(best, 4),
        average_score=round(avg, 4),
        threshold=threshold,
        reason=reason,
    )
