from datetime import UTC, datetime, timedelta

import pytest

from app.core.audit import InMemoryAuditLog
from app.core.errors import AppError
from app.core.personas import DEV_PERSONAS
from app.schemas.grievance import CaseTimelineEvent
from app.schemas.historical_duplicate import (
    DuplicateReviewRequest,
    HistoricalRetrievalFilterModel,
)
from app.services.case_historical_duplicate_service import (
    CaseHistoricalDuplicateService,
    InMemoryDuplicateRelationshipStore,
)
from app.services.duplicate_detection_provider import (
    deduplicate_authorized_recurrence_incidents,
    extract_authorized_reference_tokens,
)
from app.services.grievance_repo import InMemoryMockGrievanceRepository, StoredGrievance
from app.services.historical_case_provider import (
    CompositeHistoricalCaseProvider,
    HttpViewBHistoricalCaseProvider,
    RepositoryHistoricalCaseProvider,
)


def _clone_grievance(
    base: StoredGrievance,
    *,
    grievance_id: str,
    title: str,
    summary: str,
    status: str = "TRIAGE",
    domain_id: str | None = None,
    category_id: str | None = None,
    workspace_id: str | None = None,
    jurisdiction_id: str | None = None,
    is_restricted: bool = False,
    dynamic_fields: dict[str, object] | None = None,
    submitted_offset_hours: float = 1.0,
) -> StoredGrievance:
    now = base.submitted_at + timedelta(hours=submitted_offset_hours)
    return StoredGrievance(
        grievance_id=grievance_id,
        case_reference=grievance_id,
        title=title,
        summary=summary,
        domain_id=domain_id or base.domain_id,
        domain_label=base.domain_label,
        category_id=category_id or base.category_id,
        category_label=base.category_label,
        workspace_id=workspace_id or base.workspace_id,
        status=status,  # type: ignore[arg-type]
        priority=base.priority,
        severity=base.severity,
        is_emergency=False,
        is_restricted=is_restricted,
        jurisdiction_id=jurisdiction_id or base.jurisdiction_id,
        jurisdiction_label=base.jurisdiction_label,
        department_id=base.department_id,
        citizen_contact_masked="Citizen-B05-Test",
        incident_location_label=base.incident_location_label,
        intake_channel=base.intake_channel,
        evidence_count=0,
        assigned_officer_id=None,
        assigned_officer_name=None,
        sla_state="ON_TRACK",
        sla_remaining_hours=18,
        submitted_at=now,
        updated_at=now,
        config_id=base.config_id,
        workflow_stage_id=base.workflow_stage_id,
        dynamic_fields=dict(dynamic_fields or {}),
        prediction_status=base.prediction_status,
        is_demo=True,
    )


def test_historical_repository_and_composite_retrieval_filters_and_resolutions() -> None:
    repo = InMemoryMockGrievanceRepository()
    audit = InMemoryAuditLog()
    cyber_actor = DEV_PERSONAS["DEV_CYBER_ADMIN"].to_identity()

    # Add a genuinely resolved operational precedent with timeline resolution note
    base = repo.get_by_id("CIP-DEMO-2026-0042")
    assert base is not None
    resolved_prec = _clone_grievance(
        base,
        grievance_id="CIP-B05-RESOLVED-01",
        title="UPI Phishing Fraud Lien Recovery Completed",
        summary=base.summary,
        status="RESOLVED",
        submitted_offset_hours=-12.0,
    )
    resolved_prec.timeline.append(
        CaseTimelineEvent(
            event_id="evt_b05_res_01",
            grievance_id=resolved_prec.grievance_id,
            event_type="STATUS_CHANGED",
            title="Status updated: IN_REVIEW -> RESOLVED",
            description="NPCI lien confirmed and INR 15,000 reversed to complainant account.",
            actor_id=cyber_actor.actor_id,
            actor_name=cyber_actor.display_name,
            actor_role="ROLE_CYBER_SUPERVISOR",
            created_at=datetime.now(UTC),
            metadata={"to_status": "RESOLVED"},
        )
    )
    repo._items[resolved_prec.grievance_id] = resolved_prec  # noqa: SLF001

    provider = CompositeHistoricalCaseProvider(
        operational_provider=RepositoryHistoricalCaseProvider(repo),
        view_b_provider=HttpViewBHistoricalCaseProvider(base_url=None),
    )
    svc = CaseHistoricalDuplicateService(
        repo=repo,
        audit_log=audit,
        historical_provider=provider,
    )

    resp = svc.get_historical_cases(
        actor=cyber_actor,
        grievance_id="CIP-DEMO-2026-0042",
        filters=HistoricalRetrievalFilterModel(
            verified_resolution_only=True,
            jurisdiction_scope="SAME_JURISDICTION",
        ),
    )
    assert resp.availability_status == "AVAILABLE"
    assert resp.opa_workspace_enforced is True
    assert any(m.source_record_id == "CIP-B05-RESOLVED-01" for m in resp.matches)

    matched = next(m for m in resp.matches if m.source_record_id == "CIP-B05-RESOLVED-01")
    assert matched.outcome_available is True
    assert matched.resolution_status == "VERIFIED_OPERATIONAL_RESOLUTION"
    assert matched.similarity.is_probability_of_correctness is False
    assert matched.similarity.score_semantics == "LEXICAL_BM25_RANK"
    assert matched.can_open_reference is True
    assert len(matched.comparison_rows) == 3

    # Restricted / out-of-scope cases must NEVER leak to uncleared cyber admin
    returned_ids = {m.source_record_id for m in resp.matches}
    assert "CIP-DEMO-2026-0084" not in returned_ids
    assert "CIP-DEMO-2026-0092" not in returned_ids
    assert "CIP-DEMO-2026-0078" not in returned_ids


def test_http_view_b_provider_fails_closed_when_unconfigured_or_restricted() -> None:
    repo = InMemoryMockGrievanceRepository()
    audit = InMemoryAuditLog()
    cyber_actor = DEV_PERSONAS["DEV_CYBER_ADMIN"].to_identity()
    women_actor = DEV_PERSONAS["DEV_WOMEN_SAFETY_OFFICER"].to_identity()

    # Unconfigured base_url -> honest UNAVAILABLE (not PROVIDER_ERROR) when local
    http_unconfigured = HttpViewBHistoricalCaseProvider(base_url=None)
    http_unconfigured.is_external = False
    svc_unconf = CaseHistoricalDuplicateService(
        repo=repo,
        audit_log=audit,
        historical_provider=http_unconfigured,
    )
    res_unconf = svc_unconf.get_historical_cases(
        actor=cyber_actor,
        grievance_id="CIP-DEMO-2026-0042",
    )
    assert res_unconf.availability_status == "UNAVAILABLE"

    # External View B HTTP provider blocks restricted safeguarding records fail-closed
    http_ext = HttpViewBHistoricalCaseProvider(base_url="https://viewb.invalid")
    svc_ext = CaseHistoricalDuplicateService(
        repo=repo,
        audit_log=audit,
        historical_provider=http_ext,
    )
    res_restricted = svc_ext.get_historical_cases(
        actor=women_actor,
        grievance_id="CIP-DEMO-2026-0084",
    )
    assert res_restricted.availability_status == "PROVIDER_ERROR"
    assert res_restricted.matches == []


def test_duplicate_detection_signals_review_reversal_concurrency_and_authz() -> None:
    repo = InMemoryMockGrievanceRepository()
    audit = InMemoryAuditLog()
    store = InMemoryDuplicateRelationshipStore()
    cyber_actor = DEV_PERSONAS["DEV_CYBER_ADMIN"].to_identity()
    auditor = DEV_PERSONAS["DEV_READONLY_AUDITOR"].to_identity()

    base = repo.get_by_id("CIP-DEMO-2026-0042")
    assert base is not None
    # Seed an exact-text duplicate + shared UTR token inside DIST-01
    dup_case = _clone_grievance(
        base,
        grievance_id="CIP-B05-DUP-01",
        title="Duplicate UPI Fraud Report",
        summary=base.summary,
        dynamic_fields={"transaction_ref": "UTR-DEMO-9081"},
        submitted_offset_hours=2.0,
    )
    # Seed an unauthorized restricted duplicate that must NEVER appear to uncleared caller
    hidden_dup = _clone_grievance(
        base,
        grievance_id="CIP-B05-DUP-RESTRICTED",
        title="Hidden Restricted Case",
        summary=base.summary,
        is_restricted=True,
        submitted_offset_hours=1.5,
    )
    repo._items[dup_case.grievance_id] = dup_case  # noqa: SLF001
    repo._items[hidden_dup.grievance_id] = hidden_dup  # noqa: SLF001

    # Verify sensitive reference token extraction is gated by sensitive clearance
    assert (
        extract_authorized_reference_tokens(
            text="UTR-DEMO-9081",
            dynamic_fields={"transaction_ref": "UTR-DEMO-9081"},
            can_view_sensitive=False,
        )
        == set()
    )
    assert "UTR-DEMO-9081" in extract_authorized_reference_tokens(
        text="UTR-DEMO-9081",
        dynamic_fields={"transaction_ref": "UTR-DEMO-9081"},
        can_view_sensitive=True,
    )

    svc = CaseHistoricalDuplicateService(
        repo=repo,
        audit_log=audit,
        relationship_store=store,
    )
    detected = svc.get_duplicate_candidates(
        actor=cyber_actor,
        grievance_id="CIP-DEMO-2026-0042",
    )
    assert detected.availability_status == "AVAILABLE"
    assert detected.original_records_preserved is True
    assert detected.auto_mutation_prohibited is True

    cand_ids = {c.target_grievance_id for c in detected.candidates}
    assert "CIP-B05-DUP-01" in cand_ids
    assert "CIP-B05-DUP-RESTRICTED" not in cand_ids

    cand = next(c for c in detected.candidates if c.target_grievance_id == "CIP-B05-DUP-01")
    assert cand.signals.exact_normalized_text_match is True
    # DEV_CYBER_ADMIN lacks sensitive_clearance -> shared_authorized_references stays empty
    assert cand.signals.shared_authorized_references == []
    assert cand.relationship_type == "POTENTIAL_DUPLICATE"

    # Read-only auditor is blocked (403)
    with pytest.raises(AppError) as exc_ro:
        svc.review_duplicate_relationship(
            actor=auditor,
            grievance_id="CIP-DEMO-2026-0042",
            payload=DuplicateReviewRequest(
                source_grievance_id="CIP-DEMO-2026-0042",
                target_grievance_id="CIP-B05-DUP-01",
                target_relationship_type="CONFIRMED_DUPLICATE",
                reason="Auditor attempt to confirm duplicate link",
                expected_source_version=base.version,
                expected_target_version=dup_case.version,
            ),
            can_review_duplicates=False,
        )
    assert exc_ro.value.status_code == 403

    # Authorized confirmation creates canonical link & cluster without mutating cases
    confirmed = svc.review_duplicate_relationship(
        actor=cyber_actor,
        grievance_id="CIP-DEMO-2026-0042",
        payload=DuplicateReviewRequest(
            source_grievance_id="CIP-DEMO-2026-0042",
            target_grievance_id="CIP-B05-DUP-01",
            target_relationship_type="CONFIRMED_DUPLICATE",
            reason="Verified identical UPI fraud submission by same complainant.",
            expected_source_version=base.version,
            expected_target_version=dup_case.version,
            expected_link_version=1,
        ),
        can_review_duplicates=True,
    )
    assert confirmed.confirmed_duplicate_cluster_size == 2
    assert confirmed.confirmed_duplicate_cluster_id == "CLUSTER:CIP-B05-DUP-01"
    assert len(confirmed.review_history) == 1
    assert repo.get_by_id("CIP-B05-DUP-01").status == "TRIAGE"  # type: ignore[union-attr]

    # Stale link version triggers 409 VERSION_CONFLICT
    with pytest.raises(AppError) as exc_stale:
        svc.review_duplicate_relationship(
            actor=cyber_actor,
            grievance_id="CIP-DEMO-2026-0042",
            payload=DuplicateReviewRequest(
                source_grievance_id="CIP-DEMO-2026-0042",
                target_grievance_id="CIP-B05-DUP-01",
                target_relationship_type="DISMISSED",
                reason="Stale version reversal attempt must fail.",
                expected_source_version=base.version,
                expected_target_version=dup_case.version,
                expected_link_version=1,
            ),
            can_review_duplicates=True,
        )
    assert exc_stale.value.status_code == 409

    # Human reversal transitions CONFIRMED_DUPLICATE -> DISMISSED and preserves audit history
    reversed_resp = svc.review_duplicate_relationship(
        actor=cyber_actor,
        grievance_id="CIP-DEMO-2026-0042",
        payload=DuplicateReviewRequest(
            source_grievance_id="CIP-DEMO-2026-0042",
            target_grievance_id="CIP-B05-DUP-01",
            target_relationship_type="DISMISSED",
            reason="Reversing confirmation after distinct complainant verification.",
            expected_source_version=base.version,
            expected_target_version=dup_case.version,
            expected_link_version=2,
        ),
        can_review_duplicates=True,
    )
    assert reversed_resp.confirmed_duplicate_cluster_id is None
    assert reversed_resp.confirmed_duplicate_cluster_size == 1
    assert len(reversed_resp.review_history) == 2
    assert reversed_resp.review_history[0].previous_relationship_type == "CONFIRMED_DUPLICATE"
    assert reversed_resp.review_history[0].new_relationship_type == "DISMISSED"


def test_b04_location_recurrence_deduplication_collapses_only_authorized_confirmed_links() -> (
    None
):
    # 3 authorized nearby cases: A, B, C confirmed duplicates; D separate incident;
    # X is an unauthorized restricted case linked to A (must NEVER affect counts).
    distinct_count, raw_count, cluster_map = deduplicate_authorized_recurrence_incidents(
        active_grievance_id="CASE-A",
        authorized_nearby_ids={"CASE-B", "CASE-C", "CASE-D"},
        confirmed_duplicate_edges=[
            ("CASE-A", "CASE-B"),
            ("CASE-B", "CASE-C"),
            ("CASE-A", "CASE-X-RESTRICTED"),
        ],
    )
    assert raw_count == 4
    assert distinct_count == 2  # {A, B, C} collapsed to 1 + {D} = 2
    assert cluster_map["CASE-A"] == cluster_map["CASE-B"] == cluster_map["CASE-C"]
    assert cluster_map["CASE-D"] != cluster_map["CASE-A"]
    assert "CASE-X-RESTRICTED" not in cluster_map
