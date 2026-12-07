"""B06 SLA Monitoring, Deadline Management, and Rule-Based Escalation Service."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from app.core.audit import InMemoryAuditLog
from app.core.authz import authorize_case_read
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.sla import (
    CaseSlaStatusResponse,
    ExtendedSlaStateLiteral,
    SlaAvailableActionsModel,
    SlaEscalationActionPayload,
    SlaEventItemModel,
    SlaExtensionDecisionPayload,
    SlaExtensionRequestPayload,
    SlaPauseRequest,
    SlaPolicySummaryModel,
    SlaResumeRequest,
)
from app.services.grievance_repo import (
    GrievanceRepository,
    StoredGrievance,
    VersionConflictError,
)
from app.services.sla_policy_engine import SlaComputationResult, SlaPolicyEngine
from app.services.sla_store import InMemorySlaStore, PostgresSlaStore, StoredSlaRecord


class SlaMonitoringService:
    """Authoritative B06 SLA orchestration with injectable UTC clock and RBAC/ABAC."""

    def __init__(
        self,
        *,
        repo: GrievanceRepository,
        audit_log: InMemoryAuditLog,
        policy_engine: SlaPolicyEngine,
        store: InMemorySlaStore | PostgresSlaStore | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._repo = repo
        self._audit_log = audit_log
        self._engine = policy_engine
        self._store: InMemorySlaStore | PostgresSlaStore = store or InMemorySlaStore()
        self._clock: Callable[[], datetime] = clock or (lambda: datetime.now(UTC))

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

    def _require_sla_manager(self, actor: AdministratorIdentity, action_label: str) -> None:
        if self._is_readonly(actor) or not actor.permissions.can_manage_sla:
            raise AppError(
                status_code=403,
                code="FORBIDDEN_SLA_MUTATION",
                title="SLA Management Not Permitted",
                message=(
                    f"Actor '{actor.persona_id}' lacks supervisory SLA permission "
                    f"to {action_label}."
                ),
            )

    def _compute_for_grievance(
        self, item: StoredGrievance, existing: StoredSlaRecord | None, now: datetime
    ) -> SlaComputationResult:
        return self._engine.compute(
            domain_id=item.domain_id,
            category_id=item.category_id,
            status=item.status,
            workflow_stage_id=item.workflow_stage_id,
            assigned_officer_id=item.assigned_officer_id,
            submitted_at=existing.clock_started_at
            if existing is not None
            else item.submitted_at,
            now=now,
            is_paused=existing.is_paused if existing is not None else False,
            paused_at=existing.paused_at if existing is not None else None,
            total_paused_seconds=existing.total_paused_seconds if existing is not None else 0,
            total_extension_hours=existing.total_extension_hours
            if existing is not None
            else 0,
            completed_at=existing.completed_at if existing is not None else None,
        )

    def get_effective_queue_sla(
        self, item: StoredGrievance
    ) -> tuple[ExtendedSlaStateLiteral, int]:
        """Return authoritative (sla_state, sla_remaining_hours) for admin queue & KPIs.

        If a persisted B06 SLA record exists (after pause/resume/extension), recomputes live;
        otherwise preserves the grievance record's persisted SLA fields cleanly.
        """
        existing = self._store.get_record(item.grievance_id)
        if existing is None:
            return item.sla_state, item.sla_remaining_hours
        comp = self._compute_for_grievance(item, existing, self._clock())
        rem_int = (
            int(round(comp.remaining_hours))
            if comp.remaining_hours is not None
            else item.sla_remaining_hours
        )
        return comp.sla_state, rem_int

    def _build_response(
        self,
        *,
        item: StoredGrievance,
        actor: AdministratorIdentity,
        existing: StoredSlaRecord | None,
        comp: SlaComputationResult,
        now: datetime,
    ) -> CaseSlaStatusResponse:
        events = self._store.list_events(item.grievance_id)
        escalations = self._store.list_escalations(item.grievance_id)
        pending_ext = next(
            (
                ev
                for ev in events
                if ev.event_type == "EXTENSION_REQUESTED"
                and ev.event_status == "PENDING_APPROVAL"
            ),
            None,
        )
        is_paused = existing.is_paused if existing is not None else False
        total_ext = existing.total_extension_hours if existing is not None else 0
        ext_count = existing.approved_extensions_count if existing is not None else 0
        record_version = existing.record_version if existing is not None else 1

        policy_summary = (
            comp.policy.to_summary()
            if comp.policy is not None
            else SlaPolicySummaryModel(
                policy_provenance="UNAVAILABLE",
                is_verified_official_policy=False,
                provenance_notice=comp.unavailable_reason
                or "No configured SLA policy available for this domain/category.",
            )
        )

        is_manager = (not self._is_readonly(actor)) and bool(actor.permissions.can_manage_sla)
        can_req_ext = (
            (not self._is_readonly(actor))
            and bool(actor.permissions.can_update_status)
            and comp.policy is not None
            and comp.sla_state not in {"COMPLETED", "UNAVAILABLE"}
            and pending_ext is None
            and ext_count < comp.policy.max_extensions_count
        )
        can_pause = (
            is_manager
            and comp.policy is not None
            and comp.policy.pause_allowed
            and not is_paused
            and comp.sla_state not in {"COMPLETED", "UNAVAILABLE"}
            and item.status in comp.policy.allowed_pause_statuses
        )
        can_resume = is_manager and is_paused and comp.sla_state != "COMPLETED"
        can_decide_ext = is_manager and pending_ext is not None

        return CaseSlaStatusResponse(
            grievance_id=item.grievance_id,
            record_version=record_version,
            availability_status="AVAILABLE" if comp.policy is not None else "UNAVAILABLE",
            unavailable_reason=comp.unavailable_reason,
            sla_state=comp.sla_state,
            clock_started_at=comp.clock_started_at,
            original_deadline_at=comp.original_deadline_at,
            effective_deadline_at=comp.effective_deadline_at,
            current_stage_id=item.workflow_stage_id,
            current_stage_deadline_at=comp.current_stage_deadline_at,
            stage_overdue=comp.stage_overdue,
            elapsed_hours=comp.elapsed_hours,
            remaining_hours=comp.remaining_hours,
            overdue_hours=comp.overdue_hours,
            time_consumed_pct=comp.time_consumed_pct,
            is_paused=is_paused,
            paused_at=existing.paused_at if existing is not None else None,
            total_paused_hours=comp.total_paused_hours,
            total_extension_hours=total_ext,
            approved_extensions_count=ext_count,
            pending_extension_event_id=pending_ext.event_id if pending_ext else None,
            responsible_officer_id=item.assigned_officer_id,
            responsible_officer_name=item.assigned_officer_name,
            policy=policy_summary,
            available_actions=SlaAvailableActionsModel(
                can_pause=can_pause,
                can_resume=can_resume,
                can_request_extension=can_req_ext,
                can_decide_extension=can_decide_ext,
                can_manage_escalations=is_manager,
            ),
            events=events,
            escalations=escalations,
            computed_at=now,
        )

    def get_case_sla(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str = "req_sla_get",
        emit_audit: bool = True,
    ) -> CaseSlaStatusResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        now = self._clock()
        existing = self._store.get_record(item.grievance_id)
        comp = self._compute_for_grievance(item, existing, now)

        # Idempotent escalation registration (dedupe_key prevents duplicates on reads)
        newly_created = self._store.ensure_escalations(
            grievance_id=item.grievance_id,
            triggers=comp.eligible_escalation_triggers,
            responsible_officer_id=item.assigned_officer_id,
            triggered_at=now,
        )
        for esc in newly_created:
            self._audit_log.record(
                event_type="SLA_ESCALATION_TRIGGERED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{grievance_id}:sla:escalation:{esc.escalation_id}",
                outcome="SUCCESS",
                reason_code=esc.trigger_code,
                request_id=request_id,
            )

        if emit_audit:
            self._audit_log.record(
                event_type="SLA_ACCESSED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{grievance_id}:sla",
                outcome="SUCCESS",
                reason_code=f"SLA_STATE_{comp.sla_state}",
                request_id=request_id,
            )
        return self._build_response(
            item=item, actor=actor, existing=existing, comp=comp, now=now
        )

    def _new_base_record(
        self, item: StoredGrievance, comp: SlaComputationResult, now: datetime
    ) -> StoredSlaRecord:
        return StoredSlaRecord(
            sla_record_id=f"sla_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            policy_id=comp.policy.policy_id if comp.policy else None,
            policy_version=comp.policy.policy_version if comp.policy else None,
            policy_provenance=comp.policy.policy_provenance if comp.policy else "UNAVAILABLE",
            clock_started_at=item.submitted_at,
            original_deadline_at=comp.original_deadline_at,
            effective_deadline_at=comp.effective_deadline_at,
            current_stage_id=item.workflow_stage_id,
            current_stage_deadline_at=comp.current_stage_deadline_at,
            is_paused=False,
            paused_at=None,
            total_paused_seconds=0,
            total_extension_hours=0,
            approved_extensions_count=0,
            computed_state=comp.sla_state,
            breached_at=now if comp.sla_state == "BREACHED" else None,
            completed_at=now if comp.sla_state == "COMPLETED" else None,
            responsible_officer_id=item.assigned_officer_id,
            record_version=1,
            created_at=now,
            updated_at=now,
        )

    def pause_sla(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: SlaPauseRequest,
        request_id: str = "req_sla_pause",
    ) -> CaseSlaStatusResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_sla_manager(actor, "pause SLA clock")
        now = self._clock()
        existing = self._store.get_record(item.grievance_id)
        comp = self._compute_for_grievance(item, existing, now)
        if comp.policy is None:
            raise AppError(
                status_code=422,
                code="SLA_POLICY_UNAVAILABLE",
                title="SLA Policy Unavailable",
                message="Cannot pause SLA when no applicable SLA policy is configured.",
            )
        if not comp.policy.pause_allowed:
            raise AppError(
                status_code=422,
                code="SLA_PAUSE_NOT_ALLOWED",
                title="SLA Pause Prohibited by Policy",
                message=(
                    f"Policy '{comp.policy.policy_id}' does not permit pausing the SLA clock."
                ),
            )
        if item.status not in comp.policy.allowed_pause_statuses:
            raise AppError(
                status_code=422,
                code="SLA_PAUSE_STATUS_INVALID",
                title="Case Status Not Eligible for SLA Pause",
                message=(
                    f"Status '{item.status}' is not in allowed pause statuses "
                    f"{list(comp.policy.allowed_pause_statuses)}."
                ),
            )
        if existing is not None and existing.is_paused:
            raise AppError(
                status_code=409,
                code="SLA_ALREADY_PAUSED",
                title="SLA Clock Already Paused",
                message="SLA clock is already paused for this case.",
            )

        rec = existing or self._new_base_record(item, comp, now)
        prev_state = comp.sla_state
        rec.is_paused = True
        rec.paused_at = now
        rec.computed_state = "PAUSED"
        rec.updated_at = now

        event = SlaEventItemModel(
            event_id=f"sev_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            event_type="PAUSE",
            event_status="RECORDED",
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            reason=payload.reason.strip(),
            previous_state=prev_state,
            new_state="PAUSED",
            previous_deadline_at=comp.effective_deadline_at,
            new_deadline_at=comp.effective_deadline_at,
            created_at=now,
        )
        audit_entry = self._audit_log.build_entry(
            event_type="SLA_PAUSED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:sla",
            outcome="SUCCESS",
            reason_code="SLA_CLOCK_PAUSED",
            request_id=request_id,
            created_at=now,
        )
        try:
            saved = self._store.save_record_and_event(
                record=rec,
                expected_record_version=payload.expected_record_version,
                event=event,
                sync_grievance_sla_state="PAUSED",
                sync_grievance_remaining_hours=int(round(comp.remaining_hours or 0)),
                audit_entry=audit_entry,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="SLA Record Modified Concurrently",
                message=str(exc),
            ) from exc

        if isinstance(self._store, InMemorySlaStore):
            item.sla_state = "PAUSED"
        self._audit_log.append_committed_entry(audit_entry)
        after_comp = self._compute_for_grievance(item, saved, now)
        return self._build_response(
            item=item, actor=actor, existing=saved, comp=after_comp, now=now
        )

    def resume_sla(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: SlaResumeRequest,
        request_id: str = "req_sla_resume",
    ) -> CaseSlaStatusResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_sla_manager(actor, "resume SLA clock")
        now = self._clock()
        existing = self._store.get_record(item.grievance_id)
        if existing is None or not existing.is_paused or existing.paused_at is None:
            raise AppError(
                status_code=422,
                code="SLA_NOT_PAUSED",
                title="SLA Clock Not Paused",
                message="SLA clock is not currently paused for this case.",
            )
        before_comp = self._compute_for_grievance(item, existing, now)
        paused_delta = max(0, int((now - existing.paused_at).total_seconds()))
        existing.total_paused_seconds += paused_delta
        existing.is_paused = False
        existing.paused_at = None
        existing.updated_at = now
        after_comp = self._compute_for_grievance(item, existing, now)
        existing.computed_state = after_comp.sla_state
        existing.effective_deadline_at = after_comp.effective_deadline_at
        existing.current_stage_deadline_at = after_comp.current_stage_deadline_at

        event = SlaEventItemModel(
            event_id=f"sev_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            event_type="RESUME",
            event_status="RECORDED",
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            reason=payload.reason.strip(),
            previous_state="PAUSED",
            new_state=after_comp.sla_state,
            previous_deadline_at=before_comp.effective_deadline_at,
            new_deadline_at=after_comp.effective_deadline_at,
            created_at=now,
        )
        audit_entry = self._audit_log.build_entry(
            event_type="SLA_RESUMED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:sla",
            outcome="SUCCESS",
            reason_code=f"SLA_CLOCK_RESUMED_{after_comp.sla_state}",
            request_id=request_id,
            created_at=now,
        )
        try:
            saved = self._store.save_record_and_event(
                record=existing,
                expected_record_version=payload.expected_record_version,
                event=event,
                sync_grievance_sla_state=after_comp.sla_state,
                sync_grievance_remaining_hours=int(round(after_comp.remaining_hours or 0)),
                audit_entry=audit_entry,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="SLA Record Modified Concurrently",
                message=str(exc),
            ) from exc

        if isinstance(self._store, InMemorySlaStore):
            item.sla_state = after_comp.sla_state
            if after_comp.remaining_hours is not None:
                item.sla_remaining_hours = int(round(after_comp.remaining_hours))
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(
            item=item, actor=actor, existing=saved, comp=after_comp, now=now
        )

    def request_extension(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: SlaExtensionRequestPayload,
        request_id: str = "req_sla_ext_req",
    ) -> CaseSlaStatusResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        if self._is_readonly(actor) or not actor.permissions.can_update_status:
            raise AppError(
                status_code=403,
                code="FORBIDDEN_SLA_EXTENSION_REQUEST",
                title="Extension Request Not Permitted",
                message="Actor is not permitted to request SLA deadline extensions.",
            )
        now = self._clock()
        existing = self._store.get_record(item.grievance_id)
        comp = self._compute_for_grievance(item, existing, now)
        if comp.policy is None:
            raise AppError(
                status_code=422,
                code="SLA_POLICY_UNAVAILABLE",
                title="SLA Policy Unavailable",
                message="Cannot request extension without an applicable SLA policy.",
            )
        current_count = existing.approved_extensions_count if existing else 0
        current_hours = existing.total_extension_hours if existing else 0
        if current_count >= comp.policy.max_extensions_count:
            raise AppError(
                status_code=422,
                code="SLA_EXTENSION_LIMIT_REACHED",
                title="Maximum Extensions Reached",
                message=(
                    f"Policy '{comp.policy.policy_id}' allows at most "
                    f"{comp.policy.max_extensions_count} extension(s)."
                ),
            )
        if current_hours + payload.extension_hours > comp.policy.max_extension_hours:
            raise AppError(
                status_code=422,
                code="SLA_EXTENSION_HOURS_EXCEEDED",
                title="Extension Hours Exceed Policy Cap",
                message=(
                    f"Requested {payload.extension_hours}h exceeds policy maximum "
                    f"{comp.policy.max_extension_hours}h total extension."
                ),
            )

        rec = existing or self._new_base_record(item, comp, now)
        rec.updated_at = now
        event = SlaEventItemModel(
            event_id=f"sev_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            event_type="EXTENSION_REQUESTED",
            event_status="PENDING_APPROVAL",
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            reason=payload.reason.strip(),
            previous_state=comp.sla_state,
            new_state=comp.sla_state,
            previous_deadline_at=comp.effective_deadline_at,
            new_deadline_at=comp.effective_deadline_at,
            extension_hours=payload.extension_hours,
            created_at=now,
        )
        audit_entry = self._audit_log.build_entry(
            event_type="SLA_EXTENSION_REQUESTED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:sla:extension:{event.event_id}",
            outcome="SUCCESS",
            reason_code="EXTENSION_REQUEST_SUBMITTED",
            request_id=request_id,
            created_at=now,
        )
        try:
            saved = self._store.save_record_and_event(
                record=rec,
                expected_record_version=payload.expected_record_version,
                event=event,
                audit_entry=audit_entry,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="SLA Record Modified Concurrently",
                message=str(exc),
            ) from exc

        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, existing=saved, comp=comp, now=now)

    def decide_extension(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        event_id: str,
        payload: SlaExtensionDecisionPayload,
        request_id: str = "req_sla_ext_dec",
    ) -> CaseSlaStatusResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_sla_manager(actor, "approve or reject SLA deadline extensions")
        now = self._clock()
        existing = self._store.get_record(item.grievance_id)
        if existing is None:
            raise AppError(
                status_code=404,
                code="SLA_EXTENSION_NOT_FOUND",
                title="Extension Request Not Found",
                message="No pending SLA extension request found for this case.",
            )
        pending = next(
            (
                ev
                for ev in self._store.list_events(item.grievance_id)
                if ev.event_id == event_id
                and ev.event_type == "EXTENSION_REQUESTED"
                and ev.event_status == "PENDING_APPROVAL"
            ),
            None,
        )
        if pending is None or pending.extension_hours is None:
            raise AppError(
                status_code=404,
                code="SLA_EXTENSION_NOT_FOUND",
                title="Pending Extension Not Found",
                message=f"Pending extension request '{event_id}' was not found.",
            )

        before_comp = self._compute_for_grievance(item, existing, now)
        if payload.decision == "APPROVE":
            existing.total_extension_hours += pending.extension_hours
            existing.approved_extensions_count += 1
        existing.updated_at = now
        after_comp = self._compute_for_grievance(item, existing, now)
        # Preserve original_deadline_at; only effective_deadline_at moves forward
        existing.effective_deadline_at = after_comp.effective_deadline_at
        existing.computed_state = after_comp.sla_state

        is_approve = payload.decision == "APPROVE"
        decision_event = SlaEventItemModel(
            event_id=f"sev_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            event_type="EXTENSION_APPROVED" if is_approve else "EXTENSION_REJECTED",
            event_status="APPROVED" if is_approve else "REJECTED",
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            reason=payload.reason.strip(),
            previous_state=before_comp.sla_state,
            new_state=after_comp.sla_state,
            previous_deadline_at=before_comp.effective_deadline_at,
            new_deadline_at=after_comp.effective_deadline_at,
            extension_hours=pending.extension_hours if is_approve else 0,
            created_at=now,
        )
        audit_entry = self._audit_log.build_entry(
            event_type="SLA_EXTENSION_APPROVED" if is_approve else "SLA_EXTENSION_REJECTED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:sla:extension:{event_id}",
            outcome="SUCCESS",
            reason_code=f"EXTENSION_{payload.decision}D",
            request_id=request_id,
            created_at=now,
        )
        try:
            saved = self._store.save_record_and_event(
                record=existing,
                expected_record_version=payload.expected_record_version,
                event=decision_event,
                update_pending_event_id=event_id,
                update_pending_event_status="APPROVED" if is_approve else "REJECTED",
                sync_grievance_sla_state=after_comp.sla_state if is_approve else None,
                sync_grievance_remaining_hours=(
                    int(round(after_comp.remaining_hours or 0)) if is_approve else None
                ),
                audit_entry=audit_entry,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="SLA Record Modified Concurrently",
                message=str(exc),
            ) from exc

        if is_approve and isinstance(self._store, InMemorySlaStore):
            item.sla_state = after_comp.sla_state
            if after_comp.remaining_hours is not None:
                item.sla_remaining_hours = int(round(after_comp.remaining_hours))
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(
            item=item, actor=actor, existing=saved, comp=after_comp, now=now
        )

    def act_on_escalation(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        escalation_id: str,
        payload: SlaEscalationActionPayload,
        request_id: str = "req_sla_esc",
    ) -> CaseSlaStatusResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_sla_manager(actor, "acknowledge or resolve SLA escalations")
        now = self._clock()
        audit_entry = self._audit_log.build_entry(
            event_type=(
                "SLA_ESCALATION_ACKNOWLEDGED"
                if payload.action == "ACKNOWLEDGE"
                else "SLA_ESCALATION_RESOLVED"
            ),
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:sla:escalation:{escalation_id}",
            outcome="SUCCESS",
            reason_code=f"ESCALATION_{payload.action}D",
            request_id=request_id,
            created_at=now,
        )
        try:
            updated = self._store.update_escalation(
                grievance_id=item.grievance_id,
                escalation_id=escalation_id,
                action=payload.action,
                actor_id=actor.actor_id,
                reason=payload.reason.strip(),
                expected_record_version=payload.expected_record_version,
                acted_at=now,
                audit_entry=audit_entry,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Escalation Modified Concurrently",
                message=str(exc),
            ) from exc

        if updated is None:
            raise AppError(
                status_code=404,
                code="SLA_ESCALATION_NOT_FOUND",
                title="Escalation Not Found",
                message=f"SLA escalation '{escalation_id}' was not found for this case.",
            )
        self._audit_log.append_committed_entry(audit_entry)
        return self.get_case_sla(
            actor=actor, grievance_id=grievance_id, request_id=request_id, emit_audit=False
        )
