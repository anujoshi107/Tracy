from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import seed_benchmark
from app.database import Base
from app.evaluation import evaluator
from app.evaluation.test_cases import TEST_CASES
from app.models import KnowledgeBase, User
from app.schemas import EvidenceChunk
from app.services import retrieval_service


def _sqlite_session_factory():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        bind=engine,
        tables=[User.__table__, KnowledgeBase.__table__],
    )
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _chunk(source: str, score: float) -> EvidenceChunk:
    return EvidenceChunk(
        evidence_id="E1",
        chunk_id=f"c-{source}",
        source=source,
        service="test",
        document_type="log",
        start_line=1,
        end_line=10,
        score=score,
        text="sample evidence",
    )


def test_reciprocal_rank():
    assert evaluator.reciprocal_rank(["a.log", "b.log", "c.log"], ["b.log"]) == 0.5
    assert evaluator.reciprocal_rank(["a.log"], ["missing.log"]) == 0.0


def test_preserves_all_18_scenarios():
    assert len(TEST_CASES) == 18
    assert sum(1 for c in TEST_CASES if not c.get("should_abstain")) == 14
    assert sum(1 for c in TEST_CASES if c.get("should_abstain")) == 4


def test_run_retrieval_evaluation_enforces_ownership():
    SessionLocal = _sqlite_session_factory()
    with SessionLocal() as db:
        owner = User(auth_id="owner", email="owner@example.com")
        other = User(auth_id="other", email="other@example.com")
        db.add_all([owner, other])
        db.flush()
        kb = KnowledgeBase(user_id=owner.id, name="Owner KB")
        db.add(kb)
        db.commit()

        with pytest.raises(ValueError, match="Knowledge base not found or access denied"):
            evaluator.run_retrieval_evaluation(
                db=db,
                knowledge_base_id=kb.id,
                user_id=other.id,
            )


def test_run_retrieval_evaluation_computes_metrics_and_passes_ids(monkeypatch):
    SessionLocal = _sqlite_session_factory()
    with SessionLocal() as db:
        owner = User(auth_id="owner", email="owner@example.com")
        db.add(owner)
        db.flush()
        kb = KnowledgeBase(user_id=owner.id, name="Benchmark KB")
        db.add(kb)
        db.commit()
        owner_id = owner.id
        kb_id = kb.id

        calls = []

        def fake_retrieve(db, query, *, knowledge_base_id, user_id, top_k=None, service=None):
            calls.append((knowledge_base_id, user_id, top_k))
            case = next(c for c in TEST_CASES if c["question"] == query)
            if case.get("should_abstain"):
                return [_chunk("unrelated.log", 0.15)]
            if case["id"] == "R01":
                # Rank 2 hit (RR = 0.5, Hit@1 = False, Hit@3 = True)
                return [_chunk("other.log", 0.7), _chunk(case["expected_sources"][0], 0.6)]
            return [_chunk(case["expected_sources"][0], 0.8)]

        monkeypatch.setattr(retrieval_service, "retrieve_evidence", fake_retrieve)

        response = evaluator.run_retrieval_evaluation(
            db=db,
            knowledge_base_id=kb_id,
            user_id=owner_id,
        )

        assert len(calls) == 18
        assert all(call == (kb_id, owner_id, 5) for call in calls)
        assert response.metrics.answerable_cases == 14
        assert response.metrics.abstention_cases == 4
        assert response.metrics.hit_at_1 == round(13 / 14, 4)
        assert response.metrics.hit_at_3 == 1.0
        assert response.metrics.mrr == round((13.0 + 0.5) / 14, 4)
        assert response.metrics.abstention_accuracy == 1.0
        assert response.metrics.overall_pass_rate == 1.0


def test_seed_benchmark_verifies_owner_mismatch_and_handles_duplicates(tmp_path, monkeypatch):
    SessionLocal = _sqlite_session_factory()
    sample_file = tmp_path / "payment_api.log"
    sample_file.write_text("ERROR 503 db timeout", encoding="utf-8")

    with SessionLocal() as db:
        owner = User(auth_id="owner", email="owner@example.com")
        other = User(auth_id="other", email="other@example.com")
        db.add_all([owner, other])
        db.flush()
        kb = KnowledgeBase(user_id=owner.id, name="Owner KB")
        db.add(kb)
        db.commit()

        # Mismatched owner + KB must fail safely.
        with pytest.raises(ValueError, match="does not belong to the specified user"):
            seed_benchmark._resolve_target_context(
                db,
                knowledge_base_id=kb.id,
                auth_id="other",
            )

        # Simulate duplicate on second run.
        mock_ingest = MagicMock(
            side_effect=[
                SimpleNamespace(service="payment", document_type="log", chunk_count=2),
                ValueError("This document already exists in the knowledge base"),
            ]
        )
        monkeypatch.setattr(seed_benchmark, "ingest_document", mock_ingest)

        first = seed_benchmark.seed_benchmark_corpus(
            db,
            sample_dir=tmp_path,
            knowledge_base_id=kb.id,
        )
        second = seed_benchmark.seed_benchmark_corpus(
            db,
            sample_dir=tmp_path,
            knowledge_base_id=kb.id,
        )

        assert first.indexed == 1
        assert first.skipped_duplicates == 0
        assert first.chunks_indexed == 2
        assert second.indexed == 0
        assert second.skipped_duplicates == 1
