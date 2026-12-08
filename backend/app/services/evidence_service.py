import logging
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, cast

from app.core.audit import AuditEventRecord, InMemoryAuditLog
from app.core.authz import authorize_case_mutation, authorize_case_read
from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.evidence import (
    EvidenceAccessEventItem,
    EvidenceAccessHistoryResponse,
    EvidenceInventoryResponse,
    EvidenceMetadataResponse,
    EvidenceOcrResponse,
    EvidenceRescanResponse,
    EvidenceSensitivityLiteral,
    EvidenceUploadResponse,
)
from app.schemas.grievance import CaseTimelineEvent
from app.services.evidence_security import (
    EvidenceValidationError,
    MalwareScannerProvider,
    authorize_evidence_access,
    authorize_evidence_upload,
    build_evidence_response_headers,
    evaluate_scanner_verdict,
    validate_uploaded_file_structure,
)
from app.services.evidence_storage import (
    EmptyUploadError,
    EvidenceSizeLimitError,
    InvalidByteRangeError,
    LocalPrivateEvidenceStorageProvider,
    MissingStorageObjectError,
    StorageSecurityError,
    resolve_http_byte_range,
)
from app.services.grievance_repo import (
    GrievanceRepository,
    StoredEvidenceOcrRecord,
    StoredEvidenceRecord,
    StoredGrievance,
    build_evidence_id,
    build_timeline_event_id,
)
from app.services.ocr_provider import (
    OcrInput,
    OcrProvider,
    UnavailableOcrProvider,
    resolve_ocr_mode,
    safe_extract_ocr,
)

logger = logging.getLogger("cipher.evidence")

EvidenceActionLiteral = Literal[
    "UPLOADED",
    "SCAN_UPDATED",
    "PREVIEWED",
    "DOWNLOADED",
    "STREAMED",
    "OCR_ACCESSED",
    "OCR_EXECUTED",
    "DENIED",
]


@dataclass(frozen=True, slots=True)
class BinaryContentStream:
    """Authorized streaming response descriptor for /content and /stream routes."""

    status_code: int
    headers: dict[str, str]
    chunks: Iterator[bytes]


class EvidenceService:
    """Orchestrates quarantine storage, malware scanning, streaming, OCR, and audits."""

    def __init__(
        self,
        *,
        repo: GrievanceRepository,
        audit_log: InMemoryAuditLog,
        storage: LocalPrivateEvidenceStorageProvider,
        scanner: MalwareScannerProvider,
        ocr_provider: OcrProvider,
        settings: Settings,
    ) -> None:
        self._repo = repo
        self._audit_log = audit_log
        self._storage = storage
        self._scanner = scanner
        self._ocr_provider = ocr_provider
        self._settings = settings

    def _require_existing(self, grievance_id: str) -> StoredGrievance:
        item = self._repo.get_by_id(grievance_id)
        if item is None:
            raise AppError(
                status_code=404,
                code="GRIEVANCE_NOT_FOUND",
                title="Grievance Not Found",
                message=f"No grievance found matching identifier '{grievance_id}'.",
            )
        return item

    @staticmethod
    def _actor_has_sensitive_clearance(actor: AdministratorIdentity) -> bool:
        return bool(
            actor.permissions.can_view_sensitive_fields
            and actor.sensitive_clearance
            and "ROLE_READONLY_AUDITOR" not in actor.roles
        )

    @staticmethod
    def _can_actor_mutate(actor: AdministratorIdentity) -> bool:
        return bool(
            actor.permissions.can_update_status and "ROLE_READONLY_AUDITOR" not in actor.roles
        )

    def _to_metadata_dto(
        self,
        row: StoredEvidenceRecord,
        *,
        actor: AdministratorIdentity,
    ) -> EvidenceMetadataResponse:
        can_mutate = self._can_actor_mutate(actor)
        can_view_sensitive = self._actor_has_sensitive_clearance(actor)
        sensitive_blocked = (
            row.sensitivity_level in {"SENSITIVE_PII", "RESTRICTED_SAFEGUARDING"}
            and not can_view_sensitive
        )
        effective_availability = (
            "RESTRICTED_REDACTION" if sensitive_blocked else row.availability_status
        )
        unavailable_reason = (
            "Sensitive evidence requires explicit safeguarding clearance."
            if sensitive_blocked
            else row.unavailable_reason
        )
        is_accessible = (
            not sensitive_blocked
            and effective_availability == "AVAILABLE"
            and row.quarantine_state == "RELEASED"
            and row.scan_status == "CLEAN"
        )
        base_url = f"/api/v1/grievances/{row.grievance_id}/evidence/{row.evidence_id}"
        preview_url = (
            f"{base_url}/content?disposition=inline"
            if is_accessible
            and row.supports_inline_preview
            and row.validated_mime_type != "text/plain"
            else None
        )
        download_url = f"{base_url}/content" if is_accessible else None
        stream_url = (
            f"{base_url}/stream" if is_accessible and row.supports_media_streaming else None
        )
        rescan_allowed = (
            can_mutate
            and not sensitive_blocked
            and row.quarantine_state == "QUARANTINED"
            and row.scan_status in {"PENDING_SCAN", "SCAN_UNAVAILABLE", "SCAN_FAILED"}
        )
        ocr_allowed = can_mutate and is_accessible and row.media_kind in {"document", "image"}

        return EvidenceMetadataResponse(
            evidence_id=row.evidence_id,
            grievance_id=row.grievance_id,
            original_display_filename=(
                f"[Protected Attachment · {row.evidence_id}]"
                if sensitive_blocked
                else row.original_display_filename
            ),
            validated_mime_type=row.validated_mime_type,
            media_kind=row.media_kind,
            size_bytes=row.size_bytes,
            sha256_checksum=row.sha256_checksum,
            storage_reference_id=row.evidence_id,
            uploaded_by_actor_id=row.uploaded_by_actor_id,
            uploaded_by_name=row.uploaded_by_name,
            uploaded_at=row.uploaded_at,
            data_provenance=row.data_provenance,
            is_demo=row.is_demo,
            is_original_citizen_media=row.is_original_citizen_media,
            is_derived_artifact=row.is_derived_artifact,
            quarantine_state=row.quarantine_state,
            scan_status=row.scan_status,
            scanner_id=row.scanner_id,
            scanner_version=row.scanner_version,
            scanner_definitions_info=row.scanner_definitions_info,
            scanned_at=row.scanned_at,
            sensitivity_level=row.sensitivity_level,
            availability_status=effective_availability,
            unavailable_reason=unavailable_reason,
            supports_inline_preview=row.supports_inline_preview and is_accessible,
            supports_media_streaming=row.supports_media_streaming and is_accessible,
            preview_url=preview_url,
            download_url=download_url,
            stream_url=stream_url,
            rescan_allowed=rescan_allowed,
            ocr_allowed=ocr_allowed,
            retention_policy_code=row.retention_policy_code,
            legal_hold_active=row.legal_hold_active,
        )

    @staticmethod
    def _ocr_record_to_dto(row: StoredEvidenceOcrRecord) -> EvidenceOcrResponse:
        return EvidenceOcrResponse(
            ocr_record_id=row.ocr_record_id,
            evidence_id=row.evidence_id,
            grievance_id=row.grievance_id,
            extraction_mode=row.extraction_mode,
            ocr_status=row.ocr_status,
            unavailable_reason=row.unavailable_reason,
            provider_id=row.provider_id,
            provider_version=row.provider_version,
            model_name=row.model_name,
            extraction_version=row.extraction_version,
            source_sha256_checksum=row.source_sha256_checksum,
            pages_processed=row.pages_processed,
            page_limit_applied=row.page_limit_applied,
            truncated_output=row.truncated_output,
            extracted_text=row.extracted_text,
            confidence_score=row.confidence_score,
            confidence_calibration=row.confidence_calibration,
            data_provenance=row.data_provenance,
            is_demo=row.is_demo,
            is_untrusted_text=True,
            officer_verified_status=row.officer_verified_status,
            processed_at=row.processed_at,
            failure_reason=row.failure_reason,
        )

    def _reconcile_row_storage_health(
        self,
        row: StoredEvidenceRecord,
        *,
        actor: AdministratorIdentity,
        request_id: str,
    ) -> StoredEvidenceRecord:
        if (
            row.availability_status == "AVAILABLE"
            and row.quarantine_state == "RELEASED"
            and row.scan_status == "CLEAN"
            and (
                not row.opaque_storage_key
                or not self._storage.object_exists(row.opaque_storage_key)
            )
        ):
            audit_evt = self._audit_log.build_entry(
                event_type="EVIDENCE_STORAGE_MISSING",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{row.grievance_id}:evidence:{row.evidence_id}",
                outcome="DENIED",
                reason_code="MISSING_STORAGE_OBJECT",
                request_id=request_id,
            )
            updated = self._repo.mark_evidence_storage_issue(
                grievance_id=row.grievance_id,
                evidence_id=row.evidence_id,
                availability_status="MISSING_STORAGE_OBJECT",
                unavailable_reason=(
                    "Backing immutable object is absent from private storage."
                ),
                updated_at=datetime.now(UTC),
                audit_record=audit_evt,
            )
            self._audit_log.append_committed_entry(audit_evt)
            return updated
        return row

    def reconcile_orphan_quarantine(self, *, min_age_seconds: int = 3600) -> int:
        """Remove unreferenced .part quarantine files left by aborted uploads."""
        active_ids = self._repo.list_referenced_quarantine_ids()
        return self._storage.cleanup_orphan_quarantine_files(
            referenced_quarantine_ids=active_ids,
            min_age_seconds=min_age_seconds,
        )

    def get_evidence_inventory(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str,
    ) -> EvidenceInventoryResponse:
        grievance = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=grievance,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        self._audit_log.record(
            event_type="EVIDENCE_INVENTORY_ACCESSED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:evidence",
            outcome="SUCCESS",
            reason_code="AUTHORIZED_EVIDENCE_LIST",
            request_id=request_id,
        )
        rows = self._repo.list_evidence_attachments(grievance_id)
        reconciled = [
            self._reconcile_row_storage_health(row, actor=actor, request_id=request_id)
            for row in rows
        ]
        dtos = [self._to_metadata_dto(row, actor=actor) for row in reconciled]

        scanner_ok, scanner_ver, scanner_note = self._scanner.status_summary()

        intake = self._repo.get_intake_by_grievance_id(grievance_id)
        original_voice = next(
            (
                item
                for item in dtos
                if item.is_original_citizen_media
                and item.media_kind == "audio"
                and item.availability_status == "AVAILABLE"
                and item.stream_url is not None
            ),
            None,
        )
        if original_voice is not None:
            voice_note = (
                "Authorized original citizen audio stream ready "
                f"({original_voice.evidence_id})."
            )
        elif intake is not None and intake.voice_recording_available:
            voice_note = (
                "Deferred / Unavailable — intake metadata notes a citizen voice submission, "
                "but no authentic CLEAN original citizen audio object is stored in the vault "
                "(officer uploads are excluded from M03-03)."
            )
        else:
            voice_note = "No original citizen voice recording attached to this grievance."

        return EvidenceInventoryResponse(
            grievance_id=grievance_id,
            availability_status="AVAILABLE",
            can_upload_evidence=self._can_actor_mutate(actor),
            scanner_status_note=scanner_note,
            scanner_id=self._scanner.scanner_id if scanner_ok else "NONE",
            scanner_version=scanner_ver if scanner_ok else None,
            original_voice_evidence_id=(
                original_voice.evidence_id if original_voice else None
            ),
            original_voice_status_note=voice_note,
            items=dtos,
        )

    def upload_evidence(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        raw_filename: str,
        declared_mime_type: str,
        chunks: Iterable[bytes],
        request_id: str,
        sensitivity_level: EvidenceSensitivityLiteral | None = None,
    ) -> EvidenceUploadResponse:
        grievance = self._require_existing(grievance_id)
        authorize_evidence_upload(
            actor=actor,
            grievance=grievance,
            audit_log=self._audit_log,
            request_id=request_id,
        )

        target_sensitivity: EvidenceSensitivityLiteral = (
            "RESTRICTED_SAFEGUARDING"
            if grievance.is_restricted
            else (sensitivity_level or "STANDARD")
        )
        if (
            target_sensitivity in {"SENSITIVE_PII", "RESTRICTED_SAFEGUARDING"}
            and not self._actor_has_sensitive_clearance(actor)
            and grievance.is_restricted is False
        ):
            raise AppError(
                status_code=403,
                code="FORBIDDEN_SENSITIVE_CLASSIFICATION",
                title="Clearance Required",
                message=(
                    "Tagging sensitive or safeguarding evidence requires sensitive clearance."
                ),
            )

        try:
            q_res = self._storage.put_quarantine_stream(
                chunks,
                max_bytes=self._settings.max_evidence_upload_bytes,
            )
        except EmptyUploadError as exc:
            raise AppError(
                status_code=400,
                code="EMPTY_EVIDENCE_UPLOAD",
                title="Empty File Rejected",
                message=str(exc),
            ) from exc
        except EvidenceSizeLimitError as exc:
            raise AppError(
                status_code=413,
                code="EVIDENCE_TOO_LARGE",
                title="File Size Limit Exceeded",
                message=str(exc),
            ) from exc
        except StorageSecurityError as exc:
            raise AppError(
                status_code=400,
                code="STORAGE_SECURITY_ERROR",
                title="Storage Validation Failed",
                message=str(exc),
            ) from exc

        q_path = self._storage.get_quarantine_file_path(q_res.opaque_quarantine_id)
        try:
            sig = validate_uploaded_file_structure(
                q_path,
                raw_filename=raw_filename,
                declared_mime_type=declared_mime_type,
                max_image_pixels=self._settings.ocr_max_image_pixels,
            )
        except EvidenceValidationError as exc:
            self._storage.discard_quarantine(q_res.opaque_quarantine_id)
            self._audit_log.record(
                event_type="ACCESS_DENIED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{grievance_id}:evidence",
                outcome="DENIED",
                reason_code="INVALID_EVIDENCE_SIGNATURE_OR_STRUCTURE",
                request_id=request_id,
            )
            raise AppError(
                status_code=422,
                code="INVALID_EVIDENCE_FORMAT",
                title="Invalid Evidence File",
                message=str(exc),
            ) from exc

        existing = self._repo.find_active_evidence_by_sha256(
            grievance_id, q_res.sha256_checksum
        )
        if existing is not None:
            self._storage.discard_quarantine(q_res.opaque_quarantine_id)
            audit_evt = self._audit_log.record(
                event_type="EVIDENCE_UPLOAD_DEDUPLICATED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{grievance_id}:evidence:{existing.evidence_id}",
                outcome="SUCCESS",
                reason_code="DUPLICATE_SHA256_RETRY",
                request_id=request_id,
            )
            return EvidenceUploadResponse(
                evidence=self._to_metadata_dto(existing, actor=actor),
                deduplicated=True,
                audit_event_id=audit_evt.audit_id,
                grievance_version=grievance.version,
                evidence_count=grievance.evidence_count,
            )

        scan_res = evaluate_scanner_verdict(
            self._scanner,
            q_path,
            sha256_checksum=q_res.sha256_checksum,
        )
        now = datetime.now(UTC)
        evidence_id = build_evidence_id()
        provenance = "DEMONSTRATION" if grievance.is_demo else "VERIFIED_REAL"

        promoted_key: str | None = None
        quarantine_id: str | None = q_res.opaque_quarantine_id
        if scan_res.scan_status == "CLEAN":
            target_key = f"obj_{evidence_id}"
            try:
                promoted_key = self._storage.promote_to_immutable(
                    opaque_quarantine_id=q_res.opaque_quarantine_id,
                    target_storage_key=target_key,
                    expected_sha256=q_res.sha256_checksum,
                )
            except Exception as exc:
                self._storage.discard_quarantine(q_res.opaque_quarantine_id)
                raise AppError(
                    status_code=500,
                    code="EVIDENCE_PROMOTION_FAILED",
                    title="Evidence Storage Promotion Failed",
                    message="Unable to promote verified clean upload into immutable storage.",
                ) from exc
            quarantine_id = None
            quarantine_state = "RELEASED"
            availability_status = "AVAILABLE"
            unavailable_reason = None
        elif scan_res.scan_status == "INFECTED":
            self._storage.discard_quarantine(q_res.opaque_quarantine_id)
            quarantine_id = None
            quarantine_state = "REJECTED"
            availability_status = "SCAN_BLOCKED"
            unavailable_reason = scan_res.detail
        elif scan_res.scan_status == "SCAN_FAILED":
            quarantine_state = "QUARANTINED"
            availability_status = "SCAN_BLOCKED"
            unavailable_reason = scan_res.detail
        else:
            quarantine_state = "QUARANTINED"
            availability_status = "PENDING_SCAN"
            unavailable_reason = scan_res.detail

        record = StoredEvidenceRecord(
            evidence_id=evidence_id,
            grievance_id=grievance_id,
            original_display_filename=sig.sanitized_filename,
            declared_mime_type=declared_mime_type.split(";", 1)[0].strip().lower(),
            validated_mime_type=sig.validated_mime_type,
            media_kind=sig.media_kind,
            size_bytes=q_res.size_bytes,
            sha256_checksum=q_res.sha256_checksum,
            storage_provider_id=self._storage.provider_id,
            opaque_quarantine_id=quarantine_id,
            opaque_storage_key=promoted_key,
            quarantine_state=quarantine_state,
            scan_status=scan_res.scan_status,
            scanner_id=scan_res.scanner_id,
            scanner_version=scan_res.scanner_version,
            scanner_definitions_info=scan_res.scanner_definitions_info,
            scan_detail=scan_res.detail,
            scanned_at=scan_res.scanned_at,
            availability_status=availability_status,
            unavailable_reason=unavailable_reason,
            sensitivity_level=target_sensitivity,
            # Officer uploads are never mislabeled as citizen media (M03-03).
            is_original_citizen_media=False,
            is_derived_artifact=False,
            supports_inline_preview=sig.supports_inline_preview,
            supports_media_streaming=sig.supports_media_streaming,
            data_provenance=provenance,
            is_demo=grievance.is_demo,
            uploaded_by_actor_id=actor.actor_id,
            uploaded_by_name=actor.display_name,
            uploaded_at=now,
            retention_policy_code=None,
            retention_hold_until=None,
            legal_hold_active=False,
            created_at=now,
            updated_at=now,
        )

        actor_role = actor.roles[0] if actor.roles else actor.role_label
        timeline_event = CaseTimelineEvent(
            event_id=build_timeline_event_id(),
            grievance_id=grievance_id,
            event_type=(
                "EVIDENCE_INFECTED_REJECTED"
                if scan_res.scan_status == "INFECTED"
                else "EVIDENCE_UPLOADED"
            ),
            title=(
                "Infected evidence rejected in quarantine"
                if scan_res.scan_status == "INFECTED"
                else "Evidence attachment uploaded"
            ),
            description=(
                f"Officer uploaded '{sig.sanitized_filename}' ({sig.validated_mime_type}, "
                f"{q_res.size_bytes} bytes); scan status={scan_res.scan_status}."
            ),
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor_role,
            created_at=now,
            metadata={
                "evidence_id": evidence_id,
                "scan_status": scan_res.scan_status,
                "quarantine_state": quarantine_state,
            },
        )
        audit_evt = AuditEventRecord(
            audit_id=f"aud_{now.strftime('%Y%m%d%H%M%S')}_{evidence_id[-6:]}",
            event_type="UPLOADED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:evidence:{evidence_id}",
            outcome="DENIED" if scan_res.scan_status == "INFECTED" else "SUCCESS",
            reason_code=f"UPLOAD_SCAN_{scan_res.scan_status}",
            request_id=request_id,
            created_at=now,
        )

        try:
            saved, updated_grievance = self._repo.create_evidence_attachment(
                record=record,
                event=timeline_event,
                audit_record=audit_evt,
            )
        except Exception as exc:
            if promoted_key:
                self._storage.compensate_rollback_promoted_object(promoted_key)
            if quarantine_id:
                self._storage.discard_quarantine(quarantine_id)
            logger.exception("Evidence database commit failed; compensated storage cleanup.")
            raise AppError(
                status_code=500,
                code="EVIDENCE_PERSISTENCE_FAILED",
                title="Evidence Metadata Commit Failed",
                message="Database persistence failed; uploaded binary was safely cleaned up.",
            ) from exc

        return EvidenceUploadResponse(
            evidence=self._to_metadata_dto(saved, actor=actor),
            deduplicated=False,
            audit_event_id=audit_evt.audit_id,
            grievance_version=updated_grievance.version,
            evidence_count=updated_grievance.evidence_count,
        )

    def rescan_evidence(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        evidence_id: str,
        request_id: str,
    ) -> EvidenceRescanResponse:
        grievance = self._require_existing(grievance_id)
        authorize_case_mutation(
            actor=actor,
            grievance=grievance,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        row = self._repo.get_evidence_attachment(grievance_id, evidence_id)
        if row is None:
            raise AppError(
                status_code=404,
                code="EVIDENCE_NOT_FOUND",
                title="Evidence Not Found",
                message="Requested evidence attachment does not exist for this grievance.",
            )
        if row.sensitivity_level in {
            "SENSITIVE_PII",
            "RESTRICTED_SAFEGUARDING",
        } and not self._actor_has_sensitive_clearance(actor):
            raise AppError(
                status_code=403,
                code="FORBIDDEN_SENSITIVE_EVIDENCE",
                title="Sensitive Clearance Required",
                message="Rescanning sensitive evidence requires explicit clearance.",
            )

        now = datetime.now(UTC)
        if row.quarantine_state == "RELEASED" and row.opaque_storage_key:
            reconciled = self._reconcile_row_storage_health(
                row, actor=actor, request_id=request_id
            )
            audit_evt = self._audit_log.record(
                event_type="SCAN_UPDATED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{grievance_id}:evidence:{evidence_id}",
                outcome="SUCCESS",
                reason_code="ALREADY_RELEASED_CLEAN",
                request_id=request_id,
            )
            return EvidenceRescanResponse(
                evidence=self._to_metadata_dto(reconciled, actor=actor),
                audit_event_id=audit_evt.audit_id,
            )

        if not row.opaque_quarantine_id or not self._storage.quarantine_exists(
            row.opaque_quarantine_id
        ):
            audit_evt = self._audit_log.build_entry(
                event_type="SCAN_UPDATED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{grievance_id}:evidence:{evidence_id}",
                outcome="DENIED",
                reason_code="QUARANTINE_FILE_MISSING",
                request_id=request_id,
            )
            updated = self._repo.mark_evidence_storage_issue(
                grievance_id=grievance_id,
                evidence_id=evidence_id,
                availability_status="MISSING_STORAGE_OBJECT",
                unavailable_reason="Quarantined upload file is missing prior to rescan.",
                updated_at=now,
                audit_record=audit_evt,
            )
            self._audit_log.append_committed_entry(audit_evt)
            return EvidenceRescanResponse(
                evidence=self._to_metadata_dto(updated, actor=actor),
                audit_event_id=audit_evt.audit_id,
            )

        q_path = self._storage.get_quarantine_file_path(row.opaque_quarantine_id)
        scan_res = evaluate_scanner_verdict(
            self._scanner,
            q_path,
            sha256_checksum=row.sha256_checksum,
        )

        promoted_key = row.opaque_storage_key
        quarantine_id: str | None = row.opaque_quarantine_id
        if scan_res.scan_status == "CLEAN":
            target_key = f"obj_{evidence_id}"
            try:
                promoted_key = self._storage.promote_to_immutable(
                    opaque_quarantine_id=row.opaque_quarantine_id,
                    target_storage_key=target_key,
                    expected_sha256=row.sha256_checksum,
                )
            except StorageSecurityError as exc:
                self._storage.discard_quarantine(row.opaque_quarantine_id)
                audit_evt = AuditEventRecord(
                    audit_id=f"aud_tamper_{evidence_id[-6:]}",
                    event_type="SCAN_UPDATED",
                    actor_id=actor.actor_id,
                    persona_id=actor.persona_id,
                    target_resource=f"grievance:{grievance_id}:evidence:{evidence_id}",
                    outcome="DENIED",
                    reason_code="QUARANTINE_CHECKSUM_MISMATCH",
                    request_id=request_id,
                    created_at=now,
                )
                self._repo.update_evidence_scan_state(
                    grievance_id=grievance_id,
                    evidence_id=evidence_id,
                    quarantine_state="REJECTED",
                    scan_status="SCAN_FAILED",
                    scanner_id=scan_res.scanner_id,
                    scanner_version=scan_res.scanner_version,
                    scanner_definitions_info=scan_res.scanner_definitions_info,
                    scan_detail=str(exc),
                    scanned_at=now,
                    opaque_storage_key=None,
                    opaque_quarantine_id=None,
                    availability_status="SCAN_BLOCKED",
                    unavailable_reason=str(exc),
                    updated_at=now,
                    event=None,
                    audit_record=audit_evt,
                )
                raise AppError(
                    status_code=409,
                    code="EVIDENCE_CHECKSUM_MISMATCH",
                    title="Evidence Integrity Failure",
                    message=str(exc),
                ) from exc
            quarantine_id = None
            quarantine_state = "RELEASED"
            availability_status = "AVAILABLE"
            unavailable_reason = None
        elif scan_res.scan_status == "INFECTED":
            self._storage.discard_quarantine(row.opaque_quarantine_id)
            quarantine_id = None
            quarantine_state = "REJECTED"
            availability_status = "SCAN_BLOCKED"
            unavailable_reason = scan_res.detail
        elif scan_res.scan_status == "SCAN_FAILED":
            quarantine_state = "QUARANTINED"
            availability_status = "SCAN_BLOCKED"
            unavailable_reason = scan_res.detail
        else:
            quarantine_state = "QUARANTINED"
            availability_status = "PENDING_SCAN"
            unavailable_reason = scan_res.detail

        actor_role = actor.roles[0] if actor.roles else actor.role_label
        timeline_evt = CaseTimelineEvent(
            event_id=build_timeline_event_id(),
            grievance_id=grievance_id,
            event_type="EVIDENCE_SCAN_UPDATED",
            title=f"Evidence malware rescan: {scan_res.scan_status}",
            description=(
                f"Evidence '{row.original_display_filename}' rescanned by "
                f"{scan_res.scanner_id or 'NONE'}: {scan_res.scan_status}."
            ),
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor_role,
            created_at=now,
            metadata={"evidence_id": evidence_id, "scan_status": scan_res.scan_status},
        )
        audit_evt = AuditEventRecord(
            audit_id=f"aud_scan_{now.strftime('%H%M%S')}_{evidence_id[-6:]}",
            event_type="SCAN_UPDATED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:evidence:{evidence_id}",
            outcome="SUCCESS" if scan_res.scan_status == "CLEAN" else "DENIED",
            reason_code=f"RESCAN_{scan_res.scan_status}",
            request_id=request_id,
            created_at=now,
        )
        try:
            updated_row = self._repo.update_evidence_scan_state(
                grievance_id=grievance_id,
                evidence_id=evidence_id,
                quarantine_state=quarantine_state,
                scan_status=scan_res.scan_status,
                scanner_id=scan_res.scanner_id,
                scanner_version=scan_res.scanner_version,
                scanner_definitions_info=scan_res.scanner_definitions_info,
                scan_detail=scan_res.detail,
                scanned_at=scan_res.scanned_at,
                opaque_storage_key=promoted_key,
                opaque_quarantine_id=quarantine_id,
                availability_status=availability_status,
                unavailable_reason=unavailable_reason,
                updated_at=now,
                event=timeline_evt,
                audit_record=audit_evt,
            )
        except Exception as exc:
            if promoted_key and promoted_key != row.opaque_storage_key:
                self._storage.compensate_rollback_promoted_object(promoted_key)
            raise AppError(
                status_code=500,
                code="RESCAN_PERSISTENCE_FAILED",
                title="Rescan Save Failed",
                message="Unable to persist malware rescan outcome.",
            ) from exc

        return EvidenceRescanResponse(
            evidence=self._to_metadata_dto(updated_row, actor=actor),
            audit_event_id=audit_evt.audit_id,
        )

    def _require_accessible_clean_object(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        evidence_id: str,
        request_id: str,
    ) -> tuple[StoredGrievance, StoredEvidenceRecord, EvidenceMetadataResponse]:
        grievance = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=grievance,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        row = self._repo.get_evidence_attachment(grievance_id, evidence_id)
        if row is None:
            raise AppError(
                status_code=404,
                code="EVIDENCE_NOT_FOUND",
                title="Evidence Not Found",
                message="Requested evidence item does not belong to this grievance.",
            )
        row = self._reconcile_row_storage_health(row, actor=actor, request_id=request_id)
        dto = self._to_metadata_dto(row, actor=actor)
        authorize_evidence_access(
            actor=actor,
            grievance=grievance,
            evidence=dto,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        if not row.opaque_storage_key:
            raise AppError(
                status_code=404,
                code="MISSING_STORAGE_OBJECT",
                title="Storage Object Missing",
                message="Released evidence item lacks a valid storage key.",
            )
        try:
            checksum_ok = self._storage.verify_object_checksum(
                row.opaque_storage_key, row.sha256_checksum
            )
        except MissingStorageObjectError as exc:
            self._reconcile_row_storage_health(row, actor=actor, request_id=request_id)
            raise AppError(
                status_code=404,
                code="MISSING_STORAGE_OBJECT",
                title="Storage Object Missing",
                message="Backing file is missing from private evidence storage.",
            ) from exc

        if not checksum_ok:
            audit_evt = AuditEventRecord(
                audit_id=f"aud_chk_{evidence_id[-6:]}",
                event_type="DENIED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{grievance_id}:evidence:{evidence_id}",
                outcome="DENIED",
                reason_code="SHA256_CHECKSUM_MISMATCH",
                request_id=request_id,
                created_at=datetime.now(UTC),
            )
            self._repo.mark_evidence_storage_issue(
                grievance_id=grievance_id,
                evidence_id=evidence_id,
                availability_status="SCAN_BLOCKED",
                unavailable_reason=(
                    "SHA-256 verification failed on immutable object; access blocked."
                ),
                updated_at=datetime.now(UTC),
                audit_record=audit_evt,
            )
            raise AppError(
                status_code=500,
                code="EVIDENCE_CHECKSUM_MISMATCH",
                title="Evidence Integrity Mismatch",
                message="Stored object digest does not match recorded SHA-256 checksum.",
            )
        return grievance, row, dto

    def open_content_stream(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        evidence_id: str,
        disposition: Literal["attachment", "inline"],
        range_header: str | None,
        is_media_stream: bool,
        request_id: str,
    ) -> BinaryContentStream:
        _, row, dto = self._require_accessible_clean_object(
            actor=actor,
            grievance_id=grievance_id,
            evidence_id=evidence_id,
            request_id=request_id,
        )
        storage_key = cast(str, row.opaque_storage_key)

        if is_media_stream and row.media_kind not in {"audio", "video"}:
            raise AppError(
                status_code=415,
                code="UNSUPPORTED_MEDIA_STREAM",
                title="Streaming Unsupported",
                message="Byte-range media streaming only applies to audio and video assets.",
            )

        effective_disposition: Literal["attachment", "inline"] = (
            "inline"
            if (
                is_media_stream
                or (disposition == "inline" and row.validated_mime_type != "text/plain")
            )
            else "attachment"
        )
        headers = build_evidence_response_headers(dto, disposition=effective_disposition)
        total_size = self._storage.get_object_size(storage_key)
        headers["Accept-Ranges"] = "bytes"

        status_code = 200
        if range_header:
            try:
                byte_range = resolve_http_byte_range(range_header, total_size=total_size)
            except InvalidByteRangeError as exc:
                raise AppError(
                    status_code=416,
                    code="INVALID_BYTE_RANGE",
                    title="Range Not Satisfiable",
                    message=str(exc),
                    details={"content_range": f"bytes */{total_size}"},
                ) from exc
            if byte_range is not None:
                status_code = 206
                headers["Content-Range"] = byte_range.content_range_header
                headers["Content-Length"] = str(byte_range.content_length)
                chunk_iter = self._storage.open_range_stream(
                    storage_key, byte_range=byte_range
                )
            else:
                headers["Content-Length"] = str(total_size)
                chunk_iter = self._storage.open_range_stream(storage_key)
        else:
            headers["Content-Length"] = str(total_size)
            chunk_iter = self._storage.open_range_stream(storage_key)

        action: EvidenceActionLiteral = (
            "STREAMED"
            if is_media_stream
            else ("PREVIEWED" if effective_disposition == "inline" else "DOWNLOADED")
        )
        self._audit_log.record(
            event_type=action,
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:evidence:{evidence_id}",
            outcome="SUCCESS",
            reason_code=f"AUTHORIZED_{action}",
            request_id=request_id,
        )
        return BinaryContentStream(status_code=status_code, headers=headers, chunks=chunk_iter)

    def get_evidence_ocr(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        evidence_id: str,
        request_id: str,
    ) -> EvidenceOcrResponse:
        grievance = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=grievance,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        row = self._repo.get_evidence_attachment(grievance_id, evidence_id)
        if row is None:
            raise AppError(
                status_code=404,
                code="EVIDENCE_NOT_FOUND",
                title="Evidence Not Found",
                message="Requested evidence item does not belong to this grievance.",
            )
        dto = self._to_metadata_dto(row, actor=actor)
        authorize_evidence_access(
            actor=actor,
            grievance=grievance,
            evidence=dto,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        self._audit_log.record(
            event_type="OCR_ACCESSED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:evidence:{evidence_id}",
            outcome="SUCCESS",
            reason_code="RETRIEVED_STORED_OCR_STATE",
            request_id=request_id,
        )
        stored_ocr = self._repo.get_active_evidence_ocr(grievance_id, evidence_id)
        if stored_ocr is not None:
            return self._ocr_record_to_dto(stored_ocr)

        mode = resolve_ocr_mode(row.validated_mime_type, row.media_kind)
        if mode == "UNSUPPORTED_MEDIA":
            return UnavailableOcrProvider().extract_text(
                OcrInput(
                    evidence_id=row.evidence_id,
                    grievance_id=grievance_id,
                    validated_mime_type=row.validated_mime_type,
                    media_kind=row.media_kind,
                    file_path=None,
                    is_restricted=grievance.is_restricted,
                    contains_sensitive_pii=row.sensitivity_level != "STANDARD",
                    is_demo_case=grievance.is_demo,
                )
            )
        return EvidenceOcrResponse(
            ocr_record_id=None,
            evidence_id=row.evidence_id,
            grievance_id=grievance_id,
            extraction_mode=mode,
            ocr_status="UNAVAILABLE",
            unavailable_reason=(
                "No OCR extraction has been executed for this clean attachment yet."
            ),
            provider_id=self._ocr_provider.provider_id,
            extracted_text=None,
            confidence_score=None,
            confidence_calibration="UNAVAILABLE",
            data_provenance="NONE",
            is_demo=grievance.is_demo,
            is_untrusted_text=True,
            officer_verified_status="UNVERIFIED",
            processed_at=None,
        )

    def execute_evidence_ocr(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        evidence_id: str,
        request_id: str,
    ) -> EvidenceOcrResponse:
        grievance = self._require_existing(grievance_id)
        authorize_case_mutation(
            actor=actor,
            grievance=grievance,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        _, row, _ = self._require_accessible_clean_object(
            actor=actor,
            grievance_id=grievance_id,
            evidence_id=evidence_id,
            request_id=request_id,
        )
        obj_path: Path | None = (
            self._storage.get_object_file_path(row.opaque_storage_key)
            if row.opaque_storage_key
            else None
        )
        ocr_input = OcrInput(
            evidence_id=row.evidence_id,
            grievance_id=grievance_id,
            validated_mime_type=row.validated_mime_type,
            media_kind=row.media_kind,
            file_path=obj_path,
            is_restricted=grievance.is_restricted,
            contains_sensitive_pii=row.sensitivity_level != "STANDARD",
            is_external_provider=False,
            external_ocr_authorized=self._settings.external_ocr_authorized,
            is_demo_case=grievance.is_demo,
        )
        extracted = safe_extract_ocr(self._ocr_provider, ocr_input)
        now = datetime.now(UTC)
        audit_evt = AuditEventRecord(
            audit_id=f"aud_ocr_{now.strftime('%H%M%S')}_{evidence_id[-6:]}",
            event_type="OCR_EXECUTED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:evidence:{evidence_id}",
            outcome="SUCCESS"
            if extracted.ocr_status in {"COMPLETED", "UNSUPPORTED"}
            else "DENIED",
            reason_code=f"OCR_{extracted.ocr_status}",
            request_id=request_id,
            created_at=now,
        )
        persisted = self._repo.create_evidence_ocr_version(
            grievance_id=grievance_id,
            evidence_id=evidence_id,
            source_sha256_checksum=row.sha256_checksum,
            ocr_output=extracted,
            audit_record=audit_evt,
            created_at=now,
        )
        return self._ocr_record_to_dto(persisted)

    def get_evidence_access_history(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        evidence_id: str,
        request_id: str,
    ) -> EvidenceAccessHistoryResponse:
        grievance = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=grievance,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        row = self._repo.get_evidence_attachment(grievance_id, evidence_id)
        if row is None:
            raise AppError(
                status_code=404,
                code="EVIDENCE_NOT_FOUND",
                title="Evidence Not Found",
                message="Requested evidence item does not belong to this grievance.",
            )
        if row.sensitivity_level in {
            "SENSITIVE_PII",
            "RESTRICTED_SAFEGUARDING",
        } and not self._actor_has_sensitive_clearance(actor):
            raise AppError(
                status_code=403,
                code="FORBIDDEN_SENSITIVE_EVIDENCE",
                title="Sensitive Clearance Required",
                message="Viewing access history for sensitive evidence requires clearance.",
            )

        repo_events = self._repo.list_evidence_access_history(grievance_id, evidence_id)
        target = f"grievance:{grievance_id}:evidence:{evidence_id}"
        mem_events = [e for e in self._audit_log.list_events() if e.target_resource == target]
        seen_ids: set[str] = set()
        events: list[AuditEventRecord] = []
        for evt in [*repo_events, *mem_events]:
            if evt.audit_id not in seen_ids:
                seen_ids.add(evt.audit_id)
                events.append(evt)
        events.sort(key=lambda evt: evt.created_at, reverse=True)

        action_map: dict[str, EvidenceActionLiteral] = {
            "UPLOADED": "UPLOADED",
            "SCAN_UPDATED": "SCAN_UPDATED",
            "PREVIEWED": "PREVIEWED",
            "DOWNLOADED": "DOWNLOADED",
            "STREAMED": "STREAMED",
            "OCR_ACCESSED": "OCR_ACCESSED",
            "OCR_EXECUTED": "OCR_EXECUTED",
            "DENIED": "DENIED",
            "ACCESS_DENIED": "DENIED",
        }
        items = [
            EvidenceAccessEventItem(
                audit_id=evt.audit_id,
                evidence_id=evidence_id,
                action=action_map.get(evt.event_type, "DENIED"),
                actor_id=evt.actor_id,
                actor_label=evt.persona_id or evt.actor_id or "System",
                outcome="SUCCESS" if evt.outcome == "SUCCESS" else "DENIED",
                reason_code=evt.reason_code,
                occurred_at=evt.created_at,
            )
            for evt in events
        ]
        return EvidenceAccessHistoryResponse(
            grievance_id=grievance_id,
            evidence_id=evidence_id,
            items=items,
        )
