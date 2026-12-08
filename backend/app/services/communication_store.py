"""Memory & transactional PostgreSQL 16 stores for B08 communications & audit."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Literal, cast

from sqlalchemy import func, select

from app.core.database import DatabaseManager
from app.models.grievance import (
    AuditLogModel,
    CaseAuditEntryModel,
    CaseCitizenContactProfileModel,
    CaseCommunicationDeliveryAttemptModel,
    CaseCommunicationMessageModel,
    CaseTimelineEventModel,
    GrievanceLifecycleEventModel,
)
from app.schemas.communication import (
    CaseAuditEntryModel as AuditEntrySchema,
)
from app.schemas.communication import (
    ChannelLiteral,
    CommunicationDeliveryAttemptModel,
    CommunicationMessageModel,
    DeliveryStatusLiteral,
    MessageDirectionLiteral,
    MessageKindLiteral,
    ResponseReviewStatusLiteral,
    TranslationProvenanceLiteral,
    VerificationStatusLiteral,
)
from app.services.grievance_repo import VersionConflictError

SENSITIVE_AUDIT_KEYS = {
    "password",
    "token",
    "secret",
    "csrf",
    "cookie",
    "body",
    "original_body",
    "translated_body",
    "phone",
    "email",
    "authorized_contact",
}


def sanitize_audit_payload(data: dict[str, Any] | None) -> dict[str, Any]:
    """Strip secrets, tokens, and unnecessary message/PII content before audit persistence."""
    if not data:
        return {}
    cleaned: dict[str, Any] = {}
    for k, v in data.items():
        if k.lower() in SENSITIVE_AUDIT_KEYS:
            continue
        if isinstance(v, dict):
            cleaned[k] = sanitize_audit_payload(v)
        else:
            cleaned[k] = v
    return cleaned


def compute_audit_hash(
    *,
    grievance_id: str,
    sequence_number: int,
    event_type: str,
    outcome: str,
    actor_id: str | None,
    target_resource: str,
    previous_value: dict[str, Any],
    updated_value: dict[str, Any],
    reason: str,
    correlation_id: str,
    created_at_iso: str,
    prev_entry_hash: str,
) -> str:
    payload = json.dumps(
        {
            "grievance_id": grievance_id,
            "sequence_number": sequence_number,
            "event_type": event_type,
            "outcome": outcome,
            "actor_id": actor_id,
            "target_resource": target_resource,
            "previous_value": previous_value,
            "updated_value": updated_value,
            "reason": reason,
            "correlation_id": correlation_id,
            "created_at": created_at_iso,
            "prev_entry_hash": prev_entry_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_audit_chain(entries: list[AuditEntrySchema]) -> tuple[bool, str]:
    """Verify sequential SHA-256 hash linkage over grievance-scoped audit entries."""
    if not entries:
        return True, (
            "No chained audit entries recorded yet; SHA-256 chain begins on first entry."
        )
    ordered = sorted(entries, key=lambda e: (e.sequence_number or 0, e.created_at))
    prev = "GENESIS"
    for entry in ordered:
        if entry.sequence_number is None or not entry.entry_hash or not entry.prev_entry_hash:
            return False, f"Audit entry '{entry.audit_entry_id}' missing chain metadata."
        if entry.prev_entry_hash != prev:
            return False, (f"Hash chain discontinuity at sequence {entry.sequence_number}.")
        recomputed = compute_audit_hash(
            grievance_id=entry.grievance_id,
            sequence_number=entry.sequence_number,
            event_type=entry.event_type,
            outcome=entry.outcome,
            actor_id=entry.actor_id,
            target_resource=entry.target_resource,
            previous_value=entry.previous_value,
            updated_value=entry.updated_value,
            reason=entry.reason,
            correlation_id=entry.correlation_id,
            created_at_iso=entry.created_at.isoformat(),
            prev_entry_hash=entry.prev_entry_hash,
        )
        if entry.entry_hash != recomputed:
            return False, f"Hash mismatch detected at sequence {entry.sequence_number}."
        prev = entry.entry_hash
    return True, (
        f"Verified {len(ordered)} hash-linked application audit entries "
        "(application-level tamper-evidence check; requires DB privilege separation in prod)."
    )


@dataclass(slots=True)
class StoredContactProfile:
    grievance_id: str
    citizen_identifier: str
    preferred_language: str
    preferred_channel: ChannelLiteral
    phone_verification_status: VerificationStatusLiteral
    email_verification_status: VerificationStatusLiteral
    allow_portal_messages: bool
    allow_email_messages: bool
    allow_sms_messages: bool
    communication_restriction_note: str | None
    contact_provenance: str
    record_version: int
    updated_at: datetime


@dataclass(slots=True)
class AuditRecordRequest:
    grievance_id: str
    event_type: str
    outcome: Literal["SUCCESS", "DENIED"]
    actor_id: str | None
    actor_role: str | None
    target_resource: str
    previous_value: dict[str, Any]
    updated_value: dict[str, Any]
    reason: str
    correlation_id: str
    relevant_record_version: int | None
    source_provenance: str
    created_at: datetime


class InMemoryCommunicationStore:
    """In-memory B08 store returning defensive copies and atomic lockless semantics."""

    def __init__(self) -> None:
        self._profiles: dict[str, StoredContactProfile] = {}
        self._messages: dict[str, list[CommunicationMessageModel]] = {}
        self._attempts: dict[str, list[CommunicationDeliveryAttemptModel]] = {}
        self._audit_entries: dict[str, list[AuditEntrySchema]] = {}

    def get_contact_profile(self, grievance_id: str) -> StoredContactProfile | None:
        p = self._profiles.get(grievance_id)
        return replace(p) if p is not None else None

    def save_contact_profile(
        self,
        *,
        profile: StoredContactProfile,
        expected_version: int | None,
        audit_entry: Any | None = None,
        case_audit: AuditRecordRequest | None = None,
        timeline_event: dict[str, Any] | None = None,
    ) -> StoredContactProfile:
        existing = self._profiles.get(profile.grievance_id)
        if (
            existing is not None
            and expected_version is not None
            and existing.record_version != expected_version
        ):
            raise VersionConflictError(
                f"Expected contact profile version {expected_version}, "
                f"found {existing.record_version}."
            )
        next_ver = (existing.record_version + 1) if existing is not None else 1
        saved = replace(profile, record_version=next_ver if existing is not None else 1)
        self._profiles[profile.grievance_id] = saved
        if case_audit is not None:
            self._append_case_audit(case_audit)
        return replace(saved)

    def _append_case_audit(self, req: AuditRecordRequest) -> AuditEntrySchema:
        bucket = self._audit_entries.setdefault(req.grievance_id, [])
        seq = len(bucket) + 1
        prev_hash = bucket[-1].entry_hash if bucket else "GENESIS"
        prev_clean = sanitize_audit_payload(req.previous_value)
        upd_clean = sanitize_audit_payload(req.updated_value)
        entry_hash = compute_audit_hash(
            grievance_id=req.grievance_id,
            sequence_number=seq,
            event_type=req.event_type,
            outcome=req.outcome,
            actor_id=req.actor_id,
            target_resource=req.target_resource,
            previous_value=prev_clean,
            updated_value=upd_clean,
            reason=req.reason,
            correlation_id=req.correlation_id,
            created_at_iso=req.created_at.isoformat(),
            prev_entry_hash=prev_hash or "GENESIS",
        )
        row = AuditEntrySchema(
            audit_entry_id=f"audc_{uuid.uuid4().hex[:14]}",
            grievance_id=req.grievance_id,
            sequence_number=seq,
            event_type=req.event_type,
            outcome=req.outcome,
            actor_id=req.actor_id,
            actor_role=req.actor_role,
            target_resource=req.target_resource,
            previous_value=prev_clean,
            updated_value=upd_clean,
            reason=req.reason,
            correlation_id=req.correlation_id,
            relevant_record_version=req.relevant_record_version,
            source_provenance=req.source_provenance,
            prev_entry_hash=prev_hash,
            entry_hash=entry_hash,
            created_at=req.created_at,
        )
        bucket.append(row)
        return row

    def record_standalone_audit(
        self,
        *,
        audit_entry: Any | None = None,
        case_audit: AuditRecordRequest | None = None,
        timeline_event: dict[str, Any] | None = None,
    ) -> AuditEntrySchema | None:
        _ = (audit_entry, timeline_event)
        if case_audit is None:
            return None
        return self._append_case_audit(case_audit)

    def list_messages(self, grievance_id: str) -> list[CommunicationMessageModel]:
        msgs = self._messages.get(grievance_id, [])
        out: list[CommunicationMessageModel] = []
        for m in msgs:
            atts = [a.model_copy(deep=True) for a in self._attempts.get(m.message_id, [])]
            out.append(m.model_copy(deep=True, update={"delivery_attempts": atts}))
        return out

    def get_message(
        self, grievance_id: str, message_id: str
    ) -> CommunicationMessageModel | None:
        for m in self._messages.get(grievance_id, []):
            if m.message_id == message_id:
                atts = [a.model_copy(deep=True) for a in self._attempts.get(m.message_id, [])]
                return m.model_copy(deep=True, update={"delivery_attempts": atts})
        return None

    def get_message_by_idempotency(
        self, grievance_id: str, idempotency_key: str
    ) -> CommunicationMessageModel | None:
        for m in self._messages.get(grievance_id, []):
            if m.idempotency_key == idempotency_key:
                atts = [a.model_copy(deep=True) for a in self._attempts.get(m.message_id, [])]
                return m.model_copy(deep=True, update={"delivery_attempts": atts})
        return None

    def create_message(
        self,
        *,
        message: CommunicationMessageModel,
        attempt: CommunicationDeliveryAttemptModel | None,
        audit_entry: Any | None = None,
        case_audit: AuditRecordRequest | None = None,
        timeline_event: dict[str, Any] | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> tuple[CommunicationMessageModel, bool]:
        existing = self.get_message_by_idempotency(
            message.grievance_id, message.idempotency_key
        )
        if existing is not None:
            return existing, True
        stored_msg = message.model_copy(deep=True, update={"delivery_attempts": []})
        self._messages.setdefault(message.grievance_id, []).append(stored_msg)
        atts: list[CommunicationDeliveryAttemptModel] = []
        if attempt is not None:
            att_copy = attempt.model_copy(deep=True)
            self._attempts.setdefault(message.message_id, []).append(att_copy)
            atts.append(att_copy)
        if case_audit is not None:
            self._append_case_audit(case_audit)
        return (
            stored_msg.model_copy(deep=True, update={"delivery_attempts": atts}),
            False,
        )

    def update_message(
        self,
        *,
        message: CommunicationMessageModel,
        expected_record_version: int,
        new_attempt: CommunicationDeliveryAttemptModel | None = None,
        ack_attempt_ref: str | None = None,
        ack_status: DeliveryStatusLiteral | None = None,
        ack_failure_reason: str | None = None,
        ack_at: datetime | None = None,
        audit_entry: Any | None = None,
        case_audit: AuditRecordRequest | None = None,
        timeline_event: dict[str, Any] | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> CommunicationMessageModel:
        bucket = self._messages.get(message.grievance_id, [])
        for idx, cur in enumerate(bucket):
            if cur.message_id == message.message_id:
                if cur.record_version != expected_record_version:
                    raise VersionConflictError(
                        f"Expected message version {expected_record_version}, "
                        f"found {cur.record_version}."
                    )
                updated = message.model_copy(
                    deep=True,
                    update={
                        "record_version": cur.record_version + 1,
                        "delivery_attempts": [],
                    },
                )
                bucket[idx] = updated
                att_bucket = self._attempts.setdefault(message.message_id, [])
                if new_attempt is not None:
                    att_bucket.append(new_attempt.model_copy(deep=True))
                if ack_attempt_ref and ack_status:
                    for a_idx, att in enumerate(att_bucket):
                        if att.provider_message_ref == ack_attempt_ref:
                            att_bucket[a_idx] = att.model_copy(
                                update={
                                    "status": ack_status,
                                    "failure_reason": ack_failure_reason,
                                    "acknowledged_at": ack_at,
                                }
                            )
                if case_audit is not None:
                    self._append_case_audit(case_audit)
                return updated.model_copy(
                    deep=True,
                    update={
                        "delivery_attempts": [a.model_copy(deep=True) for a in att_bucket]
                    },
                )
        raise KeyError(message.message_id)

    def list_audit_entries(self, grievance_id: str) -> list[AuditEntrySchema]:
        return [e.model_copy(deep=True) for e in self._audit_entries.get(grievance_id, [])]


class PostgresCommunicationStore:
    """Transactional PostgreSQL 16 B08 store using SELECT ... FOR UPDATE & hash chaining."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    @staticmethod
    def _to_profile(row: CaseCitizenContactProfileModel) -> StoredContactProfile:
        return StoredContactProfile(
            grievance_id=row.grievance_id,
            citizen_identifier=row.citizen_identifier,
            preferred_language=row.preferred_language,
            preferred_channel=cast(ChannelLiteral, row.preferred_channel),
            phone_verification_status=cast(
                VerificationStatusLiteral, row.phone_verification_status
            ),
            email_verification_status=cast(
                VerificationStatusLiteral, row.email_verification_status
            ),
            allow_portal_messages=row.allow_portal_messages,
            allow_email_messages=row.allow_email_messages,
            allow_sms_messages=row.allow_sms_messages,
            communication_restriction_note=row.communication_restriction_note,
            contact_provenance=row.contact_provenance,
            record_version=row.record_version,
            updated_at=row.updated_at,
        )

    @staticmethod
    def _to_attempt(
        row: CaseCommunicationDeliveryAttemptModel,
    ) -> CommunicationDeliveryAttemptModel:
        return CommunicationDeliveryAttemptModel(
            attempt_id=row.attempt_id,
            message_id=row.message_id,
            grievance_id=row.grievance_id,
            attempt_number=row.attempt_number,
            channel=cast(ChannelLiteral, row.channel),
            provider_name=row.provider_name,
            is_simulated=row.is_simulated,
            status=cast(DeliveryStatusLiteral, row.status),
            provider_message_ref=row.provider_message_ref,
            failure_reason=row.failure_reason,
            acknowledged_at=row.acknowledged_at,
            created_at=row.created_at,
        )

    @staticmethod
    def _to_message(
        row: CaseCommunicationMessageModel,
        attempts: list[CommunicationDeliveryAttemptModel],
    ) -> CommunicationMessageModel:
        return CommunicationMessageModel(
            message_id=row.message_id,
            grievance_id=row.grievance_id,
            thread_id=row.thread_id,
            reply_to_message_id=row.reply_to_message_id,
            linked_info_request_id=row.linked_info_request_id,
            direction=cast(MessageDirectionLiteral, row.direction),
            message_kind=cast(MessageKindLiteral, row.message_kind),
            is_citizen_visible=row.is_citizen_visible,
            channel=cast(ChannelLiteral, row.channel),
            language=row.language,
            sender_type=cast(Literal["OFFICER", "CITIZEN", "SYSTEM"], row.sender_type),
            sender_id=row.sender_id,
            sender_display_name=row.sender_display_name,
            recipient_ref=row.recipient_ref,
            template_id=row.template_id,
            template_version=row.template_version,
            subject=row.subject,
            original_body=row.original_body,
            translated_body=row.translated_body,
            translation_language=row.translation_language,
            translation_provenance=cast(
                TranslationProvenanceLiteral, row.translation_provenance
            ),
            translation_reviewed_by_actor_id=row.translation_reviewed_by_actor_id,
            attachment_evidence_ids=list(row.attachment_evidence_ids_json or []),
            delivery_status=cast(DeliveryStatusLiteral, row.delivery_status),
            delivery_mode_label=cast(
                Literal["INTERNAL_PORTAL", "LOCAL_TEST_SIMULATED", "UNCONFIGURED"],
                row.delivery_mode_label,
            ),
            is_simulated=row.is_simulated,
            provider_name=row.provider_name,
            provider_message_ref=row.provider_message_ref,
            retry_count=row.retry_count,
            max_retries=row.max_retries,
            failure_reason=row.failure_reason,
            correlation_id=row.correlation_id,
            idempotency_key=row.idempotency_key,
            response_deadline_at=row.response_deadline_at,
            required_evidence_items=list(row.required_evidence_items_json or []),
            review_status=cast(ResponseReviewStatusLiteral, row.review_status),
            reviewed_by_actor_id=row.reviewed_by_actor_id,
            review_note=row.review_note,
            reviewed_at=row.reviewed_at,
            record_version=row.record_version,
            created_at=row.created_at,
            updated_at=row.updated_at,
            delivery_attempts=attempts,
        )

    @staticmethod
    def _to_case_audit(row: CaseAuditEntryModel) -> AuditEntrySchema:
        return AuditEntrySchema(
            audit_entry_id=row.audit_entry_id,
            grievance_id=row.grievance_id,
            sequence_number=row.sequence_number,
            event_type=row.event_type,
            outcome=cast(Literal["SUCCESS", "DENIED"], row.outcome),
            actor_id=row.actor_id,
            actor_role=row.actor_role,
            target_resource=row.target_resource,
            previous_value=dict(row.previous_value_json or {}),
            updated_value=dict(row.updated_value_json or {}),
            reason=row.reason,
            correlation_id=row.correlation_id,
            relevant_record_version=row.relevant_record_version,
            source_provenance=row.source_provenance,
            prev_entry_hash=row.prev_entry_hash,
            entry_hash=row.entry_hash,
            created_at=row.created_at,
        )

    @staticmethod
    def _add_side_effects(
        session: Any,
        *,
        audit_entry: Any | None = None,
        case_audit: AuditRecordRequest | None = None,
        timeline_event: dict[str, Any] | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> None:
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
                    details_json={},
                    created_at=audit_entry.created_at,
                )
            )
        if case_audit is not None:
            last_row = (
                session.execute(
                    select(CaseAuditEntryModel)
                    .where(CaseAuditEntryModel.grievance_id == case_audit.grievance_id)
                    .order_by(CaseAuditEntryModel.sequence_number.desc())
                    .limit(1)
                    .with_for_update()
                )
                .scalars()
                .first()
            )
            seq = (last_row.sequence_number + 1) if last_row is not None else 1
            prev_hash = last_row.entry_hash if last_row is not None else "GENESIS"
            prev_clean = sanitize_audit_payload(case_audit.previous_value)
            upd_clean = sanitize_audit_payload(case_audit.updated_value)
            entry_hash = compute_audit_hash(
                grievance_id=case_audit.grievance_id,
                sequence_number=seq,
                event_type=case_audit.event_type,
                outcome=case_audit.outcome,
                actor_id=case_audit.actor_id,
                target_resource=case_audit.target_resource,
                previous_value=prev_clean,
                updated_value=upd_clean,
                reason=case_audit.reason,
                correlation_id=case_audit.correlation_id,
                created_at_iso=case_audit.created_at.isoformat(),
                prev_entry_hash=prev_hash,
            )
            session.add(
                CaseAuditEntryModel(
                    audit_entry_id=f"audc_{uuid.uuid4().hex[:14]}",
                    grievance_id=case_audit.grievance_id,
                    sequence_number=seq,
                    event_type=case_audit.event_type,
                    outcome=case_audit.outcome,
                    actor_id=case_audit.actor_id,
                    actor_role=case_audit.actor_role,
                    target_resource=case_audit.target_resource,
                    previous_value_json=prev_clean,
                    updated_value_json=upd_clean,
                    reason=case_audit.reason,
                    correlation_id=case_audit.correlation_id,
                    relevant_record_version=case_audit.relevant_record_version,
                    source_provenance=case_audit.source_provenance,
                    prev_entry_hash=prev_hash,
                    entry_hash=entry_hash,
                    created_at=case_audit.created_at,
                )
            )
        if timeline_event is not None:
            session.add(CaseTimelineEventModel(**timeline_event))
        if lifecycle_event is not None:
            lc = dict(lifecycle_event)
            lc["is_training_eligible"] = False
            session.add(GrievanceLifecycleEventModel(**lc))

    def get_contact_profile(self, grievance_id: str) -> StoredContactProfile | None:
        with self._db.session_factory() as session:
            row = session.execute(
                select(CaseCitizenContactProfileModel).where(
                    CaseCitizenContactProfileModel.grievance_id == grievance_id
                )
            ).scalar_one_or_none()
            return self._to_profile(row) if row is not None else None

    def save_contact_profile(
        self,
        *,
        profile: StoredContactProfile,
        expected_version: int | None,
        audit_entry: Any | None = None,
        case_audit: AuditRecordRequest | None = None,
        timeline_event: dict[str, Any] | None = None,
    ) -> StoredContactProfile:
        with self._db.session_factory() as session:
            row = session.execute(
                select(CaseCitizenContactProfileModel)
                .where(CaseCitizenContactProfileModel.grievance_id == profile.grievance_id)
                .with_for_update()
            ).scalar_one_or_none()
            if row is None:
                row = CaseCitizenContactProfileModel(
                    grievance_id=profile.grievance_id,
                    citizen_identifier=profile.citizen_identifier,
                    preferred_language=profile.preferred_language,
                    preferred_channel=profile.preferred_channel,
                    phone_verification_status=profile.phone_verification_status,
                    email_verification_status=profile.email_verification_status,
                    allow_portal_messages=profile.allow_portal_messages,
                    allow_email_messages=profile.allow_email_messages,
                    allow_sms_messages=profile.allow_sms_messages,
                    communication_restriction_note=profile.communication_restriction_note,
                    contact_provenance=profile.contact_provenance,
                    record_version=1,
                    updated_at=profile.updated_at,
                )
                session.add(row)
            else:
                if expected_version is not None and row.record_version != expected_version:
                    raise VersionConflictError(
                        f"Expected contact profile version {expected_version}, "
                        f"found {row.record_version}."
                    )
                row.preferred_language = profile.preferred_language
                row.preferred_channel = profile.preferred_channel
                row.allow_portal_messages = profile.allow_portal_messages
                row.allow_email_messages = profile.allow_email_messages
                row.allow_sms_messages = profile.allow_sms_messages
                row.communication_restriction_note = profile.communication_restriction_note
                row.record_version += 1
                row.updated_at = profile.updated_at
            self._add_side_effects(
                session,
                audit_entry=audit_entry,
                case_audit=case_audit,
                timeline_event=timeline_event,
            )
            session.commit()
            session.refresh(row)
            return self._to_profile(row)

    def _load_attempts_map(
        self, session: Any, grievance_id: str
    ) -> dict[str, list[CommunicationDeliveryAttemptModel]]:
        rows = (
            session.execute(
                select(CaseCommunicationDeliveryAttemptModel)
                .where(CaseCommunicationDeliveryAttemptModel.grievance_id == grievance_id)
                .order_by(CaseCommunicationDeliveryAttemptModel.attempt_number.asc())
            )
            .scalars()
            .all()
        )
        by_msg: dict[str, list[CommunicationDeliveryAttemptModel]] = {}
        for r in rows:
            by_msg.setdefault(r.message_id, []).append(self._to_attempt(r))
        return by_msg

    def list_messages(self, grievance_id: str) -> list[CommunicationMessageModel]:
        with self._db.session_factory() as session:
            rows = (
                session.execute(
                    select(CaseCommunicationMessageModel)
                    .where(CaseCommunicationMessageModel.grievance_id == grievance_id)
                    .order_by(CaseCommunicationMessageModel.created_at.asc())
                )
                .scalars()
                .all()
            )
            att_map = self._load_attempts_map(session, grievance_id)
            return [self._to_message(r, att_map.get(r.message_id, [])) for r in rows]

    def get_message(
        self, grievance_id: str, message_id: str
    ) -> CommunicationMessageModel | None:
        with self._db.session_factory() as session:
            row = session.execute(
                select(CaseCommunicationMessageModel).where(
                    CaseCommunicationMessageModel.grievance_id == grievance_id,
                    CaseCommunicationMessageModel.message_id == message_id,
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            atts = [
                self._to_attempt(a)
                for a in session.execute(
                    select(CaseCommunicationDeliveryAttemptModel)
                    .where(CaseCommunicationDeliveryAttemptModel.message_id == message_id)
                    .order_by(CaseCommunicationDeliveryAttemptModel.attempt_number.asc())
                )
                .scalars()
                .all()
            ]
            return self._to_message(row, atts)

    def get_message_by_idempotency(
        self, grievance_id: str, idempotency_key: str
    ) -> CommunicationMessageModel | None:
        with self._db.session_factory() as session:
            row = session.execute(
                select(CaseCommunicationMessageModel).where(
                    CaseCommunicationMessageModel.grievance_id == grievance_id,
                    CaseCommunicationMessageModel.idempotency_key == idempotency_key,
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            atts = [
                self._to_attempt(a)
                for a in session.execute(
                    select(CaseCommunicationDeliveryAttemptModel)
                    .where(CaseCommunicationDeliveryAttemptModel.message_id == row.message_id)
                    .order_by(CaseCommunicationDeliveryAttemptModel.attempt_number.asc())
                )
                .scalars()
                .all()
            ]
            return self._to_message(row, atts)

    def create_message(
        self,
        *,
        message: CommunicationMessageModel,
        attempt: CommunicationDeliveryAttemptModel | None,
        audit_entry: Any | None = None,
        case_audit: AuditRecordRequest | None = None,
        timeline_event: dict[str, Any] | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> tuple[CommunicationMessageModel, bool]:
        with self._db.session_factory() as session:
            existing = session.execute(
                select(CaseCommunicationMessageModel).where(
                    CaseCommunicationMessageModel.grievance_id == message.grievance_id,
                    CaseCommunicationMessageModel.idempotency_key == message.idempotency_key,
                )
            ).scalar_one_or_none()
            if existing is not None:
                atts = [
                    self._to_attempt(a)
                    for a in session.execute(
                        select(CaseCommunicationDeliveryAttemptModel)
                        .where(
                            CaseCommunicationDeliveryAttemptModel.message_id
                            == existing.message_id
                        )
                        .order_by(CaseCommunicationDeliveryAttemptModel.attempt_number.asc())
                    )
                    .scalars()
                    .all()
                ]
                return self._to_message(existing, atts), True

            row = CaseCommunicationMessageModel(
                message_id=message.message_id,
                grievance_id=message.grievance_id,
                thread_id=message.thread_id,
                reply_to_message_id=message.reply_to_message_id,
                linked_info_request_id=message.linked_info_request_id,
                direction=message.direction,
                message_kind=message.message_kind,
                is_citizen_visible=message.is_citizen_visible,
                channel=message.channel,
                language=message.language,
                sender_type=message.sender_type,
                sender_id=message.sender_id,
                sender_display_name=message.sender_display_name,
                recipient_ref=message.recipient_ref,
                template_id=message.template_id,
                template_version=message.template_version,
                subject=message.subject,
                original_body=message.original_body,
                translated_body=message.translated_body,
                translation_language=message.translation_language,
                translation_provenance=message.translation_provenance,
                translation_reviewed_by_actor_id=message.translation_reviewed_by_actor_id,
                attachment_evidence_ids_json=list(message.attachment_evidence_ids),
                delivery_status=message.delivery_status,
                delivery_mode_label=message.delivery_mode_label,
                is_simulated=message.is_simulated,
                provider_name=message.provider_name,
                provider_message_ref=message.provider_message_ref,
                retry_count=message.retry_count,
                max_retries=message.max_retries,
                failure_reason=message.failure_reason,
                correlation_id=message.correlation_id,
                idempotency_key=message.idempotency_key,
                response_deadline_at=message.response_deadline_at,
                required_evidence_items_json=list(message.required_evidence_items),
                review_status=message.review_status,
                reviewed_by_actor_id=message.reviewed_by_actor_id,
                review_note=message.review_note,
                reviewed_at=message.reviewed_at,
                record_version=1,
                created_at=message.created_at,
                updated_at=message.updated_at,
            )
            session.add(row)
            session.flush()
            atts_out: list[CommunicationDeliveryAttemptModel] = []
            if attempt is not None:
                att_row = CaseCommunicationDeliveryAttemptModel(
                    attempt_id=attempt.attempt_id,
                    message_id=attempt.message_id,
                    grievance_id=attempt.grievance_id,
                    attempt_number=attempt.attempt_number,
                    channel=attempt.channel,
                    provider_name=attempt.provider_name,
                    is_simulated=attempt.is_simulated,
                    status=attempt.status,
                    provider_message_ref=attempt.provider_message_ref,
                    failure_reason=attempt.failure_reason,
                    acknowledged_at=attempt.acknowledged_at,
                    created_at=attempt.created_at,
                )
                session.add(att_row)
                atts_out.append(attempt)
            self._add_side_effects(
                session,
                audit_entry=audit_entry,
                case_audit=case_audit,
                timeline_event=timeline_event,
                lifecycle_event=lifecycle_event,
            )
            session.commit()
            session.refresh(row)
            return self._to_message(row, atts_out), False

    def update_message(
        self,
        *,
        message: CommunicationMessageModel,
        expected_record_version: int,
        new_attempt: CommunicationDeliveryAttemptModel | None = None,
        ack_attempt_ref: str | None = None,
        ack_status: DeliveryStatusLiteral | None = None,
        ack_failure_reason: str | None = None,
        ack_at: datetime | None = None,
        audit_entry: Any | None = None,
        case_audit: AuditRecordRequest | None = None,
        timeline_event: dict[str, Any] | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> CommunicationMessageModel:
        with self._db.session_factory() as session:
            row = session.execute(
                select(CaseCommunicationMessageModel)
                .where(
                    CaseCommunicationMessageModel.grievance_id == message.grievance_id,
                    CaseCommunicationMessageModel.message_id == message.message_id,
                )
                .with_for_update()
            ).scalar_one_or_none()
            if row is None:
                raise KeyError(message.message_id)
            if row.record_version != expected_record_version:
                raise VersionConflictError(
                    f"Expected message version {expected_record_version}, "
                    f"found {row.record_version}."
                )
            row.delivery_status = message.delivery_status
            row.delivery_mode_label = message.delivery_mode_label
            row.is_simulated = message.is_simulated
            row.provider_name = message.provider_name
            row.provider_message_ref = message.provider_message_ref
            row.retry_count = message.retry_count
            row.failure_reason = message.failure_reason
            row.review_status = message.review_status
            row.reviewed_by_actor_id = message.reviewed_by_actor_id
            row.review_note = message.review_note
            row.reviewed_at = message.reviewed_at
            row.record_version += 1
            row.updated_at = message.updated_at

            if new_attempt is not None:
                session.add(
                    CaseCommunicationDeliveryAttemptModel(
                        attempt_id=new_attempt.attempt_id,
                        message_id=new_attempt.message_id,
                        grievance_id=new_attempt.grievance_id,
                        attempt_number=new_attempt.attempt_number,
                        channel=new_attempt.channel,
                        provider_name=new_attempt.provider_name,
                        is_simulated=new_attempt.is_simulated,
                        status=new_attempt.status,
                        provider_message_ref=new_attempt.provider_message_ref,
                        failure_reason=new_attempt.failure_reason,
                        acknowledged_at=new_attempt.acknowledged_at,
                        created_at=new_attempt.created_at,
                    )
                )
            if ack_attempt_ref and ack_status:
                att_row = session.execute(
                    select(CaseCommunicationDeliveryAttemptModel).where(
                        CaseCommunicationDeliveryAttemptModel.message_id == message.message_id,
                        CaseCommunicationDeliveryAttemptModel.provider_message_ref
                        == ack_attempt_ref,
                    )
                ).scalar_one_or_none()
                if att_row is not None:
                    att_row.status = ack_status
                    att_row.failure_reason = ack_failure_reason
                    att_row.acknowledged_at = ack_at

            self._add_side_effects(
                session,
                audit_entry=audit_entry,
                case_audit=case_audit,
                timeline_event=timeline_event,
                lifecycle_event=lifecycle_event,
            )
            session.commit()
            session.refresh(row)
            atts = [
                self._to_attempt(a)
                for a in session.execute(
                    select(CaseCommunicationDeliveryAttemptModel)
                    .where(
                        CaseCommunicationDeliveryAttemptModel.message_id == message.message_id
                    )
                    .order_by(CaseCommunicationDeliveryAttemptModel.attempt_number.asc())
                )
                .scalars()
                .all()
            ]
            return self._to_message(row, atts)

    def list_audit_entries(self, grievance_id: str) -> list[AuditEntrySchema]:
        with self._db.session_factory() as session:
            rows = (
                session.execute(
                    select(CaseAuditEntryModel)
                    .where(CaseAuditEntryModel.grievance_id == grievance_id)
                    .order_by(CaseAuditEntryModel.sequence_number.asc())
                )
                .scalars()
                .all()
            )
            return [self._to_case_audit(r) for r in rows]

    def list_global_audit_for_grievance(self, grievance_id: str) -> list[AuditLogModel]:
        with self._db.session_factory() as session:
            target_pattern = f"%{grievance_id}%"
            return list(
                session.execute(
                    select(AuditLogModel)
                    .where(AuditLogModel.target_resource.like(target_pattern))
                    .order_by(AuditLogModel.created_at.desc())
                    .limit(func.greatest(200, 200))
                )
                .scalars()
                .all()
            )

    def record_standalone_audit(
        self,
        *,
        audit_entry: Any | None = None,
        case_audit: AuditRecordRequest | None = None,
        timeline_event: dict[str, Any] | None = None,
    ) -> None:
        with self._db.session_factory() as session:
            self._add_side_effects(
                session,
                audit_entry=audit_entry,
                case_audit=case_audit,
                timeline_event=timeline_event,
            )
            session.commit()
