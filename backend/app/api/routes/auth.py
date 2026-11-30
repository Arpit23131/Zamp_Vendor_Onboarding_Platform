from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit
from app.core.security import create_access_token, verify_password
from app.database.session import get_db
from app.models import User
from app.schemas import LoginRequest
from app.services.audit.service import AuditService
from app.services.serializers import user_public

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login", dependencies=[Depends(rate_limit("login"))])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.execute(select(User).where(User.email == str(payload.email).lower())).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account has been deactivated")

    user.last_login_at = datetime.now(timezone.utc)
    AuditService.log(
        db,
        event_type="USER_LOGIN",
        description=f"{user.name} signed in.",
        actor_type="USER",
        actor_id=user.id,
        actor_label=user.email,
    )
    db.commit()

    token = create_access_token(user.id, user.role)
    return {"access_token": token, "token_type": "bearer", "user": user_public(user)}


@router.post("/logout")
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    AuditService.log(
        db,
        event_type="USER_LOGOUT",
        description=f"{user.name} signed out.",
        actor_type="USER",
        actor_id=user.id,
        actor_label=user.email,
    )
    db.commit()
    return {"detail": "Signed out"}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_public(user)
