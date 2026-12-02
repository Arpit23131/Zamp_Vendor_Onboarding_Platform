"""Workflow orchestration: documents -> validation -> duplicates -> decision -> notify."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import constants as C
from app.models import DecisionRecord, Document, Submission, Vendor
from app.services.audit.service import AuditService
from app.services.decision.engine import decide
from app.services.document_processing.pipeline import process_document
from app.services.duplicate_detection.detector import detect_duplicates
from app.services.email.service import EmailService
from app.services.validation.engine import run_validation

logger = logging.getLogger(__name__)


STATUS_NOTIFICATION = {
    C.APPROVED: C.NOTIF_APPROVED,
    C.PENDING: C.NOTIF_PENDING,
    C.REJECTED: C.NOTIF_REJECTED,
    C.REQUIRES_REVIEW: C.NOTIF_REVIEW,
}


class WorkflowOrchestrator:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------
    def _acquire(self, submission: Submission) -> bool:
        """Simple DB-level guard against concurrent duplicate execution."""
        now = datetime.now(timezone.utc)
        if submission.workflow_state == "PROCESSING" and submission.last_processed_at:
            last = submission.last_processed_at
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            if now - last < timedelta(minutes=5):
                return False
        submission.workflow_state = "PROCESSING"
        submission.last_processed_at = now
        self.db.commit()
        return True

    # ------------------------------------------------------------------
    def run(
        self,
        submission: Submission,
        *,
        trigger: str = "SUBMISSION",
        actor_label: str = "System",
        notify: bool = True,
        force_reprocess: bool = False,
    ) -> dict:
        if not self._acquire(submission):
            return {"skipped": True, "reason": "Workflow already running"}

        vendor = self.db.get(Vendor, submission.vendor_id)
        if vendor is None:
            submission.workflow_state = "FAILED"
            self.db.commit()
            return {"error": "Vendor record not found"}

        previous_status = submission.status
        AuditService.log(
            self.db,
            submission_id=submission.id,
            event_type="WORKFLOW_STARTED",
            description=f"Automated verification workflow started ({trigger.replace('_', ' ').lower()}).",
            metadata={"trigger": trigger, "submission_version": submission.submission_version},
        )
        self.db.commit()

        try:
            # 1. Document processing -----------------------------------
            documents = list(
                self.db.execute(
                    select(Document).where(
                        Document.submission_id == submission.id, Document.is_current.is_(True)
                    )
                ).scalars().all()
            )
            for document in documents:
                needs_processing = force_reprocess or document.processing_status in {
                    C.PROC_PENDING,
                    C.PROC_FAILED,
                } or document.extraction_status in {"NOT_STARTED", C.EXTRACT_FAILED}
                if needs_processing:
                    process_document(self.db, document, commit=False)
            self.db.commit()

            # 2. Missing mandatory documents ---------------------------
            present_types = {(d.detected_type or d.document_type) for d in documents}
            missing_documents = [
                doc_type for doc_type in C.MANDATORY_DOCUMENTS if doc_type not in present_types
            ]
            submission.missing_documents = missing_documents
            for doc_type in missing_documents:
                AuditService.log(
                    self.db,
                    submission_id=submission.id,
                    event_type="DOCUMENT_MISSING",
                    description=f"Mandatory document missing: {C.DOCUMENT_LABELS[doc_type]}",
                    metadata={"document_type": doc_type},
                )

            # 3. Duplicate detection -----------------------------------
            duplicate_matches = detect_duplicates(self.db, vendor, submission)
            if duplicate_matches:
                AuditService.log(
                    self.db,
                    submission_id=submission.id,
                    event_type="DUPLICATE_CHECK_COMPLETED",
                    description=(
                        f"Potential duplicate vendor detected: "
                        f"{', '.join(m['existing_application_id'] for m in duplicate_matches)}"
                    ),
                    metadata={"matches": duplicate_matches},
                )

            # 4. Validation --------------------------------------------
            validations = run_validation(self.db, submission, vendor, duplicate_matches)

            # 5. Decision ----------------------------------------------
            decision = decide(
                validations,
                missing_documents=missing_documents,
                missing_fields=list(submission.missing_fields or []),
                duplicate_matches=duplicate_matches,
            )

            submission.status = decision.status
            submission.decision_summary = decision.summary()
            submission.missing_documents = decision.missing_documents
            submission.missing_fields = decision.missing_fields
            submission.last_processed_at = datetime.now(timezone.utc)
            submission.workflow_state = "COMPLETED"

            record = DecisionRecord(
                submission_id=submission.id,
                previous_status=previous_status,
                new_status=decision.status,
                decision_reason=decision.reasons,
                successful_checks=decision.successful_checks,
                failed_checks=decision.failed_checks,
                warnings=decision.warnings,
                missing_documents=decision.missing_documents,
                missing_fields=decision.missing_fields,
                next_action=decision.next_action,
                duplicate_matches=duplicate_matches,
                decision_source="AUTOMATED",
            )
            self.db.add(record)
            self.db.flush()

            AuditService.log(
                self.db,
                submission_id=submission.id,
                event_type="DECISION_GENERATED",
                description=(
                    f"Decision engine produced status {decision.status}: {decision.summary()}"
                ),
                old_value=previous_status,
                new_value=decision.status,
                metadata={
                    "decision_id": record.id,
                    "missing_documents": decision.missing_documents,
                    "missing_fields": decision.missing_fields,
                    "duplicate_matches": len(duplicate_matches),
                },
            )
            self.db.commit()

            # 6. Notifications -----------------------------------------
            notifications: list[dict] = []
            if notify:
                notifications = self._notify(submission, vendor, decision, trigger, previous_status)

            return {
                "status": decision.status,
                "previous_status": previous_status,
                "decision_id": record.id,
                "reasons": decision.reasons,
                "missing_documents": decision.missing_documents,
                "missing_fields": decision.missing_fields,
                "duplicate_matches": duplicate_matches,
                "notifications": notifications,
            }

        except Exception as exc:  # noqa: BLE001 - workflow failures must be visible
            logger.exception("workflow failed for %s", submission.application_id)
            self.db.rollback()
            submission = self.db.get(Submission, submission.id)
            if submission:
                submission.workflow_state = "FAILED"
                AuditService.log(
                    self.db,
                    submission_id=submission.id,
                    event_type="WORKFLOW_FAILED",
                    description=f"Automated workflow failed: {exc}",
                    metadata={"error": str(exc)},
                )
                self.db.commit()
            return {"error": str(exc)}

    # ------------------------------------------------------------------
    def _notify(
        self,
        submission: Submission,
        vendor: Vendor,
        decision,
        trigger: str,
        previous_status: str,
    ) -> list[dict]:
        results: list[dict] = []
        try:
            if trigger == "SUBMISSION":
                record = EmailService.notify(
                    self.db,
                    submission,
                    vendor,
                    C.NOTIF_SUBMITTED,
                    event_key=f"{C.NOTIF_SUBMITTED}:v{submission.submission_version}",
                )
                if record:
                    results.append(
                        {
                            "type": record.notification_type,
                            "status": record.delivery_status,
                            "error": record.error_message,
                        }
                    )
            elif trigger == "RESUBMISSION":
                record = EmailService.notify(
                    self.db,
                    submission,
                    vendor,
                    C.NOTIF_INFO_RECEIVED,
                    event_key=f"{C.NOTIF_INFO_RECEIVED}:v{submission.submission_version}",
                )
                if record:
                    results.append(
                        {
                            "type": record.notification_type,
                            "status": record.delivery_status,
                            "error": record.error_message,
                        }
                    )

            notification_type = STATUS_NOTIFICATION.get(decision.status)
            if notification_type:
                record = EmailService.notify(
                    self.db,
                    submission,
                    vendor,
                    notification_type,
                    event_key=(
                        f"{notification_type}:v{submission.submission_version}:{decision.status}"
                    ),
                    reason=decision.summary(),
                )
                if record:
                    results.append(
                        {
                            "type": record.notification_type,
                            "status": record.delivery_status,
                            "error": record.error_message,
                        }
                    )

            AuditService.log(
                self.db,
                submission_id=submission.id,
                event_type="NOTIFICATION_DISPATCHED",
                description="Vendor notification(s) dispatched for the current status.",
                metadata={
                    "status": decision.status,
                    "previous_status": previous_status,
                    "trigger": trigger,
                },
            )
            self.db.commit()
        except Exception as exc:  # noqa: BLE001 - email must never break the workflow
            logger.warning("notification dispatch failed: %s", exc)
            self.db.rollback()
        return results


def run_workflow(db: Session, submission: Submission, **kwargs) -> dict:
    return WorkflowOrchestrator(db).run(submission, **kwargs)
