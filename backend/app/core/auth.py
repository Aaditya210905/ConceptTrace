from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid4
from secrets import token_urlsafe

import httpx
from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from . import config
from .database import engine
from ..diagnosis.models import profiles


def issue_guest():
    if not config.LOCAL:
        raise HTTPException(404)
    token = token_urlsafe(32)
    with engine.begin() as db:
        db.execute(profiles.insert().values(id=uuid4(), created_at=datetime.now(UTC),
                                            guest_hash=sha256(token.encode()).hexdigest()))
    return {"access_token": token}


def actor(credentials: HTTPAuthorizationCredentials | None = Security(HTTPBearer(auto_error=False))) -> UUID:
    if not credentials:
        raise HTTPException(401, "Sign in to continue")
    token = credentials.credentials
    if config.LOCAL:
        with engine.connect() as db:
            uid = db.scalar(select(profiles.c.id).where(
                profiles.c.guest_hash == sha256(token.encode()).hexdigest(),
                profiles.c.created_at > datetime.now(UTC) - timedelta(days=7)))
        if uid:
            return uid
    else:
        try:
            response = httpx.get(f"{config.SUPABASE_URL}/auth/v1/user", headers={
                "Authorization": f"Bearer {token}", "apikey": config.PUBLISHABLE_KEY}, timeout=5)
            if response.is_success:
                return UUID(response.json()["id"])
            if response.status_code >= 500 or response.status_code == 429:
                raise HTTPException(503, "Authentication unavailable")
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(503, "Authentication unavailable") from None
    raise HTTPException(401, "Guest session expired")
