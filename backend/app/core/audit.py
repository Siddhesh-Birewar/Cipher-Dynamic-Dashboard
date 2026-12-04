import logging
import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel

logger = logging.getLogger("cipher.audit")

AuditEventType = Literal["LOGIN", "LOGOUT", "STATUS_CHANGED", "ACCESS_DENIED"]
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
    """In-memory D04 audit store excluding tokens, secrets, and sensitive descriptions."""

    def __init__(self) -> None:
        self._events: list[AuditEventRecord] = []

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
        entry = AuditEventRecord(
            audit_id=f"aud_{uuid.uuid4().hex[:16]}",
            event_type=event_type,
            actor_id=actor_id,
            persona_id=persona_id,
            target_resource=target_resource,
            outcome=outcome,
            reason_code=reason_code,
            request_id=request_id,
            created_at=datetime.now(UTC),
        )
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

    def list_events(
        self, *, event_type: AuditEventType | None = None
    ) -> list[AuditEventRecord]:
        if event_type is None:
            return list(self._events)
        return [item for item in self._events if item.event_type == event_type]
