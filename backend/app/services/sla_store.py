"""Memory and transactional PostgreSQL 16 stores for B06 SLA persistence."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Literal, cast

from sqlalchemy import select

from app.core.database import DatabaseManager
from app.models.grievance import (
    AuditLogModel,
    CaseSlaEscalationModel,
    CaseSlaEventModel,
    CaseSlaRecordModel,
    GrievanceModel,
)
from app.schemas.sla import (
    ExtendedSlaStateLiteral,
    SlaEscalationItemModel,
    SlaEscalationStatusLiteral,
    SlaEscalationTriggerLiteral,
    SlaEventItemModel,
    SlaEventTypeLiteral,
    SlaPolicyProvenanceLiteral,
)
from app.services.grievance_repo import VersionConflictError


@dataclass(slots=True)
class StoredSlaRecord:
    sla_record_id: str
    grievance_id: str
    policy_id: str | None
    policy_version: str | None
    policy_provenance: SlaPolicyProvenanceLiteral
    clock_started_at: datetime
    original_deadline_at: datetime | None
    effective_deadline_at: datetime | None
    current_stage_id: str | None
    current_stage_deadline_at: datetime | None
    is_paused: bool
    paused_at: datetime | None
    total_paused_seconds: int
    total_extension_hours: int
    approved_extensions_count: int
    computed_state: ExtendedSlaStateLiteral
    breached_at: datetime | None
    completed_at: datetime | None
    responsible_officer_id: str | None
    record_version: int
    created_at: datetime
    updated_at: datetime
    metadata: dict[str, Any] = field(default_factory=dict)


class InMemorySlaStore:
    """In-memory SLA store matching PostgresSlaStore semantics for unit & memory-mode tests."""

    def __init__(self) -> None:
        self._records: dict[str, StoredSlaRecord] = {}
        self._events: dict[str, list[SlaEventItemModel]] = {}
        self._idempotency_keys: set[str] = set()
        self._escalations: dict[str, dict[str, tuple[str, SlaEscalationItemModel]]] = {}

    def get_record(self, grievance_id: str) -> StoredSlaRecord | None:
        rec = self._records.get(grievance_id)
        return replace(rec) if rec is not None else None

    def list_events(self, grievance_id: str) -> list[SlaEventItemModel]:
        return list(self._events.get(grievance_id, []))

    def list_escalations(self, grievance_id: str) -> list[SlaEscalationItemModel]:
        by_key = self._escalations.get(grievance_id, {})
        items = [pair[1] for pair in by_key.values()]
        items.sort(key=lambda e: e.triggered_at, reverse=True)
        return items

    def ensure_escalations(
        self,
        *,
        grievance_id: str,
        triggers: tuple[tuple[SlaEscalationTriggerLiteral, str, str], ...],
        responsible_officer_id: str | None,
        triggered_at: datetime,
    ) -> list[SlaEscalationItemModel]:
        by_key = self._escalations.setdefault(grievance_id, {})
        created: list[SlaEscalationItemModel] = []
        for trigger_code, dedupe_key, summary in triggers:
            if dedupe_key in by_key:
                continue
            item = SlaEscalationItemModel(
                escalation_id=f"esc_{uuid.uuid4().hex[:14]}",
                grievance_id=grievance_id,
                trigger_code=trigger_code,
                status="OPEN",
                summary=summary,
                triggered_at=triggered_at,
                responsible_officer_id=responsible_officer_id,
                record_version=1,
            )
            by_key[dedupe_key] = (dedupe_key, item)
            created.append(item)
        return created

    def save_record_and_event(
        self,
        *,
        record: StoredSlaRecord,
        expected_record_version: int,
        event: SlaEventItemModel | None,
        idempotency_key: str | None = None,
        update_pending_event_id: str | None = None,
        update_pending_event_status: Literal["APPROVED", "REJECTED"] | None = None,
        sync_grievance_sla_state: ExtendedSlaStateLiteral | None = None,
        sync_grievance_remaining_hours: int | None = None,
        audit_entry: Any | None = None,
    ) -> StoredSlaRecord:
        _ = (sync_grievance_sla_state, sync_grievance_remaining_hours, audit_entry)
        existing = self._records.get(record.grievance_id)
        current_ver = existing.record_version if existing is not None else 1
        if expected_record_version != current_ver:
            raise VersionConflictError(
                f"Expected SLA record version {expected_record_version}, found {current_ver}."
            )
        record.record_version = current_ver + 1
        self._records[record.grievance_id] = record

        if update_pending_event_id and update_pending_event_status:
            evts = self._events.get(record.grievance_id, [])
            for idx, ev in enumerate(evts):
                if ev.event_id == update_pending_event_id:
                    evts[idx] = ev.model_copy(
                        update={"event_status": update_pending_event_status}
                    )
                    break

        if event is not None and (
            idempotency_key is None or idempotency_key not in self._idempotency_keys
        ):
            if idempotency_key is not None:
                self._idempotency_keys.add(idempotency_key)
            self._events.setdefault(record.grievance_id, []).insert(0, event)
        return record

    def update_escalation(
        self,
        *,
        grievance_id: str,
        escalation_id: str,
        action: Literal["ACKNOWLEDGE", "RESOLVE"],
        actor_id: str,
        reason: str,
        expected_record_version: int,
        acted_at: datetime,
        audit_entry: Any | None = None,
    ) -> SlaEscalationItemModel | None:
        _ = audit_entry
        by_key = self._escalations.get(grievance_id, {})
        for dedupe_key, (_, item) in by_key.items():
            if item.escalation_id == escalation_id:
                if item.record_version != expected_record_version:
                    raise VersionConflictError(
                        f"Expected escalation version {expected_record_version}, "
                        f"found {item.record_version}."
                    )
                if action == "ACKNOWLEDGE":
                    updated = item.model_copy(
                        update={
                            "status": "ACKNOWLEDGED",
                            "acknowledged_by_actor_id": actor_id,
                            "acknowledged_at": acted_at,
                            "acknowledgment_note": reason,
                            "record_version": item.record_version + 1,
                        }
                    )
                else:
                    updated = item.model_copy(
                        update={
                            "status": "RESOLVED",
                            "resolved_by_actor_id": actor_id,
                            "resolved_at": acted_at,
                            "resolution_note": reason,
                            "record_version": item.record_version + 1,
                        }
                    )
                by_key[dedupe_key] = (dedupe_key, updated)
                return updated
        return None


class PostgresSlaStore:
    """Transactional PostgreSQL 16 store for case_sla_records, events, and escalations."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db_manager = db_manager

    @staticmethod
    def _to_record(row: CaseSlaRecordModel) -> StoredSlaRecord:
        return StoredSlaRecord(
            sla_record_id=row.sla_record_id,
            grievance_id=row.grievance_id,
            policy_id=row.policy_id,
            policy_version=row.policy_version,
            policy_provenance=cast(SlaPolicyProvenanceLiteral, row.policy_provenance),
            clock_started_at=row.clock_started_at,
            original_deadline_at=row.original_deadline_at,
            effective_deadline_at=row.effective_deadline_at,
            current_stage_id=row.current_stage_id,
            current_stage_deadline_at=row.current_stage_deadline_at,
            is_paused=row.is_paused,
            paused_at=row.paused_at,
            total_paused_seconds=row.total_paused_seconds,
            total_extension_hours=row.total_extension_hours,
            approved_extensions_count=row.approved_extensions_count,
            computed_state=cast(ExtendedSlaStateLiteral, row.computed_state),
            breached_at=row.breached_at,
            completed_at=row.completed_at,
            responsible_officer_id=row.responsible_officer_id,
            record_version=row.record_version,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    @staticmethod
    def _to_event(row: CaseSlaEventModel) -> SlaEventItemModel:
        return SlaEventItemModel(
            event_id=row.event_id,
            grievance_id=row.grievance_id,
            event_type=cast(SlaEventTypeLiteral, row.event_type),
            event_status=cast(
                Literal["RECORDED", "PENDING_APPROVAL", "APPROVED", "REJECTED"],
                row.event_status,
            ),
            actor_id=row.actor_id,
            actor_name=row.actor_name,
            actor_role=row.actor_role,
            reason=row.reason,
            previous_state=row.previous_state,
            new_state=row.new_state,
            previous_deadline_at=row.previous_deadline_at,
            new_deadline_at=row.new_deadline_at,
            extension_hours=row.extension_hours,
            created_at=row.created_at,
        )

    @staticmethod
    def _to_escalation(row: CaseSlaEscalationModel) -> SlaEscalationItemModel:
        return SlaEscalationItemModel(
            escalation_id=row.escalation_id,
            grievance_id=row.grievance_id,
            trigger_code=cast(SlaEscalationTriggerLiteral, row.trigger_code),
            status=cast(SlaEscalationStatusLiteral, row.status),
            summary=row.summary,
            triggered_at=row.triggered_at,
            responsible_officer_id=row.responsible_officer_id,
            acknowledged_by_actor_id=row.acknowledged_by_actor_id,
            acknowledged_at=row.acknowledged_at,
            acknowledgment_note=row.acknowledgment_note,
            resolved_by_actor_id=row.resolved_by_actor_id,
            resolved_at=row.resolved_at,
            resolution_note=row.resolution_note,
            record_version=row.record_version,
        )

    def get_record(self, grievance_id: str) -> StoredSlaRecord | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseSlaRecordModel).where(
                    CaseSlaRecordModel.grievance_id == grievance_id
                )
            )
            return self._to_record(row) if row is not None else None

    def list_events(self, grievance_id: str) -> list[SlaEventItemModel]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(CaseSlaEventModel)
                .where(CaseSlaEventModel.grievance_id == grievance_id)
                .order_by(CaseSlaEventModel.created_at.desc())
            ).all()
            return [self._to_event(row) for row in rows]

    def list_escalations(self, grievance_id: str) -> list[SlaEscalationItemModel]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(CaseSlaEscalationModel)
                .where(CaseSlaEscalationModel.grievance_id == grievance_id)
                .order_by(CaseSlaEscalationModel.triggered_at.desc())
            ).all()
            return [self._to_escalation(row) for row in rows]

    def ensure_escalations(
        self,
        *,
        grievance_id: str,
        triggers: tuple[tuple[SlaEscalationTriggerLiteral, str, str], ...],
        responsible_officer_id: str | None,
        triggered_at: datetime,
    ) -> list[SlaEscalationItemModel]:
        if not triggers:
            return []
        created: list[SlaEscalationItemModel] = []
        with self._db_manager.session_factory() as session:
            existing_keys = set(
                session.scalars(
                    select(CaseSlaEscalationModel.dedupe_key).where(
                        CaseSlaEscalationModel.grievance_id == grievance_id
                    )
                ).all()
            )
            for trigger_code, dedupe_key, summary in triggers:
                if dedupe_key in existing_keys:
                    continue
                row = CaseSlaEscalationModel(
                    escalation_id=f"esc_{uuid.uuid4().hex[:14]}",
                    grievance_id=grievance_id,
                    trigger_code=trigger_code,
                    dedupe_key=dedupe_key,
                    status="OPEN",
                    summary=summary,
                    triggered_at=triggered_at,
                    responsible_officer_id=responsible_officer_id,
                    record_version=1,
                    updated_at=triggered_at,
                )
                session.add(row)
                existing_keys.add(dedupe_key)
                created.append(self._to_escalation(row))
            if created:
                session.commit()
        return created

    def save_record_and_event(
        self,
        *,
        record: StoredSlaRecord,
        expected_record_version: int,
        event: SlaEventItemModel | None,
        idempotency_key: str | None = None,
        update_pending_event_id: str | None = None,
        update_pending_event_status: Literal["APPROVED", "REJECTED"] | None = None,
        sync_grievance_sla_state: ExtendedSlaStateLiteral | None = None,
        sync_grievance_remaining_hours: int | None = None,
        audit_entry: Any | None = None,
    ) -> StoredSlaRecord:
        with self._db_manager.session_factory() as session:
            existing = session.scalar(
                select(CaseSlaRecordModel)
                .where(CaseSlaRecordModel.grievance_id == record.grievance_id)
                .with_for_update()
            )
            current_ver = existing.record_version if existing is not None else 1
            if expected_record_version != current_ver:
                raise VersionConflictError(
                    f"Expected SLA record version {expected_record_version}, "
                    f"found {current_ver}."
                )
            next_ver = current_ver + 1
            if existing is None:
                existing = CaseSlaRecordModel(
                    sla_record_id=record.sla_record_id,
                    grievance_id=record.grievance_id,
                    policy_id=record.policy_id,
                    policy_version=record.policy_version,
                    policy_provenance=record.policy_provenance,
                    clock_started_at=record.clock_started_at,
                    original_deadline_at=record.original_deadline_at,
                    effective_deadline_at=record.effective_deadline_at,
                    current_stage_id=record.current_stage_id,
                    current_stage_deadline_at=record.current_stage_deadline_at,
                    is_paused=record.is_paused,
                    paused_at=record.paused_at,
                    total_paused_seconds=record.total_paused_seconds,
                    total_extension_hours=record.total_extension_hours,
                    approved_extensions_count=record.approved_extensions_count,
                    computed_state=record.computed_state,
                    breached_at=record.breached_at,
                    completed_at=record.completed_at,
                    responsible_officer_id=record.responsible_officer_id,
                    record_version=next_ver,
                    created_at=record.created_at,
                    updated_at=record.updated_at,
                )
                session.add(existing)
            else:
                existing.policy_id = record.policy_id
                existing.policy_version = record.policy_version
                existing.policy_provenance = record.policy_provenance
                existing.original_deadline_at = record.original_deadline_at
                existing.effective_deadline_at = record.effective_deadline_at
                existing.current_stage_id = record.current_stage_id
                existing.current_stage_deadline_at = record.current_stage_deadline_at
                existing.is_paused = record.is_paused
                existing.paused_at = record.paused_at
                existing.total_paused_seconds = record.total_paused_seconds
                existing.total_extension_hours = record.total_extension_hours
                existing.approved_extensions_count = record.approved_extensions_count
                existing.computed_state = record.computed_state
                existing.breached_at = record.breached_at
                existing.completed_at = record.completed_at
                existing.responsible_officer_id = record.responsible_officer_id
                existing.record_version = next_ver
                existing.updated_at = record.updated_at

            if update_pending_event_id and update_pending_event_status:
                pending_row = session.scalar(
                    select(CaseSlaEventModel)
                    .where(CaseSlaEventModel.event_id == update_pending_event_id)
                    .with_for_update()
                )
                if pending_row is not None:
                    pending_row.event_status = update_pending_event_status

            if event is not None:
                skip_dup = False
                if idempotency_key is not None:
                    dup = session.scalar(
                        select(CaseSlaEventModel.event_id).where(
                            CaseSlaEventModel.idempotency_key == idempotency_key
                        )
                    )
                    skip_dup = dup is not None
                if not skip_dup:
                    session.add(
                        CaseSlaEventModel(
                            event_id=event.event_id,
                            grievance_id=event.grievance_id,
                            event_type=event.event_type,
                            event_status=event.event_status,
                            actor_id=event.actor_id,
                            actor_name=event.actor_name,
                            actor_role=event.actor_role,
                            reason=event.reason,
                            previous_state=event.previous_state,
                            new_state=event.new_state,
                            previous_deadline_at=event.previous_deadline_at,
                            new_deadline_at=event.new_deadline_at,
                            extension_hours=event.extension_hours,
                            idempotency_key=idempotency_key,
                            metadata_json={},
                            created_at=event.created_at,
                        )
                    )

            if sync_grievance_sla_state is not None:
                g_row = session.scalar(
                    select(GrievanceModel).where(
                        GrievanceModel.grievance_id == record.grievance_id
                    )
                )
                if g_row is not None:
                    g_row.sla_state = sync_grievance_sla_state
                    if sync_grievance_remaining_hours is not None:
                        g_row.sla_remaining_hours = sync_grievance_remaining_hours

            if audit_entry is not None:
                session.add(
                    AuditLogModel(
                        audit_id=audit_entry.audit_id,
                        event_type=audit_entry.event_type,
                        actor_id=audit_entry.actor_id,
                        persona_id=audit_entry.persona_id,
                        target_resource=audit_entry.target_resource,
                        outcome=audit_entry.outcome,
                        reason_code=audit_entry.reason_code,
                        request_id=audit_entry.request_id,
                        details_json={
                            "sla_state": record.computed_state,
                            "record_version": next_ver,
                            "total_extension_hours": record.total_extension_hours,
                            "is_paused": record.is_paused,
                        },
                        created_at=audit_entry.created_at,
                    )
                )

            session.commit()
            return self._to_record(existing)

    def update_escalation(
        self,
        *,
        grievance_id: str,
        escalation_id: str,
        action: Literal["ACKNOWLEDGE", "RESOLVE"],
        actor_id: str,
        reason: str,
        expected_record_version: int,
        acted_at: datetime,
        audit_entry: Any | None = None,
    ) -> SlaEscalationItemModel | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseSlaEscalationModel)
                .where(
                    CaseSlaEscalationModel.grievance_id == grievance_id,
                    CaseSlaEscalationModel.escalation_id == escalation_id,
                )
                .with_for_update()
            )
            if row is None:
                return None
            if row.record_version != expected_record_version:
                raise VersionConflictError(
                    f"Expected escalation version {expected_record_version}, "
                    f"found {row.record_version}."
                )
            if action == "ACKNOWLEDGE":
                row.status = "ACKNOWLEDGED"
                row.acknowledged_by_actor_id = actor_id
                row.acknowledged_at = acted_at
                row.acknowledgment_note = reason
            else:
                row.status = "RESOLVED"
                row.resolved_by_actor_id = actor_id
                row.resolved_at = acted_at
                row.resolution_note = reason
            row.record_version += 1
            row.updated_at = acted_at

            if audit_entry is not None:
                session.add(
                    AuditLogModel(
                        audit_id=audit_entry.audit_id,
                        event_type=audit_entry.event_type,
                        actor_id=audit_entry.actor_id,
                        persona_id=audit_entry.persona_id,
                        target_resource=audit_entry.target_resource,
                        outcome=audit_entry.outcome,
                        reason_code=audit_entry.reason_code,
                        request_id=audit_entry.request_id,
                        details_json={
                            "escalation_id": escalation_id,
                            "action": action,
                            "status": row.status,
                            "record_version": row.record_version,
                        },
                        created_at=audit_entry.created_at,
                    )
                )
            session.commit()
            return self._to_escalation(row)
