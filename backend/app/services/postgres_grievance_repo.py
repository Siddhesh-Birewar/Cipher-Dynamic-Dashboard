from datetime import datetime
from typing import Any, Literal, cast

from sqlalchemy import Select, and_, case, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.database import DatabaseManager
from app.models.grievance import (
    CaseTimelineEventModel,
    GrievanceLifecycleEventModel,
    GrievanceModel,
)
from app.schemas.auth import AdministratorIdentity
from app.schemas.config_engine import GrievanceLifecycleEventRecord
from app.schemas.grievance import (
    CaseTimelineEvent,
    KnownStatusLiteral,
    PredictionStatusModel,
    PriorityLiteral,
    SeverityLiteral,
    SlaStateLiteral,
)
from app.services.grievance_repo import StoredGrievance, VersionConflictError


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
            elif new_status == "CLOSED":
                values["verified_closed_at"] = updated_at
            elif new_status == "REOPENED":
                values["reopened_at"] = updated_at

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
            session.commit()
            timeline, lifecycle = self._load_children(session, grievance_id)
            return _model_to_stored(updated_row, timeline=timeline, lifecycle_events=lifecycle)

    def get_officer_workloads(
        self, officer_ids: list[str] | None = None
    ) -> dict[str, tuple[int, int]]:
        """Return (open_case_count, emergency_case_count) keyed by assigned_officer_id."""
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
        expected_version: int | None = None,
    ) -> StoredGrievance:
        """Atomically assign or unassign a grievance with optimistic version locking."""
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
            session.commit()
            timeline, lifecycle = self._load_children(session, grievance_id)
            return _model_to_stored(updated_row, timeline=timeline, lifecycle_events=lifecycle)
