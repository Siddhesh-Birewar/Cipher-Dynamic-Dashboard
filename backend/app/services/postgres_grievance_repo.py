from datetime import UTC, datetime
from typing import Any, Literal, cast

from sqlalchemy import Select, and_, case, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.audit import AuditEventRecord
from app.core.database import DatabaseManager
from app.models.grievance import (
    AiIntelligenceRecordModel,
    AiReviewEventModel,
    AuditLogModel,
    CaseLocationRecordModel,
    CaseTimelineEventModel,
    EvidenceAttachmentModel,
    EvidenceOcrRecordModel,
    GrievanceIntakeRecordModel,
    GrievanceLifecycleEventModel,
    GrievanceModel,
    LocationRecurrenceReviewModel,
    PriorityAssessmentModel,
    PriorityOverrideLogModel,
)
from app.schemas.auth import AdministratorIdentity
from app.schemas.case_intelligence import (
    AffectedPopulationItem,
    AiReviewHistoryItem,
    CaseAiIntelligenceResponse,
    CasePriorityAssessmentResponse,
    ConfidenceCalibrationLiteral,
    DataProvenanceLiteral,
    IntelligenceAvailabilityLiteral,
    OfficerReviewRecord,
    PriorityOverrideRecord,
    ReviewStatusLiteral,
    SourceReferenceItem,
    UrgencyAssessmentItem,
)
from app.schemas.config_engine import GrievanceLifecycleEventRecord
from app.schemas.evidence import (
    EvidenceAvailabilityStatusLiteral,
    EvidenceMediaKindLiteral,
    EvidenceOcrResponse,
    EvidenceProvenanceLiteral,
    EvidenceQuarantineStateLiteral,
    EvidenceScanStatusLiteral,
    EvidenceSensitivityLiteral,
    OcrCalibrationLiteral,
    OcrModeLiteral,
    OcrStatusLiteral,
)
from app.schemas.grievance import (
    CaseTimelineEvent,
    KnownStatusLiteral,
    PredictionStatusModel,
    PriorityLiteral,
    SeverityLiteral,
    SlaStateLiteral,
)
from app.schemas.location import (
    CoordinatePrecisionLiteral,
    JurisdictionResolutionStatusLiteral,
    LocationDataProvenanceLiteral,
    LocationSourceLiteral,
    LocationTimeBasisLiteral,
    LocationVerificationStatusLiteral,
    RecurrenceReviewDecisionLiteral,
)
from app.services.grievance_repo import (
    StoredCaseLocationRecord,
    StoredEvidenceOcrRecord,
    StoredEvidenceRecord,
    StoredGrievance,
    StoredIntakeRecord,
    StoredLocationRecurrenceReview,
    VersionConflictError,
    build_ai_assessment_id,
    build_ai_review_event_id,
    build_evidence_ocr_id,
    build_priority_assessment_id,
    build_priority_override_id,
)


def _prediction_status_for(row: GrievanceModel) -> PredictionStatusModel:
    if row.domain_id == "CYBERCRIME" and row.category_id != "UNCLASSIFIED":
        return PredictionStatusModel(
            available=False,
            status="DISABLED_BY_FEATURE_FLAG",
            reason=(
                "Resolution-time prediction is disabled by frozen v1_feature_flags.json "
                "(enable_resolution_time_prediction=false) pending validation."
            ),
        )
    return PredictionStatusModel(
        available=False,
        status="UNAVAILABLE",
        reason="No validated prediction artifact is available for this category.",
    )


def _model_to_stored(
    row: GrievanceModel,
    timeline: list[CaseTimelineEvent] | None = None,
    lifecycle_events: list[GrievanceLifecycleEventRecord] | None = None,
) -> StoredGrievance:
    return StoredGrievance(
        grievance_id=row.grievance_id,
        case_reference=row.case_reference,
        title=row.title,
        summary=row.summary,
        domain_id=row.domain_id,
        domain_label=row.domain_label,
        category_id=row.category_id,
        category_label=row.category_label,
        workspace_id=row.workspace_id,
        status=cast(KnownStatusLiteral, row.status),
        priority=cast(PriorityLiteral, row.priority),
        severity=cast(SeverityLiteral, row.severity),
        is_emergency=row.is_emergency,
        is_restricted=row.is_restricted,
        jurisdiction_id=row.jurisdiction_id,
        jurisdiction_label=row.jurisdiction_label,
        department_id=row.department_id,
        assigned_officer_id=row.assigned_officer_id,
        assigned_officer_name=row.assigned_officer_name,
        citizen_contact_masked=row.citizen_contact_masked,
        incident_location_label=row.incident_location_label,
        intake_channel=row.intake_channel,
        evidence_count=row.evidence_count,
        optional_fields_notes=row.optional_fields_notes,
        classification_confidence_note=row.classification_confidence_note,
        classification_status=row.classification_status,
        config_id=row.config_id,
        config_version=row.config_version,
        workflow_stage_id=row.workflow_stage_id,
        dynamic_fields=dict(row.dynamic_fields_json or {}),
        is_demo=row.is_demo,
        demo_provenance=row.demo_provenance or "CIPHER_D05_DEV_SEED",
        classified_at=row.classified_at,
        first_assigned_at=row.first_assigned_at,
        first_resolved_at=row.first_resolved_at,
        verified_closed_at=row.verified_closed_at,
        reopened_at=row.reopened_at,
        sla_state=cast(SlaStateLiteral, row.sla_state),
        sla_remaining_hours=row.sla_remaining_hours,
        submitted_at=row.submitted_at,
        updated_at=row.updated_at,
        prediction_status=_prediction_status_for(row),
        version=row.version,
        timeline=timeline or [],
        lifecycle_events=lifecycle_events or [],
    )


def _timeline_model_to_schema(row: CaseTimelineEventModel) -> CaseTimelineEvent:
    return CaseTimelineEvent(
        event_id=row.event_id,
        grievance_id=row.grievance_id,
        event_type=row.event_type,
        title=row.title,
        description=row.description,
        actor_id=row.actor_id,
        actor_name=row.actor_name,
        actor_role=row.actor_role,
        created_at=row.created_at,
        metadata=dict(row.metadata_json or {}),
    )


def _lifecycle_model_to_schema(
    row: GrievanceLifecycleEventModel,
) -> GrievanceLifecycleEventRecord:
    return GrievanceLifecycleEventRecord(
        lifecycle_event_id=row.lifecycle_event_id,
        grievance_id=row.grievance_id,
        event_kind=row.event_kind,
        case_status_at_observation=row.case_status_at_observation,
        workflow_stage_id=row.workflow_stage_id,
        occurred_at=row.occurred_at,
        observed_at=row.observed_at,
        actor_id=row.actor_id,
        actor_role=row.actor_role,
        provenance=cast(Literal["DEMO_SIMULATION", "OPERATIONAL"], row.provenance),
        is_training_eligible=row.is_training_eligible,
        notes=row.notes,
    )


def _authorization_clauses(actor: AdministratorIdentity) -> list[Any]:
    """Push RBAC+ABAC policy directly into SQL WHERE clauses so hidden rows never leak."""
    if not actor.is_active or not actor.permissions.can_view_cases:
        return [GrievanceModel.grievance_id == "__DENIED__"]

    clauses: list[Any] = [
        GrievanceModel.domain_id.in_(actor.allowed_domains or ["__NONE__"]),
        GrievanceModel.category_id.in_(actor.allowed_categories or ["__NONE__"]),
        GrievanceModel.workspace_id.in_(actor.workspace_ids or ["__NONE__"]),
    ]

    if "ALL" not in actor.jurisdiction_scopes:
        clauses.append(
            GrievanceModel.jurisdiction_id.in_(actor.jurisdiction_scopes or ["__NONE__"])
        )

    if not (actor.sensitive_clearance and actor.permissions.can_view_sensitive_fields):
        clauses.append(GrievanceModel.is_restricted.is_(False))

    return clauses


class PostgresGrievanceRepository:
    """Durable PostgreSQL-backed grievance, timeline, and lifecycle repository."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db_manager = db_manager

    def list_all(self) -> list[StoredGrievance]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(select(GrievanceModel)).all()
            return [_model_to_stored(row) for row in rows]

    def _apply_filters(
        self,
        stmt: Select[tuple[GrievanceModel]],
        *,
        actor: AdministratorIdentity,
        search: str | None = None,
        domain: str | None = None,
        status_filter: str | None = None,
        priority: str | None = None,
        emergency_only: bool = False,
    ) -> Select[tuple[GrievanceModel]]:
        conditions = _authorization_clauses(actor)
        if domain:
            conditions.append(GrievanceModel.domain_id == domain)
        if status_filter:
            conditions.append(GrievanceModel.status == status_filter)
        if priority:
            conditions.append(GrievanceModel.priority == priority)
        if emergency_only:
            conditions.append(GrievanceModel.is_emergency.is_(True))
        if search and search.strip():
            term = f"%{search.strip()}%"
            conditions.append(
                or_(
                    GrievanceModel.grievance_id.ilike(term),
                    GrievanceModel.title.ilike(term),
                    GrievanceModel.category_label.ilike(term),
                    GrievanceModel.domain_label.ilike(term),
                    GrievanceModel.jurisdiction_label.ilike(term),
                )
            )
        return stmt.where(and_(*conditions))

    def list_authorized(
        self,
        *,
        actor: AdministratorIdentity,
        search: str | None = None,
        domain: str | None = None,
        status_filter: str | None = None,
        priority: str | None = None,
        emergency_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[StoredGrievance], int]:
        priority_rank = case(
            (GrievanceModel.priority == "P1", 0),
            (GrievanceModel.priority == "P2", 1),
            (GrievanceModel.priority == "P3", 2),
            (GrievanceModel.priority == "P4", 3),
            else_=99,
        )
        with self._db_manager.session_factory() as session:
            base_stmt = self._apply_filters(
                select(GrievanceModel),
                actor=actor,
                search=search,
                domain=domain,
                status_filter=status_filter,
                priority=priority,
                emergency_only=emergency_only,
            )
            count_stmt = select(func.count()).select_from(base_stmt.subquery())
            total = int(session.scalar(count_stmt) or 0)

            ordered = (
                base_stmt.order_by(
                    GrievanceModel.is_emergency.desc(),
                    priority_rank.asc(),
                    GrievanceModel.updated_at.desc(),
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            rows = session.scalars(ordered).all()
            return [_model_to_stored(row) for row in rows], total

    def list_admin_authorized(
        self,
        *,
        actor: AdministratorIdentity,
        search: str | None = None,
        domain: str | None = None,
        status_filter: str | None = None,
        priority: str | None = None,
        emergency_only: bool = False,
        unassigned_only: bool = False,
        sla_state: str | None = None,
        assigned_officer_id: str | None = None,
        sort_by: Literal[
            "sla_due_at", "priority", "created_at", "updated_at", "status"
        ] = "sla_due_at",
        sort_dir: Literal["asc", "desc"] = "asc",
        pin_emergency_first: bool = True,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[StoredGrievance], int]:
        """List authorized cases with admin-specific SLA/assignment filters and sorting."""
        priority_rank = case(
            (GrievanceModel.priority == "P1", 0),
            (GrievanceModel.priority == "P2", 1),
            (GrievanceModel.priority == "P3", 2),
            (GrievanceModel.priority == "P4", 3),
            else_=99,
        )
        is_paused = case((GrievanceModel.sla_state == "PAUSED", 1), else_=0)

        with self._db_manager.session_factory() as session:
            base_stmt = self._apply_filters(
                select(GrievanceModel),
                actor=actor,
                search=search,
                domain=domain,
                status_filter=status_filter,
                priority=priority,
                emergency_only=emergency_only,
            )
            extra_conditions: list[Any] = []
            if unassigned_only:
                extra_conditions.append(GrievanceModel.assigned_officer_id.is_(None))
            if assigned_officer_id is not None:
                extra_conditions.append(
                    GrievanceModel.assigned_officer_id == assigned_officer_id
                )
            if sla_state == "AT_RISK_OR_BREACHED":
                extra_conditions.append(GrievanceModel.sla_state.in_(("AT_RISK", "BREACHED")))
            elif sla_state is not None:
                extra_conditions.append(GrievanceModel.sla_state == sla_state)

            if extra_conditions:
                base_stmt = base_stmt.where(and_(*extra_conditions))

            count_stmt = select(func.count()).select_from(base_stmt.subquery())
            total = int(session.scalar(count_stmt) or 0)

            order_clauses: list[Any] = []
            if pin_emergency_first:
                order_clauses.append(GrievanceModel.is_emergency.desc())

            if sort_by == "sla_due_at":
                order_clauses.append(is_paused.asc())
                order_clauses.append(
                    GrievanceModel.sla_remaining_hours.asc()
                    if sort_dir == "asc"
                    else GrievanceModel.sla_remaining_hours.desc()
                )
            elif sort_by == "priority":
                order_clauses.append(
                    priority_rank.asc() if sort_dir == "asc" else priority_rank.desc()
                )
            elif sort_by == "created_at":
                order_clauses.append(
                    GrievanceModel.submitted_at.asc()
                    if sort_dir == "asc"
                    else GrievanceModel.submitted_at.desc()
                )
            elif sort_by == "updated_at":
                order_clauses.append(
                    GrievanceModel.updated_at.asc()
                    if sort_dir == "asc"
                    else GrievanceModel.updated_at.desc()
                )
            elif sort_by == "status":
                order_clauses.append(
                    GrievanceModel.status.asc()
                    if sort_dir == "asc"
                    else GrievanceModel.status.desc()
                )

            order_clauses.extend(
                [GrievanceModel.submitted_at.desc(), GrievanceModel.grievance_id.asc()]
            )

            ordered = (
                base_stmt.order_by(*order_clauses)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            rows = session.scalars(ordered).all()
            return [_model_to_stored(row) for row in rows], total

    def _load_children(
        self, session: Session, grievance_id: str
    ) -> tuple[list[CaseTimelineEvent], list[GrievanceLifecycleEventRecord]]:
        tl_rows = session.scalars(
            select(CaseTimelineEventModel)
            .where(CaseTimelineEventModel.grievance_id == grievance_id)
            .order_by(CaseTimelineEventModel.created_at.desc())
        ).all()
        lc_rows = session.scalars(
            select(GrievanceLifecycleEventModel)
            .where(GrievanceLifecycleEventModel.grievance_id == grievance_id)
            .order_by(GrievanceLifecycleEventModel.occurred_at.asc())
        ).all()
        return (
            [_timeline_model_to_schema(r) for r in tl_rows],
            [_lifecycle_model_to_schema(r) for r in lc_rows],
        )

    def get_by_id(self, grievance_id: str) -> StoredGrievance | None:
        with self._db_manager.session_factory() as session:
            row = session.get(GrievanceModel, grievance_id)
            if row is None:
                return None
            timeline, lifecycle = self._load_children(session, grievance_id)
            return _model_to_stored(row, timeline=timeline, lifecycle_events=lifecycle)

    def get_intake_by_grievance_id(self, grievance_id: str) -> StoredIntakeRecord | None:
        with self._db_manager.session_factory() as session:
            row = session.get(GrievanceIntakeRecordModel, grievance_id)
            if row is None:
                return None
            return StoredIntakeRecord(
                grievance_id=row.grievance_id,
                complainant_reference=row.complainant_reference,
                complainant_display_name_fictional=row.complainant_display_name_fictional,
                authorized_contact_fictional=row.authorized_contact_fictional,
                precise_location_fictional=row.precise_location_fictional,
                preferred_language=row.preferred_language,
                original_complaint_text=row.original_complaint_text,
                original_complaint_masked_text=row.original_complaint_masked_text,
                narrative_has_sensitive_pii=row.narrative_has_sensitive_pii,
                original_language=row.original_language,
                translated_complaint_text=row.translated_complaint_text,
                translated_complaint_masked_text=row.translated_complaint_masked_text,
                translation_target_language=row.translation_target_language,
                translation_method=row.translation_method,
                voice_recording_available=row.voice_recording_available,
                voice_recording_duration_seconds=row.voice_recording_duration_seconds,
                voice_transcript_text=row.voice_transcript_text,
                transcript_has_sensitive_pii=row.transcript_has_sensitive_pii,
                voice_transcript_language=row.voice_transcript_language,
                submitted_at=row.submitted_at,
                created_at=row.created_at,
                data_provenance=row.data_provenance,
            )

    def get_timeline(self, grievance_id: str) -> list[CaseTimelineEvent]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(CaseTimelineEventModel)
                .where(CaseTimelineEventModel.grievance_id == grievance_id)
                .order_by(CaseTimelineEventModel.created_at.desc())
            ).all()
            return [_timeline_model_to_schema(r) for r in rows]

    def get_lifecycle_events(self, grievance_id: str) -> list[GrievanceLifecycleEventRecord]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(GrievanceLifecycleEventModel)
                .where(GrievanceLifecycleEventModel.grievance_id == grievance_id)
                .order_by(GrievanceLifecycleEventModel.occurred_at.asc())
            ).all()
            return [_lifecycle_model_to_schema(r) for r in rows]

    def update_status(
        self,
        *,
        grievance_id: str,
        new_status: KnownStatusLiteral,
        updated_at: datetime,
        event: CaseTimelineEvent,
        lifecycle_event: GrievanceLifecycleEventRecord | None = None,
        expected_version: int | None = None,
    ) -> StoredGrievance:
        with self._db_manager.session_factory() as session:
            values: dict[str, Any] = {
                "status": new_status,
                "updated_at": updated_at,
                "version": GrievanceModel.version + 1,
            }
            if new_status == "RESOLVED":
                values["first_resolved_at"] = func.coalesce(
                    GrievanceModel.first_resolved_at, updated_at
                )
                values["sla_state"] = "COMPLETED"
            elif new_status == "CLOSED":
                values["verified_closed_at"] = updated_at
                values["sla_state"] = "COMPLETED"
            elif new_status == "REOPENED":
                values["reopened_at"] = updated_at
                values["sla_state"] = case(
                    (GrievanceModel.sla_state == "COMPLETED", "ON_TRACK"),
                    else_=GrievanceModel.sla_state,
                )

            stmt = update(GrievanceModel).where(GrievanceModel.grievance_id == grievance_id)
            if expected_version is not None:
                stmt = stmt.where(GrievanceModel.version == expected_version)

            updated_row = session.scalars(
                stmt.values(**values).returning(GrievanceModel)
            ).first()
            if updated_row is None:
                existing = session.scalar(
                    select(GrievanceModel.version).where(
                        GrievanceModel.grievance_id == grievance_id
                    )
                )
                if existing is None:
                    raise KeyError(grievance_id)
                raise VersionConflictError(
                    f"Expected version {expected_version}, found {existing}."
                )

            session.add(
                CaseTimelineEventModel(
                    event_id=event.event_id,
                    grievance_id=grievance_id,
                    event_type=event.event_type,
                    title=event.title,
                    description=event.description,
                    actor_id=event.actor_id,
                    actor_name=event.actor_name,
                    actor_role=event.actor_role,
                    metadata_json=dict(event.metadata),
                    created_at=event.created_at,
                )
            )
            if lifecycle_event is not None:
                session.add(
                    GrievanceLifecycleEventModel(
                        lifecycle_event_id=lifecycle_event.lifecycle_event_id,
                        grievance_id=grievance_id,
                        event_kind=lifecycle_event.event_kind,
                        case_status_at_observation=lifecycle_event.case_status_at_observation,
                        workflow_stage_id=lifecycle_event.workflow_stage_id,
                        occurred_at=lifecycle_event.occurred_at,
                        observed_at=lifecycle_event.observed_at,
                        actor_id=lifecycle_event.actor_id,
                        actor_role=lifecycle_event.actor_role,
                        provenance=lifecycle_event.provenance,
                        is_training_eligible=lifecycle_event.is_training_eligible,
                        notes=lifecycle_event.notes,
                    )
                )
            self._mark_active_assessments_stale_pg(session, grievance_id, updated_row.version)
            session.commit()
            timeline, lifecycle = self._load_children(session, grievance_id)
            return _model_to_stored(updated_row, timeline=timeline, lifecycle_events=lifecycle)

    def update_dynamic_fields(
        self,
        *,
        grievance_id: str,
        dynamic_fields: dict[str, Any],
        updated_at: datetime,
        event: CaseTimelineEvent,
        expected_version: int | None = None,
    ) -> StoredGrievance:
        with self._db_manager.session_factory() as session:
            stmt = update(GrievanceModel).where(GrievanceModel.grievance_id == grievance_id)
            if expected_version is not None:
                stmt = stmt.where(GrievanceModel.version == expected_version)
            updated_row = session.scalars(
                stmt.values(
                    dynamic_fields_json=dict(dynamic_fields),
                    updated_at=updated_at,
                    version=GrievanceModel.version + 1,
                ).returning(GrievanceModel)
            ).first()
            if updated_row is None:
                existing = session.scalar(
                    select(GrievanceModel.version).where(
                        GrievanceModel.grievance_id == grievance_id
                    )
                )
                if existing is None:
                    raise KeyError(grievance_id)
                raise VersionConflictError(
                    f"Expected version {expected_version}, found {existing}."
                )
            session.add(
                CaseTimelineEventModel(
                    event_id=event.event_id,
                    grievance_id=grievance_id,
                    event_type=event.event_type,
                    title=event.title,
                    description=event.description,
                    actor_id=event.actor_id,
                    actor_name=event.actor_name,
                    actor_role=event.actor_role,
                    metadata_json=dict(event.metadata),
                    created_at=event.created_at,
                )
            )
            self._mark_active_assessments_stale_pg(session, grievance_id, updated_row.version)
            session.commit()
            timeline, lifecycle = self._load_children(session, grievance_id)
            return _model_to_stored(updated_row, timeline=timeline, lifecycle_events=lifecycle)

    def _mark_active_assessments_stale_pg(
        self, session: Session, grievance_id: str, new_version: int
    ) -> None:
        session.execute(
            update(AiIntelligenceRecordModel)
            .where(
                AiIntelligenceRecordModel.grievance_id == grievance_id,
                AiIntelligenceRecordModel.is_active.is_(True),
                AiIntelligenceRecordModel.source_grievance_version < new_version,
            )
            .values(is_stale=True)
        )
        session.execute(
            update(PriorityAssessmentModel)
            .where(
                PriorityAssessmentModel.grievance_id == grievance_id,
                PriorityAssessmentModel.is_active.is_(True),
                PriorityAssessmentModel.source_grievance_version < new_version,
            )
            .values(is_stale=True)
        )

    def _row_to_ai_response(
        self,
        session: Session,
        row: AiIntelligenceRecordModel,
        *,
        grievance_version: int,
    ) -> CaseAiIntelligenceResponse:
        rev_rows = session.scalars(
            select(AiReviewEventModel)
            .where(AiReviewEventModel.assessment_id == row.assessment_id)
            .order_by(AiReviewEventModel.reviewed_at.desc())
        ).all()
        history = [
            AiReviewHistoryItem(
                review_event_id=rv.review_event_id,
                assessment_id=rv.assessment_id,
                assessment_version=rv.assessment_version,
                actor_id=rv.actor_id,
                actor_name=rv.actor_name,
                actor_role=rv.actor_role,
                previous_review_status=cast(ReviewStatusLiteral, rv.previous_review_status),
                updated_review_status=cast(
                    Literal["ACCEPTED", "CORRECTED", "REJECTED"], rv.updated_review_status
                ),
                correction_reason=rv.correction_reason,
                corrected_summary_text=rv.corrected_summary_text,
                reviewed_at=rv.reviewed_at,
            )
            for rv in rev_rows
        ]
        latest = history[0] if history else None
        officer_review = OfficerReviewRecord(
            assessment_id=row.assessment_id,
            assessment_version=row.assessment_version,
            review_status=cast(ReviewStatusLiteral, row.current_review_status),
            reviewer_actor_id=latest.actor_id if latest else None,
            reviewer_name=latest.actor_name if latest else None,
            reviewed_at=latest.reviewed_at if latest else None,
            previous_summary_reference=row.summary_text if latest else None,
            corrected_summary_text=latest.corrected_summary_text if latest else None,
            correction_reason=latest.correction_reason if latest else None,
            record_version=row.review_version,
        )
        raw_payload = dict(row.raw_ai_payload_json or {})
        stale = row.is_stale or row.source_grievance_version < grievance_version
        stale_reason = (
            f"Underlying grievance advanced to v{grievance_version} after assessment "
            f"v{row.assessment_version} (source v{row.source_grievance_version})."
            if stale
            else None
        )
        return CaseAiIntelligenceResponse.model_validate(
            {
                "grievance_id": row.grievance_id,
                "assessment_id": row.assessment_id,
                "assessment_version": row.assessment_version,
                "source_grievance_version": row.source_grievance_version,
                "is_active": row.is_active,
                "is_stale": stale,
                "stale_reason": stale_reason,
                "availability_status": cast(
                    IntelligenceAvailabilityLiteral, row.availability_status
                ),
                "unavailable_reason": row.unavailable_reason,
                "provider_id": row.provider_id,
                "model_version": row.model_version,
                "data_provenance": cast(DataProvenanceLiteral, row.data_provenance),
                "is_demo": row.is_demo,
                "assessed_at": row.assessed_at,
                "created_at": row.created_at,
                "record_version": row.review_version,
                "suggested_domain_id": row.suggested_domain_id,
                "suggested_category_id": row.suggested_category_id,
                "summary_text": row.summary_text,
                "summary_has_sensitive_pii": row.summary_has_sensitive_pii,
                "summary_is_masked": False,
                "classification_confidence": row.classification_confidence,
                "classification_confidence_calibration": cast(
                    ConfidenceCalibrationLiteral, row.classification_confidence_calibration
                ),
                "confidence_unavailable_reason": row.confidence_unavailable_reason,
                "extracted_facts": raw_payload.get("extracted_facts", []),
                "extracted_entities": raw_payload.get("extracted_entities", []),
                "extracted_events": raw_payload.get("extracted_events", []),
                "missing_information": raw_payload.get("missing_information", []),
                "source_references": list(row.source_references_json or []),
                "review_status": cast(ReviewStatusLiteral, row.current_review_status),
                "officer_review": officer_review.model_dump(mode="python"),
                "review_history": [h.model_dump(mode="python") for h in history],
            }
        )

    def get_active_ai_intelligence(
        self, grievance_id: str
    ) -> CaseAiIntelligenceResponse | None:
        with self._db_manager.session_factory() as session:
            g_ver = session.scalar(
                select(GrievanceModel.version).where(
                    GrievanceModel.grievance_id == grievance_id
                )
            )
            if g_ver is None:
                return None
            row = session.scalar(
                select(AiIntelligenceRecordModel).where(
                    AiIntelligenceRecordModel.grievance_id == grievance_id,
                    AiIntelligenceRecordModel.is_active.is_(True),
                )
            )
            if row is None:
                return None
            return self._row_to_ai_response(session, row, grievance_version=int(g_ver))

    def list_ai_intelligence_versions(
        self, grievance_id: str
    ) -> list[CaseAiIntelligenceResponse]:
        with self._db_manager.session_factory() as session:
            g_ver = session.scalar(
                select(GrievanceModel.version).where(
                    GrievanceModel.grievance_id == grievance_id
                )
            )
            if g_ver is None:
                return []
            rows = session.scalars(
                select(AiIntelligenceRecordModel)
                .where(AiIntelligenceRecordModel.grievance_id == grievance_id)
                .order_by(AiIntelligenceRecordModel.assessment_version.asc())
            ).all()
            return [
                self._row_to_ai_response(session, r, grievance_version=int(g_ver))
                for r in rows
            ]

    def create_ai_intelligence_version(
        self,
        *,
        grievance_id: str,
        assessment: CaseAiIntelligenceResponse,
        source_grievance_version: int,
        created_at: datetime | None = None,
    ) -> CaseAiIntelligenceResponse:
        ts = created_at or datetime.now(UTC)
        asm_id = build_ai_assessment_id()
        with self._db_manager.session_factory() as session:
            g_ver = session.scalar(
                select(GrievanceModel.version).where(
                    GrievanceModel.grievance_id == grievance_id
                )
            )
            if g_ver is None:
                raise KeyError(grievance_id)
            max_ver = int(
                session.scalar(
                    select(
                        func.coalesce(
                            func.max(AiIntelligenceRecordModel.assessment_version), 0
                        )
                    ).where(AiIntelligenceRecordModel.grievance_id == grievance_id)
                )
                or 0
            )
            session.execute(
                update(AiIntelligenceRecordModel)
                .where(
                    AiIntelligenceRecordModel.grievance_id == grievance_id,
                    AiIntelligenceRecordModel.is_active.is_(True),
                )
                .values(is_active=False)
            )
            review_state = (
                "REVIEW_PENDING"
                if assessment.availability_status in {"AVAILABLE", "RESTRICTED_REDACTION"}
                else "NOT_ASSESSED"
            )
            raw_payload = {
                "extracted_facts": [
                    f.model_dump(mode="json") for f in assessment.extracted_facts
                ],
                "extracted_entities": [
                    e.model_dump(mode="json") for e in assessment.extracted_entities
                ],
                "extracted_events": [
                    ev.model_dump(mode="json") for ev in assessment.extracted_events
                ],
                "missing_information": [
                    m.model_dump(mode="json") for m in assessment.missing_information
                ],
            }
            src_refs = [
                SourceReferenceItem.model_validate(s).model_dump(mode="json")
                for s in assessment.source_references
            ]
            row = AiIntelligenceRecordModel(
                assessment_id=asm_id,
                grievance_id=grievance_id,
                assessment_version=max_ver + 1,
                is_active=True,
                is_stale=False,
                source_grievance_version=source_grievance_version,
                availability_status=assessment.availability_status,
                unavailable_reason=assessment.unavailable_reason,
                provider_id=assessment.provider_id,
                model_version=assessment.model_version,
                data_provenance=assessment.data_provenance,
                is_demo=assessment.is_demo,
                suggested_domain_id=assessment.suggested_domain_id,
                suggested_category_id=assessment.suggested_category_id,
                summary_text=assessment.summary_text,
                summary_has_sensitive_pii=assessment.summary_has_sensitive_pii,
                classification_confidence=assessment.classification_confidence,
                classification_confidence_calibration=(
                    assessment.classification_confidence_calibration
                ),
                confidence_unavailable_reason=assessment.confidence_unavailable_reason,
                raw_ai_payload_json=raw_payload,
                source_references_json=src_refs,
                current_review_status=review_state,
                review_version=1,
                assessed_at=assessment.assessed_at,
                created_at=ts,
            )
            session.add(row)
            session.commit()
            return self._row_to_ai_response(session, row, grievance_version=int(g_ver))

    def record_ai_review(
        self,
        *,
        grievance_id: str,
        assessment_id: str,
        expected_assessment_version: int,
        expected_review_version: int,
        decision: Literal["ACCEPTED", "CORRECTED", "REJECTED"],
        reason: str,
        corrected_summary_text: str | None,
        actor: AdministratorIdentity,
        reviewed_at: datetime,
        timeline_event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> tuple[CaseAiIntelligenceResponse, AiReviewHistoryItem]:
        with self._db_manager.session_factory() as session:
            g_ver = session.scalar(
                select(GrievanceModel.version).where(
                    GrievanceModel.grievance_id == grievance_id
                )
            )
            if g_ver is None:
                raise KeyError(grievance_id)
            row = session.scalar(
                select(AiIntelligenceRecordModel).where(
                    AiIntelligenceRecordModel.grievance_id == grievance_id,
                    AiIntelligenceRecordModel.is_active.is_(True),
                )
            )
            if row is None:
                raise KeyError(f"No active AI assessment for {grievance_id}")

            prev_status = cast(ReviewStatusLiteral, row.current_review_status)
            next_review_ver = expected_review_version + 1
            stmt = (
                update(AiIntelligenceRecordModel)
                .where(
                    AiIntelligenceRecordModel.assessment_id == assessment_id,
                    AiIntelligenceRecordModel.grievance_id == grievance_id,
                    AiIntelligenceRecordModel.is_active.is_(True),
                    AiIntelligenceRecordModel.assessment_version
                    == expected_assessment_version,
                    AiIntelligenceRecordModel.review_version == expected_review_version,
                )
                .values(
                    current_review_status=decision,
                    review_version=AiIntelligenceRecordModel.review_version + 1,
                )
                .returning(AiIntelligenceRecordModel)
            )
            updated_row = session.scalars(stmt).first()
            if updated_row is None:
                raise VersionConflictError(
                    f"Expected assessment {assessment_id} v{expected_assessment_version} "
                    f"(review v{expected_review_version}), found {row.assessment_id} "
                    f"v{row.assessment_version} (review v{row.review_version})."
                )

            rev_id = build_ai_review_event_id()
            actor_role = actor.roles[0] if actor.roles else actor.role_label
            clean_corrected = corrected_summary_text if decision == "CORRECTED" else None
            session.add(
                AiReviewEventModel(
                    review_event_id=rev_id,
                    assessment_id=updated_row.assessment_id,
                    grievance_id=grievance_id,
                    assessment_version=updated_row.assessment_version,
                    actor_id=actor.actor_id,
                    actor_name=actor.display_name,
                    actor_role=actor_role,
                    previous_review_status=prev_status,
                    updated_review_status=decision,
                    correction_reason=reason,
                    corrected_summary_text=clean_corrected,
                    reviewed_at=reviewed_at,
                )
            )
            session.add(
                CaseTimelineEventModel(
                    event_id=timeline_event.event_id,
                    grievance_id=grievance_id,
                    event_type=timeline_event.event_type,
                    title=timeline_event.title,
                    description=timeline_event.description,
                    actor_id=timeline_event.actor_id,
                    actor_name=timeline_event.actor_name,
                    actor_role=timeline_event.actor_role,
                    metadata_json=dict(timeline_event.metadata),
                    created_at=timeline_event.created_at,
                )
            )
            session.add(
                AuditLogModel(
                    audit_id=audit_record.audit_id,
                    event_type=audit_record.event_type,
                    actor_id=audit_record.actor_id,
                    persona_id=audit_record.persona_id,
                    target_resource=audit_record.target_resource,
                    outcome=audit_record.outcome,
                    reason_code=audit_record.reason_code,
                    request_id=audit_record.request_id,
                    details_json={
                        "assessment_id": updated_row.assessment_id,
                        "assessment_version": updated_row.assessment_version,
                        "review_version": next_review_ver,
                    },
                    created_at=audit_record.created_at,
                )
            )
            session.commit()
            history_item = AiReviewHistoryItem(
                review_event_id=rev_id,
                assessment_id=updated_row.assessment_id,
                assessment_version=updated_row.assessment_version,
                actor_id=actor.actor_id,
                actor_name=actor.display_name,
                actor_role=actor_role,
                previous_review_status=prev_status,
                updated_review_status=decision,
                correction_reason=reason,
                corrected_summary_text=clean_corrected,
                reviewed_at=reviewed_at,
            )
            return self._row_to_ai_response(
                session, updated_row, grievance_version=int(g_ver)
            ), history_item

    def get_active_priority_assessment(
        self, grievance_id: str
    ) -> tuple[CasePriorityAssessmentResponse | None, list[PriorityOverrideRecord]]:
        with self._db_manager.session_factory() as session:
            g_row = session.get(GrievanceModel, grievance_id)
            if g_row is None:
                return None, []
            ovr_rows = session.scalars(
                select(PriorityOverrideLogModel)
                .where(PriorityOverrideLogModel.grievance_id == grievance_id)
                .order_by(PriorityOverrideLogModel.overridden_at.desc())
            ).all()
            overrides = [
                PriorityOverrideRecord(
                    override_id=o.override_id,
                    assessment_id=o.assessment_id,
                    previous_priority=cast(PriorityLiteral, o.previous_priority),
                    updated_priority=cast(PriorityLiteral, o.updated_priority),
                    actor_id=o.actor_id,
                    actor_name=o.actor_name,
                    actor_role=o.actor_role,
                    reason=o.reason,
                    overridden_at=o.overridden_at,
                    record_version=o.grievance_version_after,
                )
                for o in ovr_rows
            ]
            row = session.scalar(
                select(PriorityAssessmentModel).where(
                    PriorityAssessmentModel.grievance_id == grievance_id,
                    PriorityAssessmentModel.is_active.is_(True),
                )
            )
            if row is None:
                return None, overrides
            stale = row.is_stale or row.source_grievance_version < g_row.version
            return (
                CasePriorityAssessmentResponse(
                    grievance_id=grievance_id,
                    assessment_id=row.assessment_id,
                    assessment_version=row.assessment_version,
                    source_grievance_version=row.source_grievance_version,
                    is_active=row.is_active,
                    is_stale=stale,
                    stale_reason=(
                        f"Underlying grievance advanced to v{g_row.version} after assessment "
                        f"v{row.assessment_version} (source v{row.source_grievance_version})."
                        if stale
                        else None
                    ),
                    current_priority=cast(PriorityLiteral, g_row.priority),
                    current_severity=cast(SeverityLiteral, g_row.severity),
                    is_emergency=g_row.is_emergency,
                    record_version=g_row.version,
                    availability_status=cast(
                        IntelligenceAvailabilityLiteral, row.availability_status
                    ),
                    unavailable_reason=row.unavailable_reason,
                    recommended_priority=cast(
                        PriorityLiteral | None, row.recommended_priority
                    ),
                    recommended_severity=cast(
                        SeverityLiteral | None, row.recommended_severity
                    ),
                    urgency_assessment=(
                        UrgencyAssessmentItem.model_validate(row.urgency_assessment_json)
                        if row.urgency_assessment_json
                        else None
                    ),
                    affected_population=(
                        AffectedPopulationItem.model_validate(row.affected_population_json)
                        if row.affected_population_json
                        else None
                    ),
                    assessment_explanation=row.assessment_explanation,
                    assessment_source=row.assessment_source,
                    policy_or_model_version=row.policy_or_model_version,
                    data_provenance=cast(DataProvenanceLiteral, row.data_provenance),
                    is_demo=row.is_demo,
                    assessed_at=row.assessed_at,
                    created_at=row.created_at,
                    review_status=cast(ReviewStatusLiteral, row.review_status),
                    latest_override=overrides[0] if overrides else None,
                    override_history=overrides,
                ),
                overrides,
            )

    def create_priority_assessment_version(
        self,
        *,
        grievance_id: str,
        assessment: CasePriorityAssessmentResponse,
        source_grievance_version: int,
        created_at: datetime | None = None,
    ) -> CasePriorityAssessmentResponse:
        ts = created_at or datetime.now(UTC)
        asm_id = build_priority_assessment_id()
        with self._db_manager.session_factory() as session:
            g_row = session.get(GrievanceModel, grievance_id)
            if g_row is None:
                raise KeyError(grievance_id)
            max_ver = int(
                session.scalar(
                    select(
                        func.coalesce(func.max(PriorityAssessmentModel.assessment_version), 0)
                    ).where(PriorityAssessmentModel.grievance_id == grievance_id)
                )
                or 0
            )
            session.execute(
                update(PriorityAssessmentModel)
                .where(
                    PriorityAssessmentModel.grievance_id == grievance_id,
                    PriorityAssessmentModel.is_active.is_(True),
                )
                .values(is_active=False)
            )
            row = PriorityAssessmentModel(
                assessment_id=asm_id,
                grievance_id=grievance_id,
                assessment_version=max_ver + 1,
                is_active=True,
                is_stale=False,
                source_grievance_version=source_grievance_version,
                availability_status=assessment.availability_status,
                unavailable_reason=assessment.unavailable_reason,
                recommended_priority=assessment.recommended_priority,
                recommended_severity=assessment.recommended_severity,
                urgency_assessment_json=(
                    assessment.urgency_assessment.model_dump(mode="json")
                    if assessment.urgency_assessment
                    else None
                ),
                affected_population_json=(
                    assessment.affected_population.model_dump(mode="json")
                    if assessment.affected_population
                    else None
                ),
                assessment_explanation=assessment.assessment_explanation,
                assessment_source=assessment.assessment_source,
                policy_or_model_version=assessment.policy_or_model_version,
                data_provenance=assessment.data_provenance,
                is_demo=assessment.is_demo,
                review_status=assessment.review_status,
                assessed_at=assessment.assessed_at,
                created_at=ts,
            )
            session.add(row)
            session.commit()
            return assessment.model_copy(
                update={
                    "grievance_id": grievance_id,
                    "assessment_id": asm_id,
                    "assessment_version": max_ver + 1,
                    "source_grievance_version": source_grievance_version,
                    "is_active": True,
                    "is_stale": False,
                    "stale_reason": None,
                    "current_priority": cast(PriorityLiteral, g_row.priority),
                    "current_severity": cast(SeverityLiteral, g_row.severity),
                    "is_emergency": g_row.is_emergency,
                    "record_version": g_row.version,
                    "created_at": ts,
                }
            )

    def override_priority(
        self,
        *,
        grievance_id: str,
        new_priority: PriorityLiteral,
        reason: str,
        actor: AdministratorIdentity,
        overridden_at: datetime,
        event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
        expected_version: int,
        assessment_id: str | None = None,
    ) -> tuple[StoredGrievance, PriorityOverrideRecord]:
        with self._db_manager.session_factory() as session:
            existing_prio = session.scalar(
                select(GrievanceModel.priority).where(
                    GrievanceModel.grievance_id == grievance_id
                )
            )
            if existing_prio is None:
                raise KeyError(grievance_id)
            previous_priority = cast(PriorityLiteral, existing_prio)

            stmt = (
                update(GrievanceModel)
                .where(
                    GrievanceModel.grievance_id == grievance_id,
                    GrievanceModel.version == expected_version,
                )
                .values(
                    priority=new_priority,
                    updated_at=overridden_at,
                    version=GrievanceModel.version + 1,
                )
                .returning(GrievanceModel)
            )
            updated_row = session.scalars(stmt).first()
            if updated_row is None:
                current_ver = session.scalar(
                    select(GrievanceModel.version).where(
                        GrievanceModel.grievance_id == grievance_id
                    )
                )
                if current_ver is None:
                    raise KeyError(grievance_id)
                raise VersionConflictError(
                    f"Expected version {expected_version}, found {current_ver}."
                )

            self._mark_active_assessments_stale_pg(session, grievance_id, updated_row.version)
            ovr_id = build_priority_override_id()
            actor_role = actor.roles[0] if actor.roles else actor.role_label
            session.add(
                PriorityOverrideLogModel(
                    override_id=ovr_id,
                    grievance_id=grievance_id,
                    assessment_id=assessment_id,
                    previous_priority=previous_priority,
                    updated_priority=new_priority,
                    actor_id=actor.actor_id,
                    actor_name=actor.display_name,
                    actor_role=actor_role,
                    reason=reason,
                    grievance_version_before=expected_version,
                    grievance_version_after=updated_row.version,
                    overridden_at=overridden_at,
                )
            )
            session.add(
                CaseTimelineEventModel(
                    event_id=event.event_id,
                    grievance_id=grievance_id,
                    event_type=event.event_type,
                    title=event.title,
                    description=event.description,
                    actor_id=event.actor_id,
                    actor_name=event.actor_name,
                    actor_role=event.actor_role,
                    metadata_json=dict(event.metadata),
                    created_at=event.created_at,
                )
            )
            session.add(
                AuditLogModel(
                    audit_id=audit_record.audit_id,
                    event_type=audit_record.event_type,
                    actor_id=audit_record.actor_id,
                    persona_id=audit_record.persona_id,
                    target_resource=audit_record.target_resource,
                    outcome=audit_record.outcome,
                    reason_code=audit_record.reason_code,
                    request_id=audit_record.request_id,
                    details_json={
                        "previous_priority": previous_priority,
                        "updated_priority": new_priority,
                        "grievance_version_after": updated_row.version,
                    },
                    created_at=audit_record.created_at,
                )
            )
            session.commit()
            timeline, lifecycle = self._load_children(session, grievance_id)
            override_record = PriorityOverrideRecord(
                override_id=ovr_id,
                assessment_id=assessment_id,
                previous_priority=previous_priority,
                updated_priority=new_priority,
                actor_id=actor.actor_id,
                actor_name=actor.display_name,
                actor_role=actor_role,
                reason=reason,
                overridden_at=overridden_at,
                record_version=updated_row.version,
            )
            return _model_to_stored(
                updated_row, timeline=timeline, lifecycle_events=lifecycle
            ), override_record

    @staticmethod
    def _row_to_evidence(row: EvidenceAttachmentModel) -> StoredEvidenceRecord:
        return StoredEvidenceRecord(
            evidence_id=row.evidence_id,
            grievance_id=row.grievance_id,
            original_display_filename=row.original_display_filename,
            declared_mime_type=row.declared_mime_type,
            validated_mime_type=row.validated_mime_type,
            media_kind=cast(EvidenceMediaKindLiteral, row.media_kind),
            size_bytes=row.size_bytes,
            sha256_checksum=row.sha256_checksum,
            storage_provider_id=row.storage_provider_id,
            opaque_quarantine_id=row.opaque_quarantine_id,
            opaque_storage_key=row.opaque_storage_key,
            quarantine_state=cast(EvidenceQuarantineStateLiteral, row.quarantine_state),
            scan_status=cast(EvidenceScanStatusLiteral, row.scan_status),
            scanner_id=row.scanner_id,
            scanner_version=row.scanner_version,
            scanner_definitions_info=row.scanner_definitions_info,
            scan_detail=row.scan_detail,
            scanned_at=row.scanned_at,
            availability_status=cast(
                EvidenceAvailabilityStatusLiteral, row.availability_status
            ),
            unavailable_reason=row.unavailable_reason,
            sensitivity_level=cast(EvidenceSensitivityLiteral, row.sensitivity_level),
            is_original_citizen_media=row.is_original_citizen_media,
            is_derived_artifact=row.is_derived_artifact,
            supports_inline_preview=row.supports_inline_preview,
            supports_media_streaming=row.supports_media_streaming,
            data_provenance=cast(EvidenceProvenanceLiteral, row.data_provenance),
            is_demo=row.is_demo,
            uploaded_by_actor_id=row.uploaded_by_actor_id,
            uploaded_by_name=row.uploaded_by_name,
            uploaded_at=row.uploaded_at,
            retention_policy_code=row.retention_policy_code,
            retention_hold_until=row.retention_hold_until,
            legal_hold_active=row.legal_hold_active,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    @staticmethod
    def _row_to_evidence_ocr(row: EvidenceOcrRecordModel) -> StoredEvidenceOcrRecord:
        return StoredEvidenceOcrRecord(
            ocr_record_id=row.ocr_record_id,
            evidence_id=row.evidence_id,
            grievance_id=row.grievance_id,
            extraction_version=row.extraction_version,
            is_active=row.is_active,
            source_sha256_checksum=row.source_sha256_checksum,
            extraction_mode=cast(OcrModeLiteral, row.extraction_mode),
            ocr_status=cast(OcrStatusLiteral, row.ocr_status),
            provider_id=row.provider_id,
            provider_version=row.provider_version,
            model_name=row.model_name,
            extracted_text=row.extracted_text,
            pages_processed=row.pages_processed,
            page_limit_applied=row.page_limit_applied,
            truncated_output=row.truncated_output,
            confidence_score=row.confidence_score,
            confidence_calibration=cast(OcrCalibrationLiteral, row.confidence_calibration),
            is_untrusted_text=row.is_untrusted_text,
            officer_verified_status=cast(
                Literal["UNVERIFIED", "OFFICER_VERIFIED"], row.officer_verified_status
            ),
            data_provenance=cast(EvidenceProvenanceLiteral, row.data_provenance),
            is_demo=row.is_demo,
            unavailable_reason=row.unavailable_reason,
            failure_reason=row.failure_reason,
            processed_at=row.processed_at,
            created_at=row.created_at,
        )

    @staticmethod
    def _reconcile_evidence_count_pg(session: Session, grievance_id: str) -> int:
        count = int(
            session.scalar(
                select(func.count())
                .select_from(EvidenceAttachmentModel)
                .where(
                    EvidenceAttachmentModel.grievance_id == grievance_id,
                    EvidenceAttachmentModel.quarantine_state != "REJECTED",
                )
            )
            or 0
        )
        session.execute(
            update(GrievanceModel)
            .where(GrievanceModel.grievance_id == grievance_id)
            .values(evidence_count=count)
        )
        return count

    def list_evidence_attachments(self, grievance_id: str) -> list[StoredEvidenceRecord]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(EvidenceAttachmentModel)
                .where(EvidenceAttachmentModel.grievance_id == grievance_id)
                .order_by(EvidenceAttachmentModel.uploaded_at.desc())
            ).all()
            return [self._row_to_evidence(r) for r in rows]

    def get_evidence_attachment(
        self, grievance_id: str, evidence_id: str
    ) -> StoredEvidenceRecord | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(EvidenceAttachmentModel).where(
                    EvidenceAttachmentModel.grievance_id == grievance_id,
                    EvidenceAttachmentModel.evidence_id == evidence_id,
                )
            )
            return self._row_to_evidence(row) if row is not None else None

    def find_active_evidence_by_sha256(
        self, grievance_id: str, sha256_checksum: str
    ) -> StoredEvidenceRecord | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(EvidenceAttachmentModel).where(
                    EvidenceAttachmentModel.grievance_id == grievance_id,
                    EvidenceAttachmentModel.sha256_checksum == sha256_checksum,
                    EvidenceAttachmentModel.quarantine_state != "REJECTED",
                )
            )
            return self._row_to_evidence(row) if row is not None else None

    def create_evidence_attachment(
        self,
        *,
        record: StoredEvidenceRecord,
        event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> tuple[StoredEvidenceRecord, StoredGrievance]:
        with self._db_manager.session_factory() as session:
            g_row = session.get(GrievanceModel, record.grievance_id)
            if g_row is None:
                raise KeyError(record.grievance_id)
            model = EvidenceAttachmentModel(
                evidence_id=record.evidence_id,
                grievance_id=record.grievance_id,
                original_display_filename=record.original_display_filename,
                declared_mime_type=record.declared_mime_type,
                validated_mime_type=record.validated_mime_type,
                media_kind=record.media_kind,
                size_bytes=record.size_bytes,
                sha256_checksum=record.sha256_checksum,
                storage_provider_id=record.storage_provider_id,
                opaque_quarantine_id=record.opaque_quarantine_id,
                opaque_storage_key=record.opaque_storage_key,
                quarantine_state=record.quarantine_state,
                scan_status=record.scan_status,
                scanner_id=record.scanner_id,
                scanner_version=record.scanner_version,
                scanner_definitions_info=record.scanner_definitions_info,
                scan_detail=record.scan_detail,
                scanned_at=record.scanned_at,
                availability_status=record.availability_status,
                unavailable_reason=record.unavailable_reason,
                sensitivity_level=record.sensitivity_level,
                is_original_citizen_media=record.is_original_citizen_media,
                is_derived_artifact=record.is_derived_artifact,
                supports_inline_preview=record.supports_inline_preview,
                supports_media_streaming=record.supports_media_streaming,
                data_provenance=record.data_provenance,
                is_demo=record.is_demo,
                uploaded_by_actor_id=record.uploaded_by_actor_id,
                uploaded_by_name=record.uploaded_by_name,
                uploaded_at=record.uploaded_at,
                retention_policy_code=record.retention_policy_code,
                retention_hold_until=record.retention_hold_until,
                legal_hold_active=record.legal_hold_active,
                created_at=record.created_at,
                updated_at=record.updated_at,
            )
            session.add(model)
            session.flush()
            self._reconcile_evidence_count_pg(session, record.grievance_id)
            session.execute(
                update(GrievanceModel)
                .where(GrievanceModel.grievance_id == record.grievance_id)
                .values(updated_at=record.updated_at)
            )
            session.add(
                CaseTimelineEventModel(
                    event_id=event.event_id,
                    grievance_id=record.grievance_id,
                    event_type=event.event_type,
                    title=event.title,
                    description=event.description,
                    actor_id=event.actor_id,
                    actor_name=event.actor_name,
                    actor_role=event.actor_role,
                    metadata_json=dict(event.metadata),
                    created_at=event.created_at,
                )
            )
            session.add(
                AuditLogModel(
                    audit_id=audit_record.audit_id,
                    event_type=audit_record.event_type,
                    actor_id=audit_record.actor_id,
                    persona_id=audit_record.persona_id,
                    target_resource=audit_record.target_resource,
                    outcome=audit_record.outcome,
                    reason_code=audit_record.reason_code,
                    request_id=audit_record.request_id,
                    details_json={
                        "evidence_id": record.evidence_id,
                        "scan_status": record.scan_status,
                        "quarantine_state": record.quarantine_state,
                    },
                    created_at=audit_record.created_at,
                )
            )
            session.commit()
            session.refresh(model)
            session.refresh(g_row)
            timeline, lifecycle = self._load_children(session, record.grievance_id)
            return self._row_to_evidence(model), _model_to_stored(
                g_row, timeline=timeline, lifecycle_events=lifecycle
            )

    def update_evidence_scan_state(
        self,
        *,
        grievance_id: str,
        evidence_id: str,
        quarantine_state: EvidenceQuarantineStateLiteral,
        scan_status: EvidenceScanStatusLiteral,
        scanner_id: str | None,
        scanner_version: str | None,
        scanner_definitions_info: str | None,
        scan_detail: str | None,
        scanned_at: datetime | None,
        opaque_storage_key: str | None,
        opaque_quarantine_id: str | None,
        availability_status: EvidenceAvailabilityStatusLiteral,
        unavailable_reason: str | None,
        updated_at: datetime,
        event: CaseTimelineEvent | None,
        audit_record: AuditEventRecord,
    ) -> StoredEvidenceRecord:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(EvidenceAttachmentModel).where(
                    EvidenceAttachmentModel.grievance_id == grievance_id,
                    EvidenceAttachmentModel.evidence_id == evidence_id,
                )
            )
            if row is None:
                raise KeyError(evidence_id)
            row.quarantine_state = quarantine_state
            row.scan_status = scan_status
            row.scanner_id = scanner_id
            row.scanner_version = scanner_version
            row.scanner_definitions_info = scanner_definitions_info
            row.scan_detail = scan_detail
            row.scanned_at = scanned_at
            row.opaque_storage_key = opaque_storage_key
            row.opaque_quarantine_id = opaque_quarantine_id
            row.availability_status = availability_status
            row.unavailable_reason = unavailable_reason
            row.updated_at = updated_at
            session.flush()
            self._reconcile_evidence_count_pg(session, grievance_id)
            if event is not None:
                session.add(
                    CaseTimelineEventModel(
                        event_id=event.event_id,
                        grievance_id=grievance_id,
                        event_type=event.event_type,
                        title=event.title,
                        description=event.description,
                        actor_id=event.actor_id,
                        actor_name=event.actor_name,
                        actor_role=event.actor_role,
                        metadata_json=dict(event.metadata),
                        created_at=event.created_at,
                    )
                )
            session.add(
                AuditLogModel(
                    audit_id=audit_record.audit_id,
                    event_type=audit_record.event_type,
                    actor_id=audit_record.actor_id,
                    persona_id=audit_record.persona_id,
                    target_resource=audit_record.target_resource,
                    outcome=audit_record.outcome,
                    reason_code=audit_record.reason_code,
                    request_id=audit_record.request_id,
                    details_json={
                        "evidence_id": evidence_id,
                        "scan_status": scan_status,
                        "quarantine_state": quarantine_state,
                    },
                    created_at=audit_record.created_at,
                )
            )
            session.commit()
            session.refresh(row)
            return self._row_to_evidence(row)

    def mark_evidence_storage_issue(
        self,
        *,
        grievance_id: str,
        evidence_id: str,
        availability_status: EvidenceAvailabilityStatusLiteral,
        unavailable_reason: str,
        updated_at: datetime,
        audit_record: AuditEventRecord,
    ) -> StoredEvidenceRecord:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(EvidenceAttachmentModel).where(
                    EvidenceAttachmentModel.grievance_id == grievance_id,
                    EvidenceAttachmentModel.evidence_id == evidence_id,
                )
            )
            if row is None:
                raise KeyError(evidence_id)
            row.availability_status = availability_status
            row.unavailable_reason = unavailable_reason
            row.updated_at = updated_at
            session.add(
                AuditLogModel(
                    audit_id=audit_record.audit_id,
                    event_type=audit_record.event_type,
                    actor_id=audit_record.actor_id,
                    persona_id=audit_record.persona_id,
                    target_resource=audit_record.target_resource,
                    outcome=audit_record.outcome,
                    reason_code=audit_record.reason_code,
                    request_id=audit_record.request_id,
                    details_json={
                        "evidence_id": evidence_id,
                        "availability_status": availability_status,
                    },
                    created_at=audit_record.created_at,
                )
            )
            session.commit()
            session.refresh(row)
            return self._row_to_evidence(row)

    def get_active_evidence_ocr(
        self, grievance_id: str, evidence_id: str
    ) -> StoredEvidenceOcrRecord | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(EvidenceOcrRecordModel).where(
                    EvidenceOcrRecordModel.grievance_id == grievance_id,
                    EvidenceOcrRecordModel.evidence_id == evidence_id,
                    EvidenceOcrRecordModel.is_active.is_(True),
                )
            )
            return self._row_to_evidence_ocr(row) if row is not None else None

    def create_evidence_ocr_version(
        self,
        *,
        grievance_id: str,
        evidence_id: str,
        source_sha256_checksum: str,
        ocr_output: EvidenceOcrResponse,
        audit_record: AuditEventRecord,
        created_at: datetime | None = None,
    ) -> StoredEvidenceOcrRecord:
        with self._db_manager.session_factory() as session:
            att = session.scalar(
                select(EvidenceAttachmentModel).where(
                    EvidenceAttachmentModel.grievance_id == grievance_id,
                    EvidenceAttachmentModel.evidence_id == evidence_id,
                )
            )
            if att is None:
                raise KeyError(evidence_id)
            max_ver = (
                session.scalar(
                    select(func.max(EvidenceOcrRecordModel.extraction_version)).where(
                        EvidenceOcrRecordModel.evidence_id == evidence_id
                    )
                )
                or 0
            )
            session.execute(
                update(EvidenceOcrRecordModel)
                .where(
                    EvidenceOcrRecordModel.evidence_id == evidence_id,
                    EvidenceOcrRecordModel.is_active.is_(True),
                )
                .values(is_active=False)
            )
            ts = created_at or datetime.now(UTC)
            model = EvidenceOcrRecordModel(
                ocr_record_id=build_evidence_ocr_id(),
                evidence_id=evidence_id,
                grievance_id=grievance_id,
                extraction_version=max_ver + 1,
                is_active=True,
                source_sha256_checksum=source_sha256_checksum,
                extraction_mode=ocr_output.extraction_mode,
                ocr_status=ocr_output.ocr_status,
                provider_id=ocr_output.provider_id,
                provider_version=ocr_output.provider_version,
                model_name=ocr_output.model_name,
                extracted_text=ocr_output.extracted_text,
                pages_processed=ocr_output.pages_processed,
                page_limit_applied=ocr_output.page_limit_applied,
                truncated_output=ocr_output.truncated_output,
                confidence_score=ocr_output.confidence_score,
                confidence_calibration=ocr_output.confidence_calibration,
                is_untrusted_text=True,
                officer_verified_status="UNVERIFIED",
                data_provenance=ocr_output.data_provenance,
                is_demo=ocr_output.is_demo,
                unavailable_reason=ocr_output.unavailable_reason,
                failure_reason=ocr_output.failure_reason,
                processed_at=ocr_output.processed_at,
                created_at=ts,
            )
            session.add(model)
            session.add(
                AuditLogModel(
                    audit_id=audit_record.audit_id,
                    event_type=audit_record.event_type,
                    actor_id=audit_record.actor_id,
                    persona_id=audit_record.persona_id,
                    target_resource=audit_record.target_resource,
                    outcome=audit_record.outcome,
                    reason_code=audit_record.reason_code,
                    request_id=audit_record.request_id,
                    details_json={
                        "evidence_id": evidence_id,
                        "ocr_status": ocr_output.ocr_status,
                        "extraction_version": max_ver + 1,
                    },
                    created_at=audit_record.created_at,
                )
            )
            session.commit()
            session.refresh(model)
            return self._row_to_evidence_ocr(model)

    def list_evidence_access_history(
        self, grievance_id: str, evidence_id: str
    ) -> list[AuditEventRecord]:
        target = f"grievance:{grievance_id}:evidence:{evidence_id}"
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(AuditLogModel)
                .where(AuditLogModel.target_resource == target)
                .order_by(AuditLogModel.created_at.desc())
                .limit(100)
            ).all()
            return [
                AuditEventRecord(
                    audit_id=r.audit_id,
                    event_type=r.event_type,
                    actor_id=r.actor_id,
                    persona_id=r.persona_id,
                    target_resource=r.target_resource,
                    outcome=r.outcome,
                    reason_code=r.reason_code,
                    request_id=r.request_id,
                    created_at=r.created_at,
                )
                for r in rows
            ]

    def list_referenced_quarantine_ids(self) -> set[str]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(EvidenceAttachmentModel.opaque_quarantine_id).where(
                    EvidenceAttachmentModel.quarantine_state == "QUARANTINED",
                    EvidenceAttachmentModel.opaque_quarantine_id.is_not(None),
                )
            ).all()
            return {r for r in rows if r}

    @staticmethod
    def _row_to_location(row: CaseLocationRecordModel) -> StoredCaseLocationRecord:
        return StoredCaseLocationRecord(
            grievance_id=row.grievance_id,
            reported_location_label=row.reported_location_label,
            precise_location_label=row.precise_location_label,
            complainant_location_note=row.complainant_location_note,
            is_same_as_incident_location=row.is_same_as_incident_location,
            locality_or_ward=row.locality_or_ward,
            city_or_tehsil=row.city_or_tehsil,
            postal_code=row.postal_code,
            is_online_only=row.is_online_only,
            jurisdiction_id=row.jurisdiction_id,
            jurisdiction_label=row.jurisdiction_label,
            jurisdiction_type=row.jurisdiction_type,
            station_or_unit_name=row.station_or_unit_name,
            jurisdiction_resolution_status=cast(
                JurisdictionResolutionStatusLiteral, row.jurisdiction_resolution_status
            ),
            cross_jurisdiction_note=row.cross_jurisdiction_note,
            latitude=row.latitude,
            longitude=row.longitude,
            srid=row.srid,
            coordinate_precision=cast(CoordinatePrecisionLiteral, row.coordinate_precision),
            accuracy_radius_meters=row.accuracy_radius_meters,
            location_source=cast(LocationSourceLiteral, row.location_source),
            coordinate_source=cast(LocationSourceLiteral, row.coordinate_source),
            verification_status=cast(
                LocationVerificationStatusLiteral, row.verification_status
            ),
            incident_occurred_at=row.incident_occurred_at,
            data_provenance=cast(LocationDataProvenanceLiteral, row.data_provenance),
            is_demo=row.is_demo,
            updated_by_actor_id=row.updated_by_actor_id,
            updated_by_name=row.updated_by_name,
            last_change_reason=row.last_change_reason,
            recorded_at=row.recorded_at,
            updated_at=row.updated_at,
            record_version=row.record_version,
        )

    @staticmethod
    def _row_to_recurrence_review(
        row: LocationRecurrenceReviewModel,
    ) -> StoredLocationRecurrenceReview:
        return StoredLocationRecurrenceReview(
            review_id=row.review_id,
            grievance_id=row.grievance_id,
            assessment_id=row.assessment_id,
            assessment_fingerprint=row.assessment_fingerprint,
            decision=cast(RecurrenceReviewDecisionLiteral, row.decision),
            radius_meters=row.radius_meters,
            time_window_days=row.time_window_days,
            time_basis=cast(LocationTimeBasisLiteral, row.time_basis),
            category_filter=row.category_filter,
            source_location_version=row.source_location_version,
            matched_incident_count=row.matched_incident_count,
            reason=row.reason,
            actor_id=row.actor_id,
            actor_name=row.actor_name,
            actor_role=row.actor_role,
            reviewed_at=row.reviewed_at,
            created_at=row.created_at,
        )

    def get_location_record(self, grievance_id: str) -> StoredCaseLocationRecord | None:
        with self._db_manager.session_factory() as session:
            row = session.get(CaseLocationRecordModel, grievance_id)
            if row is None:
                return None
            return self._row_to_location(row)

    def list_location_candidates_in_bbox(
        self,
        *,
        min_lat: float,
        max_lat: float,
        lon_ranges: list[tuple[float, float]],
        exclude_grievance_id: str,
    ) -> list[tuple[StoredGrievance, StoredCaseLocationRecord]]:
        with self._db_manager.session_factory() as session:
            lon_clauses = [
                and_(
                    CaseLocationRecordModel.longitude >= lo,
                    CaseLocationRecordModel.longitude <= hi,
                )
                for lo, hi in lon_ranges
            ]
            rows = session.execute(
                select(GrievanceModel, CaseLocationRecordModel)
                .join(
                    CaseLocationRecordModel,
                    CaseLocationRecordModel.grievance_id == GrievanceModel.grievance_id,
                )
                .where(
                    CaseLocationRecordModel.grievance_id != exclude_grievance_id,
                    CaseLocationRecordModel.is_online_only.is_(False),
                    CaseLocationRecordModel.latitude.is_not(None),
                    CaseLocationRecordModel.longitude.is_not(None),
                    CaseLocationRecordModel.latitude >= min_lat,
                    CaseLocationRecordModel.latitude <= max_lat,
                    or_(*lon_clauses),
                )
            ).all()
            return [
                (_model_to_stored(g_row, []), self._row_to_location(loc_row))
                for g_row, loc_row in rows
            ]

    def upsert_or_update_location_record(
        self,
        *,
        record: StoredCaseLocationRecord,
        expected_version: int | None,
        grievance_location_label: str,
        updated_at: datetime,
        timeline_event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> StoredCaseLocationRecord:
        with self._db_manager.session_factory() as session:
            g_row = session.scalar(
                select(GrievanceModel)
                .where(GrievanceModel.grievance_id == record.grievance_id)
                .with_for_update()
            )
            if g_row is None:
                raise KeyError(record.grievance_id)

            loc_row = session.scalar(
                select(CaseLocationRecordModel)
                .where(CaseLocationRecordModel.grievance_id == record.grievance_id)
                .with_for_update()
            )
            if loc_row is None:
                loc_row = CaseLocationRecordModel(
                    grievance_id=record.grievance_id,
                    reported_location_label=record.reported_location_label,
                    precise_location_label=record.precise_location_label,
                    complainant_location_note=record.complainant_location_note,
                    is_same_as_incident_location=record.is_same_as_incident_location,
                    locality_or_ward=record.locality_or_ward,
                    city_or_tehsil=record.city_or_tehsil,
                    postal_code=record.postal_code,
                    is_online_only=record.is_online_only,
                    jurisdiction_id=record.jurisdiction_id,
                    jurisdiction_label=record.jurisdiction_label,
                    jurisdiction_type=record.jurisdiction_type,
                    station_or_unit_name=record.station_or_unit_name,
                    jurisdiction_resolution_status=record.jurisdiction_resolution_status,
                    cross_jurisdiction_note=record.cross_jurisdiction_note,
                    latitude=record.latitude,
                    longitude=record.longitude,
                    srid=record.srid,
                    coordinate_precision=record.coordinate_precision,
                    accuracy_radius_meters=record.accuracy_radius_meters,
                    location_source=record.location_source,
                    coordinate_source=record.coordinate_source,
                    verification_status=record.verification_status,
                    incident_occurred_at=record.incident_occurred_at,
                    data_provenance=record.data_provenance,
                    is_demo=record.is_demo,
                    updated_by_actor_id=record.updated_by_actor_id,
                    updated_by_name=record.updated_by_name,
                    last_change_reason=record.last_change_reason,
                    recorded_at=record.recorded_at,
                    updated_at=updated_at,
                    record_version=1,
                )
                session.add(loc_row)
            else:
                if expected_version is not None and loc_row.record_version != expected_version:
                    raise VersionConflictError(
                        f"Location record version conflict: expected {expected_version}, "
                        f"found {loc_row.record_version}."
                    )
                loc_row.reported_location_label = record.reported_location_label
                loc_row.precise_location_label = record.precise_location_label
                loc_row.complainant_location_note = record.complainant_location_note
                loc_row.is_same_as_incident_location = record.is_same_as_incident_location
                loc_row.locality_or_ward = record.locality_or_ward
                loc_row.city_or_tehsil = record.city_or_tehsil
                loc_row.postal_code = record.postal_code
                loc_row.is_online_only = record.is_online_only
                loc_row.jurisdiction_id = record.jurisdiction_id
                loc_row.jurisdiction_label = record.jurisdiction_label
                loc_row.jurisdiction_type = record.jurisdiction_type
                loc_row.station_or_unit_name = record.station_or_unit_name
                loc_row.jurisdiction_resolution_status = record.jurisdiction_resolution_status
                loc_row.cross_jurisdiction_note = record.cross_jurisdiction_note
                loc_row.latitude = record.latitude
                loc_row.longitude = record.longitude
                loc_row.srid = record.srid
                loc_row.coordinate_precision = record.coordinate_precision
                loc_row.accuracy_radius_meters = record.accuracy_radius_meters
                loc_row.location_source = record.location_source
                loc_row.coordinate_source = record.coordinate_source
                loc_row.verification_status = record.verification_status
                loc_row.incident_occurred_at = record.incident_occurred_at
                loc_row.data_provenance = record.data_provenance
                loc_row.is_demo = record.is_demo
                loc_row.updated_by_actor_id = record.updated_by_actor_id
                loc_row.updated_by_name = record.updated_by_name
                loc_row.last_change_reason = record.last_change_reason
                loc_row.updated_at = updated_at
                loc_row.record_version += 1

            g_row.incident_location_label = grievance_location_label
            g_row.updated_at = updated_at
            session.add(
                CaseTimelineEventModel(
                    event_id=timeline_event.event_id,
                    grievance_id=timeline_event.grievance_id,
                    event_type=timeline_event.event_type,
                    title=timeline_event.title,
                    description=timeline_event.description,
                    actor_id=timeline_event.actor_id,
                    actor_name=timeline_event.actor_name,
                    actor_role=timeline_event.actor_role,
                    metadata_json=dict(timeline_event.metadata),
                    created_at=timeline_event.created_at,
                )
            )
            session.add(
                AuditLogModel(
                    audit_id=audit_record.audit_id,
                    event_type=audit_record.event_type,
                    actor_id=audit_record.actor_id,
                    persona_id=audit_record.persona_id,
                    target_resource=audit_record.target_resource,
                    outcome=audit_record.outcome,
                    reason_code=audit_record.reason_code,
                    request_id=audit_record.request_id,
                    details_json={
                        "grievance_id": record.grievance_id,
                        "record_version": loc_row.record_version,
                        "coordinate_precision": loc_row.coordinate_precision,
                        "verification_status": loc_row.verification_status,
                    },
                    created_at=audit_record.created_at,
                )
            )
            session.commit()
            session.refresh(loc_row)
            return self._row_to_location(loc_row)

    def get_latest_recurrence_review(
        self, grievance_id: str
    ) -> StoredLocationRecurrenceReview | None:
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(LocationRecurrenceReviewModel)
                .where(LocationRecurrenceReviewModel.grievance_id == grievance_id)
                .order_by(
                    LocationRecurrenceReviewModel.reviewed_at.desc(),
                    LocationRecurrenceReviewModel.created_at.desc(),
                )
                .limit(1)
            )
            if row is None:
                return None
            return self._row_to_recurrence_review(row)

    def create_recurrence_review(
        self,
        *,
        review: StoredLocationRecurrenceReview,
        timeline_event: CaseTimelineEvent,
        audit_record: AuditEventRecord,
    ) -> StoredLocationRecurrenceReview:
        with self._db_manager.session_factory() as session:
            model = LocationRecurrenceReviewModel(
                review_id=review.review_id,
                grievance_id=review.grievance_id,
                assessment_id=review.assessment_id,
                assessment_fingerprint=review.assessment_fingerprint,
                decision=review.decision,
                radius_meters=review.radius_meters,
                time_window_days=review.time_window_days,
                time_basis=review.time_basis,
                category_filter=review.category_filter,
                source_location_version=review.source_location_version,
                matched_incident_count=review.matched_incident_count,
                reason=review.reason,
                actor_id=review.actor_id,
                actor_name=review.actor_name,
                actor_role=review.actor_role,
                reviewed_at=review.reviewed_at,
                created_at=review.created_at,
            )
            session.add(model)
            session.add(
                CaseTimelineEventModel(
                    event_id=timeline_event.event_id,
                    grievance_id=timeline_event.grievance_id,
                    event_type=timeline_event.event_type,
                    title=timeline_event.title,
                    description=timeline_event.description,
                    actor_id=timeline_event.actor_id,
                    actor_name=timeline_event.actor_name,
                    actor_role=timeline_event.actor_role,
                    metadata_json=dict(timeline_event.metadata),
                    created_at=timeline_event.created_at,
                )
            )
            session.add(
                AuditLogModel(
                    audit_id=audit_record.audit_id,
                    event_type=audit_record.event_type,
                    actor_id=audit_record.actor_id,
                    persona_id=audit_record.persona_id,
                    target_resource=audit_record.target_resource,
                    outcome=audit_record.outcome,
                    reason_code=audit_record.reason_code,
                    request_id=audit_record.request_id,
                    details_json={
                        "review_id": review.review_id,
                        "assessment_id": review.assessment_id,
                        "decision": review.decision,
                    },
                    created_at=audit_record.created_at,
                )
            )
            session.commit()
            session.refresh(model)
            return self._row_to_recurrence_review(model)

    def get_officer_workloads(
        self,
        officer_ids: list[str] | None = None,
        *,
        actor: AdministratorIdentity | None = None,
    ) -> dict[str, tuple[int, int]]:
        """Return caller-scoped (open_case_count, emergency_case_count) by officer."""
        is_open = GrievanceModel.status.notin_(("RESOLVED", "CLOSED"))
        open_expr = func.coalesce(func.sum(case((is_open, 1), else_=0)), 0)
        emergency_expr = func.coalesce(
            func.sum(
                case(
                    (and_(is_open, GrievanceModel.is_emergency.is_(True)), 1),
                    else_=0,
                )
            ),
            0,
        )
        stmt = (
            select(
                GrievanceModel.assigned_officer_id,
                open_expr.label("open_case_count"),
                emergency_expr.label("emergency_case_count"),
            )
            .where(GrievanceModel.assigned_officer_id.is_not(None))
            .group_by(GrievanceModel.assigned_officer_id)
        )
        if actor is not None:
            stmt = stmt.where(and_(*_authorization_clauses(actor)))
        if officer_ids is not None:
            if not officer_ids:
                return {}
            stmt = stmt.where(GrievanceModel.assigned_officer_id.in_(officer_ids))

        with self._db_manager.session_factory() as session:
            rows = session.execute(stmt).all()
            return {
                str(row.assigned_officer_id): (
                    int(row.open_case_count),
                    int(row.emergency_case_count),
                )
                for row in rows
                if row.assigned_officer_id is not None
            }

    def update_assignment(
        self,
        *,
        grievance_id: str,
        assigned_officer_id: str | None,
        assigned_officer_name: str | None,
        department_id: str | None,
        updated_at: datetime,
        event: CaseTimelineEvent,
        lifecycle_event: GrievanceLifecycleEventRecord | None = None,
        audit_record: AuditEventRecord | None = None,
        previous_officer_id: str | None = None,
        expected_version: int | None = None,
    ) -> StoredGrievance:
        """Persist assignment, timeline, lifecycle, and audit with optimistic lock."""
        with self._db_manager.session_factory() as session:
            values: dict[str, Any] = {
                "assigned_officer_id": assigned_officer_id,
                "assigned_officer_name": assigned_officer_name,
                "updated_at": updated_at,
                "version": GrievanceModel.version + 1,
            }
            if department_id is not None:
                values["department_id"] = department_id
            if assigned_officer_id is not None:
                values["first_assigned_at"] = func.coalesce(
                    GrievanceModel.first_assigned_at, updated_at
                )

            stmt = update(GrievanceModel).where(GrievanceModel.grievance_id == grievance_id)
            if expected_version is not None:
                stmt = stmt.where(GrievanceModel.version == expected_version)

            updated_row = session.scalars(
                stmt.values(**values).returning(GrievanceModel)
            ).first()
            if updated_row is None:
                existing = session.scalar(
                    select(GrievanceModel.version).where(
                        GrievanceModel.grievance_id == grievance_id
                    )
                )
                if existing is None:
                    raise KeyError(grievance_id)
                raise VersionConflictError(
                    f"Expected version {expected_version}, found {existing}."
                )

            session.add(
                CaseTimelineEventModel(
                    event_id=event.event_id,
                    grievance_id=grievance_id,
                    event_type=event.event_type,
                    title=event.title,
                    description=event.description,
                    actor_id=event.actor_id,
                    actor_name=event.actor_name,
                    actor_role=event.actor_role,
                    metadata_json=dict(event.metadata),
                    created_at=event.created_at,
                )
            )
            if lifecycle_event is not None:
                session.add(
                    GrievanceLifecycleEventModel(
                        lifecycle_event_id=lifecycle_event.lifecycle_event_id,
                        grievance_id=grievance_id,
                        event_kind=lifecycle_event.event_kind,
                        case_status_at_observation=lifecycle_event.case_status_at_observation,
                        workflow_stage_id=lifecycle_event.workflow_stage_id,
                        occurred_at=lifecycle_event.occurred_at,
                        observed_at=lifecycle_event.observed_at,
                        actor_id=lifecycle_event.actor_id,
                        actor_role=lifecycle_event.actor_role,
                        provenance=lifecycle_event.provenance,
                        is_training_eligible=lifecycle_event.is_training_eligible,
                        notes=lifecycle_event.notes,
                    )
                )
            if audit_record is not None:
                session.add(
                    AuditLogModel(
                        audit_id=audit_record.audit_id,
                        event_type=audit_record.event_type,
                        actor_id=audit_record.actor_id,
                        persona_id=audit_record.persona_id,
                        target_resource=audit_record.target_resource,
                        outcome=audit_record.outcome,
                        reason_code=audit_record.reason_code,
                        request_id=audit_record.request_id,
                        details_json={
                            "previous_officer_id": previous_officer_id or "UNASSIGNED",
                            "new_officer_id": assigned_officer_id or "UNASSIGNED",
                            "department_id": updated_row.department_id,
                            "grievance_version_after": updated_row.version,
                        },
                        created_at=audit_record.created_at,
                    )
                )
            self._mark_active_assessments_stale_pg(session, grievance_id, updated_row.version)
            session.commit()
            timeline, lifecycle = self._load_children(session, grievance_id)
            return _model_to_stored(updated_row, timeline=timeline, lifecycle_events=lifecycle)
