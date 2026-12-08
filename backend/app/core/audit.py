import logging
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel

logger = logging.getLogger("cipher.audit")

AuditEventType = Literal[
    "LOGIN",
    "LOGOUT",
    "STATUS_CHANGED",
    "OFFICER_ASSIGNED",
    "OFFICER_UNASSIGNED",
    "DYNAMIC_FIELDS_UPDATED",
    "CONFIG_RESOLVED",
    "INTAKE_ACCESSED",
    "AI_INTELLIGENCE_ACCESSED",
    "AI_INTELLIGENCE_REVIEWED",
    "PRIORITY_ASSESSMENT_ACCESSED",
    "PRIORITY_OVERRIDDEN",
    "EVIDENCE_INVENTORY_ACCESSED",
    "EVIDENCE_UPLOAD_DEDUPLICATED",
    "EVIDENCE_STORAGE_MISSING",
    "UPLOADED",
    "SCAN_UPDATED",
    "PREVIEWED",
    "DOWNLOADED",
    "STREAMED",
    "OCR_ACCESSED",
    "OCR_EXECUTED",
    "LOCATION_ACCESSED",
    "LOCATION_UPDATED",
    "LOCATION_RECURRENCE_REVIEWED",
    "HISTORICAL_CASES_ACCESSED",
    "DUPLICATE_CANDIDATES_ACCESSED",
    "DUPLICATE_RELATIONSHIP_REVIEWED",
    "SLA_ACCESSED",
    "SLA_PAUSED",
    "SLA_RESUMED",
    "SLA_EXTENSION_REQUESTED",
    "SLA_EXTENSION_APPROVED",
    "SLA_EXTENSION_REJECTED",
    "SLA_ESCALATION_TRIGGERED",
    "SLA_ESCALATION_ACKNOWLEDGED",
    "SLA_ESCALATION_RESOLVED",
    "WORKFLOW_ACCESSED",
    "WORKFLOW_STAGE_TRANSITIONED",
    "WORKFLOW_CHECKPOINT_APPROVED",
    "WORKFLOW_TASK_CREATED",
    "WORKFLOW_TASK_UPDATED",
    "WORKFLOW_NOTE_CREATED",
    "WORKFLOW_NOTE_REVISED",
    "WORKFLOW_RECOMMENDATION_REVIEWED",
    "WORKFLOW_COORDINATION_REQUESTED",
    "WORKFLOW_COORDINATION_DECIDED",
    "WORKFLOW_INFO_REQUESTED",
    "WORKFLOW_RESOLUTION_PROPOSED",
    "WORKFLOW_RESOLUTION_DECIDED",
    "COMMUNICATION_ACCESSED",
    "CONTACT_PREFERENCES_UPDATED",
    "COMMUNICATION_CREATED",
    "COMMUNICATION_SENT",
    "COMMUNICATION_DELIVERY_RETRIED",
    "COMMUNICATION_DELIVERY_ACKED",
    "COMMUNICATION_ACK_REJECTED",
    "CITIZEN_RESPONSE_RECORDED",
    "CITIZEN_RESPONSE_REVIEWED",
    "TIMELINE_ACCESSED",
    "AUDIT_HISTORY_ACCESSED",
    "RESEARCH_PREVIEW_ACCESSED",
    "ANALYTICS_ACCESSED",
    "REPORT_PREVIEWED",
    "REPORT_GENERATED",
    "REPORT_EXPORTED",
    "REPORT_EXPORT_DENIED",
    "DENIED",
    "ACCESS_DENIED",
]
AuditOutcome = Literal["SUCCESS", "DENIED"]


class AuditEventRecord(BaseModel):
    """Privacy-conscious security and lifecycle audit record."""

    audit_id: str
    event_type: AuditEventType
    actor_id: str | None
    persona_id: str | None
    target_resource: str
    outcome: AuditOutcome
    reason_code: str
    request_id: str
    created_at: datetime


class InMemoryAuditLog:
    """Audit store logging security & mutation events cleanly."""

    def __init__(self, db_manager: Any | None = None) -> None:
        self._events: list[AuditEventRecord] = []
        self._db_manager = db_manager

    def build_entry(
        self,
        *,
        event_type: AuditEventType,
        actor_id: str | None,
        persona_id: str | None,
        target_resource: str,
        outcome: AuditOutcome,
        reason_code: str,
        request_id: str,
        created_at: datetime | None = None,
    ) -> AuditEventRecord:
        """Create an audit event entry without immediately opening an independent DB commit."""
        return AuditEventRecord(
            audit_id=f"aud_{uuid.uuid4().hex[:16]}",
            event_type=event_type,
            actor_id=actor_id,
            persona_id=persona_id,
            target_resource=target_resource,
            outcome=outcome,
            reason_code=reason_code,
            request_id=request_id,
            created_at=created_at or datetime.now(UTC),
        )

    def append_committed_entry(self, entry: AuditEventRecord) -> AuditEventRecord:
        """Mirror an audit entry committed atomically inside a DB transaction."""
        self._events.append(entry)
        logger.info(
            "audit_event event_type=%s outcome=%s reason_code=%s actor_id=%s target=%s",
            entry.event_type,
            entry.outcome,
            entry.reason_code,
            entry.actor_id or "anonymous",
            entry.target_resource,
        )
        return entry

    def record(
        self,
        *,
        event_type: AuditEventType,
        actor_id: str | None,
        persona_id: str | None,
        target_resource: str,
        outcome: AuditOutcome,
        reason_code: str,
        request_id: str,
    ) -> AuditEventRecord:
        entry = self.build_entry(
            event_type=event_type,
            actor_id=actor_id,
            persona_id=persona_id,
            target_resource=target_resource,
            outcome=outcome,
            reason_code=reason_code,
            request_id=request_id,
        )
        self._events.append(entry)
        if self._db_manager is not None:
            from app.models.grievance import AuditLogModel

            try:
                with self._db_manager.session_factory() as session:
                    session.add(
                        AuditLogModel(
                            audit_id=entry.audit_id,
                            event_type=entry.event_type,
                            actor_id=entry.actor_id,
                            persona_id=entry.persona_id,
                            target_resource=entry.target_resource,
                            outcome=entry.outcome,
                            reason_code=entry.reason_code,
                            request_id=entry.request_id,
                            details_json={},
                            created_at=entry.created_at,
                        )
                    )
                    session.commit()
            except Exception:
                logger.warning("Unable to persist audit log entry to PostgreSQL.")
        logger.info(
            "audit_event event_type=%s outcome=%s reason_code=%s actor_id=%s target=%s",
            entry.event_type,
            entry.outcome,
            entry.reason_code,
            entry.actor_id or "anonymous",
            entry.target_resource,
        )
        return entry

    def list_events(
        self, *, event_type: AuditEventType | None = None
    ) -> list[AuditEventRecord]:
        if event_type is None:
            return list(self._events)
        return [item for item in self._events if item.event_type == event_type]
