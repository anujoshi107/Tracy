from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

from clerk_backend_api import Clerk
from clerk_backend_api.models import ClerkBaseError
from clerk_backend_api.security import (
    TokenVerificationError,
    TokenVerificationErrorReason,
    VerifyTokenOptions,
    verify_token,
)
from clerk_backend_api.security.machine import TokenType, get_token_type
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.models import User

logger = logging.getLogger(__name__)

# auto_error=False lets us return consistent 401 responses with WWW-Authenticate
# while also exposing a Bearer Authorize button in Swagger UI (/docs).
bearer_scheme = HTTPBearer(auto_error=False)

_SERVER_ERROR_REASONS = {
    TokenVerificationErrorReason.JWK_FAILED_TO_LOAD,
    TokenVerificationErrorReason.JWK_REMOTE_INVALID,
    TokenVerificationErrorReason.JWK_FAILED_TO_RESOLVE,
    TokenVerificationErrorReason.SECRET_KEY_MISSING,
    TokenVerificationErrorReason.SERVER_ERROR,
}


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


@lru_cache(maxsize=1)
def _build_clerk_client(secret_key: str) -> Clerk:
    return Clerk(bearer_auth=secret_key)


def get_clerk_client() -> Clerk:
    if not config.CLERK_SECRET_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Clerk authentication is not configured",
        )
    return _build_clerk_client(config.CLERK_SECRET_KEY)


def verify_clerk_token(token: str) -> dict[str, Any]:
    """Cryptographically verify a Clerk session token and validate core claims.

    Uses the official Clerk Python SDK (clerk-backend-api) to verify signature
    (networklessly via CLERK_JWT_KEY if set, otherwise via Clerk JWKS fetched
    using CLERK_SECRET_KEY), allowed asymmetric algorithms, exp/nbf/iat/sub,
    optional audience, and optional authorized parties (azp).

    Because clerk-backend-api's verify_token disables issuer verification
    internally, this function explicitly checks the verified `iss` claim
    against the configured CLERK_ISSUER.
    """
    if not config.CLERK_SECRET_KEY and not config.CLERK_JWT_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Clerk authentication is not configured",
        )

    if not config.CLERK_ISSUER:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Clerk issuer is not configured",
        )

    # Reject API keys, OAuth tokens, and M2M tokens — Tracy expects user sessions.
    if get_token_type(token) != TokenType.SESSION_TOKEN:
        raise _unauthorized("Invalid token type")

    options = VerifyTokenOptions(
        secret_key=config.CLERK_SECRET_KEY or None,
        jwt_key=config.CLERK_JWT_KEY or None,
        authorized_parties=config.CLERK_AUTHORIZED_PARTIES,
        audience=config.CLERK_AUDIENCE,
        clock_skew_in_ms=config.CLERK_CLOCK_SKEW_MS,
    )

    try:
        payload = verify_token(token, options)
    except TokenVerificationError as exc:
        if exc.reason in _SERVER_ERROR_REASONS:
            logger.error("Clerk token verification backend error: %s", exc.reason)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication verification service unavailable",
            ) from exc

        logger.warning("Clerk token verification failed: %s", exc.reason)
        raise _unauthorized("Invalid or expired authentication token") from exc
    except Exception as exc:
        logger.warning("Unexpected token verification error: %s", type(exc).__name__)
        raise _unauthorized("Invalid authentication token") from exc

    # Explicitly enforce expected issuer (clerk-backend-api sets verify_iss=False).
    token_issuer = str(payload.get("iss") or "").strip().rstrip("/")
    expected_issuer = config.CLERK_ISSUER.strip().rstrip("/")
    if not token_issuer or token_issuer != expected_issuer:
        logger.warning("Rejected token with untrusted issuer")
        raise _unauthorized("Untrusted token issuer")

    clerk_user_id = payload.get("sub")
    if not isinstance(clerk_user_id, str) or not clerk_user_id.strip():
        raise _unauthorized("Token is missing a valid subject claim")

    return payload


def fetch_clerk_user_email(clerk_user_id: str) -> str:
    """Retrieve the authenticated user's verified primary email from Clerk."""
    client = get_clerk_client()

    try:
        clerk_user = client.users.get(user_id=clerk_user_id)
    except ClerkBaseError as exc:
        logger.error("Clerk user lookup failed with API error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to retrieve user profile from authentication provider",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error fetching Clerk user profile")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to retrieve user profile from authentication provider",
        ) from exc

    email_addresses = getattr(clerk_user, "email_addresses", None) or []
    primary_id = getattr(clerk_user, "primary_email_address_id", None)

    primary_entry = None
    if primary_id:
        for entry in email_addresses:
            if getattr(entry, "id", None) == primary_id:
                primary_entry = entry
                break

    if primary_entry is None:
        # Fallback to first verified email address only if primary ID was absent.
        for entry in email_addresses:
            verification = getattr(entry, "verification", None)
            if getattr(verification, "status", None) == "verified":
                primary_entry = entry
                break

    if primary_entry is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A verified primary email address is required",
        )

    verification = getattr(primary_entry, "verification", None)
    if verification is not None and getattr(verification, "status", None) != "verified":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A verified primary email address is required",
        )

    email = str(getattr(primary_entry, "email_address", "") or "").strip().lower()
    if not email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A verified primary email address is required",
        )

    return email


def sync_clerk_user(db: Session, *, clerk_user_id: str) -> User:
    """Find or safely create the PostgreSQL User row for a verified Clerk user.

    Matching is strictly by User.auth_id (Clerk user ID). Accounts are never
    merged or linked automatically by email address alone.
    """
    existing = db.scalar(select(User).where(User.auth_id == clerk_user_id))
    if existing is not None:
        return existing

    email = fetch_clerk_user_email(clerk_user_id)

    user = User(auth_id=clerk_user_id, email=email)
    db.add(user)

    try:
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as exc:
        db.rollback()
        # Handle concurrent first-request creation for the same Clerk user ID.
        raced_user = db.scalar(select(User).where(User.auth_id == clerk_user_id))
        if raced_user is not None:
            return raced_user

        logger.warning(
            "User sync email conflict for Clerk user %s; refusing automatic account linking",
            clerk_user_id,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database error synchronizing Clerk user")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to synchronize user account",
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency returning the authenticated PostgreSQL User record."""
    if credentials is None:
        raise _unauthorized("Authentication token is required")

    if credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        raise _unauthorized("Invalid authorization scheme")

    token = credentials.credentials.strip()
    payload = verify_clerk_token(token)
    clerk_user_id = payload["sub"].strip()

    return sync_clerk_user(db, clerk_user_id=clerk_user_id)
