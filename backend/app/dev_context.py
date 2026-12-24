import os
from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, Request

from app import config


@dataclass(frozen=True)
class DevelopmentContext:
    user_id: UUID
    knowledge_base_id: UUID


def get_dev_context(request: Request) -> DevelopmentContext:

    # Only allow temporary identity in development mode

    if os.getenv("TRACY_DEV_MODE", "").lower() != "true":
        raise HTTPException(
            status_code=503,
            detail="Development mode is disabled"
        )

    # Restrict this temporary dependency to local requests

    if request.client is None or request.client.host not in (
        "127.0.0.1",
        "::1",
    ):
        raise HTTPException(
            status_code=403,
            detail="Development access is restricted"
        )

    try:
        return DevelopmentContext(
            user_id=UUID(os.environ["DEV_USER_ID"]),
            knowledge_base_id=UUID(
                os.environ["DEV_KNOWLEDGE_BASE_ID"]
            )
        )

    except (KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Invalid development configuration"
        ) from exc