"""FastAPI dependencies: authentication, authorization, rate limiting."""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Depends, Header, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core import constants as C
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models import Submission, User
from app.services.tokens import validate_tracking_token

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    payload = decode_access_token(credentials.credentials)
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    user = db.get(User, payload["sub"])
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is inactive")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != C.ROLE_ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required")
    return user


def require_reviewer(user: User = Depends(get_current_user)) -> User:
    if user.role not in {C.ROLE_ADMIN, C.ROLE_REVIEWER}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Staff access required")
    return user


def require_approver(user: User = Depends(require_reviewer)) -> User:
    if not user.can_approve and user.role != C.ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="This reviewer is not authorized to approve"
        )
    return user


def actor_for_submission(
    submission_id: str,
    token: str | None = Query(default=None),
    x_tracking_token: str | None = Header(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> tuple[str, User | None, Submission]:
    """Allow either authenticated staff or a vendor holding a tracking token."""
    submission = db.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(status_code=404, detail="Submission not found")

    if credentials is not None:
        payload = decode_access_token(credentials.credentials)
        if payload and payload.get("sub"):
            user = db.get(User, payload["sub"])
            if user and user.is_active:
                return "STAFF", user, submission

    raw = x_tracking_token or token
    if validate_tracking_token(db, submission.id, raw):
        return "VENDOR", None, submission

    raise HTTPException(status_code=401, detail="Valid staff credentials or tracking token required")


# ---------------------------------------------------------------------------
# Very small in-process rate limiter (per IP + bucket). Good enough for a
# single-instance deployment; swap for Redis when scaling out.
# ---------------------------------------------------------------------------
_buckets: dict[str, deque[float]] = defaultdict(deque)
_RULES = {
    "login": (10, 60),          # 10 requests / minute
    "register": (6, 60),
    "upload": (40, 60),
}


def rate_limit(bucket: str):
    limit, window = _RULES[bucket]

    def dependency(request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        key = f"{bucket}:{client}"
        now = time.time()
        entries = _buckets[key]
        while entries and now - entries[0] > window:
            entries.popleft()
        if len(entries) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again shortly.",
            )
        entries.append(now)

    return dependency
