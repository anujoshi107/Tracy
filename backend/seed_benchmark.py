"""Seed Tracy's controlled 18-scenario retrieval benchmark corpus into PostgreSQL.

Examples:
    # Seed into an isolated dedicated benchmark user + knowledge base (default;
    # never touches existing dev or Clerk user data):
    python seed_benchmark.py

    # Seed into a specific Clerk user's benchmark knowledge base:
    python seed_benchmark.py --auth-id user_xxxxxxxxx

    # Seed into an existing knowledge base by UUID (verifying owner if provided):
    python seed_benchmark.py --knowledge-base-id <kb-uuid>

    # Also run the 18-scenario evaluation immediately after seeding:
    python seed_benchmark.py --evaluate
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import SAMPLE_DATA_DIR
from app.database import SessionLocal
from app.evaluation.evaluator import run_retrieval_evaluation
from app.models import KnowledgeBase, User
from app.services.document_processor import find_supported_files
from app.services.ingestion_service import ingest_document

DEFAULT_BENCHMARK_AUTH_ID = "tracy-benchmark"
DEFAULT_BENCHMARK_EMAIL = "tracy-benchmark@example.invalid"
DEFAULT_BENCHMARK_KB_NAME = "Tracy Retrieval Benchmark"
DEFAULT_BENCHMARK_KB_DESCRIPTION = (
    "Controlled 14-document corpus for Tracy's 18-scenario retrieval benchmark."
)


@dataclass(frozen=True)
class SeedSummary:
    user_id: UUID
    knowledge_base_id: UUID
    knowledge_base_name: str
    files_found: int
    indexed: int
    skipped_duplicates: int
    failed: int
    chunks_indexed: int


def _resolve_target_context(
    db: Session,
    *,
    knowledge_base_id: UUID | None = None,
    user_id: UUID | None = None,
    auth_id: str | None = None,
    email: str | None = None,
    kb_name: str = DEFAULT_BENCHMARK_KB_NAME,
) -> tuple[User, KnowledgeBase]:
    """Resolve (or create) the target user and benchmark knowledge base."""
    explicit_user_filters = [
        ("user_id", user_id),
        ("auth_id", auth_id),
        ("email", email),
    ]
    provided = [(k, v) for k, v in explicit_user_filters if v is not None]
    if len(provided) > 1:
        raise ValueError("Specify only one of --user-id, --auth-id, or --email")

    resolved_user: User | None = None
    if user_id is not None:
        resolved_user = db.get(User, user_id)
        if resolved_user is None:
            raise ValueError(f"User not found for id={user_id}")
    elif auth_id is not None:
        resolved_user = db.scalar(select(User).where(User.auth_id == auth_id))
        if resolved_user is None:
            raise ValueError(f"User not found for auth_id={auth_id}")
    elif email is not None:
        resolved_user = db.scalar(select(User).where(User.email == email.strip().lower()))
        if resolved_user is None:
            raise ValueError(f"User not found for email={email}")

    if knowledge_base_id is not None:
        kb = db.get(KnowledgeBase, knowledge_base_id)
        if kb is None:
            raise ValueError(f"Knowledge base not found: {knowledge_base_id}")
        if resolved_user is not None and kb.user_id != resolved_user.id:
            raise ValueError(
                "Knowledge base does not belong to the specified user"
            )
        owner = resolved_user or db.get(User, kb.user_id)
        if owner is None:
            raise ValueError("Owner user record for knowledge base not found")
        return owner, kb

    # No explicit KB specified: use existing target user, or isolate into the
    # dedicated benchmark user so real user/dev data is never touched.
    if resolved_user is None:
        resolved_user = db.scalar(
            select(User).where(User.auth_id == DEFAULT_BENCHMARK_AUTH_ID)
        )
        if resolved_user is None:
            resolved_user = User(
                auth_id=DEFAULT_BENCHMARK_AUTH_ID,
                email=DEFAULT_BENCHMARK_EMAIL,
            )
            db.add(resolved_user)
            db.flush()

    kb = db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.user_id == resolved_user.id,
            KnowledgeBase.name == kb_name,
        )
    )
    if kb is None:
        kb = KnowledgeBase(
            user_id=resolved_user.id,
            name=kb_name,
            description=DEFAULT_BENCHMARK_KB_DESCRIPTION,
        )
        db.add(kb)
        db.flush()

    db.commit()
    db.refresh(resolved_user)
    db.refresh(kb)
    return resolved_user, kb


def seed_benchmark_corpus(
    db: Session,
    *,
    sample_dir: Path = SAMPLE_DATA_DIR,
    knowledge_base_id: UUID | None = None,
    user_id: UUID | None = None,
    auth_id: str | None = None,
    email: str | None = None,
    kb_name: str = DEFAULT_BENCHMARK_KB_NAME,
) -> SeedSummary:
    """Idempotently ingest all sample_data benchmark files into PostgreSQL."""
    files = find_supported_files(sample_dir)
    if not files:
        raise ValueError(f"No supported benchmark files found in {sample_dir}")

    owner, kb = _resolve_target_context(
        db,
        knowledge_base_id=knowledge_base_id,
        user_id=user_id,
        auth_id=auth_id,
        email=email,
        kb_name=kb_name,
    )
    owner_id = owner.id
    kb_id = kb.id
    resolved_kb_name = kb.name
    # End read transaction before file processing and embedding generation.
    db.rollback()

    indexed = 0
    skipped = 0
    failed = 0
    total_chunks = 0

    for path in files:
        try:
            document = ingest_document(
                db=db,
                source_path=path,
                original_filename=path.name,
                knowledge_base_id=kb_id,
                user_id=owner_id,
            )
            indexed += 1
            total_chunks += document.chunk_count
            print(f"[INDEXED]   {path.name} ({document.service}/{document.document_type}, {document.chunk_count} chunks)")
        except ValueError as exc:
            if "already exists" in str(exc).lower():
                skipped += 1
                print(f"[DUPLICATE] {path.name} (already indexed)")
            else:
                failed += 1
                print(f"[FAILED]    {path.name}: {exc}")
        except Exception as exc:
            db.rollback()
            failed += 1
            print(f"[FAILED]    {path.name}: {exc}")

    return SeedSummary(
        user_id=owner_id,
        knowledge_base_id=kb_id,
        knowledge_base_name=resolved_kb_name,
        files_found=len(files),
        indexed=indexed,
        skipped_duplicates=skipped,
        failed=failed,
        chunks_indexed=total_chunks,
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Seed Tracy's controlled retrieval benchmark corpus into PostgreSQL."
    )
    parser.add_argument(
        "--knowledge-base-id",
        type=UUID,
        default=None,
        help="Seed into an existing knowledge base UUID.",
    )
    parser.add_argument(
        "--user-id",
        type=UUID,
        default=None,
        help="Target existing internal user UUID.",
    )
    parser.add_argument(
        "--auth-id",
        type=str,
        default=None,
        help="Target existing user by Clerk auth_id (e.g., user_xxxxx).",
    )
    parser.add_argument(
        "--email",
        type=str,
        default=None,
        help="Target existing user by email address.",
    )
    parser.add_argument(
        "--kb-name",
        type=str,
        default=DEFAULT_BENCHMARK_KB_NAME,
        help=f"Knowledge base name when creating/reusing (default: '{DEFAULT_BENCHMARK_KB_NAME}').",
    )
    parser.add_argument(
        "--evaluate",
        action="store_true",
        help="Run the 18-scenario retrieval evaluation after seeding.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    db = SessionLocal()
    try:
        summary = seed_benchmark_corpus(
            db,
            knowledge_base_id=args.knowledge_base_id,
            user_id=args.user_id,
            auth_id=args.auth_id,
            email=args.email,
            kb_name=args.kb_name,
        )

        print("\nBenchmark seed summary:")
        print(f"  USER_ID={summary.user_id}")
        print(f"  KNOWLEDGE_BASE_ID={summary.knowledge_base_id}")
        print(f"  KNOWLEDGE_BASE_NAME={summary.knowledge_base_name}")
        print(f"  FILES_FOUND={summary.files_found}")
        print(f"  INDEXED={summary.indexed}")
        print(f"  SKIPPED_DUPLICATES={summary.skipped_duplicates}")
        print(f"  FAILED={summary.failed}")
        print(f"  NEW_CHUNKS_INDEXED={summary.chunks_indexed}")

        if args.evaluate:
            print("\nRunning 18-scenario retrieval evaluation...")
            report = run_retrieval_evaluation(
                db=db,
                knowledge_base_id=summary.knowledge_base_id,
                user_id=summary.user_id,
            )
            m = report.metrics
            print(f"  ANSWERABLE_CASES={m.answerable_cases}")
            print(f"  ABSTENTION_CASES={m.abstention_cases}")
            print(f"  HIT_AT_1={m.hit_at_1:.4f} ({m.hit_at_1 * 100:.1f}%)")
            print(f"  HIT_AT_3={m.hit_at_3:.4f} ({m.hit_at_3 * 100:.1f}%)")
            print(f"  MRR={m.mrr:.4f}")
            print(f"  ABSTENTION_ACCURACY={m.abstention_accuracy:.4f} ({m.abstention_accuracy * 100:.1f}%)")
            print(f"  OVERALL_PASS_RATE={m.overall_pass_rate:.4f} ({m.overall_pass_rate * 100:.1f}%)")
            for item in report.results:
                status = "PASS" if item.passed else "FAIL"
                if item.should_abstain:
                    detail = f"abstained={item.abstained}"
                else:
                    detail = (
                        f"hit@1={item.hit_at_1} hit@3={item.hit_at_3} "
                        f"rr={item.reciprocal_rank} abstained={item.abstained} "
                        f"top3={item.retrieved_sources[:3]}"
                    )
                print(f"  [{status}] {item.id}: {detail}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
