from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.config import Settings, get_settings
from app.core.config_registry import BackendConfigRegistry
from app.core.database import DatabaseManager, create_database_manager
from app.models.grievance import (
    CaseLocationRecordModel,
    CaseTimelineEventModel,
    ConfigurationReferenceModel,
    DepartmentModel,
    EvidenceAttachmentModel,
    GrievanceIntakeRecordModel,
    GrievanceLifecycleEventModel,
    GrievanceModel,
)
from app.services.grievance_repo import (
    _build_seed_grievances,
    _build_seed_intake_records,
    _build_seed_location_records,
)

DEMO_DEPARTMENTS = [
    ("DEPT-DISTRICT-COMMAND", "District Grievance Command (DIST-01)", "CYBERCRIME", False),
    ("DEPT-CYBER-CELL", "Cybercrime Investigation Cell (DIST-01)", "CYBERCRIME", False),
    ("DEPT-CYBER-FIN-FRAUD", "Online Financial Fraud Unit", "CYBERCRIME", False),
    ("DEPT-WOMEN-SAFETY", "Women Safety Special Cell", "WOMEN_SAFETY", True),
    ("DEPT-CHILD-PROTECTION", "Child Safeguarding Unit", "CHILD_PROTECTION", True),
    ("DEPT-SENSITIVE-REVIEW", "Sensitive Content Review Cell", "WOMEN_SAFETY", True),
    ("DEPT-GENERAL-TRIAGE", "General Intake & Triage Desk", "PROPERTY_THEFT", False),
]


def seed_development_data(
    *,
    settings: Settings,
    db_manager: DatabaseManager,
    registry: BackendConfigRegistry,
) -> dict[str, int]:
    """Idempotently populate fictional demo fixtures in development/test only.

    Never erases or overwrites existing records so officer updates survive restarts.
    """
    if not settings.dev_auth_enabled:
        raise RuntimeError(
            "Development seeding is strictly disabled outside development and test."
        )

    now = datetime.now(UTC)
    inserted_grievances = 0
    inserted_intake_records = 0

    with db_manager.session_factory() as session:
        for dept_id, name, domain_id, is_restricted in DEMO_DEPARTMENTS:
            stmt = (
                pg_insert(DepartmentModel)
                .values(
                    department_id=dept_id,
                    name=name,
                    domain_id=domain_id,
                    is_restricted=is_restricted,
                    created_at=now,
                )
                .on_conflict_do_nothing(index_elements=["department_id"])
            )
            session.execute(stmt)

        for cfg_id, cfg in registry.case_configs.items():
            stmt = (
                pg_insert(ConfigurationReferenceModel)
                .values(
                    config_id=cfg_id,
                    schema_version=cfg.schema_version,
                    domain_id=cfg.domain_id,
                    category_id=cfg.category_ids[0] if cfg.category_ids else None,
                    content_hash=registry.case_config_hashes[cfg_id],
                    source_filename=registry.case_config_sources[cfg_id],
                    registered_at=now,
                )
                .on_conflict_do_nothing(index_elements=["config_id"])
            )
            session.execute(stmt)

        for item in _build_seed_grievances():
            inserted_id = session.scalar(
                pg_insert(GrievanceModel)
                .values(
                    grievance_id=item.grievance_id,
                    case_reference=item.case_reference,
                    title=item.title,
                    summary=item.summary,
                    domain_id=item.domain_id,
                    domain_label=item.domain_label,
                    category_id=item.category_id,
                    category_label=item.category_label,
                    workspace_id=item.workspace_id,
                    status=item.status,
                    priority=item.priority,
                    severity=item.severity,
                    is_emergency=item.is_emergency,
                    is_restricted=item.is_restricted,
                    jurisdiction_id=item.jurisdiction_id,
                    jurisdiction_label=item.jurisdiction_label,
                    department_id=item.department_id,
                    assigned_officer_id=item.assigned_officer_id,
                    assigned_officer_name=item.assigned_officer_name,
                    citizen_contact_masked=item.citizen_contact_masked,
                    incident_location_label=item.incident_location_label,
                    intake_channel=item.intake_channel,
                    evidence_count=item.evidence_count,
                    optional_fields_notes=item.optional_fields_notes,
                    classification_confidence_note=item.classification_confidence_note,
                    classification_status=item.classification_status,
                    config_id=item.config_id,
                    config_version=item.config_version,
                    workflow_stage_id=item.workflow_stage_id,
                    dynamic_fields_json=dict(item.dynamic_fields),
                    sla_state=item.sla_state,
                    sla_remaining_hours=item.sla_remaining_hours,
                    submitted_at=item.submitted_at,
                    classified_at=item.classified_at,
                    first_assigned_at=item.first_assigned_at,
                    first_resolved_at=item.first_resolved_at,
                    verified_closed_at=item.verified_closed_at,
                    reopened_at=item.reopened_at,
                    updated_at=item.updated_at,
                    version=item.version,
                    is_demo=True,
                    demo_provenance=item.demo_provenance,
                )
                .on_conflict_do_nothing(index_elements=["grievance_id"])
                .returning(GrievanceModel.grievance_id)
            )
            if inserted_id is not None:
                inserted_grievances += 1

            for evt in item.timeline:
                session.execute(
                    pg_insert(CaseTimelineEventModel)
                    .values(
                        event_id=evt.event_id,
                        grievance_id=evt.grievance_id,
                        event_type=evt.event_type,
                        title=evt.title,
                        description=evt.description,
                        actor_id=evt.actor_id,
                        actor_name=evt.actor_name,
                        actor_role=evt.actor_role,
                        metadata_json=dict(evt.metadata),
                        created_at=evt.created_at,
                    )
                    .on_conflict_do_nothing(index_elements=["event_id"])
                )

            for lce in item.lifecycle_events:
                session.execute(
                    pg_insert(GrievanceLifecycleEventModel)
                    .values(
                        lifecycle_event_id=lce.lifecycle_event_id,
                        grievance_id=lce.grievance_id,
                        event_kind=lce.event_kind,
                        case_status_at_observation=lce.case_status_at_observation,
                        workflow_stage_id=lce.workflow_stage_id,
                        occurred_at=lce.occurred_at,
                        observed_at=lce.observed_at,
                        actor_id=lce.actor_id,
                        actor_role=lce.actor_role,
                        provenance=lce.provenance,
                        is_training_eligible=lce.is_training_eligible,
                        notes=lce.notes,
                    )
                    .on_conflict_do_nothing(index_elements=["lifecycle_event_id"])
                )

        for intake in _build_seed_intake_records().values():
            inserted_intake_id = session.scalar(
                pg_insert(GrievanceIntakeRecordModel)
                .values(
                    grievance_id=intake.grievance_id,
                    complainant_reference=intake.complainant_reference,
                    complainant_display_name_fictional=intake.complainant_display_name_fictional,
                    authorized_contact_fictional=intake.authorized_contact_fictional,
                    precise_location_fictional=intake.precise_location_fictional,
                    preferred_language=intake.preferred_language,
                    original_complaint_text=intake.original_complaint_text,
                    original_complaint_masked_text=intake.original_complaint_masked_text,
                    narrative_has_sensitive_pii=intake.narrative_has_sensitive_pii,
                    original_language=intake.original_language,
                    translated_complaint_text=intake.translated_complaint_text,
                    translated_complaint_masked_text=intake.translated_complaint_masked_text,
                    translation_target_language=intake.translation_target_language,
                    translation_method=intake.translation_method,
                    voice_recording_available=intake.voice_recording_available,
                    voice_recording_duration_seconds=intake.voice_recording_duration_seconds,
                    voice_transcript_text=intake.voice_transcript_text,
                    transcript_has_sensitive_pii=intake.transcript_has_sensitive_pii,
                    voice_transcript_language=intake.voice_transcript_language,
                    data_provenance=intake.data_provenance,
                    submitted_at=intake.submitted_at,
                    created_at=intake.created_at,
                )
                .on_conflict_do_nothing(index_elements=["grievance_id"])
                .returning(GrievanceIntakeRecordModel.grievance_id)
            )
            if inserted_intake_id is not None:
                inserted_intake_records += 1

        for loc in _build_seed_location_records().values():
            session.execute(
                pg_insert(CaseLocationRecordModel)
                .values(
                    grievance_id=loc.grievance_id,
                    reported_location_label=loc.reported_location_label,
                    precise_location_label=loc.precise_location_label,
                    complainant_location_note=loc.complainant_location_note,
                    is_same_as_incident_location=loc.is_same_as_incident_location,
                    locality_or_ward=loc.locality_or_ward,
                    city_or_tehsil=loc.city_or_tehsil,
                    postal_code=loc.postal_code,
                    is_online_only=loc.is_online_only,
                    jurisdiction_id=loc.jurisdiction_id,
                    jurisdiction_label=loc.jurisdiction_label,
                    jurisdiction_type=loc.jurisdiction_type,
                    station_or_unit_name=loc.station_or_unit_name,
                    jurisdiction_resolution_status=loc.jurisdiction_resolution_status,
                    cross_jurisdiction_note=loc.cross_jurisdiction_note,
                    latitude=loc.latitude,
                    longitude=loc.longitude,
                    srid=loc.srid,
                    coordinate_precision=loc.coordinate_precision,
                    accuracy_radius_meters=loc.accuracy_radius_meters,
                    location_source=loc.location_source,
                    coordinate_source=loc.coordinate_source,
                    verification_status=loc.verification_status,
                    incident_occurred_at=loc.incident_occurred_at,
                    data_provenance=loc.data_provenance,
                    is_demo=loc.is_demo,
                    updated_by_actor_id=loc.updated_by_actor_id,
                    updated_by_name=loc.updated_by_name,
                    last_change_reason=loc.last_change_reason,
                    recorded_at=loc.recorded_at,
                    updated_at=loc.updated_at,
                    record_version=loc.record_version,
                )
                .on_conflict_do_nothing(index_elements=["grievance_id"])
            )

        # Reconcile demo evidence_count to match actual non-rejected persisted attachments.
        for g_row in session.scalars(
            select(GrievanceModel).where(GrievanceModel.is_demo.is_(True))
        ).all():
            actual_count = int(
                session.scalar(
                    select(func.count())
                    .select_from(EvidenceAttachmentModel)
                    .where(
                        EvidenceAttachmentModel.grievance_id == g_row.grievance_id,
                        EvidenceAttachmentModel.quarantine_state != "REJECTED",
                    )
                )
                or 0
            )
            if g_row.evidence_count != actual_count:
                session.execute(
                    update(GrievanceModel)
                    .where(GrievanceModel.grievance_id == g_row.grievance_id)
                    .values(evidence_count=actual_count)
                )

        session.commit()

    return {
        "inserted_grievances": inserted_grievances,
        "inserted_intake_records": inserted_intake_records,
    }


def main() -> None:
    settings = get_settings()
    db_manager = create_database_manager(settings)
    try:
        registry = BackendConfigRegistry(settings.shared_configs_dir)
        result = seed_development_data(
            settings=settings,
            db_manager=db_manager,
            registry=registry,
        )
        print(f"CIPHER dev seed complete: {result}")
    finally:
        db_manager.dispose()


if __name__ == "__main__":
    main()
