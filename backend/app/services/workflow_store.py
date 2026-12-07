"""Memory and transactional PostgreSQL 16 stores for B07 workflow and officer actions."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, cast

from sqlalchemy import select

from app.core.database import DatabaseManager
from app.models.grievance import (
    AuditLogModel,
    CaseCoordinationRequestModel,
    CaseInvestigationNoteModel,
    CaseInvestigationTaskModel,
    CaseRecommendationReviewModel,
    CaseResolutionProposalModel,
    CaseTimelineEventModel,
    CaseWorkflowStateModel,
    GrievanceLifecycleEventModel,
    GrievanceModel,
)
from app.schemas.workflow import (
    CoordinationRequestModel,
    CoordinationRequestTypeLiteral,
    CoordinationStatusLiteral,
    InvestigationNoteModel,
    InvestigationTaskModel,
    NoteRevisionEntryModel,
    NoteTypeLiteral,
    NoteVisibilityLiteral,
    ResolutionOutcomeLiteral,
    ResolutionProposalModel,
    ResolutionProposalStatusLiteral,
    TaskPriorityLiteral,
    TaskStatusLiteral,
    WorkflowProvenanceLiteral,
)
from app.services.grievance_repo import VersionConflictError


@dataclass(slots=True)
class StoredWorkflowState:
    state_id: str
    grievance_id: str
    workflow_id: str
    workflow_version: str
    workflow_provenance: WorkflowProvenanceLiteral
    current_stage_id: str
    completed_stage_ids: list[str] = field(default_factory=list)
    approved_checkpoints: list[str] = field(default_factory=list)
    record_version: int = 1
    initialized_at: datetime | None = None
    updated_at: datetime | None = None


class InMemoryWorkflowStore:
    """In-memory B07 workflow store returning defensive copies for optimistic locking."""

    def __init__(self) -> None:
        self._states: dict[str, StoredWorkflowState] = {}
        self._tasks: dict[str, dict[str, InvestigationTaskModel]] = {}
        self._notes: dict[str, dict[str, InvestigationNoteModel]] = {}
        self._rec_reviews: dict[str, dict[str, dict[str, Any]]] = {}
        self._coord: dict[str, dict[str, CoordinationRequestModel]] = {}
        self._resolutions: dict[str, dict[str, ResolutionProposalModel]] = {}

    def get_state(self, grievance_id: str) -> StoredWorkflowState | None:
        st = self._states.get(grievance_id)
        if st is None:
            return None
        return replace(
            st,
            completed_stage_ids=list(st.completed_stage_ids),
            approved_checkpoints=list(st.approved_checkpoints),
        )

    def init_state_if_missing(
        self,
        *,
        state: StoredWorkflowState,
        initial_tasks: list[InvestigationTaskModel],
        lifecycle_event: dict[str, Any] | None = None,
    ) -> StoredWorkflowState:
        _ = lifecycle_event
        existing = self._states.get(state.grievance_id)
        if existing is not None:
            return self.get_state(state.grievance_id)  # type: ignore[return-value]
        self._states[state.grievance_id] = state
        tmap = self._tasks.setdefault(state.grievance_id, {})
        for t in initial_tasks:
            tmap[t.task_id] = t
        return self.get_state(state.grievance_id)  # type: ignore[return-value]

    def save_state(
        self,
        *,
        state: StoredWorkflowState,
        expected_record_version: int,
        sync_stage_id: str | None = None,
        audit_entry: Any | None = None,
        timeline_event: dict[str, Any] | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> StoredWorkflowState:
        _ = (sync_stage_id, audit_entry, timeline_event, lifecycle_event)
        existing = self._states.get(state.grievance_id)
        cur = existing.record_version if existing is not None else 1
        if expected_record_version != cur:
            raise VersionConflictError(
                f"Expected workflow version {expected_record_version}, found {cur}."
            )
        state.record_version = cur + 1
        self._states[state.grievance_id] = state
        return self.get_state(state.grievance_id)  # type: ignore[return-value]

    def list_tasks(self, grievance_id: str) -> list[InvestigationTaskModel]:
        items = [t.model_copy(deep=True) for t in self._tasks.get(grievance_id, {}).values()]
        items.sort(key=lambda t: t.created_at)
        return items

    def get_task(self, grievance_id: str, task_id: str) -> InvestigationTaskModel | None:
        t = self._tasks.get(grievance_id, {}).get(task_id)
        return t.model_copy(deep=True) if t is not None else None

    def create_task(
        self,
        *,
        task: InvestigationTaskModel,
        audit_entry: Any | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> InvestigationTaskModel:
        _ = (audit_entry, lifecycle_event)
        self._tasks.setdefault(task.grievance_id, {})[task.task_id] = task.model_copy(
            deep=True
        )
        return task.model_copy(deep=True)

    def update_task(
        self,
        *,
        task: InvestigationTaskModel,
        expected_record_version: int,
        audit_entry: Any | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> InvestigationTaskModel:
        _ = (audit_entry, lifecycle_event)
        existing = self._tasks.get(task.grievance_id, {}).get(task.task_id)
        if existing is None:
            raise KeyError(task.task_id)
        if existing.record_version != expected_record_version:
            raise VersionConflictError(
                f"Expected task version {expected_record_version}, "
                f"found {existing.record_version}."
            )
        updated = task.model_copy(update={"record_version": existing.record_version + 1})
        self._tasks[task.grievance_id][task.task_id] = updated
        return updated.model_copy(deep=True)

    def list_notes(self, grievance_id: str) -> list[InvestigationNoteModel]:
        items = [n.model_copy(deep=True) for n in self._notes.get(grievance_id, {}).values()]
        items.sort(key=lambda n: n.created_at, reverse=True)
        return items

    def get_note(self, grievance_id: str, note_id: str) -> InvestigationNoteModel | None:
        n = self._notes.get(grievance_id, {}).get(note_id)
        return n.model_copy(deep=True) if n is not None else None

    def create_note(
        self, *, note: InvestigationNoteModel, audit_entry: Any | None = None
    ) -> InvestigationNoteModel:
        _ = audit_entry
        self._notes.setdefault(note.grievance_id, {})[note.note_id] = note.model_copy(
            deep=True
        )
        return note.model_copy(deep=True)

    def revise_note(
        self,
        *,
        note: InvestigationNoteModel,
        expected_record_version: int,
        audit_entry: Any | None = None,
    ) -> InvestigationNoteModel:
        _ = audit_entry
        existing = self._notes.get(note.grievance_id, {}).get(note.note_id)
        if existing is None:
            raise KeyError(note.note_id)
        if existing.record_version != expected_record_version:
            raise VersionConflictError(
                f"Expected note version {expected_record_version}, "
                f"found {existing.record_version}."
            )
        updated = note.model_copy(update={"record_version": existing.record_version + 1})
        self._notes[note.grievance_id][note.note_id] = updated
        return updated.model_copy(deep=True)

    def get_recommendation_reviews(self, grievance_id: str) -> dict[str, dict[str, Any]]:
        return dict(self._rec_reviews.get(grievance_id, {}))

    def save_recommendation_review(
        self,
        *,
        grievance_id: str,
        recommendation_key: str,
        suggested_action: str,
        decision: str,
        reason: str,
        actor_id: str,
        actor_name: str,
        reviewed_at: datetime,
        audit_entry: Any | None = None,
    ) -> None:
        _ = audit_entry
        self._rec_reviews.setdefault(grievance_id, {})[recommendation_key] = {
            "suggested_action": suggested_action,
            "decision": decision,
            "reason": reason,
            "actor_id": actor_id,
            "actor_name": actor_name,
            "reviewed_at": reviewed_at,
        }

    def list_coordination(self, grievance_id: str) -> list[CoordinationRequestModel]:
        items = [c.model_copy(deep=True) for c in self._coord.get(grievance_id, {}).values()]
        items.sort(key=lambda c: c.created_at, reverse=True)
        return items

    def get_coordination(
        self, grievance_id: str, request_id: str
    ) -> CoordinationRequestModel | None:
        c = self._coord.get(grievance_id, {}).get(request_id)
        return c.model_copy(deep=True) if c is not None else None

    def create_coordination(
        self, *, req: CoordinationRequestModel, audit_entry: Any | None = None
    ) -> CoordinationRequestModel:
        _ = audit_entry
        self._coord.setdefault(req.grievance_id, {})[req.request_id] = req.model_copy(
            deep=True
        )
        return req.model_copy(deep=True)

    def update_coordination(
        self,
        *,
        req: CoordinationRequestModel,
        expected_record_version: int,
        audit_entry: Any | None = None,
    ) -> CoordinationRequestModel:
        _ = audit_entry
        existing = self._coord.get(req.grievance_id, {}).get(req.request_id)
        if existing is None:
            raise KeyError(req.request_id)
        if existing.record_version != expected_record_version:
            raise VersionConflictError(
                f"Expected coordination version {expected_record_version}, "
                f"found {existing.record_version}."
            )
        updated = req.model_copy(update={"record_version": existing.record_version + 1})
        self._coord[req.grievance_id][req.request_id] = updated
        return updated.model_copy(deep=True)

    def list_resolutions(self, grievance_id: str) -> list[ResolutionProposalModel]:
        items = [
            r.model_copy(deep=True) for r in self._resolutions.get(grievance_id, {}).values()
        ]
        items.sort(key=lambda r: r.proposed_at, reverse=True)
        return items

    def get_resolution(
        self, grievance_id: str, proposal_id: str
    ) -> ResolutionProposalModel | None:
        r = self._resolutions.get(grievance_id, {}).get(proposal_id)
        return r.model_copy(deep=True) if r is not None else None

    def create_resolution(
        self,
        *,
        proposal: ResolutionProposalModel,
        audit_entry: Any | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> ResolutionProposalModel:
        _ = (audit_entry, lifecycle_event)
        self._resolutions.setdefault(proposal.grievance_id, {})[proposal.proposal_id] = (
            proposal.model_copy(deep=True)
        )
        return proposal.model_copy(deep=True)

    def update_resolution(
        self,
        *,
        proposal: ResolutionProposalModel,
        expected_record_version: int,
        audit_entry: Any | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> ResolutionProposalModel:
        _ = (audit_entry, lifecycle_event)
        existing = self._resolutions.get(proposal.grievance_id, {}).get(proposal.proposal_id)
        if existing is None:
            raise KeyError(proposal.proposal_id)
        if existing.record_version != expected_record_version:
            raise VersionConflictError(
                f"Expected proposal version {expected_record_version}, "
                f"found {existing.record_version}."
            )
        updated = proposal.model_copy(update={"record_version": existing.record_version + 1})
        self._resolutions[proposal.grievance_id][proposal.proposal_id] = updated
        return updated.model_copy(deep=True)


class PostgresWorkflowStore:
    """Transactional PostgreSQL 16 store for all 6 B07 tables + atomic audit/lifecycle."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db_manager = db_manager

    @staticmethod
    def _add_audit_and_lifecycle(
        session: Any,
        *,
        audit_entry: Any | None = None,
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
        if timeline_event is not None:
            session.add(CaseTimelineEventModel(**timeline_event))
        if lifecycle_event is not None:
            # Fail-closed training eligibility invariant
            lc = dict(lifecycle_event)
            lc["is_training_eligible"] = False
            session.add(GrievanceLifecycleEventModel(**lc))

    @staticmethod
    def _to_state(row: CaseWorkflowStateModel) -> StoredWorkflowState:
        return StoredWorkflowState(
            state_id=row.state_id,
            grievance_id=row.grievance_id,
            workflow_id=row.workflow_id,
            workflow_version=row.workflow_version,
            workflow_provenance=cast(WorkflowProvenanceLiteral, row.workflow_provenance),
            current_stage_id=row.current_stage_id,
            completed_stage_ids=list(row.completed_stage_ids_json or []),
            approved_checkpoints=list(row.approved_checkpoints_json or []),
            record_version=row.record_version,
            initialized_at=row.initialized_at,
            updated_at=row.updated_at,
        )

    @staticmethod
    def _to_task(row: CaseInvestigationTaskModel) -> InvestigationTaskModel:
        return InvestigationTaskModel(
            task_id=row.task_id,
            grievance_id=row.grievance_id,
            workflow_stage_id=row.workflow_stage_id,
            title=row.title,
            description=row.description,
            assigned_officer_id=row.assigned_officer_id,
            assigned_officer_name=row.assigned_officer_name,
            priority=cast(TaskPriorityLiteral, row.priority),
            due_at=row.due_at,
            status=cast(TaskStatusLiteral, row.status),
            is_required=row.is_required,
            is_followup=row.is_followup,
            depends_on_task_ids=list(row.depends_on_task_ids_json or []),
            evidence_ids=list(row.evidence_ids_json or []),
            completion_notes=row.completion_notes,
            completed_at=row.completed_at,
            cancelled_reason=row.cancelled_reason,
            cancelled_at=row.cancelled_at,
            created_by_actor_id=row.created_by_actor_id,
            record_version=row.record_version,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    @staticmethod
    def _to_note(row: CaseInvestigationNoteModel) -> InvestigationNoteModel:
        revs = [
            NoteRevisionEntryModel.model_validate(r) for r in (row.revision_history_json or [])
        ]
        return InvestigationNoteModel(
            note_id=row.note_id,
            grievance_id=row.grievance_id,
            note_type=cast(NoteTypeLiteral, row.note_type),
            visibility=cast(NoteVisibilityLiteral, row.visibility),
            body=row.body,
            evidence_ids=list(row.evidence_ids_json or []),
            author_actor_id=row.author_actor_id,
            author_name=row.author_name,
            author_role=row.author_role,
            revision_number=row.revision_number,
            revision_history=revs,
            record_version=row.record_version,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    @staticmethod
    def _to_coord(row: CaseCoordinationRequestModel) -> CoordinationRequestModel:
        return CoordinationRequestModel(
            request_id=row.request_id,
            grievance_id=row.grievance_id,
            request_type=cast(CoordinationRequestTypeLiteral, row.request_type),
            target_department_id=row.target_department_id,
            target_officer_id=row.target_officer_id,
            target_jurisdiction_id=row.target_jurisdiction_id,
            status=cast(CoordinationStatusLiteral, row.status),
            reason=row.reason,
            requested_by_actor_id=row.requested_by_actor_id,
            requested_by_name=row.requested_by_name,
            decided_by_actor_id=row.decided_by_actor_id,
            decision_note=row.decision_note,
            decided_at=row.decided_at,
            record_version=row.record_version,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    @staticmethod
    def _to_resolution(row: CaseResolutionProposalModel) -> ResolutionProposalModel:
        return ResolutionProposalModel(
            proposal_id=row.proposal_id,
            grievance_id=row.grievance_id,
            outcome_category=cast(ResolutionOutcomeLiteral, row.outcome_category),
            findings_summary=row.findings_summary,
            action_taken=row.action_taken,
            evidence_ids=list(row.evidence_ids_json or []),
            status=cast(ResolutionProposalStatusLiteral, row.status),
            proposed_by_actor_id=row.proposed_by_actor_id,
            proposed_by_name=row.proposed_by_name,
            proposed_at=row.proposed_at,
            reviewed_by_actor_id=row.reviewed_by_actor_id,
            reviewed_by_name=row.reviewed_by_name,
            review_note=row.review_note,
            reviewed_at=row.reviewed_at,
            record_version=row.record_version,
        )

    def get_state(self, grievance_id: str) -> StoredWorkflowState | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseWorkflowStateModel).where(
                    CaseWorkflowStateModel.grievance_id == grievance_id
                )
            )
            return self._to_state(row) if row is not None else None

    def init_state_if_missing(
        self,
        *,
        state: StoredWorkflowState,
        initial_tasks: list[InvestigationTaskModel],
        lifecycle_event: dict[str, Any] | None = None,
    ) -> StoredWorkflowState:
        with self._db_manager.session_factory() as session:
            existing = session.scalar(
                select(CaseWorkflowStateModel).where(
                    CaseWorkflowStateModel.grievance_id == state.grievance_id
                )
            )
            if existing is not None:
                return self._to_state(existing)
            row = CaseWorkflowStateModel(
                state_id=state.state_id,
                grievance_id=state.grievance_id,
                workflow_id=state.workflow_id,
                workflow_version=state.workflow_version,
                workflow_provenance=state.workflow_provenance,
                current_stage_id=state.current_stage_id,
                completed_stage_ids_json=list(state.completed_stage_ids),
                approved_checkpoints_json=list(state.approved_checkpoints),
                record_version=state.record_version,
                initialized_at=state.initialized_at,
                updated_at=state.updated_at,
            )
            session.add(row)
            for t in initial_tasks:
                session.add(
                    CaseInvestigationTaskModel(
                        task_id=t.task_id,
                        grievance_id=t.grievance_id,
                        workflow_stage_id=t.workflow_stage_id,
                        title=t.title,
                        description=t.description,
                        assigned_officer_id=t.assigned_officer_id,
                        assigned_officer_name=t.assigned_officer_name,
                        priority=t.priority,
                        due_at=t.due_at,
                        status=t.status,
                        is_required=t.is_required,
                        is_followup=t.is_followup,
                        depends_on_task_ids_json=list(t.depends_on_task_ids),
                        evidence_ids_json=list(t.evidence_ids),
                        created_by_actor_id=t.created_by_actor_id,
                        record_version=t.record_version,
                        created_at=t.created_at,
                        updated_at=t.updated_at,
                    )
                )
            self._add_audit_and_lifecycle(session, lifecycle_event=lifecycle_event)
            session.commit()
            return self._to_state(row)

    def save_state(
        self,
        *,
        state: StoredWorkflowState,
        expected_record_version: int,
        sync_stage_id: str | None = None,
        audit_entry: Any | None = None,
        timeline_event: dict[str, Any] | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> StoredWorkflowState:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseWorkflowStateModel)
                .where(CaseWorkflowStateModel.grievance_id == state.grievance_id)
                .with_for_update()
            )
            if row is None:
                raise KeyError(state.grievance_id)
            if row.record_version != expected_record_version:
                raise VersionConflictError(
                    f"Expected workflow version {expected_record_version}, "
                    f"found {row.record_version}."
                )
            row.current_stage_id = state.current_stage_id
            row.completed_stage_ids_json = list(state.completed_stage_ids)
            row.approved_checkpoints_json = list(state.approved_checkpoints)
            row.record_version += 1
            row.updated_at = state.updated_at  # type: ignore[assignment]
            if sync_stage_id is not None:
                g = session.scalar(
                    select(GrievanceModel).where(
                        GrievanceModel.grievance_id == state.grievance_id
                    )
                )
                if g is not None:
                    g.workflow_stage_id = sync_stage_id
            self._add_audit_and_lifecycle(
                session,
                audit_entry=audit_entry,
                timeline_event=timeline_event,
                lifecycle_event=lifecycle_event,
            )
            session.commit()
            return self._to_state(row)

    def list_tasks(self, grievance_id: str) -> list[InvestigationTaskModel]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(CaseInvestigationTaskModel)
                .where(CaseInvestigationTaskModel.grievance_id == grievance_id)
                .order_by(CaseInvestigationTaskModel.created_at.asc())
            ).all()
            return [self._to_task(r) for r in rows]

    def get_task(self, grievance_id: str, task_id: str) -> InvestigationTaskModel | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseInvestigationTaskModel).where(
                    CaseInvestigationTaskModel.grievance_id == grievance_id,
                    CaseInvestigationTaskModel.task_id == task_id,
                )
            )
            return self._to_task(row) if row is not None else None

    def create_task(
        self,
        *,
        task: InvestigationTaskModel,
        audit_entry: Any | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> InvestigationTaskModel:
        with self._db_manager.session_factory() as session:
            row = CaseInvestigationTaskModel(
                task_id=task.task_id,
                grievance_id=task.grievance_id,
                workflow_stage_id=task.workflow_stage_id,
                title=task.title,
                description=task.description,
                assigned_officer_id=task.assigned_officer_id,
                assigned_officer_name=task.assigned_officer_name,
                priority=task.priority,
                due_at=task.due_at,
                status=task.status,
                is_required=task.is_required,
                is_followup=task.is_followup,
                depends_on_task_ids_json=list(task.depends_on_task_ids),
                evidence_ids_json=list(task.evidence_ids),
                created_by_actor_id=task.created_by_actor_id,
                record_version=1,
                created_at=task.created_at,
                updated_at=task.updated_at,
            )
            session.add(row)
            self._add_audit_and_lifecycle(
                session, audit_entry=audit_entry, lifecycle_event=lifecycle_event
            )
            session.commit()
            return self._to_task(row)

    def update_task(
        self,
        *,
        task: InvestigationTaskModel,
        expected_record_version: int,
        audit_entry: Any | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> InvestigationTaskModel:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseInvestigationTaskModel)
                .where(
                    CaseInvestigationTaskModel.grievance_id == task.grievance_id,
                    CaseInvestigationTaskModel.task_id == task.task_id,
                )
                .with_for_update()
            )
            if row is None:
                raise KeyError(task.task_id)
            if row.record_version != expected_record_version:
                raise VersionConflictError(
                    f"Expected task version {expected_record_version}, "
                    f"found {row.record_version}."
                )
            row.status = task.status
            row.assigned_officer_id = task.assigned_officer_id
            row.assigned_officer_name = task.assigned_officer_name
            row.priority = task.priority
            row.due_at = task.due_at
            row.completion_notes = task.completion_notes
            row.completed_at = task.completed_at
            row.cancelled_reason = task.cancelled_reason
            row.cancelled_at = task.cancelled_at
            row.evidence_ids_json = list(task.evidence_ids)
            row.record_version += 1
            row.updated_at = task.updated_at
            self._add_audit_and_lifecycle(
                session, audit_entry=audit_entry, lifecycle_event=lifecycle_event
            )
            session.commit()
            return self._to_task(row)

    def list_notes(self, grievance_id: str) -> list[InvestigationNoteModel]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(CaseInvestigationNoteModel)
                .where(CaseInvestigationNoteModel.grievance_id == grievance_id)
                .order_by(CaseInvestigationNoteModel.created_at.desc())
            ).all()
            return [self._to_note(r) for r in rows]

    def get_note(self, grievance_id: str, note_id: str) -> InvestigationNoteModel | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseInvestigationNoteModel).where(
                    CaseInvestigationNoteModel.grievance_id == grievance_id,
                    CaseInvestigationNoteModel.note_id == note_id,
                )
            )
            return self._to_note(row) if row is not None else None

    def create_note(
        self, *, note: InvestigationNoteModel, audit_entry: Any | None = None
    ) -> InvestigationNoteModel:
        with self._db_manager.session_factory() as session:
            row = CaseInvestigationNoteModel(
                note_id=note.note_id,
                grievance_id=note.grievance_id,
                note_type=note.note_type,
                visibility=note.visibility,
                body=note.body,
                evidence_ids_json=list(note.evidence_ids),
                author_actor_id=note.author_actor_id,
                author_name=note.author_name,
                author_role=note.author_role,
                revision_number=1,
                revision_history_json=[],
                record_version=1,
                created_at=note.created_at,
                updated_at=note.updated_at,
            )
            session.add(row)
            self._add_audit_and_lifecycle(session, audit_entry=audit_entry)
            session.commit()
            return self._to_note(row)

    def revise_note(
        self,
        *,
        note: InvestigationNoteModel,
        expected_record_version: int,
        audit_entry: Any | None = None,
    ) -> InvestigationNoteModel:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseInvestigationNoteModel)
                .where(
                    CaseInvestigationNoteModel.grievance_id == note.grievance_id,
                    CaseInvestigationNoteModel.note_id == note.note_id,
                )
                .with_for_update()
            )
            if row is None:
                raise KeyError(note.note_id)
            if row.record_version != expected_record_version:
                raise VersionConflictError(
                    f"Expected note version {expected_record_version}, "
                    f"found {row.record_version}."
                )
            row.body = note.body
            row.revision_number = note.revision_number
            row.revision_history_json = [
                r.model_dump(mode="json") for r in note.revision_history
            ]
            row.record_version += 1
            row.updated_at = note.updated_at
            self._add_audit_and_lifecycle(session, audit_entry=audit_entry)
            session.commit()
            return self._to_note(row)

    def get_recommendation_reviews(self, grievance_id: str) -> dict[str, dict[str, Any]]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(CaseRecommendationReviewModel).where(
                    CaseRecommendationReviewModel.grievance_id == grievance_id
                )
            ).all()
            return {
                r.recommendation_key: {
                    "suggested_action": r.suggested_action,
                    "decision": r.decision,
                    "reason": r.reason,
                    "actor_id": r.actor_id,
                    "actor_name": r.actor_name,
                    "reviewed_at": r.reviewed_at,
                }
                for r in rows
            }

    def save_recommendation_review(
        self,
        *,
        grievance_id: str,
        recommendation_key: str,
        suggested_action: str,
        decision: str,
        reason: str,
        actor_id: str,
        actor_name: str,
        reviewed_at: datetime,
        audit_entry: Any | None = None,
    ) -> None:
        with self._db_manager.session_factory() as session:
            existing = session.scalar(
                select(CaseRecommendationReviewModel)
                .where(
                    CaseRecommendationReviewModel.grievance_id == grievance_id,
                    CaseRecommendationReviewModel.recommendation_key == recommendation_key,
                )
                .with_for_update()
            )
            if existing is None:
                session.add(
                    CaseRecommendationReviewModel(
                        review_id=f"rrev_{uuid.uuid4().hex[:14]}",
                        grievance_id=grievance_id,
                        recommendation_key=recommendation_key,
                        suggested_action=suggested_action,
                        decision=decision,
                        reason=reason,
                        actor_id=actor_id,
                        actor_name=actor_name,
                        reviewed_at=reviewed_at,
                    )
                )
            else:
                existing.decision = decision
                existing.reason = reason
                existing.actor_id = actor_id
                existing.actor_name = actor_name
                existing.reviewed_at = reviewed_at
            self._add_audit_and_lifecycle(session, audit_entry=audit_entry)
            session.commit()

    def list_coordination(self, grievance_id: str) -> list[CoordinationRequestModel]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(CaseCoordinationRequestModel)
                .where(CaseCoordinationRequestModel.grievance_id == grievance_id)
                .order_by(CaseCoordinationRequestModel.created_at.desc())
            ).all()
            return [self._to_coord(r) for r in rows]

    def get_coordination(
        self, grievance_id: str, request_id: str
    ) -> CoordinationRequestModel | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseCoordinationRequestModel).where(
                    CaseCoordinationRequestModel.grievance_id == grievance_id,
                    CaseCoordinationRequestModel.request_id == request_id,
                )
            )
            return self._to_coord(row) if row is not None else None

    def create_coordination(
        self, *, req: CoordinationRequestModel, audit_entry: Any | None = None
    ) -> CoordinationRequestModel:
        with self._db_manager.session_factory() as session:
            row = CaseCoordinationRequestModel(
                request_id=req.request_id,
                grievance_id=req.grievance_id,
                request_type=req.request_type,
                target_department_id=req.target_department_id,
                target_officer_id=req.target_officer_id,
                target_jurisdiction_id=req.target_jurisdiction_id,
                status="OPEN",
                reason=req.reason,
                requested_by_actor_id=req.requested_by_actor_id,
                requested_by_name=req.requested_by_name,
                record_version=1,
                created_at=req.created_at,
                updated_at=req.updated_at,
            )
            session.add(row)
            self._add_audit_and_lifecycle(session, audit_entry=audit_entry)
            session.commit()
            return self._to_coord(row)

    def update_coordination(
        self,
        *,
        req: CoordinationRequestModel,
        expected_record_version: int,
        audit_entry: Any | None = None,
    ) -> CoordinationRequestModel:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseCoordinationRequestModel)
                .where(
                    CaseCoordinationRequestModel.grievance_id == req.grievance_id,
                    CaseCoordinationRequestModel.request_id == req.request_id,
                )
                .with_for_update()
            )
            if row is None:
                raise KeyError(req.request_id)
            if row.record_version != expected_record_version:
                raise VersionConflictError(
                    f"Expected coordination version {expected_record_version}, "
                    f"found {row.record_version}."
                )
            row.status = req.status
            row.decided_by_actor_id = req.decided_by_actor_id
            row.decision_note = req.decision_note
            row.decided_at = req.decided_at
            row.record_version += 1
            row.updated_at = req.updated_at
            self._add_audit_and_lifecycle(session, audit_entry=audit_entry)
            session.commit()
            return self._to_coord(row)

    def list_resolutions(self, grievance_id: str) -> list[ResolutionProposalModel]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(CaseResolutionProposalModel)
                .where(CaseResolutionProposalModel.grievance_id == grievance_id)
                .order_by(CaseResolutionProposalModel.proposed_at.desc())
            ).all()
            return [self._to_resolution(r) for r in rows]

    def get_resolution(
        self, grievance_id: str, proposal_id: str
    ) -> ResolutionProposalModel | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseResolutionProposalModel).where(
                    CaseResolutionProposalModel.grievance_id == grievance_id,
                    CaseResolutionProposalModel.proposal_id == proposal_id,
                )
            )
            return self._to_resolution(row) if row is not None else None

    def create_resolution(
        self,
        *,
        proposal: ResolutionProposalModel,
        audit_entry: Any | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> ResolutionProposalModel:
        with self._db_manager.session_factory() as session:
            row = CaseResolutionProposalModel(
                proposal_id=proposal.proposal_id,
                grievance_id=proposal.grievance_id,
                outcome_category=proposal.outcome_category,
                findings_summary=proposal.findings_summary,
                action_taken=proposal.action_taken,
                evidence_ids_json=list(proposal.evidence_ids),
                status="PROPOSED",
                proposed_by_actor_id=proposal.proposed_by_actor_id,
                proposed_by_name=proposal.proposed_by_name,
                proposed_at=proposal.proposed_at,
                record_version=1,
            )
            session.add(row)
            self._add_audit_and_lifecycle(
                session, audit_entry=audit_entry, lifecycle_event=lifecycle_event
            )
            session.commit()
            return self._to_resolution(row)

    def update_resolution(
        self,
        *,
        proposal: ResolutionProposalModel,
        expected_record_version: int,
        audit_entry: Any | None = None,
        lifecycle_event: dict[str, Any] | None = None,
    ) -> ResolutionProposalModel:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(CaseResolutionProposalModel)
                .where(
                    CaseResolutionProposalModel.grievance_id == proposal.grievance_id,
                    CaseResolutionProposalModel.proposal_id == proposal.proposal_id,
                )
                .with_for_update()
            )
            if row is None:
                raise KeyError(proposal.proposal_id)
            if row.record_version != expected_record_version:
                raise VersionConflictError(
                    f"Expected proposal version {expected_record_version}, "
                    f"found {row.record_version}."
                )
            row.status = proposal.status
            row.reviewed_by_actor_id = proposal.reviewed_by_actor_id
            row.reviewed_by_name = proposal.reviewed_by_name
            row.review_note = proposal.review_note
            row.reviewed_at = proposal.reviewed_at
            row.record_version += 1
            self._add_audit_and_lifecycle(
                session, audit_entry=audit_entry, lifecycle_event=lifecycle_event
            )
            session.commit()
            return self._to_resolution(row)
