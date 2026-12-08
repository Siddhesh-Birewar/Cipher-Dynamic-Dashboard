from __future__ import annotations

import io
import os
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import delete, select

from app.core.config import Settings
from app.main import create_app
from app.models.grievance import (
    AuditLogModel,
    CaseAuditEntryModel,
    CaseCitizenContactProfileModel,
    CaseCommunicationDeliveryAttemptModel,
    CaseCommunicationMessageModel,
    CaseInvestigationNoteModel,
    CaseInvestigationTaskModel,
    CaseLocationRecordModel,
    CaseSlaEscalationModel,
    CaseSlaEventModel,
    CaseSlaRecordModel,
    CaseTimelineEventModel,
    CaseWorkflowStateModel,
    GrievanceIntakeRecordModel,
    GrievanceLifecycleEventModel,
    GrievanceModel,
    PriorityOverrideLogModel,
)
from app.schemas.grievance import PredictionStatusModel
from app.services.grievance_repo import (
    CaseTimelineEvent,
    GrievanceLifecycleEventRecord,
    StoredGrievance,
    StoredIntakeRecord,
)


def _login(client: TestClient, persona_id: str) -> str:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200, res.text
    token = res.json().get("csrf_token")
    assert token
    return str(token)


def _build_fictional_b10a_case(
    grievance_id: str,
) -> tuple[StoredGrievance, StoredIntakeRecord]:
    now = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
    item = StoredGrievance(
        grievance_id=grievance_id,
        case_reference=grievance_id,
        title="B10-A Consolidation Fixture: Unauthorized Wallet Debit Investigation",
        summary=(
            "Fictional B10-A integration fixture testing cross-module lifecycle progression "
            "across intake, priority, evidence, location, duplicates, SLA, workflow, comms, "
            "analytics, and redacted report exports."
        ),
        domain_id="CYBERCRIME",
        domain_label="Cybercrime",
        category_id="CYBER_FINANCIAL_FRAUD",
        category_label="Online Financial Fraud",
        workspace_id="CYBERCRIME_WORKSPACE",
        status="IN_REVIEW",
        priority="P3",
        severity="MEDIUM",
        is_emergency=False,
        is_restricted=False,
        jurisdiction_id="DIST-01",
        jurisdiction_label="District-01 Metro North",
        department_id="DEPT-CYBER-FIN-FRAUD",
        citizen_contact_masked="+91-XXXX-XX9012",
        incident_location_label="Sector 14 Market Node, District 01",
        intake_channel="WEB_PORTAL",
        evidence_count=0,
        assigned_officer_id=None,
        assigned_officer_name=None,
        sla_state="ON_TRACK",
        sla_remaining_hours=48,
        submitted_at=now - timedelta(hours=3),
        classified_at=now - timedelta(hours=2, minutes=45),
        updated_at=now - timedelta(hours=2),
        prediction_status=PredictionStatusModel(
            available=False,
            status="UNAVAILABLE",
            reason="B10-A integration baseline: operational predictions disabled.",
        ),
        classification_status="CLASSIFIED",
        config_id="CASE_CYBER_FINANCIAL_FRAUD",
        config_version="1.1.0",
        workflow_stage_id="STAGE_INTAKE",
        dynamic_fields={
            "fraud_channel": "UPI",
            "reported_loss_inr": 48500.0,
        },
        is_demo=True,
        demo_provenance="CIPHER_B10A_CONSOLIDATION_FIXTURE",
        version=1,
        timeline=[
            CaseTimelineEvent(
                event_id=f"evt-{grievance_id}-init",
                grievance_id=grievance_id,
                event_type="GRIEVANCE_SUBMITTED",
                title="Case Registered (B10-A Fixture)",
                description="B10-A integration fixture initialized in IN_REVIEW.",
                actor_id="SYSTEM_INGEST",
                actor_name="CIPHER Intake",
                actor_role="SYSTEM",
                created_at=now - timedelta(hours=3),
            )
        ],
        lifecycle_events=[
            GrievanceLifecycleEventRecord(
                lifecycle_event_id=f"lce-{grievance_id}-sub",
                grievance_id=grievance_id,
                event_kind="SUBMITTED",
                case_status_at_observation="SUBMITTED",
                workflow_stage_id="STAGE_INTAKE",
                occurred_at=now - timedelta(hours=3),
                observed_at=now - timedelta(hours=3),
                actor_id="SYSTEM_INGEST",
                actor_role="SYSTEM",
                provenance="DEMO_SIMULATION",
                is_training_eligible=False,
            ),
            GrievanceLifecycleEventRecord(
                lifecycle_event_id=f"lce-{grievance_id}-rev",
                grievance_id=grievance_id,
                event_kind="TRANSITIONED",
                case_status_at_observation="IN_REVIEW",
                workflow_stage_id="STAGE_TRIAGE",
                occurred_at=now - timedelta(hours=2),
                observed_at=now - timedelta(hours=2),
                actor_id="SYSTEM_INGEST",
                actor_role="SYSTEM",
                provenance="DEMO_SIMULATION",
                is_training_eligible=False,
            ),
        ],
    )
    intake = StoredIntakeRecord(
        grievance_id=grievance_id,
        complainant_reference="CIT-B10A-FIXTURE-01",
        complainant_display_name_fictional="Aarav Deshmukh (Fictional)",
        authorized_contact_fictional="+91-9876500112",
        precise_location_fictional="Plot 22, Sector 14 Market, District 01",
        preferred_language="en",
        original_complaint_text=(
            "Fictional test complaint: unauthorized UPI transfer of INR 48,500 "
            "after phishing call."
        ),
        original_complaint_masked_text=(
            "Fictional test complaint: unauthorized UPI transfer of INR [MASKED] "
            "after phishing."
        ),
        narrative_has_sensitive_pii=True,
        original_language="en",
        translated_complaint_text=None,
        translated_complaint_masked_text=None,
        translation_target_language=None,
        translation_method=None,
        voice_recording_available=False,
        voice_recording_duration_seconds=None,
        voice_transcript_text=None,
        transcript_has_sensitive_pii=False,
        voice_transcript_language=None,
        submitted_at=now - timedelta(hours=3),
        created_at=now - timedelta(hours=3),
        data_provenance="CIPHER_B10A_CONSOLIDATION_FIXTURE",
    )
    return item, intake


def _insert_fictional_memory_case(app, grievance_id: str) -> None:
    item, intake = _build_fictional_b10a_case(grievance_id)
    repo = app.state.grievance_repo
    repo._items[item.grievance_id] = item  # noqa: SLF001
    repo._intake_records[item.grievance_id] = intake  # noqa: SLF001


def test_b10a_consolidation_fixes_unit_and_single_pass_orchestration() -> None:
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="memory",
        comm_provider_mode="local_test",
    )
    app = create_app(settings)
    with TestClient(app) as tc:
        _insert_fictional_memory_case(app, "CIP-FICT-2026-B10A-UNIT")
        csrf = _login(tc, "DEV_DISTRICT_ADMIN")

        # 1. Verify P2 priority triggers RISK_EMERGENCY_PRIORITY (Severity HIGH)
        pr = tc.patch(
            "/api/v1/grievances/CIP-FICT-2026-B10A-UNIT/priority",
            headers={"X-CSRF-Token": csrf},
            json={
                "new_priority": "P2",
                "reason": "Escalated financial fraud velocity requires P2 priority.",
                "expected_version": 1,
            },
        )
        assert pr.status_code == 200, pr.text

        an = tc.get("/api/v1/grievances/CIP-FICT-2026-B10A-UNIT/analytics")
        assert an.status_code == 200, an.text
        indicators = {r["indicator_code"]: r for r in an.json()["risk_indicators"]}
        assert indicators["RISK_EMERGENCY_PRIORITY"]["triggered"] is True
        assert indicators["RISK_EMERGENCY_PRIORITY"]["severity"] == "HIGH"

        # 2. Verify P1 without is_emergency triggers CRITICAL RISK_EMERGENCY_PRIORITY
        pr1 = tc.patch(
            "/api/v1/grievances/CIP-FICT-2026-B10A-UNIT/priority",
            headers={"X-CSRF-Token": csrf},
            json={
                "new_priority": "P1",
                "reason": "Escalate to highest canonical P1 priority band.",
                "expected_version": 2,
            },
        )
        assert pr1.status_code == 200, pr1.text
        an1 = tc.get("/api/v1/grievances/CIP-FICT-2026-B10A-UNIT/analytics").json()
        indicators1 = {r["indicator_code"]: r for r in an1["risk_indicators"]}
        assert indicators1["RISK_EMERGENCY_PRIORITY"]["triggered"] is True
        assert indicators1["RISK_EMERGENCY_PRIORITY"]["severity"] == "CRITICAL"

        # 3. Verify CaseReportService reuses analytics context without double-fetching siblings
        with (
            patch.object(
                app.state.sla_service,
                "get_case_sla",
                wraps=app.state.sla_service.get_case_sla,
            ) as spy_sla,
            patch.object(
                app.state.workflow_service,
                "get_case_workflow",
                wraps=app.state.workflow_service.get_case_workflow,
            ) as spy_wf,
            patch.object(
                app.state.evidence_service,
                "get_evidence_inventory",
                wraps=app.state.evidence_service.get_evidence_inventory,
            ) as spy_ev,
            patch.object(
                app.state.location_service,
                "get_case_location_intelligence",
                wraps=app.state.location_service.get_case_location_intelligence,
            ) as spy_loc,
        ):
            rp = tc.post(
                "/api/v1/grievances/CIP-FICT-2026-B10A-UNIT/reports/preview",
                headers={"X-CSRF-Token": csrf},
                json={"report_type": "CASE_SUMMARY", "redaction_profile": "CITIZEN_SAFE"},
            )
            assert rp.status_code == 200, rp.text
            assert spy_sla.call_count == 1
            assert spy_wf.call_count == 1
            assert spy_ev.call_count == 1
            assert spy_loc.call_count == 1

        # 4. Verify CaseHistoricalDuplicateService invokes repo.list_all() only once
        with patch.object(
            app.state.grievance_repo,
            "list_all",
            wraps=app.state.grievance_repo.list_all,
        ) as spy_list:
            dup = tc.get("/api/v1/grievances/CIP-FICT-2026-B10A-UNIT/duplicates")
            assert dup.status_code == 200, dup.text
            assert spy_list.call_count == 1

        # 5. Verify B07+B08 notice is accurate when B08 communication service is wired
        wf = tc.get("/api/v1/grievances/CIP-FICT-2026-B10A-UNIT/workflow")
        assert wf.status_code == 200, wf.text
        assert "B08_COMMUNICATION_LINKED" in wf.json()["citizen_communication_boundary_notice"]


def test_b10a_fresh_fictional_case_full_lifecycle_memory() -> None:
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="memory",
        comm_provider_mode="local_test",
    )
    app = create_app(settings)
    case_id = "CIP-FICT-2026-B10A"
    with TestClient(app) as tc:
        _insert_fictional_memory_case(app, case_id)
        csrf = _login(tc, "DEV_DISTRICT_ADMIN")

        # Assign officer
        assign = tc.patch(
            f"/api/v1/admin/grievances/{case_id}/assignment",
            headers={"X-CSRF-Token": csrf},
            json={
                "assigned_officer_id": "actor_dev_fin_fraud_officer",
                "reason": "Assigning B10-A consolidated lifecycle fixture to cyber lead.",
                "expected_version": 1,
            },
        )
        assert assign.status_code == 200, assign.text
        ver = assign.json()["grievance"]["version"]
        assert ver == 2

        # Override priority to P2
        prio = tc.patch(
            f"/api/v1/grievances/{case_id}/priority",
            headers={"X-CSRF-Token": csrf},
            json={
                "new_priority": "P2",
                "reason": "Confirmed bank trace loss boosts priority to P2.",
                "expected_version": ver,
            },
        )
        assert prio.status_code == 200, prio.text
        ver = prio.json()["grievance"]["version"]

        # Stale optimistic concurrency conflict (409)
        conflict = tc.patch(
            f"/api/v1/grievances/{case_id}/priority",
            headers={"X-CSRF-Token": csrf},
            json={
                "new_priority": "P1",
                "reason": "Stale version must trigger 409 Conflict cleanly.",
                "expected_version": 1,
            },
        )
        assert conflict.status_code == 409

        # Upload clean evidence (auto-clean local test scanner)
        ev = tc.post(
            f"/api/v1/grievances/{case_id}/evidence",
            headers={"X-CSRF-Token": csrf},
            files={
                "file": ("upi_receipt.txt", b"Clean UPI reference TXN-B10A-991", "text/plain")
            },
            data={"category": "DOCUMENT", "description": "Fictional B10-A transaction log"},
        )
        assert ev.status_code == 201, ev.text

        # Update location
        loc = tc.patch(
            f"/api/v1/grievances/{case_id}/location",
            headers={"X-CSRF-Token": csrf},
            json={
                "reported_location_label": "Sector 14 ATM Vestibule, District 01",
                "latitude": 19.076,
                "longitude": 72.877,
                "coordinate_precision": "EXACT_POINT",
                "verification_status": "OFFICER_VERIFIED",
                "reason": "Verified incident ATM booth coordinates in B10-A lifecycle.",
                "expected_version": ver,
            },
        )
        assert loc.status_code == 200, loc.text
        ver = tc.get(f"/api/v1/grievances/{case_id}").json()["version"]

        # Duplicates lookup
        dups = tc.get(f"/api/v1/grievances/{case_id}/duplicates")
        assert dups.status_code == 200, dups.text

        # Workflow task & B07->B08 info request
        task = tc.post(
            f"/api/v1/grievances/{case_id}/workflow/tasks",
            headers={"X-CSRF-Token": csrf},
            json={
                "workflow_stage_id": "STAGE_NODAL_FREEZE",
                "title": "Verify UPI beneficiary bank branch freeze request",
                "priority": "HIGH",
            },
        )
        assert task.status_code == 200, task.text

        info_req = tc.post(
            f"/api/v1/grievances/{case_id}/workflow/info-requests",
            headers={"X-CSRF-Token": csrf},
            json={
                "requested_items": "Signed bank UTR statement for transaction TXN-B10A-991",
                "reason": "Need verified bank UTR proof for freeze execution.",
                "expected_grievance_version": ver,
            },
        )
        assert info_req.status_code == 200, info_req.text
        info_notes = [n for n in info_req.json()["notes"] if n["note_type"] == "INFO_REQUEST"]
        assert info_notes and "B08_COMMUNICATION_LINKED" in info_notes[-1]["body"]

        # Fetch updated version
        ver = tc.get(f"/api/v1/grievances/{case_id}").json()["version"]

        # Dispatch communication message + idempotency key replay
        comm_payload = {
            "message_kind": "STATUS_UPDATE",
            "channel": "INTERNAL_PORTAL",
            "language": "en",
            "template_id": "TPL_STATUS_UPDATE",
            "template_variables": {
                "case_reference": case_id,
                "citizen_name": "Complainant",
                "case_status": "CLARIFICATION_REQUESTED",
                "update_summary": "Investigation Active",
            },
            "send_immediately": True,
            "idempotency_key": "b10a-lifecycle-idem-001",
            "expected_grievance_version": ver,
        }
        c1 = tc.post(
            f"/api/v1/grievances/{case_id}/communications/messages",
            headers={"X-CSRF-Token": csrf},
            json=comm_payload,
        )
        c2 = tc.post(
            f"/api/v1/grievances/{case_id}/communications/messages",
            headers={"X-CSRF-Token": csrf},
            json=comm_payload,
        )
        assert c1.status_code == 200, c1.text
        assert c2.status_code == 200, c2.text
        assert c1.json()["messages"][0]["message_id"] == c2.json()["messages"][0]["message_id"]

        # Pause SLA
        sla_ws = tc.get(f"/api/v1/grievances/{case_id}/sla").json()
        sla_pause = tc.post(
            f"/api/v1/grievances/{case_id}/sla/pause",
            headers={"X-CSRF-Token": csrf},
            json={
                "reason": "Awaiting complainant UTR document upload in lifecycle test.",
                "expected_record_version": sla_ws["record_version"],
            },
        )
        assert sla_pause.status_code == 200, sla_pause.text
        assert sla_pause.json()["is_paused"] is True

        # Resume after clarification: CLARIFICATION_REQUESTED -> IN_REVIEW -> RESOLVED
        ver = tc.get(f"/api/v1/grievances/{case_id}").json()["version"]
        in_rev = tc.patch(
            f"/api/v1/grievances/{case_id}/status",
            headers={"X-CSRF-Token": csrf},
            json={
                "new_status": "IN_REVIEW",
                "reason": "Citizen UTR clarification received; resuming investigation.",
                "expected_version": ver,
            },
        )
        assert in_rev.status_code == 200, in_rev.text
        ver = in_rev.json()["grievance"]["version"]
        res_resp = tc.patch(
            f"/api/v1/grievances/{case_id}/status",
            headers={"X-CSRF-Token": csrf},
            json={
                "new_status": "RESOLVED",
                "reason": "Beneficiary funds frozen and complainant refunded in full.",
                "expected_version": ver,
            },
        )
        assert res_resp.status_code == 200, res_resp.text
        assert res_resp.json()["grievance"]["sla_state"] == "COMPLETED"

        # Transition REOPENED -> sla_state must transition out of COMPLETED back to ON_TRACK
        ver = res_resp.json()["grievance"]["version"]
        reopen_resp = tc.patch(
            f"/api/v1/grievances/{case_id}/status",
            headers={"X-CSRF-Token": csrf},
            json={
                "new_status": "REOPENED",
                "reason": "Complainant reported residual bank fee discrepancy.",
                "expected_version": ver,
            },
        )
        assert reopen_resp.status_code == 200, reopen_resp.text
        assert reopen_resp.json()["grievance"]["sla_state"] == "ON_TRACK"

        # Verify consolidated timeline & hash-chained audit
        tl = tc.get(f"/api/v1/grievances/{case_id}/timeline/consolidated")
        assert tl.status_code == 200, tl.text
        assert tl.json()["total"] >= 5

        audit = tc.get(f"/api/v1/grievances/{case_id}/audit", params={"page_size": 100})
        assert audit.status_code == 200, audit.text
        assert audit.json()["chain_verified"] is True

        # Analytics + PDF export verification
        an = tc.get(f"/api/v1/grievances/{case_id}/analytics")
        assert an.status_code == 200, an.text
        assert an.json()["completeness"]["applicable_fields_count"] > 0

        pdf_res = tc.post(
            f"/api/v1/grievances/{case_id}/reports/pdf",
            headers={"X-CSRF-Token": csrf},
            json={
                "report_type": "DETAILED_INVESTIGATION",
                "redaction_profile": "CITIZEN_SAFE",
            },
        )
        assert pdf_res.status_code == 200, pdf_res.text
        reader = PdfReader(io.BytesIO(pdf_res.content))
        assert len(reader.pages) >= 1
        assert case_id in "\n".join(p.extract_text() or "" for p in reader.pages)


def test_b10a_direct_api_security_matrix_rbac_abac_csrf() -> None:
    settings = Settings(env="test", auth_mode="development", persistence_mode="memory")
    app = create_app(settings)
    with TestClient(app) as tc:
        # 1. Unauthenticated read denied (401)
        assert tc.get("/api/v1/grievances/CIP-DEMO-2026-0042/analytics").status_code == 401
        assert tc.get("/api/v1/admin/grievances").status_code == 401

        # 2. Missing CSRF rejected (403) even with authenticated session
        csrf_cyber = _login(tc, "DEV_CYBER_ADMIN")
        no_csrf = tc.patch(
            "/api/v1/grievances/CIP-DEMO-2026-0042/priority",
            json={
                "new_priority": "P1",
                "reason": "Attempt mutation without CSRF header must fail.",
                "expected_version": 1,
            },
        )
        assert no_csrf.status_code == 403

        # 3. Restricted women-safety isolation (DEV_CYBER_ADMIN lacks women-safety clearance)
        for path in [
            "/api/v1/grievances/CIP-DEMO-2026-0084/analytics",
            "/api/v1/grievances/CIP-DEMO-2026-0084/workflow",
            "/api/v1/grievances/CIP-DEMO-2026-0084/communications",
            "/api/v1/grievances/CIP-DEMO-2026-0084/audit",
            "/api/v1/grievances/CIP-DEMO-2026-0084/location",
            "/api/v1/grievances/CIP-DEMO-2026-0084/duplicates",
        ]:
            assert tc.get(path).status_code == 404, f"Expected 404 isolation for {path}"

        iso_pdf = tc.post(
            "/api/v1/grievances/CIP-DEMO-2026-0084/reports/pdf",
            headers={"X-CSRF-Token": csrf_cyber},
            json={"report_type": "CASE_SUMMARY", "redaction_profile": "CITIZEN_SAFE"},
        )
        assert iso_pdf.status_code == 404

        # 4. Read-only auditor can inspect non-restricted analytics/audit but cannot mutate
        csrf_auditor = _login(tc, "DEV_READONLY_AUDITOR")
        assert tc.get("/api/v1/grievances/CIP-DEMO-2026-0042/analytics").status_code == 200
        assert (
            tc.patch(
                "/api/v1/grievances/CIP-DEMO-2026-0042/priority",
                headers={"X-CSRF-Token": csrf_auditor},
                json={
                    "new_priority": "P1",
                    "reason": "Readonly auditor must be denied priority mutations.",
                    "expected_version": 1,
                },
            ).status_code
            == 403
        )
        assert (
            tc.post(
                "/api/v1/grievances/CIP-DEMO-2026-0042/workflow/tasks",
                headers={"X-CSRF-Token": csrf_auditor},
                json={
                    "workflow_stage_id": "STAGE_TRIAGE",
                    "title": "Readonly auditor cannot create workflow tasks",
                    "priority": "MEDIUM",
                },
            ).status_code
            == 403
        )
        assert (
            tc.post(
                "/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages",
                headers={"X-CSRF-Token": csrf_auditor},
                json={
                    "message_kind": "STATUS_UPDATE",
                    "channel": "INTERNAL_PORTAL",
                    "language": "en",
                    "template_id": "TPL_STATUS_UPDATE",
                    "template_variables": {
                        "case_reference": "CIP-DEMO-2026-0042",
                        "citizen_name": "Complainant",
                        "case_status": "IN_REVIEW",
                        "update_summary": "Denied test",
                    },
                    "idempotency_key": "auditor-denied-001",
                },
            ).status_code
            == 403
        )


def test_b10a_fresh_fictional_case_full_lifecycle_postgres16() -> None:
    pg_url = os.environ.get("CIPHER_INTEGRATION_DATABASE_URL")
    if not pg_url:
        pytest.skip("CIPHER_INTEGRATION_DATABASE_URL not configured")

    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="postgres",
        database_url=pg_url,
        seed_demo_on_startup=True,
        comm_provider_mode="local_test",
    )
    app = create_app(settings)
    case_id = "CIP-FICT-2026-B10A-PG"
    item, intake = _build_fictional_b10a_case(case_id)

    with TestClient(app) as tc:
        db = app.state.db_manager
        with db.session_factory() as s:
            # Clean any leftover from an interrupted run
            for child_model in (
                CaseAuditEntryModel,
                CaseCommunicationDeliveryAttemptModel,
                CaseCommunicationMessageModel,
                CaseCitizenContactProfileModel,
                CaseInvestigationNoteModel,
                CaseInvestigationTaskModel,
                CaseWorkflowStateModel,
                CaseSlaEscalationModel,
                CaseSlaEventModel,
                CaseSlaRecordModel,
                CaseLocationRecordModel,
                PriorityOverrideLogModel,
            ):
                s.execute(delete(child_model).where(child_model.grievance_id == case_id))
            s.execute(delete(GrievanceModel).where(GrievanceModel.grievance_id == case_id))
            s.commit()

            s.add(
                GrievanceModel(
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
                    classification_status=item.classification_status,
                    config_id=item.config_id,
                    config_version=item.config_version,
                    workflow_stage_id=item.workflow_stage_id,
                    dynamic_fields_json=dict(item.dynamic_fields),
                    sla_state=item.sla_state,
                    sla_remaining_hours=item.sla_remaining_hours,
                    submitted_at=item.submitted_at,
                    classified_at=item.classified_at,
                    updated_at=item.updated_at,
                    version=item.version,
                    is_demo=True,
                    demo_provenance=item.demo_provenance,
                )
            )
            s.flush()
            s.add(
                GrievanceIntakeRecordModel(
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
            )
            for evt in item.timeline:
                s.add(
                    CaseTimelineEventModel(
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
                )
            for lce in item.lifecycle_events:
                s.add(
                    GrievanceLifecycleEventModel(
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
                )
            s.commit()

        try:
            csrf = _login(tc, "DEV_DISTRICT_ADMIN")

            # Priority P2 + risk check in PostgreSQL
            pr = tc.patch(
                f"/api/v1/grievances/{case_id}/priority",
                headers={"X-CSRF-Token": csrf},
                json={
                    "new_priority": "P2",
                    "reason": "PG lifecycle test upgrading fixture to P2.",
                    "expected_version": 1,
                },
            )
            assert pr.status_code == 200, pr.text

            # Stale version 409 rollback preserves DB version == 2
            conflict = tc.patch(
                f"/api/v1/grievances/{case_id}/status",
                headers={"X-CSRF-Token": csrf},
                json={
                    "new_status": "RESOLVED",
                    "reason": "Stale version must roll back cleanly.",
                    "expected_version": 1,
                },
            )
            assert conflict.status_code == 409
            with db.session_factory() as s:
                row = s.scalar(
                    select(GrievanceModel).where(GrievanceModel.grievance_id == case_id)
                )
                assert row is not None and row.version == 2 and row.status == "IN_REVIEW"

            # Status RESOLVED -> COMPLETED & REOPENED -> ON_TRACK in PostgreSQL
            resolved = tc.patch(
                f"/api/v1/grievances/{case_id}/status",
                headers={"X-CSRF-Token": csrf},
                json={
                    "new_status": "RESOLVED",
                    "reason": "Resolve fixture case to verify PG sla_state COMPLETED sync.",
                    "expected_version": 2,
                },
            )
            assert resolved.status_code == 200, resolved.text
            assert resolved.json()["grievance"]["sla_state"] == "COMPLETED"

            reopened = tc.patch(
                f"/api/v1/grievances/{case_id}/status",
                headers={"X-CSRF-Token": csrf},
                json={
                    "new_status": "REOPENED",
                    "reason": "Reopen fixture case to verify PG sla_state ON_TRACK reset.",
                    "expected_version": resolved.json()["grievance"]["version"],
                },
            )
            assert reopened.status_code == 200, reopen_resp_err(reopened)
            assert reopened.json()["grievance"]["sla_state"] == "ON_TRACK"

            # Analytics + PDF export + hash-chained audit verification
            an = tc.get(f"/api/v1/grievances/{case_id}/analytics")
            assert an.status_code == 200, an.text
            risks = {r["indicator_code"]: r for r in an.json()["risk_indicators"]}
            assert risks["RISK_EMERGENCY_PRIORITY"]["triggered"] is True
            assert risks["RISK_REOPENED_CASE"]["triggered"] is True

            pdf_res = tc.post(
                f"/api/v1/grievances/{case_id}/reports/pdf",
                headers={"X-CSRF-Token": csrf},
                json={"report_type": "CASE_SUMMARY", "redaction_profile": "CITIZEN_SAFE"},
            )
            assert pdf_res.status_code == 200, pdf_res.text

            audit = tc.get(f"/api/v1/grievances/{case_id}/audit", params={"page_size": 100})
            assert audit.status_code == 200, audit.text
            assert audit.json()["chain_verified"] is True
        finally:
            with db.session_factory() as s:
                s.execute(
                    delete(AuditLogModel).where(
                        AuditLogModel.target_resource.like(f"%{case_id}%")
                    )
                )
                for child_model in (
                    CaseAuditEntryModel,
                    CaseCommunicationDeliveryAttemptModel,
                    CaseCommunicationMessageModel,
                    CaseCitizenContactProfileModel,
                    CaseInvestigationNoteModel,
                    CaseInvestigationTaskModel,
                    CaseWorkflowStateModel,
                    CaseSlaEscalationModel,
                    CaseSlaEventModel,
                    CaseSlaRecordModel,
                    CaseLocationRecordModel,
                    PriorityOverrideLogModel,
                ):
                    s.execute(delete(child_model).where(child_model.grievance_id == case_id))
                s.execute(delete(GrievanceModel).where(GrievanceModel.grievance_id == case_id))
                s.commit()


def reopen_resp_err(resp) -> str:
    return resp.text
