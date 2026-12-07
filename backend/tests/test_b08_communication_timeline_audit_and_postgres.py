from __future__ import annotations

import hashlib
import hmac
import json
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from app.core.config import Settings
from app.main import create_app
from app.models.grievance import (
    CaseAuditEntryModel,
    CaseCitizenContactProfileModel,
    CaseCommunicationDeliveryAttemptModel,
    CaseCommunicationMessageModel,
    CaseInvestigationNoteModel,
    CaseTimelineEventModel,
    GrievanceLifecycleEventModel,
    GrievanceModel,
)


def _login(client: TestClient, persona_id: str) -> str:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200, res.text
    token = res.json().get("csrf_token")
    assert token
    return str(token)


def _sign(secret: str, raw_body: bytes) -> str:
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def _custom_client(
    *,
    comm_provider_mode: str = "disabled",
    webhook_secret: str | None = None,
    portal_secret: str | None = None,
    max_retries: int = 3,
) -> TestClient:
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="memory",
        seed_demo_on_startup=False,
        comm_provider_mode=comm_provider_mode,  # type: ignore[arg-type]
        comm_webhook_hmac_secret=webhook_secret,
        comm_citizen_portal_hmac_secret=portal_secret,
        comm_max_delivery_retries=max_retries,
    )
    return TestClient(create_app(settings))


def test_b08_contact_permissions_masking_templates_and_security(
    client: TestClient,
) -> None:
    # Unauthenticated access rejected
    assert (
        client.get("/api/v1/grievances/CIP-DEMO-2026-0042/communications").status_code == 401
    )

    csrf_admin = _login(client, "DEV_CYBER_ADMIN")

    # Restricted case isolation (DEV_CYBER_ADMIN lacks women-safety clearance)
    assert (
        client.get("/api/v1/grievances/CIP-DEMO-2026-0084/communications").status_code == 404
    )

    # Contact profile masking & unconfigured external providers (UNAVAILABLE)
    ws = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/communications")
    assert ws.status_code == 200, ws.text
    assert "no-store" in ws.headers["cache-control"]
    body = ws.json()
    profile = body["contact_profile"]
    assert profile["is_identity_masked"] is True
    assert profile["phone_authorized"] is None
    assert profile["email_authorized"] is None

    by_chan = {p["channel"]: p for p in body["provider_statuses"]}
    assert by_chan["INTERNAL_PORTAL"]["available"] is True
    assert by_chan["EMAIL"]["available"] is False
    assert by_chan["EMAIL"]["mode"] == "UNCONFIGURED"
    assert by_chan["SMS"]["available"] is False

    # Template injection rejection (422)
    inj = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "message_kind": "INFO_REQUEST",
            "channel": "INTERNAL_PORTAL",
            "language": "en",
            "template_id": "TPL_INFO_REQUEST",
            "template_variables": {
                "case_reference": "CIP-DEMO-2026-0042",
                "citizen_name": "{{7*7}}",
                "requested_items": "Bank UTR",
                "response_deadline": "2026-12-15",
            },
            "idempotency_key": "idem_inj_check_001",
        },
    )
    assert inj.status_code == 422

    # Valid multilingual Marathi template renders safely & persists
    mr_msg = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "message_kind": "INFO_REQUEST",
            "channel": "INTERNAL_PORTAL",
            "language": "mr",
            "template_id": "TPL_INFO_REQUEST",
            "template_variables": {
                "case_reference": "CIP-DEMO-2026-0042",
                "citizen_name": "Citizen",
                "requested_items": "UTR क्रमांक",
                "response_deadline": "2026-12-15",
            },
            "idempotency_key": "idem_mr_template_001",
        },
    )
    assert mr_msg.status_code == 200, mr_msg.text
    msg0 = mr_msg.json()["messages"][0]
    assert msg0["delivery_status"] == "SENT"
    assert msg0["translation_provenance"] == "AUTHORED_MULTILINGUAL_TEMPLATE"
    assert msg0["is_citizen_visible"] is True

    # Duplicate idempotency key returns existing message without creating duplicate
    dup_msg = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "message_kind": "INFO_REQUEST",
            "channel": "INTERNAL_PORTAL",
            "language": "mr",
            "template_id": "TPL_INFO_REQUEST",
            "template_variables": {
                "case_reference": "CIP-DEMO-2026-0042",
                "citizen_name": "Citizen",
                "requested_items": "UTR क्रमांक",
                "response_deadline": "2026-12-15",
            },
            "idempotency_key": "idem_mr_template_001",
        },
    )
    assert dup_msg.status_code == 200
    assert len(dup_msg.json()["messages"]) == 1

    # Translation review required on custom translated citizen-facing message
    unrev = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "message_kind": "OFFICER_REPLY",
            "channel": "INTERNAL_PORTAL",
            "language": "en",
            "subject": "Status verification note",
            "body": "Please confirm receipt.",
            "translated_body": "कृपया पावतीची पुष्टी करा.",
            "translation_language": "mr",
            "translation_reviewed": False,
            "idempotency_key": "idem_unreviewed_trans_001",
        },
    )
    assert unrev.status_code == 422

    # Unconfigured external channel records UNAVAILABLE (never fake SENT/DELIVERED)
    prefs = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/contact-preferences",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "allow_sms_messages": True,
            "reason": "Enable SMS permission to verify unconfigured provider state.",
            "expected_record_version": profile["record_version"],
        },
    )
    assert prefs.status_code == 200, prefs.text

    # Stale contact profile version -> 409
    stale_prefs = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/contact-preferences",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "allow_email_messages": False,
            "reason": "Stale version test.",
            "expected_record_version": profile["record_version"],
        },
    )
    assert stale_prefs.status_code == 409

    sms_unavail = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "message_kind": "STATUS_UPDATE",
            "channel": "SMS",
            "language": "en",
            "subject": "Case update notification",
            "body": "Your grievance status was updated to IN_REVIEW.",
            "idempotency_key": "idem_sms_unavail_001",
        },
    )
    assert sms_unavail.status_code == 200, sms_unavail.text
    sms_rec = sms_unavail.json()["messages"][-1]
    assert sms_rec["delivery_status"] == "UNAVAILABLE"
    assert sms_rec["delivery_mode_label"] == "UNCONFIGURED"

    # Internal draft is excluded from CITIZEN_SAFE consolidated timeline
    draft_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "message_kind": "INTERNAL_DRAFT",
            "save_as_draft": True,
            "send_immediately": False,
            "channel": "INTERNAL_PORTAL",
            "language": "en",
            "subject": "Internal officer draft only",
            "body": "Internal verification note not ready for citizen.",
            "idempotency_key": "idem_internal_draft_001",
        },
    )
    assert draft_res.status_code == 200
    assert draft_res.json()["messages"][-1]["is_citizen_visible"] is False

    tl_officer = client.get(
        "/api/v1/grievances/CIP-DEMO-2026-0042/timeline/consolidated",
        params={"visibility_scope": "OFFICER_INTERNAL", "page": 1, "page_size": 50},
    ).json()
    tl_citizen = client.get(
        "/api/v1/grievances/CIP-DEMO-2026-0042/timeline/consolidated",
        params={"visibility_scope": "CITIZEN_SAFE", "page": 1, "page_size": 50},
    ).json()
    assert tl_citizen["total"] < tl_officer["total"]
    assert all(ev["is_internal_only"] is False for ev in tl_citizen["items"])

    # Read-only auditor cannot mutate communications (403)
    csrf_auditor = _login(client, "DEV_READONLY_AUDITOR")
    aud_msg = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages",
        headers={"X-CSRF-Token": csrf_auditor},
        json={
            "message_kind": "OFFICER_REPLY",
            "channel": "INTERNAL_PORTAL",
            "language": "en",
            "subject": "Unauthorized attempt",
            "body": "Auditor should not send.",
            "idempotency_key": "idem_auditor_403",
        },
    )
    assert aud_msg.status_code == 403

    # Audit history hash chain verified & excludes secrets/raw message body
    aud = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/audit").json()
    assert aud["chain_verified"] is True
    assert aud["total"] >= 3
    for entry in aud["items"]:
        assert "original_body" not in entry["updated_value"]
        assert "password" not in entry["updated_value"]


def test_b08_simulated_provider_retry_limits_hmac_ack_and_citizen_portal() -> None:
    webhook_secret = "test-webhook-hmac-secret-001"
    portal_secret = "test-portal-hmac-secret-001"
    with _custom_client(
        comm_provider_mode="local_test",
        webhook_secret=webhook_secret,
        portal_secret=portal_secret,
        max_retries=2,
    ) as client:
        csrf_admin = _login(client, "DEV_CYBER_ADMIN")
        ws = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/communications").json()
        prof = ws["contact_profile"]
        client.patch(
            "/api/v1/grievances/CIP-DEMO-2026-0042/communications/contact-preferences",
            headers={"X-CSRF-Token": csrf_admin},
            json={
                "allow_email_messages": True,
                "reason": "Enable email for simulator dispatch check.",
                "expected_record_version": prof["record_version"],
            },
        )

        # Simulated email dispatch -> QUEUED + is_simulated=True
        email_res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages",
            headers={"X-CSRF-Token": csrf_admin},
            json={
                "message_kind": "STATUS_UPDATE",
                "channel": "EMAIL",
                "language": "en",
                "subject": "Simulated email notice",
                "body": "Simulated update via local test provider.",
                "idempotency_key": "idem_sim_email_001",
            },
        )
        assert email_res.status_code == 200, email_res.text
        sim_msg = email_res.json()["messages"][0]
        assert sim_msg["delivery_status"] == "QUEUED"
        assert sim_msg["is_simulated"] is True
        assert sim_msg["provider_name"] == "LOCAL_TEST_SIMULATOR"

        # Retry up to max_retries=2 then reject 3rd retry (422)
        r1 = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages/{sim_msg['message_id']}/retry",
            headers={"X-CSRF-Token": csrf_admin},
            json={
                "reason": "Retry delivery attempt 1.",
                "expected_record_version": sim_msg["record_version"],
            },
        )
        assert r1.status_code == 200
        m1 = r1.json()["messages"][0]
        r2 = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages/{m1['message_id']}/retry",
            headers={"X-CSRF-Token": csrf_admin},
            json={
                "reason": "Retry delivery attempt 2.",
                "expected_record_version": m1["record_version"],
            },
        )
        assert r2.status_code == 200
        m2 = r2.json()["messages"][0]
        r3 = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages/{m2['message_id']}/retry",
            headers={"X-CSRF-Token": csrf_admin},
            json={
                "reason": "Exceeding retry limit.",
                "expected_record_version": m2["record_version"],
            },
        )
        assert r3.status_code == 422

        # Forged provider ack rejected (403)
        ack_payload = {
            "provider_name": "LOCAL_TEST_SIMULATOR",
            "provider_message_ref": m2["provider_message_ref"],
            "delivery_status": "DELIVERED",
        }
        ack_bytes = json.dumps(ack_payload).encode("utf-8")
        forged_ack = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages/{m2['message_id']}/ack",
            content=ack_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Cipher-Webhook-Signature": "sha256=deadbeef",
            },
        )
        assert forged_ack.status_code == 403

        # Valid signed provider ack promotes to DELIVERED
        valid_ack = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages/{m2['message_id']}/ack",
            content=ack_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Cipher-Webhook-Signature": _sign(webhook_secret, ack_bytes),
            },
        )
        assert valid_ack.status_code == 200, valid_ack.text
        assert valid_ack.json()["delivery_status"] == "DELIVERED"

        # Citizen portal ownership mismatch rejected (403)
        bad_citizen = {
            "citizen_identifier": "WRONG-CITIZEN-999",
            "response_kind": "CITIZEN_MESSAGE",
            "language": "en",
            "subject": "Reply attempt",
            "body": "Trying to reply to another citizen case.",
            "attachment_evidence_ids": [],
            "idempotency_key": "idem_cit_bad_001",
        }
        bad_bytes = json.dumps(bad_citizen).encode("utf-8")
        bad_c_res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/communications/citizen-response",
            content=bad_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Cipher-Portal-Signature": _sign(portal_secret, bad_bytes),
            },
        )
        assert bad_c_res.status_code == 403

        # Authorized owner citizen reply + officer review
        ok_citizen = {
            "citizen_identifier": prof["citizen_identifier"],
            "response_kind": "CITIZEN_MESSAGE",
            "language": "en",
            "subject": "Provided UTR reference",
            "body": "Here is the 12-digit UTR requested by officer.",
            "attachment_evidence_ids": [],
            "idempotency_key": "idem_cit_ok_001",
        }
        ok_bytes = json.dumps(ok_citizen).encode("utf-8")
        ok_c_res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/communications/citizen-response",
            content=ok_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Cipher-Portal-Signature": _sign(portal_secret, ok_bytes),
            },
        )
        assert ok_c_res.status_code == 200, ok_c_res.text
        c_msg = ok_c_res.json()
        assert c_msg["review_status"] == "PENDING_REVIEW"

        rev = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages/{c_msg['message_id']}/review",
            headers={"X-CSRF-Token": csrf_admin},
            json={
                "decision": "ACCEPTED",
                "review_note": "Citizen UTR accepted by reviewing officer.",
                "resume_investigation": False,
                "expected_message_version": c_msg["record_version"],
            },
        )
        assert rev.status_code == 200, rev.text
        reviewed = next(
            m for m in rev.json()["messages"] if m["message_id"] == c_msg["message_id"]
        )
        assert reviewed["review_status"] == "ACCEPTED"


def test_b08_unconfigured_webhooks_fail_closed_503(client: TestClient) -> None:
    payload = json.dumps(
        {
            "provider_name": "TEST",
            "provider_message_ref": "ref_1",
            "delivery_status": "DELIVERED",
        }
    ).encode("utf-8")
    res_ack = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/messages/msg_1/ack",
        content=payload,
        headers={"Content-Type": "application/json"},
    )
    assert res_ack.status_code == 503

    cit_payload = json.dumps(
        {
            "citizen_identifier": "CIT-1",
            "response_kind": "CITIZEN_MESSAGE",
            "language": "en",
            "subject": "Subj",
            "body": "Body text",
            "attachment_evidence_ids": [],
            "idempotency_key": "idem_503_cit",
        }
    ).encode("utf-8")
    res_cit = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/communications/citizen-response",
        content=cit_payload,
        headers={"Content-Type": "application/json"},
    )
    assert res_cit.status_code == 503


def test_b08_postgres_transactional_communication_timeline_audit_and_cleanup() -> None:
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
            res = client1.post(
                f"/api/v1/grievances/{case_id}/communications/messages",
                headers={"X-CSRF-Token": csrf},
                json={
                    "message_kind": "OFFICER_REPLY",
                    "channel": "INTERNAL_PORTAL",
                    "language": "hi",
                    "subject": "PG persistent portal reply",
                    "body": "कृपया संदर्भ संख्या साझा करें।",
                    "idempotency_key": "pg_b08_persist_001",
                },
            )
            assert res.status_code == 200, res.text

            # Verify durability across fresh app instance against PostgreSQL 16
            app2 = create_app(settings)
            with TestClient(app2) as client2:
                _login(client2, "DEV_CYBER_ADMIN")
                ws2 = client2.get(f"/api/v1/grievances/{case_id}/communications").json()
                assert any(
                    m["idempotency_key"] == "pg_b08_persist_001"
                    and m["delivery_status"] == "SENT"
                    for m in ws2["messages"]
                )
                tl2 = client2.get(
                    f"/api/v1/grievances/{case_id}/timeline/consolidated",
                    params={"visibility_scope": "CITIZEN_SAFE"},
                ).json()
                assert any(ev["category"] == "COMMUNICATION" for ev in tl2["items"])
                aud2 = client2.get(f"/api/v1/grievances/{case_id}/audit").json()
                assert aud2["chain_verified"] is True
                assert any(e["event_type"] == "COMMUNICATION_SENT" for e in aud2["items"])

            # Fail-closed training eligibility invariant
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
                    delete(CaseCommunicationDeliveryAttemptModel).where(
                        CaseCommunicationDeliveryAttemptModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(CaseCommunicationMessageModel).where(
                        CaseCommunicationMessageModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(CaseCitizenContactProfileModel).where(
                        CaseCitizenContactProfileModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(CaseAuditEntryModel).where(
                        CaseAuditEntryModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(CaseInvestigationNoteModel).where(
                        CaseInvestigationNoteModel.grievance_id == case_id
                    )
                )
                s.execute(
                    delete(CaseTimelineEventModel).where(
                        CaseTimelineEventModel.grievance_id == case_id,
                        CaseTimelineEventModel.event_type.in_(
                            ["COMMUNICATION_CREATED", "COMMUNICATION_SENT"]
                        ),
                    )
                )
                s.execute(
                    delete(GrievanceLifecycleEventModel).where(
                        GrievanceLifecycleEventModel.grievance_id == case_id,
                        GrievanceLifecycleEventModel.event_kind.in_(
                            ["COMMUNICATION_CREATED", "COMMUNICATION_SENT"]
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
