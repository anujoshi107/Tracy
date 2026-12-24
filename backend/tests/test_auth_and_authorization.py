from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import UUID, uuid4

from clerk_backend_api.security import (
    TokenVerificationError,
    TokenVerificationErrorReason,
)
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import auth, config, main
from app.database import Base, get_db
from app.evaluation.test_cases import TEST_CASES
from app.models import Document, KnowledgeBase, User
from app.schemas import EvidenceChunk, RCAReport
from app.services import ingestion_service

TEST_ISSUER = "https://clerk.example.test"
TEST_AZP = "http://localhost:5173"


def _generate_rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return private_pem, public_pem


def _sign_clerk_token(
    private_pem: bytes,
    *,
    sub: str = "user_test_a",
    iss: str = TEST_ISSUER,
    azp: str = TEST_AZP,
    exp_delta: timedelta = timedelta(minutes=10),
    nbf_delta: timedelta = timedelta(seconds=-5),
    alg: str = "RS256",
    cat: str = "cl_B7d4PD111AAA",
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "iss": iss,
        "azp": azp,
        "iat": int(now.timestamp()),
        "nbf": int((now + nbf_delta).timestamp()),
        "exp": int((now + exp_delta).timestamp()),
    }
    return jwt.encode(payload, private_pem, algorithm=alg, headers={"cat": cat})


def _fake_clerk_user(email: str, *, status: str = "verified"):
    return SimpleNamespace(
        primary_email_address_id="idn_primary",
        email_addresses=[
            SimpleNamespace(
                id="idn_primary",
                email_address=email,
                verification=SimpleNamespace(status=status),
            )
        ],
    )


def _sqlite_session_factory():
    """Create an in-memory SQLite DB with User & KnowledgeBase tables for auth tests."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # Create only tables compatible with SQLite (DocumentChunk uses pgvector Vector(384)).
    Base.metadata.create_all(
        bind=engine,
        tables=[User.__table__, KnowledgeBase.__table__, Document.__table__],
    )
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture
def auth_env(monkeypatch):
    private_pem, public_pem = _generate_rsa_keypair()
    monkeypatch.setattr(config, "CLERK_SECRET_KEY", "sk_test_mock")
    monkeypatch.setattr(config, "CLERK_JWT_KEY", public_pem)
    monkeypatch.setattr(config, "CLERK_ISSUER", TEST_ISSUER)
    monkeypatch.setattr(config, "CLERK_AUTHORIZED_PARTIES", [TEST_AZP])
    monkeypatch.setattr(config, "CLERK_AUDIENCE", None)
    monkeypatch.setattr(config, "CLERK_CLOCK_SKEW_MS", 5000)

    clerk_users = {
        "user_a": _fake_clerk_user("alice@example.com"),
        "user_b": _fake_clerk_user("bob@example.com"),
        "user_unverified": _fake_clerk_user("unverified@example.com", status="unverified"),
    }
    fake_client = MagicMock()
    fake_client.users.get.side_effect = lambda user_id: clerk_users[user_id]
    monkeypatch.setattr(auth, "get_clerk_client", lambda: fake_client)

    return SimpleNamespace(
        private_pem=private_pem,
        public_pem=public_pem,
        clerk_client=fake_client,
        clerk_users=clerk_users,
    )


@pytest.fixture
def test_client(auth_env):
    SessionLocal = _sqlite_session_factory()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(main.app) as client:
            yield client, SessionLocal, auth_env
    finally:
        main.app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Public & disabled endpoints
# ---------------------------------------------------------------------------

def test_root_and_health_remain_public(test_client):
    client, _, _ = test_client
    root = client.get("/")
    assert root.status_code == 200
    assert "user" not in root.json()

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert "user" not in health.json()


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/knowledge/reindex"),
    ],
)
def test_pending_endpoints_remain_disabled(test_client, method, path):
    client, _, _ = test_client
    response = client.request(method, path)
    assert response.status_code == 503


# ---------------------------------------------------------------------------
# Authentication tests (real RS256 verification via clerk-backend-api + jwt_key)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("GET", "/api/knowledge-bases", {}),
        ("POST", "/api/knowledge-bases", {"json": {"name": "Prod KB"}}),
        ("GET", f"/api/knowledge/stats?knowledge_base_id={uuid4()}", {}),
        ("GET", f"/api/evaluation/retrieval?knowledge_base_id={uuid4()}", {}),
        ("GET", f"/evaluate?knowledge_base_id={uuid4()}", {}),
        (
            "POST",
            "/api/knowledge/upload",
            {
                "data": {"knowledge_base_id": str(uuid4())},
                "files": {"file": ("app.log", b"error log", "text/plain")},
            },
        ),
        (
            "POST",
            "/api/incidents/analyze",
            {"json": {"knowledge_base_id": str(uuid4()), "question": "Why did payments fail?"}},
        ),
        (
            "POST",
            "/incident-intelligence",
            {"json": {"knowledge_base_id": str(uuid4()), "question": "Why did payments fail?"}},
        ),
    ],
)
def test_unauthenticated_requests_are_rejected(test_client, method, path, kwargs):
    client, _, _ = test_client
    response = client.request(method, path, **kwargs)
    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"


def test_invalid_scheme_is_rejected(test_client):
    client, _, _ = test_client
    response = client.get(
        "/api/knowledge-bases",
        headers={"Authorization": "Basic dXNlcjpwYXNz"},
    )
    assert response.status_code == 401


def test_invalid_token_signature_is_rejected(test_client):
    client, _, _ = test_client
    attacker_private_pem, _ = _generate_rsa_keypair()
    forged_token = _sign_clerk_token(attacker_private_pem, sub="user_a")

    response = client.get(
        "/api/knowledge-bases",
        headers={"Authorization": f"Bearer {forged_token}"},
    )
    assert response.status_code == 401


def test_expired_token_is_rejected(test_client):
    client, _, env = test_client
    expired_token = _sign_clerk_token(
        env.private_pem,
        sub="user_a",
        exp_delta=timedelta(minutes=-5),
    )

    response = client.get(
        "/api/knowledge-bases",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401


def test_untrusted_issuer_is_rejected(test_client):
    client, _, env = test_client
    bad_issuer_token = _sign_clerk_token(
        env.private_pem,
        sub="user_a",
        iss="https://evil.example.test",
    )

    response = client.get(
        "/api/knowledge-bases",
        headers={"Authorization": f"Bearer {bad_issuer_token}"},
    )
    assert response.status_code == 401
    assert "issuer" in response.json()["detail"].lower()


def test_unauthorized_party_is_rejected(test_client):
    client, _, env = test_client
    bad_azp_token = _sign_clerk_token(
        env.private_pem,
        sub="user_a",
        azp="https://attacker.example.com",
    )

    response = client.get(
        "/api/knowledge-bases",
        headers={"Authorization": f"Bearer {bad_azp_token}"},
    )
    assert response.status_code == 401


def test_non_session_token_is_rejected(test_client):
    client, _, _ = test_client
    response = client.get(
        "/api/knowledge-bases",
        headers={"Authorization": "Bearer ak_fake_api_key_token"},
    )
    assert response.status_code == 401


def test_jwk_server_error_returns_503(test_client, monkeypatch):
    client, _, _ = test_client

    def fail_jwk(*args, **kwargs):
        raise TokenVerificationError(TokenVerificationErrorReason.JWK_FAILED_TO_LOAD)

    monkeypatch.setattr(auth, "verify_token", fail_jwk)

    response = client.get(
        "/api/knowledge-bases",
        headers={"Authorization": "Bearer fake.jwt.token"},
    )
    assert response.status_code == 503


def test_valid_token_syncs_user_once_and_reuses_uuid(test_client):
    client, SessionLocal, env = test_client
    token = _sign_clerk_token(env.private_pem, sub="user_a")
    headers = {"Authorization": f"Bearer {token}"}

    first = client.get("/api/knowledge-bases", headers=headers)
    assert first.status_code == 200
    assert first.json() == []
    assert env.clerk_client.users.get.call_count == 1

    second = client.get("/api/knowledge-bases", headers=headers)
    assert second.status_code == 200
    # Repeat request must reuse the DB row without hitting Clerk API again.
    assert env.clerk_client.users.get.call_count == 1

    with SessionLocal() as db:
        users = db.query(User).all()
        assert len(users) == 1
        assert users[0].auth_id == "user_a"
        assert users[0].email == "alice@example.com"
        assert isinstance(users[0].id, UUID)
        assert str(users[0].id) != "user_a"


def test_unverified_primary_email_is_rejected(test_client):
    client, SessionLocal, env = test_client
    token = _sign_clerk_token(env.private_pem, sub="user_unverified")

    response = client.get(
        "/api/knowledge-bases",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    with SessionLocal() as db:
        assert db.query(User).count() == 0


def test_email_conflict_does_not_auto_link_unrelated_user(test_client):
    client, SessionLocal, env = test_client
    # Pre-seed an unrelated user (e.g., local dev account) with alice's email.
    with SessionLocal() as db:
        db.add(User(auth_id="tracy-local-dev", email="alice@example.com"))
        db.commit()

    token = _sign_clerk_token(env.private_pem, sub="user_a")
    response = client.get(
        "/api/knowledge-bases",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 409

    with SessionLocal() as db:
        users = db.query(User).all()
        assert len(users) == 1
        assert users[0].auth_id == "tracy-local-dev"


def test_concurrent_user_sync_handles_integrity_race(monkeypatch):
    SessionLocal = _sqlite_session_factory()
    monkeypatch.setattr(auth, "fetch_clerk_user_email", lambda _: "race@example.com")

    with SessionLocal() as db:
        existing_after_race = User(auth_id="user_race", email="race@example.com")
        # Simulate another worker committing the row between our SELECT and COMMIT.
        original_commit = db.commit

        def raced_commit():
            with SessionLocal() as other_db:
                other_db.add(User(auth_id="user_race", email="race@example.com"))
                other_db.commit()
            raise IntegrityError("INSERT", {}, Exception("unique violation"))

        monkeypatch.setattr(db, "commit", raced_commit)
        user = auth.sync_clerk_user(db, clerk_user_id=existing_after_race.auth_id)
        monkeypatch.setattr(db, "commit", original_commit)

        assert user.auth_id == "user_race"
        assert db.query(User).count() == 1


# ---------------------------------------------------------------------------
# Multi-user knowledge base isolation & endpoint authorization tests
# ---------------------------------------------------------------------------

def test_user_can_create_kb_and_other_user_cannot_access_it(test_client, monkeypatch, tmp_path):
    client, _, env = test_client
    token_a = _sign_clerk_token(env.private_pem, sub="user_a")
    token_b = _sign_clerk_token(env.private_pem, sub="user_b")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A creates a knowledge base.
    created = client.post(
        "/api/knowledge-bases",
        json={"name": "Alice Production KB", "description": "Primary runbooks"},
        headers=headers_a,
    )
    assert created.status_code == 201
    kb_a_id = created.json()["id"]

    # User A sees their KB; User B does NOT.
    assert [kb["id"] for kb in client.get("/api/knowledge-bases", headers=headers_a).json()] == [kb_a_id]
    assert client.get("/api/knowledge-bases", headers=headers_b).json() == []

    # Track side effects to verify authorization runs BEFORE disk writes / embeddings / LLM.
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    ingest_mock = MagicMock()
    retrieve_mock = MagicMock()
    analyze_mock = MagicMock()
    monkeypatch.setattr(main, "ingest_document", ingest_mock)
    monkeypatch.setattr(main, "retrieve_evidence", retrieve_mock)
    monkeypatch.setattr(main, "analyze_incident", analyze_mock)

    # User B cannot read User A's knowledge base stats.
    stats_b = client.get(
        f"/api/knowledge/stats?knowledge_base_id={kb_a_id}",
        headers=headers_b,
    )
    assert stats_b.status_code == 404

    # User B cannot upload to User A's KB, and no file is written.
    upload_b = client.post(
        "/api/knowledge/upload",
        data={"knowledge_base_id": kb_a_id},
        files={"file": ("secret.log", b"boom", "text/plain")},
        headers=headers_b,
    )
    assert upload_b.status_code == 404
    assert list(tmp_path.rglob("*")) == []
    ingest_mock.assert_not_called()

    # User B cannot analyze incidents against User A's KB (main or legacy alias).
    for endpoint in ("/api/incidents/analyze", "/incident-intelligence"):
        analyze_b = client.post(
            endpoint,
            json={"knowledge_base_id": kb_a_id, "question": "What caused the outage?"},
            headers=headers_b,
        )
        assert analyze_b.status_code == 404
    retrieve_mock.assert_not_called()
    analyze_mock.assert_not_called()

    # User B cannot run retrieval evaluation against User A's KB (main or legacy alias).
    eval_mock = MagicMock()
    monkeypatch.setattr(main, "run_retrieval_evaluation", eval_mock)
    for endpoint in (
        f"/api/evaluation/retrieval?knowledge_base_id={kb_a_id}",
        f"/evaluate?knowledge_base_id={kb_a_id}",
    ):
        eval_b = client.get(endpoint, headers=headers_b)
        assert eval_b.status_code == 404
    eval_mock.assert_not_called()


def test_authorized_upload_and_duplicate_detection(test_client, monkeypatch, tmp_path):
    client, SessionLocal, env = test_client
    token_a = _sign_clerk_token(env.private_pem, sub="user_a")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    kb_a_id = client.post(
        "/api/knowledge-bases",
        json={"name": "Alice KB"},
        headers=headers_a,
    ).json()["id"]

    with SessionLocal() as db:
        alice = db.query(User).filter_by(auth_id="user_a").one()
        alice_uuid = alice.id

    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)

    captured = {}

    def fake_ingest_document(db, *, source_path, original_filename, knowledge_base_id, user_id, service, document_type):
        captured["knowledge_base_id"] = knowledge_base_id
        captured["user_id"] = user_id
        captured["original_filename"] = original_filename
        captured["exists"] = source_path.is_file()
        return SimpleNamespace(
            filename=original_filename,
            service=service or "payment",
            document_type=document_type or "log",
            chunk_count=3,
        )

    monkeypatch.setattr(main, "ingest_document", fake_ingest_document)

    upload = client.post(
        "/api/knowledge/upload",
        data={"knowledge_base_id": kb_a_id, "service": "payment", "document_type": "log"},
        files={"file": ("payment.log", b"ERROR 503 db timeout", "text/plain")},
        headers=headers_a,
    )
    assert upload.status_code == 200
    assert upload.json()["chunks_indexed"] == 3
    assert str(captured["knowledge_base_id"]) == kb_a_id
    assert captured["user_id"] == alice_uuid
    assert captured["exists"] is True

    # Duplicate upload error returns 400 and cleans up temporary file.
    def fake_duplicate(*args, **kwargs):
        raise ValueError("This document already exists in the knowledge base")

    monkeypatch.setattr(main, "ingest_document", fake_duplicate)
    dup = client.post(
        "/api/knowledge/upload",
        data={"knowledge_base_id": kb_a_id},
        files={"file": ("payment.log", b"ERROR 503 db timeout", "text/plain")},
        headers=headers_a,
    )
    assert dup.status_code == 400
    assert "already exists" in dup.json()["detail"].lower()


def test_authorized_analysis_sufficient_and_abstention(test_client, monkeypatch):
    client, _, env = test_client
    token_a = _sign_clerk_token(env.private_pem, sub="user_a")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    kb_a_id = client.post(
        "/api/knowledge-bases",
        json={"name": "Alice KB"},
        headers=headers_a,
    ).json()["id"]

    # Case 1: Sufficient evidence -> Mistral RCA generated.
    strong_evidence = [
        EvidenceChunk(
            evidence_id="E1",
            chunk_id="chunk-1",
            source="database_pool.md",
            service="database",
            document_type="runbook",
            start_line=1,
            end_line=12,
            score=0.82,
            text="Connection pool exhausted caused 503 errors.",
        )
    ]
    monkeypatch.setattr(main, "retrieve_evidence", lambda *args, **kwargs: strong_evidence)
    monkeypatch.setattr(
        main,
        "analyze_incident",
        lambda *args, **kwargs: RCAReport(
            root_cause="Database connection pool exhaustion",
            evidence_ids=["E1"],
            remediation=["Increase pool timeout / fix leak"],
            preventive_actions=["Alert on pool saturation"],
        ),
    )

    ok_res = client.post(
        "/api/incidents/analyze",
        json={"knowledge_base_id": kb_a_id, "question": "Why did payments return 503?"},
        headers=headers_a,
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["abstained"] is False
    assert ok_res.json()["report"]["root_cause"] == "Database connection pool exhaustion"

    # Case 2: Weak evidence -> gate abstains, LLM is NOT called.
    weak_evidence = [
        EvidenceChunk(
            evidence_id="E1",
            chunk_id="chunk-2",
            source="unrelated.log",
            service="catalog",
            document_type="log",
            start_line=1,
            end_line=5,
            score=0.12,
            text="Unrelated startup line.",
        )
    ]
    llm_mock = MagicMock()
    monkeypatch.setattr(main, "retrieve_evidence", lambda *args, **kwargs: weak_evidence)
    monkeypatch.setattr(main, "analyze_incident", llm_mock)

    abstain_res = client.post(
        "/api/incidents/analyze",
        json={"knowledge_base_id": kb_a_id, "question": "What caused a DNS outage?"},
        headers=headers_a,
    )
    assert abstain_res.status_code == 200
    assert abstain_res.json()["abstained"] is True
    assert abstain_res.json()["report"] is None
    llm_mock.assert_not_called()


def test_authorized_stats_endpoint_passes_internal_uuids(test_client, monkeypatch):
    client, SessionLocal, env = test_client
    token_a = _sign_clerk_token(env.private_pem, sub="user_a")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    kb_a_id = client.post(
        "/api/knowledge-bases",
        json={"name": "Stats KB"},
        headers=headers_a,
    ).json()["id"]

    with SessionLocal() as db:
        alice_uuid = db.query(User).filter_by(auth_id="user_a").one().id

    captured = {}

    def fake_stats(db, *, knowledge_base_id, user_id):
        captured["knowledge_base_id"] = knowledge_base_id
        captured["user_id"] = user_id
        return {
            "knowledge_base_id": knowledge_base_id,
            "knowledge_base_name": "Stats KB",
            "chunks": 12,
            "sources": 2,
            "services": 1,
            "document_types": {"log": 2},
            "embedding_model": config.EMBEDDING_MODEL,
        }

    monkeypatch.setattr(main, "get_knowledge_stats", fake_stats)

    res = client.get(
        f"/api/knowledge/stats?knowledge_base_id={kb_a_id}",
        headers=headers_a,
    )
    assert res.status_code == 200
    assert res.json()["chunks"] == 12
    assert str(captured["knowledge_base_id"]) == kb_a_id
    assert captured["user_id"] == alice_uuid


def test_ingestion_service_rejects_missing_ownership(tmp_path):
    """Defense in depth: ingestion_service rejects wrong user_id before embedding."""
    SessionLocal = _sqlite_session_factory()
    file_path = tmp_path / "incident.log"
    file_path.write_text("database pool exhausted", encoding="utf-8")

    with SessionLocal() as db:
        owner = User(auth_id="owner_1", email="owner@example.com")
        other = User(auth_id="other_1", email="other@example.com")
        db.add_all([owner, other])
        db.flush()
        kb = KnowledgeBase(user_id=owner.id, name="Owner KB")
        db.add(kb)
        db.commit()

        with pytest.raises(ValueError, match="Knowledge base not found or access denied"):
            ingestion_service.ingest_document(
                db=db,
                source_path=file_path,
                original_filename="incident.log",
                knowledge_base_id=kb.id,
                user_id=other.id,
            )


def test_evaluation_rejects_incomplete_or_unrelated_kb_and_allows_complete_kb(test_client, monkeypatch):
    client, SessionLocal, env = test_client
    token_a = _sign_clerk_token(env.private_pem, sub="user_a")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    kb_a_id = client.post(
        "/api/knowledge-bases",
        json={"name": "Incomplete KB"},
        headers=headers_a,
    ).json()["id"]

    eval_mock = MagicMock(
        return_value={
            "metrics": {
                "answerable_cases": 14,
                "abstention_cases": 4,
                "hit_at_1": 0.0,
                "hit_at_3": 0.0,
                "mrr": 0.0,
                "abstention_accuracy": 0.0,
                "overall_pass_rate": 0.0,
            },
            "results": [],
        }
    )
    monkeypatch.setattr(main, "run_retrieval_evaluation", eval_mock)

    # Empty KB -> 400
    for endpoint in (
        f"/api/evaluation/retrieval?knowledge_base_id={kb_a_id}",
        f"/evaluate?knowledge_base_id={kb_a_id}",
    ):
        empty_res = client.get(endpoint, headers=headers_a)
        assert empty_res.status_code == 400
        assert "complete benchmark dataset" in empty_res.json()["detail"].lower()
    eval_mock.assert_not_called()

    # Partial/unrelated KB with only 1 indexed doc -> 400
    with SessionLocal() as db:
        db.add(
            Document(
                knowledge_base_id=UUID(kb_a_id),
                filename="payment_api.log",
                storage_path="/tmp/payment_api.log",
                content_hash="a" * 64,
                chunk_count=2,
                status="indexed",
            )
        )
        db.commit()

    partial_res = client.get(
        f"/api/evaluation/retrieval?knowledge_base_id={kb_a_id}",
        headers=headers_a,
    )
    assert partial_res.status_code == 400
    assert "payment_api.log" not in partial_res.json()["detail"]
    assert "database_pool.md" in partial_res.json()["detail"]
    eval_mock.assert_not_called()

    # Add remaining required sources, leaving one failed/empty -> still 400
    required = sorted(
        {src for case in TEST_CASES for src in case.get("expected_sources", [])}
    )
    with SessionLocal() as db:
        for idx, name in enumerate(required):
            if name == "payment_api.log":
                continue
            status_value = "failed" if idx == len(required) - 1 else "indexed"
            chunks = 0 if status_value == "failed" else 1
            db.add(
                Document(
                    knowledge_base_id=UUID(kb_a_id),
                    filename=name,
                    storage_path=f"/tmp/{name}",
                    content_hash=f"{idx:064x}",
                    chunk_count=chunks,
                    status=status_value,
                )
            )
        db.commit()

    failed_doc_res = client.get(
        f"/api/evaluation/retrieval?knowledge_base_id={kb_a_id}",
        headers=headers_a,
    )
    assert failed_doc_res.status_code == 400
    assert required[-1] in failed_doc_res.json()["detail"]
    eval_mock.assert_not_called()

    # Mark last doc indexed with chunk_count=1 -> now allowed!
    with SessionLocal() as db:
        doc = db.query(Document).filter_by(filename=required[-1]).one()
        doc.status = "indexed"
        doc.chunk_count = 1
        db.commit()

    ok_res = client.get(
        f"/api/evaluation/retrieval?knowledge_base_id={kb_a_id}",
        headers=headers_a,
    )
    assert ok_res.status_code == 200
    eval_mock.assert_called_once()
