"""B07 Investigation Workflow, Tasks, Notes, Recommendations, Coordination & Resolution."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.audit import InMemoryAuditLog
from app.core.authz import authorize_case_read
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.grievance import GrievanceStatusUpdate
from app.schemas.workflow import (
    CaseWorkflowResponse,
    CheckpointApprovalRequest,
    CoordinationRequestModel,
    CreateCoordinationRequest,
    CreateNoteRequest,
    CreateResolutionProposalRequest,
    CreateTaskRequest,
    DecideCoordinationRequest,
    InfoRequestPayload,
    InvestigationNoteModel,
    InvestigationTaskModel,
    NoteRevisionEntryModel,
    ResolutionProposalModel,
    ReviewRecommendationRequest,
    ReviewResolutionProposalRequest,
    ReviseNoteRequest,
    StageTransitionRequest,
    UpdateTaskRequest,
)
from app.services.grievance_repo import (
    GrievanceRepository,
    StoredGrievance,
    VersionConflictError,
)
from app.services.grievance_service import GrievanceService
from app.services.workflow_engine import InvestigationWorkflowEngine, WorkflowDefinition
from app.services.workflow_store import (
    InMemoryWorkflowStore,
    PostgresWorkflowStore,
    StoredWorkflowState,
)


class InvestigationWorkflowService:
    """Orchestrates M13–M16 with RBAC/ABAC, fail-closed lifecycle events, and B06 SLA sync."""

    def __init__(
        self,
        *,
        repo: GrievanceRepository,
        grievance_service: GrievanceService,
        audit_log: InMemoryAuditLog,
        engine: InvestigationWorkflowEngine,
        store: InMemoryWorkflowStore | PostgresWorkflowStore | None = None,
        duplicate_store: Any | None = None,
        sla_service: Any | None = None,
        communication_service: Any | None = None,
    ) -> None:
        self._repo = repo
        self._grievance_service = grievance_service
        self._audit_log = audit_log
        self._engine = engine
        self._store: InMemoryWorkflowStore | PostgresWorkflowStore = (
            store or InMemoryWorkflowStore()
        )
        self._duplicate_store = duplicate_store
        self._sla_service = sla_service
        self._communication_service = communication_service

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

    def _require_mutator(self, actor: AdministratorIdentity, action: str) -> None:
        if self._is_readonly(actor) or not actor.permissions.can_update_status:
            raise AppError(
                status_code=403,
                code="FORBIDDEN_WORKFLOW_MUTATION",
                title="Workflow Action Not Permitted",
                message=f"Actor '{actor.persona_id}' is not permitted to {action}.",
            )

    def _require_supervisor(self, actor: AdministratorIdentity, action: str) -> None:
        if self._is_readonly(actor) or not (
            actor.permissions.can_manage_sla or actor.permissions.can_assign_cases
        ):
            raise AppError(
                status_code=403,
                code="FORBIDDEN_SUPERVISORY_APPROVAL",
                title="Supervisory Approval Required",
                message=f"Actor '{actor.persona_id}' lacks supervisory authority to {action}.",
            )

    def _ensure_initialized(
        self, item: StoredGrievance, actor: AdministratorIdentity
    ) -> tuple[WorkflowDefinition, StoredWorkflowState]:
        existing = self._store.get_state(item.grievance_id)
        if existing is not None:
            wf = self._engine.get_by_id(existing.workflow_id) or self._engine.resolve_workflow(
                domain_id=item.domain_id, category_id=item.category_id
            )
            return wf, existing

        wf = self._engine.resolve_workflow(
            domain_id=item.domain_id, category_id=item.category_id
        )
        now = datetime.now(UTC)
        valid_stage_ids = {s.stage_id for s in wf.stages}
        initial_stage = (
            item.workflow_stage_id
            if item.workflow_stage_id in valid_stage_ids
            else wf.stages[0].stage_id
        )
        state = StoredWorkflowState(
            state_id=f"wfs_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            workflow_id=wf.workflow_id,
            workflow_version=wf.workflow_version,
            workflow_provenance=wf.workflow_provenance,
            current_stage_id=initial_stage,
            completed_stage_ids=[],
            approved_checkpoints=[],
            record_version=1,
            initialized_at=now,
            updated_at=now,
        )
        initial_tasks: list[InvestigationTaskModel] = []
        for st in wf.stages:
            if not self._engine.evaluate_condition(st.condition_rule, item):
                continue
            for title in st.required_tasks:
                initial_tasks.append(
                    InvestigationTaskModel(
                        task_id=f"tsk_{uuid.uuid4().hex[:14]}",
                        grievance_id=item.grievance_id,
                        workflow_stage_id=st.stage_id,
                        title=title,
                        description=f"Required stage task for {st.label}.",
                        assigned_officer_id=item.assigned_officer_id,
                        assigned_officer_name=item.assigned_officer_name,
                        priority="HIGH" if item.is_emergency else "MEDIUM",
                        status="PENDING",
                        is_required=True,
                        created_by_actor_id=actor.actor_id,
                        record_version=1,
                        created_at=now,
                        updated_at=now,
                    )
                )
        lc = {
            "lifecycle_event_id": f"lce_{uuid.uuid4().hex[:14]}",
            "grievance_id": item.grievance_id,
            "event_kind": "WORKFLOW_INITIALIZED",
            "case_status_at_observation": item.status,
            "workflow_stage_id": initial_stage,
            "occurred_at": now,
            "observed_at": now,
            "actor_id": actor.actor_id,
            "actor_role": actor.roles[0] if actor.roles else actor.role_label,
            "provenance": "DEMO_SIMULATION" if item.is_demo else "OPERATIONAL",
            "is_training_eligible": False,
            "notes": f"workflow={wf.workflow_id}@{wf.workflow_version}",
        }
        saved = self._store.init_state_if_missing(
            state=state, initial_tasks=initial_tasks, lifecycle_event=lc
        )
        return wf, saved

    def _build_response(
        self,
        *,
        item: StoredGrievance,
        actor: AdministratorIdentity,
        wf: WorkflowDefinition,
        state: StoredWorkflowState,
    ) -> CaseWorkflowResponse:
        stages, progress_pct, next_action = self._engine.build_stage_states(
            wf=wf,
            grievance=item,
            current_stage_id=state.current_stage_id,
            completed_stages=set(state.completed_stage_ids),
            approved_checkpoints=set(state.approved_checkpoints),
        )
        tasks = self._store.list_tasks(item.grievance_id)
        is_sup = (not self._is_readonly(actor)) and bool(
            actor.permissions.can_manage_sla or actor.permissions.can_assign_cases
        )
        all_notes = self._store.list_notes(item.grievance_id)
        visible_notes = [
            n
            for n in all_notes
            if n.visibility != "SUPERVISOR_ONLY"
            or is_sup
            or n.author_actor_id == actor.actor_id
        ]

        dup_count = 1
        if self._duplicate_store is not None:
            pairs = self._duplicate_store.get_confirmed_duplicate_pairs({item.grievance_id})
            if pairs:
                dup_count = len(pairs) + 1

        sla_state = item.sla_state
        if self._sla_service is not None:
            sla_state, _ = self._sla_service.get_effective_queue_sla(item)

        recs = self._engine.generate_recommendations(
            grievance=item,
            current_stage_id=state.current_stage_id,
            evidence_count=item.evidence_count,
            sla_state=sla_state,
            confirmed_duplicate_count=dup_count,
            review_map=self._store.get_recommendation_reviews(item.grievance_id),
        )
        return CaseWorkflowResponse(
            grievance_id=item.grievance_id,
            workflow_id=wf.workflow_id,
            workflow_version=state.workflow_version,
            workflow_label=wf.label,
            workflow_provenance=wf.workflow_provenance,
            is_verified_official_procedure=wf.is_verified_official_procedure,
            provenance_notice=wf.provenance_notice,
            current_stage_id=state.current_stage_id,
            progress_pct=progress_pct,
            next_recommended_action=next_action,
            record_version=state.record_version,
            can_mutate_workflow=(
                (not self._is_readonly(actor)) and bool(actor.permissions.can_update_status)
            ),
            can_approve_checkpoints_and_resolutions=is_sup,
            stages=stages,
            tasks=tasks,
            notes=visible_notes,
            recommendations=recs,
            coordination_requests=self._store.list_coordination(item.grievance_id),
            resolution_proposals=self._store.list_resolutions(item.grievance_id),
            citizen_communication_boundary_notice=(
                "Info requests persist an internal CITIZEN_PREPARED_DRAFT workflow note and "
                "dispatch a linked citizen communication draft/record "
                "(B08_COMMUNICATION_LINKED) via the Communication Hub."
                if self._communication_service is not None
                else "Info requests are persisted in B07 workflow state only "
                "(NOT_DELIVERED_PENDING_B08); attach B08 communication service for delivery."
            ),
        )

    def get_case_workflow(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str = "req_wf_get",
        emit_audit: bool = True,
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        wf, state = self._ensure_initialized(item, actor)
        if emit_audit:
            self._audit_log.record(
                event_type="WORKFLOW_ACCESSED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{grievance_id}:workflow",
                outcome="SUCCESS",
                reason_code=f"WORKFLOW_{wf.workflow_id}",
                request_id=request_id,
            )
        return self._build_response(item=item, actor=actor, wf=wf, state=state)

    def transition_stage(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: StageTransitionRequest,
        request_id: str = "req_wf_trans",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "transition investigation workflow stage")
        wf, state = self._ensure_initialized(item, actor)
        if state.record_version != payload.expected_record_version:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Workflow State Modified Concurrently",
                message=(
                    f"Expected workflow record version {payload.expected_record_version}, "
                    f"found {state.record_version}."
                ),
            )

        current_def = next(
            (s for s in wf.stages if s.stage_id == state.current_stage_id), None
        )
        target_def = next(
            (s for s in wf.stages if s.stage_id == payload.target_stage_id), None
        )
        if current_def is None or target_def is None:
            raise AppError(
                status_code=422,
                code="INVALID_WORKFLOW_STAGE",
                title="Invalid Workflow Stage",
                message=(
                    f"Target stage '{payload.target_stage_id}' does not exist in workflow."
                ),
            )
        if payload.target_stage_id not in current_def.allowed_next_stages:
            raise AppError(
                status_code=422,
                code="INVALID_STAGE_TRANSITION",
                title="Invalid Stage Transition",
                message=(
                    f"Cannot transition from '{current_def.stage_id}' to "
                    f"'{payload.target_stage_id}'. "
                    f"Allowed: {list(current_def.allowed_next_stages)}."
                ),
            )
        if not self._engine.evaluate_condition(target_def.condition_rule, item):
            raise AppError(
                status_code=422,
                code="STAGE_CONDITION_NOT_MET",
                title="Conditional Stage Not Active",
                message=(
                    f"Conditional stage '{target_def.stage_id}' is not active for this case."
                ),
            )
        # Check required tasks in current stage are completed
        tasks = self._store.list_tasks(item.grievance_id)
        incomplete_req = [
            t.title
            for t in tasks
            if t.workflow_stage_id == current_def.stage_id
            and t.is_required
            and t.status != "COMPLETED"
        ]
        if incomplete_req:
            raise AppError(
                status_code=422,
                code="REQUIRED_TASKS_INCOMPLETE",
                title="Required Stage Tasks Incomplete",
                message=(
                    "Complete required stage tasks before advancing: "
                    f"{', '.join(incomplete_req)}."
                ),
            )
        if (
            current_def.requires_approval
            and current_def.stage_id not in state.approved_checkpoints
        ):
            raise AppError(
                status_code=422,
                code="APPROVAL_CHECKPOINT_REQUIRED",
                title="Supervisory Approval Checkpoint Required",
                message=(
                    f"Stage '{current_def.stage_id}' requires supervisory approval "
                    "before advancing."
                ),
            )

        now = datetime.now(UTC)
        if current_def.stage_id not in state.completed_stage_ids:
            state.completed_stage_ids.append(current_def.stage_id)
        prev_stage = state.current_stage_id
        state.current_stage_id = target_def.stage_id
        state.updated_at = now

        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_STAGE_TRANSITIONED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:workflow:stage:{target_def.stage_id}",
            outcome="SUCCESS",
            reason_code=f"{prev_stage}_TO_{target_def.stage_id}",
            request_id=request_id,
            created_at=now,
        )
        lc = {
            "lifecycle_event_id": f"lce_{uuid.uuid4().hex[:14]}",
            "grievance_id": item.grievance_id,
            "event_kind": "WORKFLOW_STAGE_TRANSITIONED",
            "case_status_at_observation": item.status,
            "workflow_stage_id": target_def.stage_id,
            "occurred_at": now,
            "observed_at": now,
            "actor_id": actor.actor_id,
            "actor_role": actor.roles[0] if actor.roles else actor.role_label,
            "provenance": "DEMO_SIMULATION" if item.is_demo else "OPERATIONAL",
            "is_training_eligible": False,
            "notes": f"{prev_stage} -> {target_def.stage_id}: {payload.reason.strip()}"[:500],
        }
        try:
            saved = self._store.save_state(
                state=state,
                expected_record_version=payload.expected_record_version,
                sync_stage_id=target_def.stage_id,
                audit_entry=audit_entry,
                lifecycle_event=lc,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Workflow Modified Concurrently",
                message=str(exc),
            ) from exc

        if isinstance(self._store, InMemoryWorkflowStore):
            item.workflow_stage_id = target_def.stage_id
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, wf=wf, state=saved)

    def approve_checkpoint(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        stage_id: str,
        payload: CheckpointApprovalRequest,
        request_id: str = "req_wf_chk",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_supervisor(actor, "approve workflow checkpoints")
        wf, state = self._ensure_initialized(item, actor)
        st_def = next((s for s in wf.stages if s.stage_id == stage_id), None)
        if st_def is None or not st_def.requires_approval:
            raise AppError(
                status_code=422,
                code="INVALID_APPROVAL_CHECKPOINT",
                title="Invalid Approval Checkpoint",
                message=f"Stage '{stage_id}' is not an approval checkpoint.",
            )
        now = datetime.now(UTC)
        if stage_id not in state.approved_checkpoints:
            state.approved_checkpoints.append(stage_id)
        state.updated_at = now
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_CHECKPOINT_APPROVED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:workflow:checkpoint:{stage_id}",
            outcome="SUCCESS",
            reason_code=f"CHECKPOINT_{stage_id}_APPROVED",
            request_id=request_id,
            created_at=now,
        )
        try:
            saved = self._store.save_state(
                state=state,
                expected_record_version=payload.expected_record_version,
                audit_entry=audit_entry,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Workflow Modified Concurrently",
                message=str(exc),
            ) from exc
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, wf=wf, state=saved)

    def create_task(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: CreateTaskRequest,
        request_id: str = "req_wf_task_c",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "create investigation tasks")
        wf, state = self._ensure_initialized(item, actor)
        now = datetime.now(UTC)
        task = InvestigationTaskModel(
            task_id=f"tsk_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            workflow_stage_id=payload.workflow_stage_id,
            title=payload.title.strip(),
            description=payload.description.strip(),
            assigned_officer_id=payload.assigned_officer_id,
            assigned_officer_name=payload.assigned_officer_name,
            priority=payload.priority,
            due_at=payload.due_at,
            status="PENDING",
            is_required=payload.is_required,
            is_followup=payload.is_followup,
            depends_on_task_ids=list(payload.depends_on_task_ids),
            evidence_ids=list(payload.evidence_ids),
            created_by_actor_id=actor.actor_id,
            record_version=1,
            created_at=now,
            updated_at=now,
        )
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_TASK_CREATED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:task:{task.task_id}",
            outcome="SUCCESS",
            reason_code="TASK_CREATED",
            request_id=request_id,
            created_at=now,
        )
        self._store.create_task(task=task, audit_entry=audit_entry)
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, wf=wf, state=state)

    def update_task(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        task_id: str,
        payload: UpdateTaskRequest,
        request_id: str = "req_wf_task_u",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "update investigation tasks")
        wf, state = self._ensure_initialized(item, actor)
        existing = self._store.get_task(item.grievance_id, task_id)
        if existing is None:
            raise AppError(
                status_code=404,
                code="TASK_NOT_FOUND",
                title="Task Not Found",
                message=f"Task '{task_id}' was not found.",
            )
        if payload.status == "COMPLETED" and existing.depends_on_task_ids:
            all_tasks = {t.task_id: t for t in self._store.list_tasks(item.grievance_id)}
            unmet = [
                dep
                for dep in existing.depends_on_task_ids
                if dep in all_tasks and all_tasks[dep].status != "COMPLETED"
            ]
            if unmet:
                raise AppError(
                    status_code=422,
                    code="TASK_DEPENDENCIES_UNMET",
                    title="Task Dependencies Incomplete",
                    message=f"Complete dependent task(s) first: {', '.join(unmet)}.",
                )
        now = datetime.now(UTC)
        updates: dict[str, Any] = {"updated_at": now}
        if payload.status is not None:
            updates["status"] = payload.status
            if payload.status == "COMPLETED":
                updates["completed_at"] = now
            elif payload.status == "CANCELLED":
                updates["cancelled_at"] = now
        if payload.assigned_officer_id is not None:
            updates["assigned_officer_id"] = payload.assigned_officer_id
        if payload.assigned_officer_name is not None:
            updates["assigned_officer_name"] = payload.assigned_officer_name
        if payload.priority is not None:
            updates["priority"] = payload.priority
        if payload.due_at is not None:
            updates["due_at"] = payload.due_at
        if payload.completion_notes is not None:
            updates["completion_notes"] = payload.completion_notes.strip()
        if payload.cancelled_reason is not None:
            updates["cancelled_reason"] = payload.cancelled_reason.strip()
        if payload.evidence_ids is not None:
            updates["evidence_ids"] = list(payload.evidence_ids)

        updated_task = existing.model_copy(update=updates)
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_TASK_UPDATED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:task:{task_id}",
            outcome="SUCCESS",
            reason_code=f"TASK_{updated_task.status}",
            request_id=request_id,
            created_at=now,
        )
        try:
            self._store.update_task(
                task=updated_task,
                expected_record_version=payload.expected_record_version,
                audit_entry=audit_entry,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Task Modified Concurrently",
                message=str(exc),
            ) from exc
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, wf=wf, state=state)

    def create_note(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: CreateNoteRequest,
        request_id: str = "req_wf_note_c",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "add investigation notes")
        wf, state = self._ensure_initialized(item, actor)
        now = datetime.now(UTC)
        note = InvestigationNoteModel(
            note_id=f"not_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            note_type=payload.note_type,
            visibility=payload.visibility,
            body=payload.body.strip(),
            evidence_ids=list(payload.evidence_ids),
            author_actor_id=actor.actor_id,
            author_name=actor.display_name,
            author_role=actor.roles[0] if actor.roles else actor.role_label,
            revision_number=1,
            revision_history=[],
            record_version=1,
            created_at=now,
            updated_at=now,
        )
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_NOTE_CREATED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:note:{note.note_id}",
            outcome="SUCCESS",
            reason_code=f"NOTE_{payload.note_type}",
            request_id=request_id,
            created_at=now,
        )
        self._store.create_note(note=note, audit_entry=audit_entry)
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, wf=wf, state=state)

    def revise_note(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        note_id: str,
        payload: ReviseNoteRequest,
        request_id: str = "req_wf_note_r",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "revise investigation notes")
        wf, state = self._ensure_initialized(item, actor)
        existing = self._store.get_note(item.grievance_id, note_id)
        if existing is None:
            raise AppError(
                status_code=404,
                code="NOTE_NOT_FOUND",
                title="Note Not Found",
                message=f"Investigation note '{note_id}' was not found.",
            )
        now = datetime.now(UTC)
        history = list(existing.revision_history)
        history.append(
            NoteRevisionEntryModel(
                revision_number=existing.revision_number,
                body=existing.body,
                edited_by_actor_id=existing.author_actor_id,
                edited_by_name=existing.author_name,
                edited_at=existing.updated_at,
            )
        )
        revised = existing.model_copy(
            update={
                "body": payload.body.strip(),
                "revision_number": existing.revision_number + 1,
                "revision_history": history,
                "updated_at": now,
            }
        )
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_NOTE_REVISED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:note:{note_id}",
            outcome="SUCCESS",
            reason_code=f"NOTE_REV_{revised.revision_number}",
            request_id=request_id,
            created_at=now,
        )
        try:
            self._store.revise_note(
                note=revised,
                expected_record_version=payload.expected_record_version,
                audit_entry=audit_entry,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Note Modified Concurrently",
                message=str(exc),
            ) from exc
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, wf=wf, state=state)

    def review_recommendation(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: ReviewRecommendationRequest,
        request_id: str = "req_wf_rec",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "review investigation recommendations")
        wf, state = self._ensure_initialized(item, actor)
        now = datetime.now(UTC)
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_RECOMMENDATION_REVIEWED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:rec:{payload.recommendation_key}",
            outcome="SUCCESS",
            reason_code=f"REC_{payload.decision}",
            request_id=request_id,
            created_at=now,
        )
        self._store.save_recommendation_review(
            grievance_id=item.grievance_id,
            recommendation_key=payload.recommendation_key,
            suggested_action=payload.suggested_action,
            decision=payload.decision,
            reason=payload.reason.strip(),
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            reviewed_at=now,
            audit_entry=audit_entry,
        )
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, wf=wf, state=state)

    def create_coordination_request(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: CreateCoordinationRequest,
        request_id: str = "req_wf_coord_c",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "create coordination or transfer requests")
        wf, state = self._ensure_initialized(item, actor)
        now = datetime.now(UTC)
        req = CoordinationRequestModel(
            request_id=f"crd_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            request_type=payload.request_type,
            target_department_id=payload.target_department_id,
            target_officer_id=payload.target_officer_id,
            target_jurisdiction_id=payload.target_jurisdiction_id,
            status="OPEN",
            reason=payload.reason.strip(),
            requested_by_actor_id=actor.actor_id,
            requested_by_name=actor.display_name,
            record_version=1,
            created_at=now,
            updated_at=now,
        )
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_COORDINATION_REQUESTED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:coordination:{req.request_id}",
            outcome="SUCCESS",
            reason_code=payload.request_type,
            request_id=request_id,
            created_at=now,
        )
        self._store.create_coordination(req=req, audit_entry=audit_entry)
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, wf=wf, state=state)

    def decide_coordination_request(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        coord_request_id: str,
        payload: DecideCoordinationRequest,
        request_id: str = "req_wf_coord_d",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_supervisor(
            actor, "decide coordination or jurisdiction transfer requests"
        )
        wf, state = self._ensure_initialized(item, actor)
        existing = self._store.get_coordination(item.grievance_id, coord_request_id)
        if existing is None:
            raise AppError(
                status_code=404,
                code="COORDINATION_NOT_FOUND",
                title="Coordination Request Not Found",
                message=f"Coordination request '{coord_request_id}' was not found.",
            )
        now = datetime.now(UTC)
        updated = existing.model_copy(
            update={
                "status": payload.decision,
                "decided_by_actor_id": actor.actor_id,
                "decision_note": payload.decision_note.strip(),
                "decided_at": now,
                "updated_at": now,
            }
        )
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_COORDINATION_DECIDED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:coordination:{coord_request_id}",
            outcome="SUCCESS",
            reason_code=f"COORD_{payload.decision}",
            request_id=request_id,
            created_at=now,
        )
        try:
            self._store.update_coordination(
                req=updated,
                expected_record_version=payload.expected_record_version,
                audit_entry=audit_entry,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Coordination Request Modified Concurrently",
                message=str(exc),
            ) from exc
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, wf=wf, state=state)

    def request_additional_info(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: InfoRequestPayload,
        request_id: str = "req_wf_info",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "request additional citizen information")
        wf, state = self._ensure_initialized(item, actor)
        # Transition status to CLARIFICATION_REQUESTED via canonical status machine
        self._grievance_service.update_grievance_status(
            actor=actor,
            grievance_id=grievance_id,
            payload=GrievanceStatusUpdate(
                new_status="CLARIFICATION_REQUESTED",
                reason=payload.reason.strip(),
                expected_version=payload.expected_grievance_version,
            ),
            request_id=request_id,
        )
        now = datetime.now(UTC)
        b08_linked = self._communication_service is not None
        status_tag = "B08_COMMUNICATION_LINKED" if b08_linked else "NOT_DELIVERED_PENDING_B08"
        note = InvestigationNoteModel(
            note_id=f"not_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            note_type="INFO_REQUEST",
            visibility="CITIZEN_PREPARED_DRAFT",
            body=(
                f"[{status_tag}] Requested additional information: "
                f"{payload.requested_items.strip()}"
            ),
            evidence_ids=[],
            author_actor_id=actor.actor_id,
            author_name=actor.display_name,
            author_role=actor.roles[0] if actor.roles else actor.role_label,
            revision_number=1,
            revision_history=[],
            record_version=1,
            created_at=now,
            updated_at=now,
        )
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_INFO_REQUESTED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:info-request:{note.note_id}",
            outcome="SUCCESS",
            reason_code=(
                "INFO_REQUEST_LINKED_TO_B08"
                if b08_linked
                else "INFO_REQUEST_PERSISTED_PENDING_B08"
            ),
            request_id=request_id,
            created_at=now,
        )
        self._store.create_note(note=note, audit_entry=audit_entry)
        self._audit_log.append_committed_entry(audit_entry)
        if self._communication_service is not None:
            from app.schemas.communication import CreateCommunicationMessageRequest

            self._communication_service.create_message(
                actor=actor,
                grievance_id=grievance_id,
                payload=CreateCommunicationMessageRequest(
                    message_kind="INFO_REQUEST",
                    channel="INTERNAL_PORTAL",
                    language="en",
                    save_as_draft=False,
                    send_immediately=True,
                    subject=f"Additional information requested for {item.case_reference}",
                    body=(
                        f"{payload.requested_items.strip()}\n\n"
                        f"Reason: {payload.reason.strip()}"
                    ),
                    transition_to_clarification=False,
                    idempotency_key=f"wf_info_{note.note_id}",
                ),
                request_id=request_id,
                linked_info_request_id=note.note_id,
            )
        refreshed = self._require_existing(grievance_id)
        return self._build_response(item=refreshed, actor=actor, wf=wf, state=state)

    def propose_resolution(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: CreateResolutionProposalRequest,
        request_id: str = "req_wf_res_p",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_mutator(actor, "submit resolution proposals")
        wf, state = self._ensure_initialized(item, actor)
        now = datetime.now(UTC)
        proposal = ResolutionProposalModel(
            proposal_id=f"rsp_{uuid.uuid4().hex[:14]}",
            grievance_id=item.grievance_id,
            outcome_category=payload.outcome_category,
            findings_summary=payload.findings_summary.strip(),
            action_taken=payload.action_taken.strip(),
            evidence_ids=list(payload.evidence_ids),
            status="PROPOSED",
            proposed_by_actor_id=actor.actor_id,
            proposed_by_name=actor.display_name,
            proposed_at=now,
            record_version=1,
        )
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_RESOLUTION_PROPOSED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:resolution:{proposal.proposal_id}",
            outcome="SUCCESS",
            reason_code=f"PROPOSED_{payload.outcome_category}",
            request_id=request_id,
            created_at=now,
        )
        lc = {
            "lifecycle_event_id": f"lce_{uuid.uuid4().hex[:14]}",
            "grievance_id": item.grievance_id,
            "event_kind": "RESOLUTION_PROPOSED",
            "case_status_at_observation": item.status,
            "workflow_stage_id": state.current_stage_id,
            "occurred_at": now,
            "observed_at": now,
            "actor_id": actor.actor_id,
            "actor_role": actor.roles[0] if actor.roles else actor.role_label,
            "provenance": "DEMO_SIMULATION" if item.is_demo else "OPERATIONAL",
            "is_training_eligible": False,
            "notes": f"proposal={proposal.proposal_id} outcome={payload.outcome_category}",
        }
        self._store.create_resolution(
            proposal=proposal, audit_entry=audit_entry, lifecycle_event=lc
        )
        self._audit_log.append_committed_entry(audit_entry)
        return self._build_response(item=item, actor=actor, wf=wf, state=state)

    def review_resolution_proposal(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        proposal_id: str,
        payload: ReviewResolutionProposalRequest,
        request_id: str = "req_wf_res_d",
    ) -> CaseWorkflowResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor, grievance=item, audit_log=self._audit_log, request_id=request_id
        )
        self._require_supervisor(actor, "approve or reject resolution proposals")
        wf, state = self._ensure_initialized(item, actor)
        existing = self._store.get_resolution(item.grievance_id, proposal_id)
        if existing is None or existing.status != "PROPOSED":
            raise AppError(
                status_code=404,
                code="RESOLUTION_PROPOSAL_NOT_FOUND",
                title="Pending Resolution Proposal Not Found",
                message=f"Pending resolution proposal '{proposal_id}' was not found.",
            )
        if payload.decision == "APPROVED":
            # Transition canonical status to RESOLVED via GrievanceService (optimistic lock)
            self._grievance_service.update_grievance_status(
                actor=actor,
                grievance_id=grievance_id,
                payload=GrievanceStatusUpdate(
                    new_status="RESOLVED",
                    reason=(f"[{existing.outcome_category}] {payload.review_note.strip()}"),
                    expected_version=payload.expected_grievance_version,
                ),
                request_id=request_id,
            )
        now = datetime.now(UTC)
        updated = existing.model_copy(
            update={
                "status": payload.decision,
                "reviewed_by_actor_id": actor.actor_id,
                "reviewed_by_name": actor.display_name,
                "review_note": payload.review_note.strip(),
                "reviewed_at": now,
            }
        )
        audit_entry = self._audit_log.build_entry(
            event_type="WORKFLOW_RESOLUTION_DECIDED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:resolution:{proposal_id}",
            outcome="SUCCESS",
            reason_code=f"RESOLUTION_{payload.decision}_{existing.outcome_category}",
            request_id=request_id,
            created_at=now,
        )
        lc = {
            "lifecycle_event_id": f"lce_{uuid.uuid4().hex[:14]}",
            "grievance_id": item.grievance_id,
            "event_kind": f"RESOLUTION_{payload.decision}",
            "case_status_at_observation": (
                "RESOLVED" if payload.decision == "APPROVED" else item.status
            ),
            "workflow_stage_id": state.current_stage_id,
            "occurred_at": now,
            "observed_at": now,
            "actor_id": actor.actor_id,
            "actor_role": actor.roles[0] if actor.roles else actor.role_label,
            "provenance": "DEMO_SIMULATION" if item.is_demo else "OPERATIONAL",
            "is_training_eligible": False,
            "notes": (
                f"proposal={proposal_id} outcome={existing.outcome_category} "
                f"decision={payload.decision}"
            ),
        }
        try:
            self._store.update_resolution(
                proposal=updated,
                expected_record_version=payload.expected_record_version,
                audit_entry=audit_entry,
                lifecycle_event=lc,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Resolution Proposal Modified Concurrently",
                message=str(exc),
            ) from exc
        self._audit_log.append_committed_entry(audit_entry)
        refreshed = self._require_existing(grievance_id)
        return self._build_response(item=refreshed, actor=actor, wf=wf, state=state)
