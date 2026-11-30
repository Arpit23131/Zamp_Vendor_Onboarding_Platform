"""Audit logging service. Audit rows are append-only by design."""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog

logger = logging.getLogger(__name__)


class AuditService:
    @staticmethod
    def log(
        db: Session,
        *,
        event_type: str,
        description: str,
        submission_id: str | None = None,
        actor_type: str = "SYSTEM",
        actor_id: str | None = None,
        actor_label: str | None = None,
        old_value: str | None = None,
        new_value: str | None = None,
        metadata: dict[str, Any] | None = None,
        commit: bool = False,
    ) -> AuditLog:
        entry = AuditLog(
            submission_id=submission_id,
            actor_type=actor_type,
            actor_id=actor_id,
            actor_label=actor_label,
            event_type=event_type,
            description=description,
            old_value=old_value,
            new_value=new_value,
            event_metadata=metadata or {},
        )
        db.add(entry)
        if commit:
            db.commit()
        logger.info("audit %s %s", event_type, description)
        return entry
