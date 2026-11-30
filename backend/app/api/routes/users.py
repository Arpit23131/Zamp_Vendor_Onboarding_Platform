from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.security import hash_password
from app.database.session import get_db
from app.models import User
from app.schemas import UserCreate, UserUpdate
from app.services.audit.service import AuditService
from app.services.serializers import user_public

router = APIRouter(prefix="/api/users", tags=["User management"])


@router.get("")
def list_users(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    users = db.execute(select(User).order_by(User.created_at)).scalars().all()
    return {"items": [user_public(u) for u in users], "total": len(users)}


@router.post("", status_code=201)
def create_user(payload: UserCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    email = str(payload.email).lower()
    if db.execute(select(User).where(User.email == email)).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A user with this email already exists")
    user = User(
        name=payload.name,
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        can_approve=payload.can_approve,
    )
    db.add(user)
    db.flush()
    AuditService.log(
        db,
        event_type="USER_CREATED",
        description=f"{admin.name} created {user.role.lower()} account {user.email}.",
        actor_type="USER",
        actor_id=admin.id,
        actor_label=admin.email,
        metadata={"user_id": user.id, "role": user.role},
    )
    db.commit()
    return user_public(user)


@router.put("/{user_id}")
def update_user(
    user_id: str,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account")

    changes: list[str] = []
    if payload.name is not None:
        user.name = payload.name
        changes.append("name")
    if payload.role is not None:
        user.role = payload.role.upper()
        changes.append("role")
    if payload.is_active is not None:
        user.is_active = payload.is_active
        changes.append("is_active")
    if payload.can_approve is not None:
        user.can_approve = payload.can_approve
        changes.append("can_approve")
    if payload.password:
        user.password_hash = hash_password(payload.password)
        changes.append("password")

    AuditService.log(
        db,
        event_type="USER_UPDATED",
        description=f"{admin.name} updated account {user.email} ({', '.join(changes) or 'no changes'}).",
        actor_type="USER",
        actor_id=admin.id,
        actor_label=admin.email,
        metadata={"user_id": user.id, "fields": changes},
    )
    db.commit()
    return user_public(user)
