from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.core.authz import GrievanceAccessSubject
from app.core.personas import DEV_PERSONAS
from app.schemas.historical_duplicate import (
    CaseDuplicateDetectionResponse,
    CaseHistoricalMemoryResponse,
    DuplicateCandidateItemModel,
    DuplicateMatchingSignalsModel,
    DuplicateReviewRequest,
    HistoricalCaseMatchItemModel,
    HistoricalRetrievalFilterModel,
    HistoricalSimilarityIndicatorModel,
    SopPrecedentReferenceModel,
)
from app.services.duplicate_detection_provider import (
    UnavailableDuplicateCandidateProvider,
    apply_human_duplicate_review,
    canonical_relationship_pair,
    compute_authorized_duplicate_clusters,
    compute_domain_category_compatibility,
    compute_geographic_signal,
    compute_temporal_signal,
    is_exact_normalized_text_match,
    safe_detect_duplicates,
)
from app.services.historical_case_provider import (
    HistoricalRetrievalQuery,
    UnavailableHistoricalCaseProvider,
    safe_retrieve_historical_cases,
)


@dataclass(frozen=True)
class _TestSubject:
    grievance_id: str
    domain_id: str
    category_id: str
    workspace_id: str
    jurisdiction_id: str
    is_restricted: bool


def _subj(
    gid: str,
    *,
    domain: str = "CYBERCRIME",
    category: str = "CYBER_FINANCIAL_FRAUD",
    workspace: str = "CYBERCRIME_WORKSPACE",
    jurisdiction: str = "DIST-01",
    restricted: bool = False,
) -> GrievanceAccessSubject:
    return _TestSubject(
        grievance_id=gid,
        domain_id=domain,
        category_id=category,
        workspace_id=workspace,
        jurisdiction_id=jurisdiction,
        is_restricted=restricted,
    )


def _persona(pid: str):
    return DEV_PERSONAS[pid].to_identity()


def test_default_providers_return_honest_unavailable_states() -> None:
    cyber_actor = _persona("DEV_CYBER_ADMIN")
    hist_provider = UnavailableHistoricalCaseProvider()
    hist_res = safe_retrieve_historical_cases(
        hist_provider,
        HistoricalRetrievalQuery(
            grievance_id="CIP-DEMO-2026-0042",
            domain_id="CYBERCRIME",
            category_id="CYBER_FINANCIAL_FRAUD",
            workspace_id="CYBERCRIME_WORKSPACE",
            jurisdiction_id="DIST-01",
            is_restricted=False,
            query_narrative_untrusted="Unauthorized UPI collect fraud.",
        ),
        actor=cyber_actor,
    )
    assert hist_res.availability_status == "UNAVAILABLE"
    assert hist_res.provider_id is None
    assert hist_res.data_provenance == "NONE"
    assert hist_res.matches == []

    dup_provider = UnavailableDuplicateCandidateProvider()
    from app.services.duplicate_detection_provider import DuplicateDetectionQuery

    dup_res = safe_detect_duplicates(
        dup_provider,
        DuplicateDetectionQuery(
            grievance_id="CIP-DEMO-2026-0042",
            source_grievance_version=5,
            domain_id="CYBERCRIME",
            category_id="CYBER_FINANCIAL_FRAUD",
            workspace_id="CYBERCRIME_WORKSPACE",
            jurisdiction_id="DIST-01",
            is_restricted=False,
        ),
        actor=cyber_actor,
        subjects_by_id={},
    )
    assert dup_res.availability_status == "UNAVAILABLE"
    assert dup_res.original_records_preserved is True
    assert dup_res.auto_mutation_prohibited is True
    assert dup_res.candidates == []


def test_historical_provider_rejects_invalid_scores_script_and_forged_corpus_resolution() -> (
    None
):
    cyber_actor = _persona("DEV_CYBER_ADMIN")

    class _BadCorpusResolutionProvider:
        provider_id = "FAKE_RAG"
        supports_workspace_filtering = True
        supports_restricted_cases = False

        def retrieve_similar_cases(self, query: HistoricalRetrievalQuery):
            return {
                "grievance_id": query.grievance_id,
                "availability_status": "AVAILABLE",
                "provider_id": "FAKE_RAG",
                "model_version": "test-v1",
                "retrieved_at": datetime.now(UTC).isoformat(),
                "data_provenance": "SYNTHETIC",
                "is_demo": True,
                "matches": [
                    {
                        "match_id": "m1",
                        "source_record_id": "P01_0001",
                        "source_kind": "DATASET_CORPUS",
                        "source_dataset_or_system": "case_memory_corpus.parquet",
                        "data_provenance": "SYNTHETIC",
                        "domain_id": "CYBERCRIME",
                        "relevant_excerpt": "UPI fraud corpus row",
                        "similarity": {
                            "score": 0.91,
                            "score_semantics": "COSINE_EMBEDDING_SIMILARITY",
                            "is_probability_of_correctness": False,
                        },
                        "outcome_available": True,
                        "resolution_status": "VERIFIED_OPERATIONAL_RESOLUTION",
                        "resolution_summary": "Fabricated closure summary.",
                    }
                ],
                "sop_references": [],
            }

    blocked = safe_retrieve_historical_cases(
        _BadCorpusResolutionProvider(),
        HistoricalRetrievalQuery(
            grievance_id="CIP-DEMO-2026-0042",
            domain_id="CYBERCRIME",
            category_id="CYBER_FINANCIAL_FRAUD",
            workspace_id="CYBERCRIME_WORKSPACE",
            jurisdiction_id="DIST-01",
            is_restricted=False,
            query_narrative_untrusted="UPI test",
        ),
        actor=cyber_actor,
    )
    assert blocked.availability_status == "PROVIDER_ERROR"
    assert blocked.matches == []

    # Invalid similarity score (> 1.0, NaN, or UNAVAILABLE) raises ValidationError
    with pytest.raises(ValidationError):
        HistoricalSimilarityIndicatorModel(
            score=1.25,
            score_semantics="COSINE_EMBEDDING_SIMILARITY",
        )
    with pytest.raises(ValidationError):
        HistoricalSimilarityIndicatorModel(
            score=float("nan"),
            score_semantics="COSINE_EMBEDDING_SIMILARITY",
        )
    with pytest.raises(ValidationError):
        HistoricalSimilarityIndicatorModel(
            score=0.5,
            score_semantics="UNAVAILABLE",
        )


def test_historical_provider_enforces_provenance_authorization_and_redaction() -> None:
    # DEV_CYBER_ADMIN has DIST-01, CYBERCRIME_WORKSPACE, no sensitive_clearance
    cyber_actor = _persona("DEV_CYBER_ADMIN")
    # DEV_WOMEN_SAFETY_OFFICER has WOMEN_SAFETY + sensitive_clearance=True
    women_actor = _persona("DEV_WOMEN_SAFETY_OFFICER")

    now = datetime.now(UTC)

    class _MixedHistoricalProvider:
        provider_id = "TEST_RAG_V1"
        supports_workspace_filtering = True
        supports_restricted_cases = True

        def retrieve_similar_cases(
            self, query: HistoricalRetrievalQuery
        ) -> CaseHistoricalMemoryResponse:
            return CaseHistoricalMemoryResponse(
                grievance_id=query.grievance_id,
                availability_status="AVAILABLE",
                provider_id="TEST_RAG_V1",
                model_version="rag-test-1.0",
                retrieved_at=now,
                data_provenance="DEMONSTRATION",
                is_demo=True,
                opa_workspace_enforced=True,
                applied_filters=query.filters,
                matches=[
                    HistoricalCaseMatchItemModel(
                        match_id="m_ok_op",
                        source_record_id="CIP-DEMO-2026-0010",
                        source_kind="OPERATIONAL_CASE",
                        source_dataset_or_system="cipher_postgres_operational",
                        data_provenance="DEMONSTRATION",
                        domain_id="CYBERCRIME",
                        category_id="CYBER_FINANCIAL_FRAUD",
                        workspace_id="CYBERCRIME_WORKSPACE",
                        jurisdiction_id="DIST-01",
                        relevant_excerpt="Authorized cyber refund fraud resolution example.",
                        similarity=HistoricalSimilarityIndicatorModel(
                            score=0.84,
                            score_semantics="COSINE_EMBEDDING_SIMILARITY",
                            model_version="rag-test-1.0",
                            retrieved_at=now,
                        ),
                        outcome_available=True,
                        resolution_status="VERIFIED_OPERATIONAL_RESOLUTION",
                        resolution_summary="Funds recalled via bank lien within 18 hours.",
                        resolution_provenance="OFFICER_CLOSED_VERIFIED",
                        referenced_grievance_id="CIP-DEMO-2026-0010",
                        referenced_case_reference="CIP-DEMO-2026-0010",
                        can_open_reference=True,
                    ),
                    HistoricalCaseMatchItemModel(
                        match_id="m_cross_dist",
                        source_record_id="CIP-DEMO-2026-0078",
                        source_kind="OPERATIONAL_CASE",
                        source_dataset_or_system="cipher_postgres_operational",
                        data_provenance="DEMONSTRATION",
                        domain_id="CYBERCRIME",
                        category_id="CYBER_FINANCIAL_FRAUD",
                        workspace_id="CYBERCRIME_WORKSPACE",
                        jurisdiction_id="DIST-02",
                        relevant_excerpt="Cross-district case outside DIST-01 admin scope.",
                        similarity=HistoricalSimilarityIndicatorModel(
                            score=0.79,
                            score_semantics="COSINE_EMBEDDING_SIMILARITY",
                        ),
                        outcome_available=False,
                        resolution_status="NOT_RECORDED",
                        referenced_grievance_id="CIP-DEMO-2026-0078",
                        referenced_case_reference="CIP-DEMO-2026-0078",
                        can_open_reference=True,
                    ),
                    HistoricalCaseMatchItemModel(
                        match_id="m_corpus_cyber",
                        source_record_id="P01_88421",
                        source_kind="DATASET_CORPUS",
                        source_dataset_or_system="case_memory_corpus.parquet",
                        data_provenance="SYNTHETIC",
                        domain_id="CYBERCRIME",
                        workspace_id="CYBERCRIME_WORKSPACE",
                        relevant_excerpt="Sensitive account pattern excerpt from corpus.",
                        similarity=HistoricalSimilarityIndicatorModel(
                            score=0.73,
                            score_semantics="LEXICAL_BM25_RANK",
                        ),
                        outcome_available=False,
                        resolution_status="UNAVAILABLE_CORPUS_TEXT_ONLY",
                        sensitivity_flags=["SENSITIVE_FINANCIAL_DETAIL"],
                    ),
                    HistoricalCaseMatchItemModel(
                        match_id="m_corpus_women",
                        source_record_id="SAFECITY_00012",
                        source_kind="DATASET_CORPUS",
                        source_dataset_or_system="case_memory_corpus.parquet",
                        data_provenance="SYNTHETIC",
                        domain_id="WOMEN_SAFETY",
                        workspace_id="WOMEN_SAFETY",
                        relevant_excerpt="Confidential women safety corpus excerpt.",
                        similarity=HistoricalSimilarityIndicatorModel(
                            score=0.69,
                            score_semantics="COSINE_EMBEDDING_SIMILARITY",
                        ),
                        outcome_available=False,
                        resolution_status="UNAVAILABLE_CORPUS_TEXT_ONLY",
                        sensitivity_flags=["WOMEN_SAFETY_CONFIDENTIAL"],
                    ),
                ],
                sop_references=[
                    SopPrecedentReferenceModel(
                        doc_id="SOP_004",
                        domain="cybercrime",
                        filename="CFCFRMS_SOP.pdf",
                        relative_path="docs/sops/cybercrime/CFCFRMS_SOP.pdf",
                        section_or_clause="Section 4.2 — Immediate Lien Placement",
                        excerpt="Trigger NCRP 1930 / CFCFRMS bank ticket immediately.",
                    )
                ],
            )

    subjects = {
        "CIP-DEMO-2026-0010": _subj("CIP-DEMO-2026-0010", jurisdiction="DIST-01"),
        "CIP-DEMO-2026-0078": _subj("CIP-DEMO-2026-0078", jurisdiction="DIST-02"),
    }
    res = safe_retrieve_historical_cases(
        _MixedHistoricalProvider(),
        HistoricalRetrievalQuery(
            grievance_id="CIP-DEMO-2026-0042",
            domain_id="CYBERCRIME",
            category_id="CYBER_FINANCIAL_FRAUD",
            workspace_id="CYBERCRIME_WORKSPACE",
            jurisdiction_id="DIST-01",
            is_restricted=False,
            query_narrative_untrusted="UPI scam",
            filters=HistoricalRetrievalFilterModel(),
        ),
        actor=cyber_actor,
        operational_subjects_by_id=subjects,
    )
    assert res.availability_status == "AVAILABLE"
    match_ids = [m.match_id for m in res.matches]
    # Authorized DIST-01 case & CYBERCRIME corpus retained; DIST-02 & WOMEN_SAFETY excluded!
    assert match_ids == ["m_ok_op", "m_corpus_cyber"]
    # Non-cleared actor gets sensitive excerpt redacted
    corpus_item = res.matches[1]
    assert corpus_item.excerpt_is_redacted is True
    assert "[REDACTED" in corpus_item.relevant_excerpt
    assert len(res.sop_references) == 1
    assert res.sop_references[0].intended_use == "RAG_POLICY_AND_OPA_GROUNDING"

    # External un-authorized or non-workspace-filtering retrieval fails closed
    bad_ext = safe_retrieve_historical_cases(
        _MixedHistoricalProvider(),
        HistoricalRetrievalQuery(
            grievance_id="CIP-DEMO-2026-0055",
            domain_id="WOMEN_SAFETY",
            category_id="RESTRICTED_WOMEN_HARASSMENT_ONLINE",
            workspace_id="WOMEN_SAFETY",
            jurisdiction_id="DIST-01",
            is_restricted=True,
            query_narrative_untrusted="Restricted complaint",
            is_external_provider=True,
            external_retrieval_authorized=True,
        ),
        actor=women_actor,
    )
    assert bad_ext.availability_status == "PROVIDER_ERROR"


def test_duplicate_signals_isolation_self_link_and_human_review_workflow() -> None:
    cyber_actor = _persona("DEV_CYBER_ADMIN")
    fin_officer = _persona("DEV_FIN_FRAUD_OFFICER")
    auditor = _persona("DEV_READONLY_AUDITOR")
    now = datetime.now(UTC)

    # Decoupled signal helpers: exact text normalization, temporal separation, B04 haversine
    assert is_exact_normalized_text_match("  UPI  Collect Fraud! ", "upi collect fraud!")
    assert compute_temporal_signal(None, now, time_basis="INCIDENT_OCCURRED_AT") is None
    temp = compute_temporal_signal(
        now - timedelta(hours=4),
        now,
        time_basis="INCIDENT_OCCURRED_AT",
    )
    assert temp is not None and temp.delta_hours == 4.0 and temp.within_window is True

    geo = compute_geographic_signal(
        lat_a=19.0760,
        lng_a=72.8777,
        precision_a="APPROXIMATE_LOCALITY",
        accuracy_a_meters=350.0,
        lat_b=19.0800,
        lng_b=72.8800,
        precision_b="COARSE_GRID",
        accuracy_b_meters=500.0,
    )
    assert (
        geo is not None and geo.distance_meters > 0 and geo.is_uncertain_distance_match is True
    )
    assert (
        compute_domain_category_compatibility(
            domain_a="CYBERCRIME",
            category_a="CYBER_FINANCIAL_FRAUD",
            domain_b="CYBERCRIME",
            category_b="CYBER_FINANCIAL_FRAUD",
        )
        == "EXACT_CATEGORY_MATCH"
    )

    # Self-link & symmetry protections
    with pytest.raises(ValueError):
        canonical_relationship_pair("CIP-DEMO-2026-0042", "CIP-DEMO-2026-0042")
    assert canonical_relationship_pair("CIP-DEMO-2026-0042", "CIP-DEMO-2026-0010") == (
        "CIP-DEMO-2026-0010",
        "CIP-DEMO-2026-0042",
    )

    from app.services.duplicate_detection_provider import DuplicateDetectionQuery

    subjects = {
        "CIP-DEMO-2026-0042": _subj("CIP-DEMO-2026-0042", jurisdiction="DIST-01"),
        "CIP-DEMO-2026-0010": _subj("CIP-DEMO-2026-0010", jurisdiction="DIST-01"),
        "CIP-DEMO-2026-0078": _subj("CIP-DEMO-2026-0078", jurisdiction="DIST-02"),
        "CIP-DEMO-2026-0055": _subj(
            "CIP-DEMO-2026-0055",
            domain="WOMEN_SAFETY",
            category="RESTRICTED_WOMEN_HARASSMENT_ONLINE",
            workspace="WOMEN_SAFETY",
            restricted=True,
        ),
    }

    low1, high1 = canonical_relationship_pair("CIP-DEMO-2026-0042", "CIP-DEMO-2026-0010")
    low2, high2 = canonical_relationship_pair("CIP-DEMO-2026-0042", "CIP-DEMO-2026-0078")
    low3, high3 = canonical_relationship_pair("CIP-DEMO-2026-0042", "CIP-DEMO-2026-0055")

    class _TestDuplicateProvider:
        provider_id = "TEST_DUP_DETECTOR"
        supports_restricted_cases = False

        def detect_candidates(
            self, query: DuplicateDetectionQuery
        ) -> CaseDuplicateDetectionResponse:
            return CaseDuplicateDetectionResponse(
                grievance_id=query.grievance_id,
                source_grievance_version=query.source_grievance_version,
                availability_status="AVAILABLE",
                provider_id="TEST_DUP_DETECTOR",
                model_version="signals-v1",
                retrieved_at=now,
                data_provenance="DEMONSTRATION",
                is_demo=True,
                candidates=[
                    DuplicateCandidateItemModel(
                        canonical_low_grievance_id=low1,
                        canonical_high_grievance_id=high1,
                        target_grievance_id="CIP-DEMO-2026-0010",
                        target_case_reference="CIP-DEMO-2026-0010",
                        target_title="Repeated UPI fraud collect request",
                        target_domain_id="CYBERCRIME",
                        target_category_label="Online Financial Fraud",
                        target_status="IN_REVIEW",
                        target_priority="P1",
                        target_jurisdiction_id="DIST-01",
                        target_version=2,
                        excerpt_redacted="Similar UPI collect request incident.",
                        relationship_type="POTENTIAL_DUPLICATE",
                        review_status="UNREVIEWED_CANDIDATE",
                        candidate_provenance="RULE_BASED_SIGNALS",
                        signals=DuplicateMatchingSignalsModel(
                            exact_normalized_text_match=False,
                            shared_authorized_references=["UTR-DEMO-9911"],
                            temporal_proximity=temp,
                            geographic_proximity=geo,
                            domain_category_compatibility="EXACT_CATEGORY_MATCH",
                        ),
                    ),
                    DuplicateCandidateItemModel(
                        canonical_low_grievance_id=low2,
                        canonical_high_grievance_id=high2,
                        target_grievance_id="CIP-DEMO-2026-0078",
                        target_case_reference="CIP-DEMO-2026-0078",
                        target_title="Cross-jurisdiction DIST-02 case",
                        target_domain_id="CYBERCRIME",
                        target_category_label="Online Financial Fraud",
                        target_status="SUBMITTED",
                        target_priority="P2",
                        target_jurisdiction_id="DIST-02",
                        target_version=1,
                        excerpt_redacted="Should be hidden from DIST-01 cyber admin.",
                        relationship_type="RELATED_INCIDENT",
                        review_status="UNREVIEWED_CANDIDATE",
                        candidate_provenance="RULE_BASED_SIGNALS",
                        signals=DuplicateMatchingSignalsModel(),
                    ),
                    DuplicateCandidateItemModel(
                        canonical_low_grievance_id=low3,
                        canonical_high_grievance_id=high3,
                        target_grievance_id="CIP-DEMO-2026-0055",
                        target_case_reference="CIP-DEMO-2026-0055",
                        target_title="Restricted safeguarding case",
                        target_domain_id="WOMEN_SAFETY",
                        target_category_label="Restricted",
                        target_status="IN_REVIEW",
                        target_priority="P1",
                        target_jurisdiction_id="DIST-01",
                        target_version=1,
                        excerpt_redacted="Restricted safeguarding text.",
                        relationship_type="POTENTIAL_DUPLICATE",
                        review_status="UNREVIEWED_CANDIDATE",
                        candidate_provenance="RULE_BASED_SIGNALS",
                        signals=DuplicateMatchingSignalsModel(),
                    ),
                ],
            )

    detected = safe_detect_duplicates(
        _TestDuplicateProvider(),
        DuplicateDetectionQuery(
            grievance_id="CIP-DEMO-2026-0042",
            source_grievance_version=5,
            domain_id="CYBERCRIME",
            category_id="CYBER_FINANCIAL_FRAUD",
            workspace_id="CYBERCRIME_WORKSPACE",
            jurisdiction_id="DIST-01",
            is_restricted=False,
        ),
        actor=cyber_actor,
        subjects_by_id=subjects,
    )
    assert detected.availability_status == "AVAILABLE"
    # DIST-02 and Restricted safeguarding candidates MUST be completely excluded!
    assert [c.target_grievance_id for c in detected.candidates] == ["CIP-DEMO-2026-0010"]
    # Without sensitive clearance, shared transaction reference tokens are withheld.
    assert detected.candidates[0].signals.shared_authorized_references == []

    # DEV_FIN_FRAUD_OFFICER with DIST-01+DIST-02 sees DIST-02 (never restricted 0055)
    fin_detected = safe_detect_duplicates(
        _TestDuplicateProvider(),
        DuplicateDetectionQuery(
            grievance_id="CIP-DEMO-2026-0042",
            source_grievance_version=5,
            domain_id="CYBERCRIME",
            category_id="CYBER_FINANCIAL_FRAUD",
            workspace_id="CYBERCRIME_WORKSPACE",
            jurisdiction_id="DIST-01",
            is_restricted=False,
        ),
        actor=fin_officer,
        subjects_by_id=subjects,
    )
    assert [c.target_grievance_id for c in fin_detected.candidates] == [
        "CIP-DEMO-2026-0010",
        "CIP-DEMO-2026-0078",
    ]

    # Permission checks on human review
    confirm_req = DuplicateReviewRequest(
        source_grievance_id="CIP-DEMO-2026-0042",
        target_grievance_id="CIP-DEMO-2026-0010",
        target_relationship_type="CONFIRMED_DUPLICATE",
        reason="Verified identical complainant UTR and occurrence timeline.",
        expected_source_version=5,
        expected_target_version=2,
        expected_link_version=1,
    )
    with pytest.raises(PermissionError):
        apply_human_duplicate_review(
            detected,
            confirm_req,
            actor=auditor,
            source_subject=subjects["CIP-DEMO-2026-0042"],
            target_subject=subjects["CIP-DEMO-2026-0010"],
        )
    with pytest.raises(PermissionError):
        apply_human_duplicate_review(
            detected,
            confirm_req,
            actor=cyber_actor,
            source_subject=subjects["CIP-DEMO-2026-0042"],
            target_subject=subjects["CIP-DEMO-2026-0010"],
            require_explicit_duplicate_permission=True,
            can_review_duplicates=False,
        )

    confirmed = apply_human_duplicate_review(
        detected,
        confirm_req,
        actor=cyber_actor,
        source_subject=subjects["CIP-DEMO-2026-0042"],
        target_subject=subjects["CIP-DEMO-2026-0010"],
        now=now,
    )
    assert confirmed.candidates[0].relationship_type == "CONFIRMED_DUPLICATE"
    assert confirmed.confirmed_duplicate_cluster_id == "CLUSTER:CIP-DEMO-2026-0010"
    assert confirmed.confirmed_duplicate_cluster_size == 2
    assert len(confirmed.review_history) == 1

    # Reversal back to DISMISSED preserves review trail & breaks confirmed cluster cleanly
    reversed_state = apply_human_duplicate_review(
        confirmed,
        DuplicateReviewRequest(
            source_grievance_id="CIP-DEMO-2026-0042",
            target_grievance_id="CIP-DEMO-2026-0010",
            target_relationship_type="DISMISSED",
            reason="Officer confirmed two distinct victims and separate transactions.",
            expected_source_version=5,
            expected_target_version=2,
            expected_link_version=2,
        ),
        actor=cyber_actor,
        source_subject=subjects["CIP-DEMO-2026-0042"],
        target_subject=subjects["CIP-DEMO-2026-0010"],
        now=now + timedelta(minutes=5),
    )
    assert reversed_state.candidates[0].relationship_type == "DISMISSED"
    assert reversed_state.candidates[0].review_status == "REVERSED"
    assert reversed_state.confirmed_duplicate_cluster_id is None
    assert len(reversed_state.review_history) == 2

    # Cluster isolation: restricted edge (0055, 0042) cannot leak to DIST-01 actor
    clusters_public = compute_authorized_duplicate_clusters(
        accessible_grievance_ids={"CIP-DEMO-2026-0010", "CIP-DEMO-2026-0042"},
        confirmed_links=[("CIP-DEMO-2026-0001", "CIP-DEMO-2026-0042")],
    )
    assert clusters_public["CIP-DEMO-2026-0042"] == "CLUSTER:CIP-DEMO-2026-0042"
