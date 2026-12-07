"""B05 API contract, RBAC/ABAC isolation, audit, and PostgreSQL 16 integration tests."""

from __future__ import annotations

import os
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.core.database import create_database_manager
from app.main import create_app
from app.models.grievance import (
    AuditLogModel,
    GrievanceRelationshipLinkModel,
    GrievanceRelationshipReviewModel,
)


def _memory_client() -> TestClient:
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="memory",
        seed_demo_on_startup=False,
    )
    return TestClient(create_app(settings))


def _login(client: TestClient, persona_id: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert resp.status_code == 200, resp.text
    return str(resp.json()["csrf_token"])


def test_b05_historical_and_duplicate_api_end_to_end_lifecycle() -> None:
    with _memory_client() as client:
        # Unauthenticated must fail closed
        assert (
            client.get("/api/v1/grievances/CIP-DEMO-2026-0042/historical-cases").status_code
            == 401
        )
        assert (
            client.get("/api/v1/grievances/CIP-DEMO-2026-0042/duplicates").status_code == 401
        )

        csrf = _login(client, "DEV_CYBER_ADMIN")

        # 1. Historical case memory retrieval with private no-store headers
        hist_resp = client.get(
            "/api/v1/grievances/CIP-DEMO-2026-0042/historical-cases",
            params={"jurisdiction_scope": "ALL_AUTHORIZED", "limit": 10},
        )
        assert hist_resp.status_code == 200, hist_resp.text
        assert "no-store" in hist_resp.headers.get("cache-control", "")
        hist_data = hist_resp.json()
        assert hist_data["grievance_id"] == "CIP-DEMO-2026-0042"
        # Restricted cases must never appear in historical matches
        for cand in hist_data["matches"]:
            assert "WOMEN" not in cand["domain_id"]
            assert "CHILD" not in cand["domain_id"]
            assert cand["similarity"]["is_probability_of_correctness"] is False

        # 2. Duplicate candidate detection
        dup_resp = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/duplicates")
        assert dup_resp.status_code == 200, dup_resp.text
        assert "no-store" in dup_resp.headers.get("cache-control", "")
        dup_data = dup_resp.json()
        assert dup_data["availability_status"] == "AVAILABLE"
        assert len(dup_data["candidates"]) >= 1
        target_cand = dup_data["candidates"][0]
        target_id = target_cand["target_grievance_id"]
        src_ver = dup_data["source_grievance_version"]
        tgt_ver = target_cand["target_version"]

        # Snapshot original grievances before review to verify non-mutation
        src_before = client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()
        tgt_before = client.get(f"/api/v1/grievances/{target_id}").json()

        # 3. Missing CSRF rejected
        no_csrf = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/duplicates/review",
            json={
                "source_grievance_id": "CIP-DEMO-2026-0042",
                "target_grievance_id": target_id,
                "target_relationship_type": "CONFIRMED_DUPLICATE",
                "reason": "Same unauthorized UPI merchant debit incident reported twice.",
                "expected_source_version": src_ver,
                "expected_target_version": tgt_ver,
                "expected_link_version": 1,
            },
        )
        assert no_csrf.status_code == 403

        # 4. Confirm duplicate with CSRF
        confirm_resp = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/duplicates/review",
            headers={"X-CSRF-Token": csrf},
            json={
                "source_grievance_id": "CIP-DEMO-2026-0042",
                "target_grievance_id": target_id,
                "target_relationship_type": "CONFIRMED_DUPLICATE",
                "reason": "Same unauthorized UPI merchant debit incident reported twice.",
                "expected_source_version": src_ver,
                "expected_target_version": tgt_ver,
                "expected_link_version": 1,
            },
        )
        assert confirm_resp.status_code == 200, confirm_resp.text
        confirmed = confirm_resp.json()
        assert confirmed["confirmed_duplicate_cluster_size"] == 2
        matched = next(
            c for c in confirmed["candidates"] if c["target_grievance_id"] == target_id
        )
        assert matched["relationship_type"] == "CONFIRMED_DUPLICATE"
        assert matched["link_version"] == 2
        assert len(confirmed["review_history"]) == 1

        # Original grievances remain completely preserved (never merged/closed)
        src_after = client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()
        tgt_after = client.get(f"/api/v1/grievances/{target_id}").json()
        assert src_after["status"] == src_before["status"]
        assert src_after["version"] == src_before["version"]
        assert tgt_after["status"] == tgt_before["status"]
        assert tgt_after["version"] == tgt_before["version"]

        # 5. Stale link version rejected with 409 VERSION_CONFLICT
        stale_resp = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/duplicates/review",
            headers={"X-CSRF-Token": csrf},
            json={
                "source_grievance_id": "CIP-DEMO-2026-0042",
                "target_grievance_id": target_id,
                "target_relationship_type": "DISMISSED",
                "reason": "Attempting stale link transition with version 1.",
                "expected_source_version": src_ver,
                "expected_target_version": tgt_ver,
                "expected_link_version": 1,
            },
        )
        assert stale_resp.status_code == 409

        # 6. Safe human reversal CONFIRMED_DUPLICATE -> RELATED_INCIDENT
        reverse_resp = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/duplicates/review",
            headers={"X-CSRF-Token": csrf},
            json={
                "source_grievance_id": "CIP-DEMO-2026-0042",
                "target_grievance_id": target_id,
                "target_relationship_type": "RELATED_INCIDENT",
                "reason": (
                    "Reversing duplicate confirmation: distinct transactions by same ring."
                ),
                "expected_source_version": src_ver,
                "expected_target_version": tgt_ver,
                "expected_link_version": 2,
            },
        )
        assert reverse_resp.status_code == 200, reverse_resp.text
        reversed_data = reverse_resp.json()
        assert reversed_data["confirmed_duplicate_cluster_size"] == 1
        matched_rev = next(
            c for c in reversed_data["candidates"] if c["target_grievance_id"] == target_id
        )
        assert matched_rev["relationship_type"] == "RELATED_INCIDENT"
        assert matched_rev["review_status"] == "REVERSED"
        assert matched_rev["link_version"] == 3
        assert len(reversed_data["review_history"]) == 2

        # 7. Audit events emitted
        audit_events = [e.event_type for e in client.app.state.audit_log.list_events()]
        assert "HISTORICAL_CASES_ACCESSED" in audit_events
        assert "DUPLICATE_CANDIDATES_ACCESSED" in audit_events
        assert "DUPLICATE_RELATIONSHIP_REVIEWED" in audit_events


def test_b05_readonly_auditor_and_restricted_case_isolation() -> None:
    with _memory_client() as client:
        csrf = _login(client, "DEV_READONLY_AUDITOR")
        # Can read non-restricted duplicates
        dup_resp = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/duplicates")
        assert dup_resp.status_code == 200
        target_cand = dup_resp.json()["candidates"][0]

        # Cannot submit duplicate review (403)
        rev_resp = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/duplicates/review",
            headers={"X-CSRF-Token": csrf},
            json={
                "source_grievance_id": "CIP-DEMO-2026-0042",
                "target_grievance_id": target_cand["target_grievance_id"],
                "target_relationship_type": "DISMISSED",
                "reason": "Read-only auditor must be denied mutation.",
                "expected_source_version": dup_resp.json()["source_grievance_version"],
                "expected_target_version": target_cand["target_version"],
                "expected_link_version": 1,
            },
        )
        assert rev_resp.status_code == 403

        # Cannot access restricted case historical or duplicate endpoints (masked 404/403)
        assert client.get(
            "/api/v1/grievances/CIP-DEMO-2026-0091/historical-cases"
        ).status_code in {403, 404}
        assert client.get("/api/v1/grievances/CIP-DEMO-2026-0091/duplicates").status_code in {
            403,
            404,
        }


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set; skipping live PostgreSQL 16 B05 test.",
)
def test_b05_postgres_transactional_persistence_and_constraints() -> None:
    db_url = os.environ["CIPHER_INTEGRATION_DATABASE_URL"]
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="postgres",
        database_url=db_url,
        seed_demo_on_startup=True,
    )
    db_manager = create_database_manager(settings)
    # Clean any pre-existing B05 link/review rows from prior test runs
    with db_manager.session_factory() as session:
        session.execute(delete(GrievanceRelationshipReviewModel))
        session.execute(delete(GrievanceRelationshipLinkModel))
        session.commit()

    try:
        with TestClient(create_app(settings)) as client:
            csrf = _login(client, "DEV_CYBER_ADMIN")
            dup_resp = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/duplicates")
            assert dup_resp.status_code == 200
            dup_data = dup_resp.json()
            target_cand = dup_data["candidates"][0]
            target_id = target_cand["target_grievance_id"]

            # Confirm duplicate -> persists link + review + audit atomically in PostgreSQL
            confirm_resp = client.post(
                "/api/v1/grievances/CIP-DEMO-2026-0042/duplicates/review",
                headers={"X-CSRF-Token": csrf},
                json={
                    "source_grievance_id": "CIP-DEMO-2026-0042",
                    "target_grievance_id": target_id,
                    "target_relationship_type": "CONFIRMED_DUPLICATE",
                    "reason": (
                        "PostgreSQL persistence verification for duplicate confirmation."
                    ),
                    "expected_source_version": dup_data["source_grievance_version"],
                    "expected_target_version": target_cand["target_version"],
                    "expected_link_version": 1,
                },
            )
            assert confirm_resp.status_code == 200, confirm_resp.text

            # Reverse to DISMISSED -> appends 2nd review row and bumps link_version to 3
            rev_resp = client.post(
                "/api/v1/grievances/CIP-DEMO-2026-0042/duplicates/review",
                headers={"X-CSRF-Token": csrf},
                json={
                    "source_grievance_id": "CIP-DEMO-2026-0042",
                    "target_grievance_id": target_id,
                    "target_relationship_type": "DISMISSED",
                    "reason": (
                        "PostgreSQL reversal verification preserving append-only history."
                    ),
                    "expected_source_version": dup_data["source_grievance_version"],
                    "expected_target_version": target_cand["target_version"],
                    "expected_link_version": 2,
                },
            )
            assert rev_resp.status_code == 200, rev_resp.text

        # Verify persistence across a fresh SQLAlchemy session
        with db_manager.session_factory() as session:
            links = session.scalars(select(GrievanceRelationshipLinkModel)).all()
            reviews = session.scalars(select(GrievanceRelationshipReviewModel)).all()
            audits = session.scalars(
                select(AuditLogModel).where(
                    AuditLogModel.event_type == "DUPLICATE_RELATIONSHIP_REVIEWED"
                )
            ).all()
            assert len(links) == 1
            assert links[0].relationship_type == "DISMISSED"
            assert links[0].review_status == "REVERSED"
            assert links[0].link_version == 3
            assert len(reviews) == 2
            assert len(audits) >= 2

            # DB-level CheckConstraint must reject self-links (canonical_low == canonical_high)
            bad_link = GrievanceRelationshipLinkModel(
                link_id="lnk_self_test",
                canonical_low_grievance_id="CIP-DEMO-2026-0042",
                canonical_high_grievance_id="CIP-DEMO-2026-0042",
                relationship_type="POTENTIAL_DUPLICATE",
                review_status="UNREVIEWED_CANDIDATE",
                candidate_provenance="RULE_BASED_SIGNALS",
                data_provenance="DEMONSTRATION",
                signals_snapshot_json={},
                source_grievance_version_snapshot=1,
                target_grievance_version_snapshot=1,
                link_version=1,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
            session.add(bad_link)
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
    finally:
        with db_manager.session_factory() as session:
            session.execute(delete(GrievanceRelationshipReviewModel))
            session.execute(delete(GrievanceRelationshipLinkModel))
            session.commit()
        db_manager.dispose()
