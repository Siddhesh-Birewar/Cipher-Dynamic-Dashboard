"""B08 Citizen Communication, Delivery Lifecycle, Timeline & Audit Service."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Literal, cast

from app.core.audit import InMemoryAuditLog
from app.core.authz import authorize_case_read
from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.communication import (
    CaseAuditEntryModel,
    CaseAuditHistoryResponse,
    CaseCommunicationWorkspaceResponse,
    ChannelLiteral,
    CitizenContactProfileModel,
    CitizenPortalResponseRequest,
    CommunicationDeliveryAttemptModel,
    CommunicationMessageModel,
    ConsolidatedTimelineEventModel,
    ConsolidatedTimelineResponse,
    CreateCommunicationMessageRequest,
    MessageKindLiteral,
    ProviderDeliveryAckRequest,
    RetryDeliveryRequest,
    ReviewCitizenResponseRequest,
    TimelineVisibilityScopeLiteral,
    TranslationProvenanceLiteral,
    UpdateContactPreferencesRequest,
    VerificationStatusLiteral,
)
from app.schemas.grievance import GrievanceStatusUpdate
from app.services.communication_provider import (
    CommunicationProviderRouter,
    verify_hmac_signature,
)
from app.services.communication_store import (
    AuditRecordRequest,
    InMemoryCommunicationStore,
    PostgresCommunicationStore,
    StoredContactProfile,
    sanitize_audit_payload,
    verify_audit_chain,
)
from app.services.communication_templates import CommunicationTemplateEngine
from app.services.grievance_repo import (
    GrievanceRepository,
    StoredGrievance,
    StoredIntakeRecord,
    VersionConflictError,
)
from app.services.grievance_service import GrievanceService


def _mask_name(name: str | None, fallback_ref: str) -> str:
    if not name or not name.strip():
        return fallback_ref
    parts = [p for p in name.strip().split() if p]
    if not parts:
        return fallback_ref
    return " ".join(f"{p[0]}***" for p in parts)


def _mask_phone(val: str) -> str:
    digits = [c for c in val if c.isdigit()]
    if len(digits) < 4:
        return "****"
    return f"******{''.join(digits[-4:])}"


def _mask_email(val: str) -> str:
    local, _, domain = val.partition("@")
    if not domain:
        return "***"
    prefix = local[:1] if local else "*"
    return f"{prefix}***@{domain}"


class CommunicationService:
    """Orchestrates M02 contact contract, M17 messaging, M18 timeline, and M19 audit."""

    def __init__(
        self,
        *,
        settings: Settings,
        repo: GrievanceRepository,
        grievance_service: GrievanceService,
        audit_log: InMemoryAuditLog,
        template_engine: CommunicationTemplateEngine,
        provider_router: CommunicationProviderRouter,
        store: InMemoryCommunicationStore | PostgresCommunicationStore | None = None,
        sla_store: Any | None = None,
        workflow_store: Any | None = None,
        duplicate_store: Any | None = None,
    ) -> None:
        self._settings = settings
        self._repo = repo
        self._grievance_service = grievance_service
        self._audit_log = audit_log
        self._templates = template_engine
        self._providers = provider_router
        self._store: InMemoryCommunicationStore | PostgresCommunicationStore = (
            store or InMemoryCommunicationStore()
        )
        self._sla_store = sla_store
        self._workflow_store = workflow_store
        self._duplicate_store = duplicate_store

    def _require_existing(self, grievance_id: str) -> StoredGrievance:
        item = self._repo.get_by_id(grievance_id)
        if item is None:
            raise AppError(
                status_code=404,
                code="CASE_NOT_FOUND",
                title="Case Not Found",
                message=f"Grievance '{grievance_id}' was not found.",
            )
        return item

    @staticmethod
    def _is_readonly(actor: AdministratorIdentity) -> bool:
        return "ROLE_READONLY_AUDITOR" in actor.roles

    @staticmethod
    def _has_clearance(actor: AdministratorIdentity) -> bool:
        return bool(actor.sensitive_clearance and actor.permissions.can_view_sensitive_fields)

    def _require_mutator(self, actor: AdministratorIdentity, action: str) -> None:
        if self._is_readonly(actor) or not actor.permissions.can_update_status:
            raise AppError(
                status_code=403,
                code="FORBIDDEN_COMMUNICATION_MUTATION",
                title="Communication Action Not Permitted",
                message=f"Actor '{actor.persona_id}' is not permitted to {action}.",
            )

    def _get_intake_safe(self, grievance_id: str) -> StoredIntakeRecord | None:
        getter = getattr(self._repo, "get_intake_record", None)
        if callable(getter):
            return cast(StoredIntakeRecord | None, getter(grievance_id))
        return None

    def _ensure_contact_profile(
        self, item: StoredGrievance, intake: StoredIntakeRecord | None
    ) -> StoredContactProfile:
        existing = self._store.get_contact_profile(item.grievance_id)
        if existing is not None:
            return existing
        citizen_ref = (
            intake.complainant_reference
            if intake is not None
            else f"CITIZEN-{item.grievance_id}"
        )
        raw_contact = intake.authorized_contact_fictional if intake else None
        has_email = bool(raw_contact and "@" in raw_contact)
        has_phone = bool(raw_contact and sum(1 for c in raw_contact if c.isdigit()) >= 6)
        lang = (
            intake.preferred_language
            if intake and intake.preferred_language in {"en", "hi", "mr"}
            else "en"
        )
        phone_verif: VerificationStatusLiteral = "UNVERIFIED" if has_phone else "NOT_PROVIDED"
        email_verif: VerificationStatusLiteral = "UNVERIFIED" if has_email else "NOT_PROVIDED"
        restriction_note = (
            "Restricted safeguarding case: external contact details limited to "
            "sensitive-clearance officers only."
            if item.is_restricted
            else None
        )
        profile = StoredContactProfile(
            grievance_id=item.grievance_id,
            citizen_identifier=citizen_ref,
            preferred_language=lang,
            preferred_channel="INTERNAL_PORTAL",
            phone_verification_status=phone_verif,
            email_verification_status=email_verif,
            allow_portal_messages=True,
            allow_email_messages=has_email and not item.is_restricted,
            allow_sms_messages=has_phone and not item.is_restricted,
            communication_restriction_note=restriction_note,
            contact_provenance=(
                intake.data_provenance if intake else "GRIEVANCE_SUMMARY_PROJECTION"
            ),
            record_version=1,
            updated_at=item.updated_at,
        )
        return self._store.save_contact_profile(profile=profile, expected_version=None)

    def _build_contact_model(
        self,
        *,
        item: StoredGrievance,
        actor: AdministratorIdentity | None,
        intake: StoredIntakeRecord | None,
        profile: StoredContactProfile,
    ) -> CitizenContactProfileModel:
        cleared = bool(actor and self._has_clearance(actor))
        raw_name = intake.complainant_display_name_fictional if intake else None
        raw_contact = intake.authorized_contact_fictional if intake else None

        phone_masked: str | None = None
        phone_auth: str | None = None
        email_masked: str | None = None
        email_auth: str | None = None

        if raw_contact:
            for part in [p.strip() for p in raw_contact.split("/")]:
                if "@" in part:
                    email_masked = _mask_email(part)
                    if cleared:
                        email_auth = part
                elif sum(1 for c in part if c.isdigit()) >= 6:
                    phone_masked = _mask_phone(part)
                    if cleared:
                        phone_auth = part

        if (
            phone_masked is None
            and profile.phone_verification_status == "NOT_PROVIDED"
            and item.citizen_contact_masked
            and "*" in item.citizen_contact_masked
        ):
            phone_masked = item.citizen_contact_masked

        phone_verif = profile.phone_verification_status
        email_verif = profile.email_verification_status
        if item.is_restricted and not cleared:
            phone_verif = "RESTRICTED"
            email_verif = "RESTRICTED"
            phone_masked = "[RESTRICTED]"
            email_masked = "[RESTRICTED]"

        return CitizenContactProfileModel(
            grievance_id=item.grievance_id,
            citizen_identifier=profile.citizen_identifier,
            display_name_masked=_mask_name(raw_name, profile.citizen_identifier),
            display_name_authorized=raw_name if cleared else None,
            is_identity_masked=not cleared,
            phone_masked=phone_masked,
            phone_authorized=phone_auth,
            phone_verification_status=phone_verif,
            email_masked=email_masked,
            email_authorized=email_auth,
            email_verification_status=email_verif,
            preferred_language=profile.preferred_language,
            preferred_channel=profile.preferred_channel,
            allow_portal_messages=profile.allow_portal_messages,
            allow_email_messages=profile.allow_email_messages,
            allow_sms_messages=profile.allow_sms_messages,
            communication_restriction_note=profile.communication_restriction_note,
            contact_provenance=profile.contact_provenance,
            record_version=profile.record_version,
            updated_at=profile.updated_at,
        )

    def _build_workspace(
        self,
        *,
        item: StoredGrievance,
        actor: AdministratorIdentity,
    ) -> CaseCommunicationWorkspaceResponse:
        intake = self._get_intake_safe(item.grievance_id)
        profile = self._ensure_contact_profile(item, intake)
        contact_model = self._build_contact_model(
            item=item, actor=actor, intake=intake, profile=profile
        )
        can_mutate = not self._is_readonly(actor) and actor.permissions.can_update_status
        portal_ready = bool(self._settings.comm_citizen_portal_hmac_secret)
        portal_notice = (
            "Citizen portal response contract active (HMAC-authenticated inbound webhook)."
            if portal_ready
            else "External citizen-facing portal not yet integrated "
            "(CIPHER_COMM_CITIZEN_PORTAL_HMAC_SECRET unconfigured); outbound internal "
            "portal messages persist locally for review."
        )
        return CaseCommunicationWorkspaceResponse(
            grievance_id=item.grievance_id,
            contact_profile=contact_model,
            provider_statuses=self._providers.get_provider_statuses(),
            templates=self._templates.list_templates(),
            template_provenance_notice=self._templates.provenance_notice,
            citizen_portal_integration_available=portal_ready,
            citizen_portal_dependency_notice=portal_notice,
            can_mutate_communications=can_mutate,
            can_update_contact_preferences=can_mutate,
            messages=self._store.list_messages(item.grievance_id),
        )

    def get_communications(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str = "req_comm_get",
    ) -> CaseCommunicationWorkspaceResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._audit_log.record(
            event_type="COMMUNICATION_ACCESSED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:communications",
            outcome="SUCCESS",
            reason_code="AUTHORIZED_READ",
            request_id=request_id,
        )
        return self._build_workspace(item=item, actor=actor)

    def update_contact_preferences(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: UpdateContactPreferencesRequest,
        request_id: str = "req_comm_pref",
    ) -> CaseCommunicationWorkspaceResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "update citizen contact preferences")
        intake = self._get_intake_safe(grievance_id)
        current = self._ensure_contact_profile(item, intake)

        prev_snapshot = {
            "preferred_language": current.preferred_language,
            "preferred_channel": current.preferred_channel,
            "allow_portal_messages": current.allow_portal_messages,
            "allow_email_messages": current.allow_email_messages,
            "allow_sms_messages": current.allow_sms_messages,
        }
        updated = StoredContactProfile(
            grievance_id=current.grievance_id,
            citizen_identifier=current.citizen_identifier,
            preferred_language=payload.preferred_language or current.preferred_language,
            preferred_channel=payload.preferred_channel or current.preferred_channel,
            phone_verification_status=current.phone_verification_status,
            email_verification_status=current.email_verification_status,
            allow_portal_messages=(
                payload.allow_portal_messages
                if payload.allow_portal_messages is not None
                else current.allow_portal_messages
            ),
            allow_email_messages=(
                payload.allow_email_messages
                if payload.allow_email_messages is not None
                else current.allow_email_messages
            ),
            allow_sms_messages=(
                payload.allow_sms_messages
                if payload.allow_sms_messages is not None
                else current.allow_sms_messages
            ),
            communication_restriction_note=current.communication_restriction_note,
            contact_provenance=current.contact_provenance,
            record_version=current.record_version,
            updated_at=datetime.now(UTC),
        )
        upd_snapshot = {
            "preferred_language": updated.preferred_language,
            "preferred_channel": updated.preferred_channel,
            "allow_portal_messages": updated.allow_portal_messages,
            "allow_email_messages": updated.allow_email_messages,
            "allow_sms_messages": updated.allow_sms_messages,
        }
        now = updated.updated_at
        audit_entry = self._audit_log.build_entry(
            event_type="CONTACT_PREFERENCES_UPDATED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:contact-profile",
            outcome="SUCCESS",
            reason_code="CONTACT_PREFERENCES_SAVED",
            request_id=request_id,
            created_at=now,
        )
        case_audit = AuditRecordRequest(
            grievance_id=grievance_id,
            event_type="CONTACT_PREFERENCES_UPDATED",
            outcome="SUCCESS",
            actor_id=actor.actor_id,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            target_resource=f"grievance:{grievance_id}:contact-profile",
            previous_value=prev_snapshot,
            updated_value=upd_snapshot,
            reason=payload.reason.strip(),
            correlation_id=request_id,
            relevant_record_version=payload.expected_record_version + 1,
            source_provenance="COMMUNICATION_SERVICE",
            created_at=now,
        )
        try:
            self._store.save_contact_profile(
                profile=updated,
                expected_version=payload.expected_record_version,
                audit_entry=audit_entry,
                case_audit=case_audit,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Contact Profile Modified Concurrently",
                message=str(exc),
            ) from exc
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_workspace(item=item, actor=actor)

    @staticmethod
    def _enforce_channel_permission(
        *, profile: StoredContactProfile, channel: ChannelLiteral, is_draft: bool
    ) -> None:
        if is_draft:
            return
        if channel == "INTERNAL_PORTAL" and not profile.allow_portal_messages:
            raise AppError(
                status_code=422,
                code="CONTACT_PERMISSION_DENIED",
                title="Portal Communication Disabled",
                message="Citizen contact preferences disallow internal portal messages.",
            )
        if channel == "EMAIL" and not profile.allow_email_messages:
            raise AppError(
                status_code=422,
                code="CONTACT_PERMISSION_DENIED",
                title="Email Communication Not Permitted",
                message=(
                    "Email communication is disabled or restricted for this citizen profile."
                ),
            )
        if channel == "SMS" and not profile.allow_sms_messages:
            raise AppError(
                status_code=422,
                code="CONTACT_PERMISSION_DENIED",
                title="SMS Communication Not Permitted",
                message=(
                    "SMS communication is disabled or restricted for this citizen profile."
                ),
            )

    def create_message(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: CreateCommunicationMessageRequest,
        request_id: str = "req_comm_msg",
        linked_info_request_id: str | None = None,
    ) -> CaseCommunicationWorkspaceResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "compose or send citizen communications")
        intake = self._get_intake_safe(grievance_id)
        profile = self._ensure_contact_profile(item, intake)

        existing_idem = (
            self._store.get_message_by_idempotency(grievance_id, payload.idempotency_key)
            if hasattr(self._store, "get_message_by_idempotency")
            else None
        )
        if existing_idem is not None:
            return self._build_workspace(item=item, actor=actor)

        is_draft = payload.save_as_draft or payload.message_kind == "INTERNAL_DRAFT"
        is_citizen_visible = not is_draft
        self._enforce_channel_permission(
            profile=profile, channel=payload.channel, is_draft=is_draft
        )

        # Render template or validate direct content safely (reject injection syntax)
        tpl_id: str | None = None
        tpl_ver: str | None = None
        effective_kind: MessageKindLiteral = payload.message_kind
        trans_prov: TranslationProvenanceLiteral = "NONE"
        if payload.template_id:
            tpl, rendered_subject, rendered_body = self._templates.render(
                template_id=payload.template_id,
                language=payload.language,
                variables=payload.template_variables,
            )
            tpl_id = tpl.template_id
            tpl_ver = tpl.template_version
            subject = rendered_subject
            original_body = rendered_body
            if payload.language != "en":
                trans_prov = "AUTHORED_MULTILINGUAL_TEMPLATE"
        else:
            if not payload.subject or len(payload.subject.strip()) < 3:
                raise AppError(
                    status_code=422,
                    code="INVALID_MESSAGE_CONTENT",
                    title="Message Subject Required",
                    message="Subject (min 3 characters) is required when no template is used.",
                )
            if not payload.body or len(payload.body.strip()) < 5:
                raise AppError(
                    status_code=422,
                    code="INVALID_MESSAGE_CONTENT",
                    title="Message Body Required",
                    message="Message body (min 5 characters) is required.",
                )
            self._templates.validate_safe_text(payload.subject, "subject")
            self._templates.validate_safe_text(payload.body, "body")
            subject = payload.subject.strip()
            original_body = payload.body.strip()

        translated_body: str | None = None
        trans_reviewer: str | None = None
        if payload.translated_body is not None and payload.translated_body.strip():
            self._templates.validate_safe_text(payload.translated_body, "translated_body")
            if is_citizen_visible and not payload.translation_reviewed:
                raise AppError(
                    status_code=422,
                    code="TRANSLATION_REVIEW_REQUIRED",
                    title="Officer Translation Review Required",
                    message=(
                        "Consequential citizen-facing translated messages require explicit "
                        "translation_reviewed=true sign-off."
                    ),
                )
            translated_body = payload.translated_body.strip()
            trans_prov = "OFFICER_TRANSLATED"
            trans_reviewer = actor.actor_id
        elif payload.translation_language and payload.translation_language != payload.language:
            trans_prov = "UNAVAILABLE_NO_PROVIDER"

        if payload.transition_to_clarification and not is_draft:
            if payload.expected_grievance_version is None:
                raise AppError(
                    status_code=422,
                    code="EXPECTED_VERSION_REQUIRED",
                    title="Grievance Version Required",
                    message="expected_grievance_version is required to change case status.",
                )
            self._grievance_service.update_grievance_status(
                actor=actor,
                grievance_id=grievance_id,
                payload=GrievanceStatusUpdate(
                    new_status="CLARIFICATION_REQUESTED",
                    reason=f"Officer requested information: {subject}"[:500],
                    expected_version=payload.expected_grievance_version,
                ),
                request_id=request_id,
            )

        now = datetime.now(UTC)
        msg_id = f"msg_{uuid.uuid4().hex[:14]}"
        thread_id = payload.thread_id or f"thr_{msg_id}"

        attempt: CommunicationDeliveryAttemptModel | None = None
        if is_draft or not payload.send_immediately:
            delivery_status = "DRAFT"
            delivery_mode_label: Literal[
                "INTERNAL_PORTAL", "LOCAL_TEST_SIMULATED", "UNCONFIGURED"
            ] = "INTERNAL_PORTAL"
            is_simulated = False
            provider_name = "INTERNAL_DRAFT_STORE"
            provider_ref: str | None = None
            failure_reason: str | None = None
        else:
            res = self._providers.dispatch(channel=payload.channel, message_id=msg_id)
            delivery_status = res.delivery_status
            delivery_mode_label = res.delivery_mode_label
            is_simulated = res.is_simulated
            provider_name = res.provider_name
            provider_ref = res.provider_message_ref
            failure_reason = res.failure_reason
            attempt = CommunicationDeliveryAttemptModel(
                attempt_id=f"att_{uuid.uuid4().hex[:14]}",
                message_id=msg_id,
                grievance_id=grievance_id,
                attempt_number=1,
                channel=payload.channel,
                provider_name=provider_name,
                is_simulated=is_simulated,
                status=delivery_status,
                provider_message_ref=provider_ref,
                failure_reason=failure_reason,
                acknowledged_at=None,
                created_at=now,
            )

        msg = CommunicationMessageModel(
            message_id=msg_id,
            grievance_id=grievance_id,
            thread_id=thread_id,
            reply_to_message_id=payload.reply_to_message_id,
            linked_info_request_id=linked_info_request_id,
            direction="INTERNAL_DRAFT" if is_draft else "OUTBOUND_OFFICER",
            message_kind="INTERNAL_DRAFT" if is_draft else effective_kind,
            is_citizen_visible=is_citizen_visible,
            channel=payload.channel,
            language=payload.language,
            sender_type="OFFICER",
            sender_id=actor.actor_id,
            sender_display_name=actor.display_name,
            recipient_ref=profile.citizen_identifier,
            template_id=tpl_id,
            template_version=tpl_ver,
            subject=subject,
            original_body=original_body,
            translated_body=translated_body,
            translation_language=payload.translation_language,
            translation_provenance=trans_prov,
            translation_reviewed_by_actor_id=trans_reviewer,
            attachment_evidence_ids=list(payload.attachment_evidence_ids),
            delivery_status=delivery_status,
            delivery_mode_label=delivery_mode_label,
            is_simulated=is_simulated,
            provider_name=provider_name,
            provider_message_ref=provider_ref,
            retry_count=0,
            max_retries=self._settings.comm_max_delivery_retries,
            failure_reason=failure_reason,
            correlation_id=request_id,
            idempotency_key=payload.idempotency_key,
            response_deadline_at=payload.response_deadline_at,
            required_evidence_items=list(payload.required_evidence_items),
            review_status="NOT_APPLICABLE",
            record_version=1,
            created_at=now,
            updated_at=now,
        )

        event_type = "COMMUNICATION_CREATED" if is_draft else "COMMUNICATION_SENT"
        audit_entry = self._audit_log.build_entry(
            event_type=cast(Any, event_type),
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:communication:{msg_id}",
            outcome="SUCCESS",
            reason_code=f"{payload.channel}_{delivery_status}",
            request_id=request_id,
            created_at=now,
        )
        case_audit = AuditRecordRequest(
            grievance_id=grievance_id,
            event_type=event_type,
            outcome="SUCCESS",
            actor_id=actor.actor_id,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            target_resource=f"grievance:{grievance_id}:communication:{msg_id}",
            previous_value={},
            updated_value=sanitize_audit_payload(
                {
                    "message_id": msg_id,
                    "channel": payload.channel,
                    "message_kind": msg.message_kind,
                    "delivery_status": delivery_status,
                    "is_citizen_visible": is_citizen_visible,
                    "template_id": tpl_id,
                    "provider_name": provider_name,
                }
            ),
            reason=f"{msg.message_kind} via {payload.channel} ({delivery_status})",
            correlation_id=request_id,
            relevant_record_version=1,
            source_provenance=provider_name,
            created_at=now,
        )
        tl_event = (
            {
                "event_id": f"evt_{uuid.uuid4().hex[:14]}",
                "grievance_id": grievance_id,
                "event_type": event_type,
                "title": f"{msg.message_kind.replace('_', ' ').title()} ({payload.channel})",
                "description": (
                    f"Message {msg_id} recorded ({delivery_status}, "
                    f"mode={delivery_mode_label})."
                ),
                "actor_id": actor.actor_id,
                "actor_name": actor.display_name,
                "actor_role": actor.role_label,
                "metadata_json": {
                    "message_id": msg_id,
                    "channel": payload.channel,
                    "delivery_status": delivery_status,
                    "is_citizen_visible": str(is_citizen_visible).lower(),
                },
                "created_at": now,
            }
            if is_citizen_visible
            else None
        )
        lc_event = {
            "lifecycle_event_id": f"lce_{uuid.uuid4().hex[:14]}",
            "grievance_id": grievance_id,
            "event_kind": event_type,
            "case_status_at_observation": item.status,
            "workflow_stage_id": item.workflow_stage_id,
            "occurred_at": now,
            "observed_at": now,
            "actor_id": actor.actor_id,
            "actor_role": actor.roles[0] if actor.roles else actor.role_label,
            "provenance": "DEMO_SIMULATION" if item.is_demo else "OPERATIONAL",
            "is_training_eligible": False,
            "notes": f"comm={msg_id} kind={msg.message_kind} status={delivery_status}",
        }
        _, was_duplicate = self._store.create_message(
            message=msg,
            attempt=attempt,
            audit_entry=audit_entry,
            case_audit=case_audit,
            timeline_event=tl_event,
            lifecycle_event=lc_event,
        )
        if not was_duplicate:
            self._audit_log.append_committed_entry(audit_entry)
        return self._build_workspace(item=item, actor=actor)

    def retry_message_delivery(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        message_id: str,
        payload: RetryDeliveryRequest,
        request_id: str = "req_comm_retry",
    ) -> CaseCommunicationWorkspaceResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "retry message delivery")
        msg = self._store.get_message(grievance_id, message_id)
        if msg is None:
            raise AppError(
                status_code=404,
                code="COMMUNICATION_NOT_FOUND",
                title="Communication Message Not Found",
                message=f"Message '{message_id}' was not found on '{grievance_id}'.",
            )
        if msg.direction == "INTERNAL_DRAFT":
            raise AppError(
                status_code=422,
                code="CANNOT_RETRY_DRAFT",
                title="Cannot Dispatch Internal Draft",
                message=(
                    "Internal drafts cannot be retried through external delivery channels."
                ),
            )
        if msg.delivery_status in {"SENT", "DELIVERED", "CANCELLED"}:
            raise AppError(
                status_code=422,
                code="INVALID_RETRY_STATE",
                title="Message Already Sent or Terminal",
                message=f"Message '{message_id}' is already in state '{msg.delivery_status}'.",
            )
        if msg.retry_count >= msg.max_retries:
            raise AppError(
                status_code=422,
                code="DELIVERY_RETRY_LIMIT_REACHED",
                title="Delivery Retry Limit Reached",
                message=(
                    f"Message '{message_id}' has reached maximum retry limit "
                    f"({msg.max_retries})."
                ),
            )

        now = datetime.now(UTC)
        res = self._providers.dispatch(channel=msg.channel, message_id=msg.message_id)
        next_retry = msg.retry_count + 1
        attempt_num = len(msg.delivery_attempts) + 1
        new_attempt = CommunicationDeliveryAttemptModel(
            attempt_id=f"att_{uuid.uuid4().hex[:14]}",
            message_id=msg.message_id,
            grievance_id=grievance_id,
            attempt_number=attempt_num,
            channel=msg.channel,
            provider_name=res.provider_name,
            is_simulated=res.is_simulated,
            status=res.delivery_status,
            provider_message_ref=res.provider_message_ref,
            failure_reason=res.failure_reason,
            acknowledged_at=None,
            created_at=now,
        )
        updated_msg = msg.model_copy(
            update={
                "delivery_status": res.delivery_status,
                "delivery_mode_label": res.delivery_mode_label,
                "is_simulated": res.is_simulated,
                "provider_name": res.provider_name,
                "provider_message_ref": res.provider_message_ref,
                "failure_reason": res.failure_reason,
                "retry_count": next_retry,
                "updated_at": now,
            }
        )
        audit_entry = self._audit_log.build_entry(
            event_type="COMMUNICATION_DELIVERY_RETRIED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:communication:{message_id}",
            outcome="SUCCESS",
            reason_code=f"RETRY_{next_retry}_{res.delivery_status}",
            request_id=request_id,
            created_at=now,
        )
        case_audit = AuditRecordRequest(
            grievance_id=grievance_id,
            event_type="COMMUNICATION_DELIVERY_RETRIED",
            outcome="SUCCESS",
            actor_id=actor.actor_id,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            target_resource=f"grievance:{grievance_id}:communication:{message_id}",
            previous_value={
                "delivery_status": msg.delivery_status,
                "retry_count": msg.retry_count,
            },
            updated_value={
                "delivery_status": res.delivery_status,
                "retry_count": next_retry,
                "provider_name": res.provider_name,
            },
            reason=payload.reason.strip(),
            correlation_id=request_id,
            relevant_record_version=payload.expected_record_version + 1,
            source_provenance=res.provider_name,
            created_at=now,
        )
        try:
            self._store.update_message(
                message=updated_msg,
                expected_record_version=payload.expected_record_version,
                new_attempt=new_attempt,
                audit_entry=audit_entry,
                case_audit=case_audit,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Communication Modified Concurrently",
                message=str(exc),
            ) from exc
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_workspace(item=item, actor=actor)

    def acknowledge_provider_delivery(
        self,
        *,
        grievance_id: str,
        message_id: str,
        payload: ProviderDeliveryAckRequest,
        raw_body: bytes,
        signature_header: str | None,
        request_id: str = "req_comm_ack",
    ) -> CommunicationMessageModel:
        secret = self._settings.comm_webhook_hmac_secret
        if not secret:
            raise AppError(
                status_code=503,
                code="WEBHOOK_SECRET_UNCONFIGURED",
                title="Provider Webhook Verification Unavailable",
                message=(
                    "CIPHER_COMM_WEBHOOK_HMAC_SECRET is not configured; delivery "
                    "acknowledgment webhook cannot accept unauthenticated callbacks."
                ),
            )
        ok, code = verify_hmac_signature(
            secret=secret, payload_bytes=raw_body, provided_signature=signature_header
        )
        if not ok:
            self._audit_log.record(
                event_type="COMMUNICATION_ACK_REJECTED",
                actor_id=None,
                persona_id=None,
                target_resource=f"grievance:{grievance_id}:communication:{message_id}",
                outcome="DENIED",
                reason_code=code,
                request_id=request_id,
            )
            raise AppError(
                status_code=403,
                code="INVALID_PROVIDER_SIGNATURE",
                title="Invalid Provider Delivery Signature",
                message="Forged or invalid HMAC signature on provider acknowledgment.",
            )

        msg = self._store.get_message(grievance_id, message_id)
        if msg is None:
            raise AppError(
                status_code=404,
                code="COMMUNICATION_NOT_FOUND",
                title="Communication Message Not Found",
                message=f"Message '{message_id}' not found.",
            )
        if (
            msg.provider_message_ref
            and payload.provider_message_ref != msg.provider_message_ref
        ):
            raise AppError(
                status_code=403,
                code="PROVIDER_REFERENCE_MISMATCH",
                title="Provider Reference Mismatch",
                message="provider_message_ref does not match dispatched reference.",
            )

        now = datetime.now(UTC)
        updated = msg.model_copy(
            update={
                "delivery_status": payload.delivery_status,
                "provider_name": payload.provider_name,
                "provider_message_ref": payload.provider_message_ref,
                "failure_reason": payload.failure_reason,
                "updated_at": now,
            }
        )
        audit_entry = self._audit_log.build_entry(
            event_type="COMMUNICATION_DELIVERY_ACKED",
            actor_id=f"provider:{payload.provider_name}",
            persona_id=None,
            target_resource=f"grievance:{grievance_id}:communication:{message_id}",
            outcome="SUCCESS",
            reason_code=f"ACK_{payload.delivery_status}",
            request_id=request_id,
            created_at=now,
        )
        case_audit = AuditRecordRequest(
            grievance_id=grievance_id,
            event_type="COMMUNICATION_DELIVERY_ACKED",
            outcome="SUCCESS",
            actor_id=f"provider:{payload.provider_name}",
            actor_role="PROVIDER_WEBHOOK",
            target_resource=f"grievance:{grievance_id}:communication:{message_id}",
            previous_value={"delivery_status": msg.delivery_status},
            updated_value={
                "delivery_status": payload.delivery_status,
                "provider_message_ref": payload.provider_message_ref,
            },
            reason=f"Signed provider webhook callback: {payload.delivery_status}",
            correlation_id=request_id,
            relevant_record_version=msg.record_version + 1,
            source_provenance=payload.provider_name,
            created_at=now,
        )
        saved = self._store.update_message(
            message=updated,
            expected_record_version=msg.record_version,
            ack_attempt_ref=payload.provider_message_ref,
            ack_status=payload.delivery_status,
            ack_failure_reason=payload.failure_reason,
            ack_at=now,
            audit_entry=audit_entry,
            case_audit=case_audit,
        )
        self._audit_log.append_committed_entry(audit_entry)
        return saved

    def record_citizen_response(
        self,
        *,
        grievance_id: str,
        payload: CitizenPortalResponseRequest,
        raw_body: bytes,
        signature_header: str | None,
        request_id: str = "req_comm_citizen",
    ) -> CommunicationMessageModel:
        secret = self._settings.comm_citizen_portal_hmac_secret
        if not secret:
            raise AppError(
                status_code=503,
                code="CITIZEN_PORTAL_UNCONFIGURED",
                title="Citizen Portal Integration Unavailable",
                message=(
                    "CIPHER_COMM_CITIZEN_PORTAL_HMAC_SECRET is not configured; "
                    "external citizen portal integration is unavailable."
                ),
            )
        ok, code = verify_hmac_signature(
            secret=secret, payload_bytes=raw_body, provided_signature=signature_header
        )
        if not ok:
            raise AppError(
                status_code=403,
                code="INVALID_CITIZEN_PORTAL_SIGNATURE",
                title="Invalid Citizen Portal Signature",
                message=f"Rejected citizen response signature ({code}).",
            )
        item = self._require_existing(grievance_id)
        intake = self._get_intake_safe(grievance_id)
        profile = self._ensure_contact_profile(item, intake)
        if payload.citizen_identifier.strip() != profile.citizen_identifier:
            raise AppError(
                status_code=403,
                code="CITIZEN_OWNERSHIP_MISMATCH",
                title="Citizen Ownership Mismatch",
                message=(
                    "Authenticated citizen_identifier does not own this grievance record."
                ),
            )
        existing = (
            self._store.get_message_by_idempotency(grievance_id, payload.idempotency_key)
            if hasattr(self._store, "get_message_by_idempotency")
            else None
        )
        if existing is not None:
            return existing

        self._templates.validate_safe_text(payload.subject, "subject")
        self._templates.validate_safe_text(payload.body, "body")
        now = datetime.now(UTC)
        msg_id = f"msg_{uuid.uuid4().hex[:14]}"
        thread_id = f"thr_{msg_id}"
        if payload.reply_to_message_id:
            parent = self._store.get_message(grievance_id, payload.reply_to_message_id)
            if parent is not None:
                thread_id = parent.thread_id

        msg = CommunicationMessageModel(
            message_id=msg_id,
            grievance_id=grievance_id,
            thread_id=thread_id,
            reply_to_message_id=payload.reply_to_message_id,
            direction="INBOUND_CITIZEN",
            message_kind=payload.response_kind,
            is_citizen_visible=True,
            channel="INTERNAL_PORTAL",
            language=payload.language,
            sender_type="CITIZEN",
            sender_id=profile.citizen_identifier,
            sender_display_name=profile.citizen_identifier,
            recipient_ref=item.department_id,
            subject=payload.subject.strip(),
            original_body=payload.body.strip(),
            attachment_evidence_ids=list(payload.attachment_evidence_ids),
            delivery_status="DELIVERED",
            delivery_mode_label="INTERNAL_PORTAL",
            is_simulated=False,
            provider_name="AUTHENTICATED_CITIZEN_PORTAL",
            provider_message_ref=f"citizen_in_{msg_id}",
            correlation_id=request_id,
            idempotency_key=payload.idempotency_key,
            review_status="PENDING_REVIEW",
            record_version=1,
            created_at=now,
            updated_at=now,
        )
        audit_entry = self._audit_log.build_entry(
            event_type="CITIZEN_RESPONSE_RECORDED",
            actor_id=profile.citizen_identifier,
            persona_id=None,
            target_resource=f"grievance:{grievance_id}:communication:{msg_id}",
            outcome="SUCCESS",
            reason_code=payload.response_kind,
            request_id=request_id,
            created_at=now,
        )
        case_audit = AuditRecordRequest(
            grievance_id=grievance_id,
            event_type="CITIZEN_RESPONSE_RECORDED",
            outcome="SUCCESS",
            actor_id=profile.citizen_identifier,
            actor_role="CITIZEN",
            target_resource=f"grievance:{grievance_id}:communication:{msg_id}",
            previous_value={},
            updated_value={
                "message_id": msg_id,
                "message_kind": payload.response_kind,
                "review_status": "PENDING_REVIEW",
            },
            reason=f"Inbound citizen {payload.response_kind} recorded.",
            correlation_id=request_id,
            relevant_record_version=1,
            source_provenance="AUTHENTICATED_CITIZEN_PORTAL",
            created_at=now,
        )
        tl_event = {
            "event_id": f"evt_{uuid.uuid4().hex[:14]}",
            "grievance_id": grievance_id,
            "event_type": "CITIZEN_RESPONSE_RECORDED",
            "title": f"Citizen {payload.response_kind.replace('_', ' ').title()}",
            "description": f"Citizen submitted {payload.response_kind} (pending review).",
            "actor_id": profile.citizen_identifier,
            "actor_name": profile.citizen_identifier,
            "actor_role": "CITIZEN",
            "metadata_json": {"message_id": msg_id, "kind": payload.response_kind},
            "created_at": now,
        }
        lc_event = {
            "lifecycle_event_id": f"lce_{uuid.uuid4().hex[:14]}",
            "grievance_id": grievance_id,
            "event_kind": "CITIZEN_RESPONSE_RECORDED",
            "case_status_at_observation": item.status,
            "workflow_stage_id": item.workflow_stage_id,
            "occurred_at": now,
            "observed_at": now,
            "actor_id": profile.citizen_identifier,
            "actor_role": "CITIZEN",
            "provenance": "DEMO_SIMULATION" if item.is_demo else "OPERATIONAL",
            "is_training_eligible": False,
            "notes": f"citizen_msg={msg_id} kind={payload.response_kind}",
        }
        saved, was_dup = self._store.create_message(
            message=msg,
            attempt=None,
            audit_entry=audit_entry,
            case_audit=case_audit,
            timeline_event=tl_event,
            lifecycle_event=lc_event,
        )
        if not was_dup:
            self._audit_log.append_committed_entry(audit_entry)
        return saved

    def review_citizen_response(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        message_id: str,
        payload: ReviewCitizenResponseRequest,
        request_id: str = "req_comm_rev",
    ) -> CaseCommunicationWorkspaceResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "review citizen responses")
        msg = self._store.get_message(grievance_id, message_id)
        if msg is None or msg.direction != "INBOUND_CITIZEN":
            raise AppError(
                status_code=404,
                code="CITIZEN_RESPONSE_NOT_FOUND",
                title="Citizen Response Not Found",
                message=f"Inbound citizen response '{message_id}' was not found.",
            )
        if payload.resume_investigation and item.status == "CLARIFICATION_REQUESTED":
            if payload.expected_grievance_version is None:
                raise AppError(
                    status_code=422,
                    code="EXPECTED_VERSION_REQUIRED",
                    title="Grievance Version Required",
                    message="expected_grievance_version is required to resume investigation.",
                )
            self._grievance_service.update_grievance_status(
                actor=actor,
                grievance_id=grievance_id,
                payload=GrievanceStatusUpdate(
                    new_status="IN_REVIEW",
                    reason=(
                        f"Resumed investigation after citizen response: {payload.review_note}"
                    )[:500],
                    expected_version=payload.expected_grievance_version,
                ),
                request_id=request_id,
            )

        now = datetime.now(UTC)
        updated = msg.model_copy(
            update={
                "review_status": payload.decision,
                "reviewed_by_actor_id": actor.actor_id,
                "review_note": payload.review_note.strip(),
                "reviewed_at": now,
                "updated_at": now,
            }
        )
        audit_entry = self._audit_log.build_entry(
            event_type="CITIZEN_RESPONSE_REVIEWED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:communication:{message_id}",
            outcome="SUCCESS",
            reason_code=f"CITIZEN_RESPONSE_{payload.decision}",
            request_id=request_id,
            created_at=now,
        )
        case_audit = AuditRecordRequest(
            grievance_id=grievance_id,
            event_type="CITIZEN_RESPONSE_REVIEWED",
            outcome="SUCCESS",
            actor_id=actor.actor_id,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            target_resource=f"grievance:{grievance_id}:communication:{message_id}",
            previous_value={"review_status": msg.review_status},
            updated_value={"review_status": payload.decision},
            reason=payload.review_note.strip(),
            correlation_id=request_id,
            relevant_record_version=payload.expected_message_version + 1,
            source_provenance="COMMUNICATION_SERVICE",
            created_at=now,
        )
        try:
            self._store.update_message(
                message=updated,
                expected_record_version=payload.expected_message_version,
                audit_entry=audit_entry,
                case_audit=case_audit,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Communication Modified Concurrently",
                message=str(exc),
            ) from exc
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_workspace(item=item, actor=actor)

    @staticmethod
    def _categorize_event(
        event_type: str,
    ) -> Literal[
        "REGISTRATION",
        "CLASSIFICATION",
        "PRIORITY",
        "ASSIGNMENT",
        "EVIDENCE",
        "DUPLICATE",
        "SLA",
        "ESCALATION",
        "WORKFLOW",
        "TASK",
        "INFO_REQUEST",
        "COMMUNICATION",
        "RESOLUTION",
        "LIFECYCLE",
    ]:
        et = event_type.upper()
        if "SUBMIT" in et or "REGISTER" in et:
            return "REGISTRATION"
        if "CLASSIF" in et:
            return "CLASSIFICATION"
        if "PRIORITY" in et:
            return "PRIORITY"
        if "ASSIGN" in et:
            return "ASSIGNMENT"
        if "EVIDENCE" in et or "OCR" in et or "SCAN" in et:
            return "EVIDENCE"
        if "DUPLICATE" in et:
            return "DUPLICATE"
        if "ESCALAT" in et:
            return "ESCALATION"
        if "SLA" in et:
            return "SLA"
        if "TASK" in et:
            return "TASK"
        if "INFO_REQUEST" in et:
            return "INFO_REQUEST"
        if "COMM" in et or "CITIZEN" in et:
            return "COMMUNICATION"
        if "RESOL" in et or "CLOS" in et or "REOPEN" in et:
            return "RESOLUTION"
        if "WORKFLOW" in et or "STAGE" in et or "CHECKPOINT" in et:
            return "WORKFLOW"
        return "LIFECYCLE"

    def get_consolidated_timeline(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        visibility_scope: TimelineVisibilityScopeLiteral = "OFFICER_INTERNAL",
        category: str | None = None,
        page: int = 1,
        page_size: int = 25,
        request_id: str = "req_timeline_get",
    ) -> ConsolidatedTimelineResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        events: list[ConsolidatedTimelineEventModel] = [
            ConsolidatedTimelineEventModel(
                event_id=f"reg_{item.grievance_id}",
                grievance_id=item.grievance_id,
                category="REGISTRATION",
                event_type="GRIEVANCE_REGISTERED",
                title="Grievance Registered",
                description=(
                    f"Submitted via {item.intake_channel} under {item.domain_label} / "
                    f"{item.category_label}."
                ),
                actor_id="system",
                actor_name="CIPHER Intake",
                actor_role="SYSTEM",
                source_provenance="GRIEVANCE_CORE",
                is_internal_only=False,
                occurred_at=item.submitted_at,
                metadata={"case_reference": item.case_reference},
            )
        ]

        seen_ids: set[str] = {f"reg_{item.grievance_id}"}

        for ev in item.timeline:
            if ev.event_id in seen_ids:
                continue
            seen_ids.add(ev.event_id)
            cat = self._categorize_event(ev.event_type)
            internal_flag = (
                ev.event_type in {"WORKFLOW_NOTE_CREATED", "WORKFLOW_NOTE_REVISED"}
                or ev.metadata.get("is_citizen_visible") == "false"
            )
            events.append(
                ConsolidatedTimelineEventModel(
                    event_id=ev.event_id,
                    grievance_id=item.grievance_id,
                    category=cat,
                    event_type=ev.event_type,
                    title=ev.title,
                    description=ev.description,
                    actor_id=ev.actor_id,
                    actor_name=ev.actor_name,
                    actor_role=ev.actor_role,
                    source_provenance="CASE_TIMELINE_EVENTS",
                    is_internal_only=internal_flag,
                    occurred_at=ev.created_at,
                    metadata=dict(ev.metadata),
                )
            )

        for lc in item.lifecycle_events:
            eid = f"lc_{lc.lifecycle_event_id}"
            if eid in seen_ids:
                continue
            seen_ids.add(eid)
            events.append(
                ConsolidatedTimelineEventModel(
                    event_id=eid,
                    grievance_id=item.grievance_id,
                    category=self._categorize_event(lc.event_kind),
                    event_type=lc.event_kind,
                    title=f"Lifecycle: {lc.event_kind.replace('_', ' ').title()}",
                    description=f"Status observation: {lc.case_status_at_observation}.",
                    actor_id=lc.actor_id,
                    actor_name=lc.actor_id,
                    actor_role=lc.actor_role,
                    source_provenance=f"LIFECYCLE ({lc.provenance})",
                    is_internal_only=True,
                    occurred_at=lc.occurred_at,
                    metadata={"status": lc.case_status_at_observation},
                )
            )

        if self._sla_store is not None:
            for sev in self._sla_store.list_events(grievance_id):
                eid = f"sla_{sev.event_id}"
                if eid in seen_ids:
                    continue
                seen_ids.add(eid)
                events.append(
                    ConsolidatedTimelineEventModel(
                        event_id=eid,
                        grievance_id=grievance_id,
                        category="SLA",
                        event_type=sev.event_type,
                        title=f"SLA: {sev.event_type.replace('_', ' ').title()}",
                        description=sev.reason,
                        actor_id=sev.actor_id,
                        actor_name=sev.actor_name,
                        actor_role="OFFICER",
                        source_provenance="SLA_STORE",
                        is_internal_only=True,
                        occurred_at=sev.created_at,
                        metadata={},
                    )
                )
            for esc in self._sla_store.list_escalations(grievance_id):
                eid = f"esc_{esc.escalation_id}"
                if eid in seen_ids:
                    continue
                seen_ids.add(eid)
                events.append(
                    ConsolidatedTimelineEventModel(
                        event_id=eid,
                        grievance_id=grievance_id,
                        category="ESCALATION",
                        event_type=f"SLA_ESCALATION_{esc.trigger_code}",
                        title=f"SLA Escalation ({esc.status})",
                        description=esc.summary,
                        actor_id=esc.responsible_officer_id or "system",
                        actor_name=esc.responsible_officer_id or "SLA Engine",
                        actor_role="SYSTEM",
                        source_provenance="SLA_ESCALATIONS",
                        is_internal_only=False,
                        occurred_at=esc.triggered_at,
                        metadata={"status": esc.status},
                    )
                )

        if self._workflow_store is not None:
            for t in self._workflow_store.list_tasks(grievance_id):
                eid = f"tsk_{t.task_id}"
                if eid in seen_ids:
                    continue
                seen_ids.add(eid)
                events.append(
                    ConsolidatedTimelineEventModel(
                        event_id=eid,
                        grievance_id=grievance_id,
                        category="TASK",
                        event_type=f"TASK_{t.status}",
                        title=f"Task ({t.status}): {t.title}",
                        description=f"Stage {t.workflow_stage_id}",
                        actor_id=t.created_by_actor_id,
                        actor_name=t.created_by_actor_id,
                        actor_role="OFFICER",
                        source_provenance="WORKFLOW_TASKS",
                        is_internal_only=True,
                        occurred_at=t.updated_at,
                        metadata={"status": t.status},
                    )
                )
            for p in self._workflow_store.list_resolutions(grievance_id):
                eid = f"res_{p.proposal_id}"
                if eid in seen_ids:
                    continue
                seen_ids.add(eid)
                events.append(
                    ConsolidatedTimelineEventModel(
                        event_id=eid,
                        grievance_id=grievance_id,
                        category="RESOLUTION",
                        event_type=f"RESOLUTION_{p.status}",
                        title=f"Resolution ({p.status}): {p.outcome_category}",
                        description=p.findings_summary[:180],
                        actor_id=p.reviewed_by_actor_id or p.proposed_by_actor_id,
                        actor_name=p.reviewed_by_name or p.proposed_by_name,
                        actor_role="SUPERVISOR" if p.reviewed_by_actor_id else "OFFICER",
                        source_provenance="WORKFLOW_RESOLUTIONS",
                        is_internal_only=p.status != "APPROVED",
                        occurred_at=p.reviewed_at or p.proposed_at,
                        metadata={"status": p.status},
                    )
                )

        for msg in self._store.list_messages(grievance_id):
            eid = f"cmsg_{msg.message_id}"
            if eid in seen_ids:
                continue
            seen_ids.add(eid)
            events.append(
                ConsolidatedTimelineEventModel(
                    event_id=eid,
                    grievance_id=grievance_id,
                    category="INFO_REQUEST"
                    if msg.message_kind == "INFO_REQUEST"
                    else "COMMUNICATION",
                    event_type=f"{msg.direction}_{msg.delivery_status}",
                    title=f"{msg.message_kind.replace('_', ' ').title()} ({msg.channel})",
                    description=f"Subject: {msg.subject} · Status: {msg.delivery_status}",
                    actor_id=msg.sender_id,
                    actor_name=msg.sender_display_name,
                    actor_role=msg.sender_type,
                    source_provenance=msg.provider_name,
                    is_internal_only=not msg.is_citizen_visible,
                    occurred_at=msg.created_at,
                    metadata={"message_id": msg.message_id, "channel": msg.channel},
                )
            )

        # Filter visibility & category BEFORE calculating total/pagination
        if visibility_scope == "CITIZEN_SAFE":
            events = [e for e in events if not e.is_internal_only]
        if category:
            events = [e for e in events if e.category == category.upper()]

        events.sort(key=lambda e: (e.occurred_at, e.event_id), reverse=True)
        total = len(events)
        start = (page - 1) * page_size
        end = start + page_size
        sliced = events[start:end]

        self._audit_log.record(
            event_type="TIMELINE_ACCESSED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:timeline",
            outcome="SUCCESS",
            reason_code=f"SCOPE_{visibility_scope}",
            request_id=request_id,
        )
        return ConsolidatedTimelineResponse(
            grievance_id=grievance_id,
            visibility_scope=visibility_scope,
            total=total,
            page=page,
            page_size=page_size,
            has_next=end < total,
            items=sliced,
        )

    def get_audit_history(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        page: int = 1,
        page_size: int = 25,
        event_type: str | None = None,
        request_id: str = "req_audit_get",
    ) -> CaseAuditHistoryResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        chained = self._store.list_audit_entries(grievance_id)
        chain_ok, chain_note = verify_audit_chain(chained)

        combined: list[CaseAuditEntryModel] = list(chained)
        seen_ids: set[str] = {c.audit_entry_id for c in combined}

        def _append_global(
            *,
            aid: str,
            ev_type: str,
            outcome: str,
            actor_id: str | None,
            persona_id: str | None,
            target_resource: str,
            reason_code: str,
            req_id: str,
            created_at: datetime,
        ) -> None:
            if aid in seen_ids or grievance_id not in target_resource:
                return
            seen_ids.add(aid)
            combined.append(
                CaseAuditEntryModel(
                    audit_entry_id=aid,
                    grievance_id=grievance_id,
                    sequence_number=None,
                    event_type=ev_type,
                    outcome=cast(Literal["SUCCESS", "DENIED"], outcome),
                    actor_id=actor_id,
                    actor_role=persona_id,
                    target_resource=target_resource,
                    previous_value={},
                    updated_value={},
                    reason=reason_code,
                    correlation_id=req_id,
                    relevant_record_version=None,
                    source_provenance="AUDIT_LOG",
                    prev_entry_hash=None,
                    entry_hash=None,
                    created_at=created_at,
                )
            )

        pg_fetcher = getattr(self._store, "list_global_audit_for_grievance", None)
        if callable(pg_fetcher):
            for row in cast(list[Any], pg_fetcher(grievance_id)):
                _append_global(
                    aid=row.audit_id,
                    ev_type=row.event_type,
                    outcome=row.outcome,
                    actor_id=row.actor_id,
                    persona_id=row.persona_id,
                    target_resource=row.target_resource,
                    reason_code=row.reason_code,
                    req_id=row.request_id,
                    created_at=row.created_at,
                )

        # Also include security/system audit_logs from in-memory ring (non-chained)
        for a in self._audit_log.list_events():
            _append_global(
                aid=a.audit_id,
                ev_type=a.event_type,
                outcome=a.outcome,
                actor_id=a.actor_id,
                persona_id=a.persona_id,
                target_resource=a.target_resource,
                reason_code=a.reason_code,
                req_id=a.request_id,
                created_at=a.created_at,
            )

        if event_type:
            combined = [e for e in combined if e.event_type == event_type.upper()]

        combined.sort(key=lambda e: (e.created_at, e.audit_entry_id), reverse=True)
        total = len(combined)
        start = (page - 1) * page_size
        end = start + page_size

        self._audit_log.record(
            event_type="AUDIT_HISTORY_ACCESSED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:audit",
            outcome="SUCCESS",
            reason_code="AUTHORIZED_AUDIT_READ",
            request_id=request_id,
        )
        return CaseAuditHistoryResponse(
            grievance_id=grievance_id,
            total=total,
            page=page,
            page_size=page_size,
            has_next=end < total,
            chain_verified=chain_ok,
            chain_note=chain_note,
            items=combined[start:end],
        )
