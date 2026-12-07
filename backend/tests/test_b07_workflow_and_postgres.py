from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from app.core.config import Settings
from app.main import create_app
from app.models.grievance import (
    CaseCoordinationRequestModel,
    CaseInvestigationNoteModel,
    CaseInvestigationTaskModel,
    CaseRecommendationReviewModel,
    CaseResolutionProposalModel,
    CaseWorkflowStateModel,
    GrievanceLifecycleEventModel,
    GrievanceModel,
)
from app.services.workflow_engine import InvestigationWorkflowEngine


def _login(client: TestClient, persona_id: str) -> str:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200, res.text
    token = res.json().get("csrf_token")
    assert token
    return str(token)


def test_b07_workflow_engine_resolution_and_generic_fallback() -> None:
    settings = Settings()
    engine = InvestigationWorkflowEngine(
        settings.shared_configs_dir / "workflows" / "investigation_workflows.v1.json"
    )
    cyber_fin = engine.resolve_workflow(
        domain_id="CYBERCRIME", category_id="CYBER_FINANCIAL_FRAUD"
    )
    assert cyber_fin.workflow_id == "WF-DEMO-CYBER-FIN-FRAUD"
    assert cyber_fin.workflow_provenance == "DEMONSTRATION"

    women = engine.resolve_workflow(domain_id="WOMEN_SAFETY", category_id="WS_HARASSMENT")
    assert women.workflow_id == "WF-DEMO-WOMEN-SAFETY"

    fallback = engine.resolve_workflow(
        domain_id="UNKNOWN_DOMAIN", category_id="UNKNOWN_CATEGORY"
    )
    assert fallback.workflow_id == "WF-DEMO-GENERIC-FALLBACK"


def test_b07_stage_transitions_checkpoints_tasks_notes_recommendations(
    client: TestClient,
) -> None:
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0042/workflow").status_code == 401

    csrf_admin = _login(client, "DEV_CYBER_ADMIN")
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0084/workflow").status_code == 404

    wf_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/workflow")
    assert wf_res.status_code == 200, wf_res.text
    assert "no-store" in wf_res.headers["cache-control"]
    wf = wf_res.json()
    assert wf["workflow_id"] == "WF-DEMO-CYBER-FIN-FRAUD"
    assert wf["workflow_provenance"] == "DEMONSTRATION"
    assert wf["is_verified_official_procedure"] is False
    assert any(
        s["stage_id"] == "STAGE_NODAL_FREEZE" and s["is_active_condition"]
        for s in wf["stages"]
    )
    assert len(wf["recommendations"]) >= 1
    for rec in wf["recommendations"]:
        assert rec["confidence"] is None
        assert rec["human_review_required"] is True

    # Invalid stage transition rejected (422)
    bad_trans = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/workflow/transition",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "target_stage_id": "STAGE_RESOLUTION",
            "reason": "Attempting to skip directly to resolution stage.",
            "expected_record_version": wf["record_version"],
        },
    )
    assert bad_trans.status_code == 422

    current_stage = next(s for s in wf["stages"] if s["is_current"])
    allowed_next = current_stage["allowed_next_stages"]
    assert allowed_next

    required_open = [
        t
        for t in wf["tasks"]
        if t["workflow_stage_id"] == wf["current_stage_id"]
        and t["is_required"]
        and t["status"] != "COMPLETED"
    ]
    if required_open:
        blocked = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/workflow/transition",
            headers={"X-CSRF-Token": csrf_admin},
            json={
                "target_stage_id": allowed_next[0],
                "reason": "Trying to advance before completing required tasks.",
                "expected_record_version": wf["record_version"],
            },
        )
        assert blocked.status_code == 422

        for t in required_open:
            upd = client.patch(
                f"/api/v1/grievances/CIP-DEMO-2026-0042/workflow/tasks/{t['task_id']}",
                headers={"X-CSRF-Token": csrf_admin},
                json={
                    "status": "COMPLETED",
                    "completion_notes": "Verified required intake evidence and bank details.",
                    "expected_record_version": t["record_version"],
                },
            )
            assert upd.status_code == 200, upd.text
            wf = upd.json()

    # Advance stage cleanly
    adv = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/workflow/transition",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "target_stage_id": allowed_next[0],
            "reason": "All required stage tasks verified and completed.",
            "expected_record_version": wf["record_version"],
        },
    )
    assert adv.status_code == 200, adv.text
    wf = adv.json()
    assert wf["current_stage_id"] == allowed_next[0]
    assert wf["progress_pct"] > 0

    # Stale version conflict returns 409
    next_stage = next(s for s in wf["stages"] if s["is_current"])
    stale = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/workflow/transition",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "target_stage_id": next_stage["allowed_next_stages"][0],
            "reason": "Stale version check for optimistic locking.",
            "expected_record_version": wf["record_version"] - 1,
        },
    )
    assert stale.status_code == 409

    # Create two tasks with dependency; verify dependency enforcement + non-destructive cancel
    t1_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/workflow/tasks",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "workflow_stage_id": wf["current_stage_id"],
            "title": "Collect bank nodal acknowledgement",
            "description": "Obtain reference ID from bank nodal desk.",
            "is_required": False,
        },
    )
    assert t1_res.status_code == 200, t1_res.text
    t1 = next(
        t for t in t1_res.json()["tasks"] if t["title"] == "Collect bank nodal acknowledgement"
    )

    t2_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/workflow/tasks",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "workflow_stage_id": wf["current_stage_id"],
            "title": "Verify lien hold confirmation",
            "description": "Confirm lien amount with bank.",
            "is_required": False,
            "depends_on_task_ids": [t1["task_id"]],
        },
    )
    assert t2_res.status_code == 200, t2_res.text
    t2 = next(
        t for t in t2_res.json()["tasks"] if t["title"] == "Verify lien hold confirmation"
    )

    dep_fail = client.patch(
        f"/api/v1/grievances/CIP-DEMO-2026-0042/workflow/tasks/{t2['task_id']}",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "status": "COMPLETED",
            "completion_notes": "Premature completion attempt.",
            "expected_record_version": t2["record_version"],
        },
    )
    assert dep_fail.status_code == 422

    cancel_res = client.patch(
        f"/api/v1/grievances/CIP-DEMO-2026-0042/workflow/tasks/{t2['task_id']}",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "status": "CANCELLED",
            "cancelled_reason": "Superseded by consolidated nodal verification.",
            "expected_record_version": t2["record_version"],
        },
    )
    assert cancel_res.status_code == 200, cancel_res.text
    cancelled_t2 = next(t for t in cancel_res.json()["tasks"] if t["task_id"] == t2["task_id"])
    assert cancelled_t2["status"] == "CANCELLED"

    # Notes: create + append-only revision history
    note_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/workflow/notes",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "note_type": "OBSERVATION",
            "visibility": "SUPERVISOR_ONLY",
            "body": "Initial supervisory review confirms merchant account mismatch.",
        },
    )
    assert note_res.status_code == 200, note_res.text
    created_note = note_res.json()["notes"][0]

    rev_res = client.patch(
        f"/api/v1/grievances/CIP-DEMO-2026-0042/workflow/notes/{created_note['note_id']}",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "body": "Updated observation: nodal bank confirmed temporary hold on beneficiary.",
            "expected_record_version": created_note["record_version"],
        },
    )
    assert rev_res.status_code == 200, rev_res.text
    revised_note = next(
        n for n in rev_res.json()["notes"] if n["note_id"] == created_note["note_id"]
    )
    assert revised_note["revision_number"] == 2
    assert len(revised_note["revision_history"]) == 1
    assert "merchant account mismatch" in revised_note["revision_history"][0]["body"]

    # Recommendation review persisted (ACCEPTED)
    rec0 = wf["recommendations"][0]
    rec_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/workflow/recommendations/review",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "recommendation_key": rec0["recommendation_key"],
            "suggested_action": rec0["suggested_action"],
            "decision": "ACCEPTED",
            "reason": "Added to active officer checklist for verification.",
        },
    )
    assert rec_res.status_code == 200, rec_res.text
    reviewed_rec = next(
        r
        for r in rec_res.json()["recommendations"]
        if r["recommendation_key"] == rec0["recommendation_key"]
    )
    assert reviewed_rec["review_decision"] == "ACCEPTED"

    # Read-only auditor cannot mutate workflow (403)
    csrf_auditor = _login(client, "DEV_READONLY_AUDITOR")
    auditor_note = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/workflow/notes",
        headers={"X-CSRF-Token": csrf_auditor},
        json={
            "note_type": "INTERNAL",
            "visibility": "INTERNAL_ONLY",
            "body": "Unauthorized auditor note attempt.",
        },
    )
    assert auditor_note.status_code == 403


def test_b07_coordination_info_request_and_resolution_proposal_lifecycle(
    client: TestClient,
) -> None:
    csrf_admin = _login(client, "DEV_CYBER_ADMIN")

    # 1. Coordination request & supervisory approval
    coord_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0043/workflow/coordination",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "request_type": "INTERDEPARTMENTAL_COORDINATION",
            "target_department_id": "DEPT_CYBER_FORENSICS",
            "reason": "Request forensic packet correlation for phishing domain.",
        },
    )
    assert coord_res.status_code == 200, coord_res.text
    req = coord_res.json()["coordination_requests"][0]
    assert req["status"] == "OPEN"

    dec_coord = client.post(
        f"/api/v1/grievances/CIP-DEMO-2026-0043/workflow/coordination/{req['request_id']}/decision",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "decision": "APPROVED",
            "decision_note": "Approved for joint cyber forensics assistance.",
            "expected_record_version": req["record_version"],
        },
    )
    assert dec_coord.status_code == 200, dec_coord.text
    assert dec_coord.json()["coordination_requests"][0]["status"] == "APPROVED"

    # 2. Info request (move SUBMITTED -> IN_REVIEW first per canonical status machine)
    detail_before = client.get("/api/v1/grievances/CIP-DEMO-2026-0043").json()
    if detail_before["status"] == "SUBMITTED":
        to_review = client.patch(
            "/api/v1/grievances/CIP-DEMO-2026-0043/status",
            headers={"X-CSRF-Token": csrf_admin},
            json={
                "new_status": "IN_REVIEW",
                "reason": "Moving submitted case into active officer review.",
                "expected_version": detail_before["version"],
            },
        )
        assert to_review.status_code == 200, to_review.text
        detail_before = to_review.json()["grievance"]

    info_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0043/workflow/info-requests",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "requested_items": "12-digit bank UTR number and SMS alert screenshot",
            "reason": "Need verified bank transaction reference for nodal desk.",
            "expected_grievance_version": detail_before["version"],
        },
    )
    assert info_res.status_code == 200, info_res.text
    notes = info_res.json()["notes"]
    assert any(
        n["note_type"] == "INFO_REQUEST" and "B08_COMMUNICATION_LINKED" in n["body"]
        for n in notes
    )
    comm_after_info = client.get("/api/v1/grievances/CIP-DEMO-2026-0043/communications").json()
    assert any(
        m["message_kind"] == "INFO_REQUEST" and m["linked_info_request_id"]
        for m in comm_after_info["messages"]
    )

    # 3. Resolution proposal + supervisory approval -> RESOLVED with fail-closed training flag
    prop_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0043/workflow/resolutions",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "outcome_category": "SUBSTANTIVE_RESOLUTION",
            "findings_summary": (
                "Fraudulent UPI transaction reversed via bank nodal lien hold."
            ),
            "action_taken": "Coordinated with nodal bank desk and verified reversal UTR.",
            "evidence_ids": [],
        },
    )
    assert prop_res.status_code == 200, prop_res.text
    proposal = prop_res.json()["resolution_proposals"][0]
    assert proposal["status"] == "PROPOSED"

    detail = client.get("/api/v1/grievances/CIP-DEMO-2026-0043").json()
    if detail["status"] == "CLARIFICATION_REQUESTED":
        back_res = client.patch(
            "/api/v1/grievances/CIP-DEMO-2026-0043/status",
            headers={"X-CSRF-Token": csrf_admin},
            json={
                "new_status": "IN_REVIEW",
                "reason": "Clarification details verified for resolution review.",
                "expected_version": detail["version"],
            },
        )
        assert back_res.status_code == 200, back_res.text
        detail = back_res.json()["grievance"]

    approve_res = client.post(
        f"/api/v1/grievances/CIP-DEMO-2026-0043/workflow/resolutions/{proposal['proposal_id']}/decision",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "decision": "APPROVED",
            "review_note": "Supervisory sign-off completed for substantive resolution.",
            "expected_record_version": proposal["record_version"],
            "expected_grievance_version": detail["version"],
        },
    )
    assert approve_res.status_code == 200, approve_res.text
    approved_prop = approve_res.json()["resolution_proposals"][0]
    assert approved_prop["status"] == "APPROVED"

    detail_after = client.get("/api/v1/grievances/CIP-DEMO-2026-0043").json()
    assert detail_after["status"] == "RESOLVED"

    lc_events = client.get("/api/v1/grievances/CIP-DEMO-2026-0043/lifecycle").json()["events"]
    assert all(ev["is_training_eligible"] is False for ev in lc_events)


def test_b07_postgres_transactional_workflow_persistence_and_cleanup() -> None:
    pg_url = os.environ.get("CIPHER_INTEGRATION_DATABASE_URL")
    if not pg_url:
        pytest.skip("CIPHER_INTEGRATION_DATABASE_URL not configured")

    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="postgres",
        database_url=pg_url,
        seed_demo_on_startup=True,
    )
    case_id = "CIP-DEMO-2026-0042"
    app1 = create_app(settings)
    orig_status = "IN_REVIEW"
    orig_stage = "STAGE_INTAKE"
    orig_version = 1

    with TestClient(app1) as client1:
        db = app1.state.db_manager
        with db.session_factory() as s:
            row = s.execute(
                select(GrievanceModel).where(GrievanceModel.grievance_id == case_id)
            ).scalar_one()
            orig_status = row.status
            orig_stage = row.workflow_stage_id
            orig_version = row.version

        try:
            csrf = _login(client1, "DEV_CYBER_ADMIN")
            wf = client1.get(f"/api/v1/grievances/{case_id}/workflow").json()
            assert wf["workflow_id"] == "WF-DEMO-CYBER-FIN-FRAUD"

            t_res = client1.post(
                f"/api/v1/grievances/{case_id}/workflow/tasks",
                headers={"X-CSRF-Token": csrf},
                json={
                    "workflow_stage_id": wf["current_stage_id"],
                    "title": "PG persistent task check",
                    "description": "Verify Postgres durability across restarts.",
                    "is_required": False,
                },
            )
            assert t_res.status_code == 200, t_res.text

            n_res = client1.post(
                f"/api/v1/grievances/{case_id}/workflow/notes",
                headers={"X-CSRF-Token": csrf},
                json={
                    "note_type": "OBSERVATION",
                    "visibility": "INTERNAL_ONLY",
                    "body": "PG persistent investigation note body.",
                },
            )
            assert n_res.status_code == 200, n_res.text

            rec0 = wf["recommendations"][0]
            r_res = client1.post(
                f"/api/v1/grievances/{case_id}/workflow/recommendations/review",
                headers={"X-CSRF-Token": csrf},
                json={
                    "recommendation_key": rec0["recommendation_key"],
                    "suggested_action": rec0["suggested_action"],
                    "decision": "ACCEPTED",
                    "reason": "PG persisted recommendation review verified.",
                },
            )
            assert r_res.status_code == 200, r_res.text

            c_res = client1.post(
                f"/api/v1/grievances/{case_id}/workflow/coordination",
                headers={"X-CSRF-Token": csrf},
                json={
                    "request_type": "REASSIGNMENT_REQUEST",
                    "target_department_id": "DEPT_CYBER_CELL",
                    "reason": "PG persisted reassignment request for verification.",
                },
            )
            assert c_res.status_code == 200, c_res.text

            p_res = client1.post(
                f"/api/v1/grievances/{case_id}/workflow/resolutions",
                headers={"X-CSRF-Token": csrf},
                json={
                    "outcome_category": "ADMINISTRATIVE_DISPOSAL",
                    "findings_summary": (
                        "PG persisted administrative disposal proposal verified."
                    ),
                    "action_taken": "Recorded verification details for supervisor review.",
                    "evidence_ids": [],
                },
            )
            assert p_res.status_code == 200, p_res.text

            app2 = create_app(settings)
            with TestClient(app2) as client2:
                _login(client2, "DEV_CYBER_ADMIN")
                wf2 = client2.get(f"/api/v1/grievances/{case_id}/workflow").json()
                assert any(t["title"] == "PG persistent task check" for t in wf2["tasks"])
                assert any(
                    "PG persistent investigation note body." in n["body"] for n in wf2["notes"]
                )
                assert any(
                    r["recommendation_key"] == rec0["recommendation_key"]
                    and r["review_decision"] == "ACCEPTED"
                    for r in wf2["recommendations"]
                )
                assert any(
                    c["reason"] == "PG persisted reassignment request for verification."
                    for c in wf2["coordination_requests"]
                )
                assert any(
                    p["findings_summary"]
                    == "PG persisted administrative disposal proposal verified."
                    for p in wf2["resolution_proposals"]
                )

            with db.session_factory() as s:
                eligible_rows = (
                    s.execute(
                        select(GrievanceLifecycleEventModel).where(
                            GrievanceLifecycleEventModel.grievance_id == case_id,
                            GrievanceLifecycleEventModel.is_training_eligible.is_(True),
                        )
                    )
                    .scalars()
                    .all()
                )
                assert eligible_rows == []
        finally:
            with db.session_factory() as s:
                s.execute(
                    delete(CaseResolutionProposalModel).where(
                        CaseResolutionProposalModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(CaseCoordinationRequestModel).where(
                        CaseCoordinationRequestModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(CaseRecommendationReviewModel).where(
                        CaseRecommendationReviewModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(CaseInvestigationNoteModel).where(
                        CaseInvestigationNoteModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(CaseInvestigationTaskModel).where(
                        CaseInvestigationTaskModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(CaseWorkflowStateModel).where(
                        CaseWorkflowStateModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(GrievanceLifecycleEventModel).where(
                        GrievanceLifecycleEventModel.grievance_id == case_id,
                        GrievanceLifecycleEventModel.event_kind.in_(
                            [
                                "WORKFLOW_INITIALIZED",
                                "WORKFLOW_STAGE_TRANSITIONED",
                                "RESOLUTION_PROPOSED",
                                "RESOLUTION_APPROVED",
                                "RESOLUTION_REJECTED",
                            ]
                        ),
                    )
                )
                s.execute(
                    update(GrievanceModel)
                    .where(GrievanceModel.grievance_id == case_id)
                    .values(
                        status=orig_status,
                        workflow_stage_id=orig_stage,
                        version=orig_version,
                    )
                )
                s.commit()
