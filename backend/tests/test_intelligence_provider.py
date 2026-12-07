from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from app.core.personas import DEV_PERSONAS
from app.schemas.case_intelligence import (
    CaseAiIntelligenceResponse,
    CasePriorityAssessmentResponse,
    OfficerReviewRequest,
    PriorityOverrideRequest,
)
from app.services.intelligence_provider import (
    ExternalAiTransmissionBlockedError,
    IntelligenceProviderInput,
    ProviderValidationError,
    UnavailableCaseIntelligenceProvider,
    apply_manual_priority_override,
    apply_officer_ai_review,
    ensure_external_transmission_allowed,
    safe_assess_case,
    validate_provider_ai_output,
    validate_provider_priority_output,
)


def _sample_input(
    *, is_restricted: bool = False, is_external: bool = False
) -> IntelligenceProviderInput:
    return IntelligenceProviderInput(
        grievance_id="CIP-DEMO-2026-0042",
        domain_id="WOMEN_SAFETY" if is_restricted else "CYBERCRIME",
        category_id=(
            "RESTRICTED_WOMEN_HARASSMENT_ONLINE" if is_restricted else "CYBER_FINANCIAL_FRAUD"
        ),
        workspace_id="WOMEN_SAFETY" if is_restricted else "CYBERCRIME_WORKSPACE",
        is_restricted=is_restricted,
        taxonomy_version="1.0.0-frozen",
        intake_narrative_untrusted="Citizen statement mentioning INR 42,500 UPI debit.",
        translated_narrative_untrusted=None,
        current_priority="P1",
        current_severity="CRITICAL",
        is_emergency=True,
        is_external_provider=is_external,
    )


def _valid_ai_payload(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "grievance_id": "CIP-DEMO-2026-0042",
        "availability_status": "AVAILABLE",
        "unavailable_reason": None,
        "provider_id": "DEMO_FIXTURE_PROVIDER",
        "model_version": "fixture-v0.1",
        "data_provenance": "DEMONSTRATION",
        "is_demo": True,
        "assessed_at": "2026-12-05T05:00:00Z",
        "record_version": 1,
        "suggested_domain_id": "CYBERCRIME",
        "suggested_category_id": "CYBER_FINANCIAL_FRAUD",
        "summary_text": "Fictional demonstration summary of reported UPI debit.",
        "classification_confidence": None,
        "confidence_unavailable_reason": "Confidence intentionally omitted.",
        "extracted_facts": [
            {
                "fact_id": "f_1",
                "statement": "Citizen reported INR 42,500 transfer via collect alert.",
                "claim_type": "CITIZEN_REPORTED",
                "source_reference": None,
                "is_sensitive_pii": False,
                "is_masked": False,
            },
            {
                "fact_id": "f_2",
                "statement": "Witness callback +91-98000-04201 from private intake line.",
                "claim_type": "AI_SUGGESTED",
                "source_reference": {
                    "source_kind": "INTAKE_NARRATIVE",
                    "source_id": "src_1",
                    "excerpt_label": "Line 4 sensitive callback",
                    "requires_sensitive_clearance": True,
                },
                "is_sensitive_pii": True,
                "is_masked": False,
            },
        ],
        "extracted_entities": [
            {
                "entity_id": "e_1",
                "entity_type": "PERSON_REF",
                "display_value": "A. Rao (+91-98000-04201)",
                "claim_type": "CITIZEN_REPORTED",
                "source_reference": None,
                "is_sensitive_pii": True,
                "is_masked": False,
            }
        ],
        "extracted_events": [],
        "missing_information": [
            {
                "gap_id": "g_1",
                "missing_item": "Verified NPCI freeze confirmation timestamp",
                "importance": "HIGH",
                "policy_basis": "Financial Fraud SOP",
            }
        ],
        "source_references": [],
        "review_status": "REVIEW_PENDING",
        "officer_review": {"review_status": "REVIEW_PENDING", "record_version": 1},
    }
    base.update(overrides)
    return base


def test_default_unavailable_provider_returns_honest_states() -> None:
    provider = UnavailableCaseIntelligenceProvider()
    payload = _sample_input()

    ai_res = provider.assess_case(payload)
    assert ai_res.availability_status == "UNAVAILABLE"
    assert ai_res.data_provenance == "NONE"
    assert ai_res.classification_confidence is None
    assert ai_res.summary_text is None
    assert ai_res.extracted_facts == []

    prio_res = provider.assess_priority(payload)
    assert prio_res.availability_status == "UNAVAILABLE"
    assert prio_res.recommended_priority is None
    assert prio_res.urgency_assessment is None
    assert prio_res.current_priority == "P1"


def test_valid_provider_with_missing_confidence_and_missing_sources() -> None:
    parsed = validate_provider_ai_output(_valid_ai_payload())
    assert parsed.availability_status == "AVAILABLE"
    assert parsed.classification_confidence is None
    assert parsed.confidence_unavailable_reason == "Confidence intentionally omitted."
    assert parsed.extracted_facts[0].claim_type == "CITIZEN_REPORTED"
    assert parsed.extracted_facts[0].source_reference is None


def test_malformed_unexpected_xss_and_fabricated_unavailable_rejected() -> None:
    # Unexpected extra field rejected.
    with pytest.raises(ProviderValidationError):
        validate_provider_ai_output(_valid_ai_payload(unexpected_admin_flag=True))

    # Confidence out of [0, 1] or NaN rejected.
    with pytest.raises(ProviderValidationError):
        validate_provider_ai_output(_valid_ai_payload(classification_confidence=1.45))

    # Executable script injection inside complaint/provider output rejected.
    with pytest.raises(ProviderValidationError):
        validate_provider_ai_output(
            _valid_ai_payload(summary_text="<script>alert(1)</script>")
        )

    # Fabricated content while availability_status == UNAVAILABLE rejected.
    with pytest.raises(ProviderValidationError):
        validate_provider_ai_output(
            _valid_ai_payload(availability_status="UNAVAILABLE", summary_text="Fake")
        )


def test_external_ai_privacy_guard_and_provider_outage_fail_closed() -> None:
    restricted_external = _sample_input(is_restricted=True, is_external=True)
    with pytest.raises(ExternalAiTransmissionBlockedError):
        ensure_external_transmission_allowed(restricted_external)

    class BrokenExternalProvider:
        provider_id = "UNTRUSTED_BROKEN"
        supports_restricted_cases = False

        def assess_case(self, payload: IntelligenceProviderInput) -> Any:
            return {"invalid": True}

        def assess_priority(
            self, payload: IntelligenceProviderInput
        ) -> CasePriorityAssessmentResponse:
            raise RuntimeError("Outage")

    actor = DEV_PERSONAS["DEV_WOMEN_SAFETY_OFFICER"].to_identity()
    res = safe_assess_case(BrokenExternalProvider(), restricted_external, actor=actor)
    assert res.availability_status == "PROVIDER_ERROR"
    assert res.summary_text is None
    assert res.classification_confidence is None


def test_sensitive_pii_redaction_for_non_clearance_and_readonly_actors() -> None:
    class ValidFixtureProvider:
        provider_id = "DEMO_FIXTURE_PROVIDER"
        supports_restricted_cases = False

        def assess_case(
            self, payload: IntelligenceProviderInput
        ) -> CaseAiIntelligenceResponse:
            return validate_provider_ai_output(_valid_ai_payload())

        def assess_priority(
            self, payload: IntelligenceProviderInput
        ) -> CasePriorityAssessmentResponse:
            return UnavailableCaseIntelligenceProvider().assess_priority(payload)

    non_cleared = DEV_PERSONAS["DEV_FIN_FRAUD_OFFICER"].to_identity()
    projected = safe_assess_case(ValidFixtureProvider(), _sample_input(), actor=non_cleared)
    assert projected.extracted_facts[0].is_masked is False
    assert projected.extracted_facts[1].is_masked is True
    assert "+91-98000-04201" not in projected.model_dump_json()
    assert projected.extracted_entities[0].display_value == "[REDACTED]"


def test_officer_ai_review_correction_immutability_readonly_and_stale_version() -> None:
    current = validate_provider_ai_output(_valid_ai_payload())
    auditor = DEV_PERSONAS["DEV_READONLY_AUDITOR"].to_identity()
    officer = DEV_PERSONAS["DEV_FIN_FRAUD_OFFICER"].to_identity()

    with pytest.raises(PermissionError):
        apply_officer_ai_review(
            current,
            OfficerReviewRequest(
                decision="ACCEPTED",
                reason="Auditors must never submit reviews.",
                expected_version=1,
            ),
            actor=auditor,
        )

    with pytest.raises(ValueError, match="Stale"):
        apply_officer_ai_review(
            current,
            OfficerReviewRequest(
                decision="ACCEPTED",
                reason="Stale version should fail cleanly.",
                expected_version=99,
            ),
            actor=officer,
        )

    corrected = apply_officer_ai_review(
        current,
        OfficerReviewRequest(
            decision="CORRECTED",
            corrected_summary_text="Officer-verified UPI collect hold confirmed at PSP.",
            reason="Verified hold ticket reference against bank desk.",
            expected_version=1,
        ),
        actor=officer,
        now=datetime(2026, 12, 5, 6, 0, tzinfo=UTC),
    )
    # Original AI summary text remains untouched alongside separate officer correction.
    assert corrected.summary_text == current.summary_text
    assert corrected.review_status == "CORRECTED"
    assert (
        corrected.officer_review.corrected_summary_text
        == "Officer-verified UPI collect hold confirmed at PSP."
    )
    assert corrected.officer_review.previous_summary_reference == current.summary_text
    assert corrected.record_version == 2


def test_priority_assessment_separation_and_authorized_manual_override() -> None:
    raw_prio: dict[str, Any] = {
        "grievance_id": "CIP-DEMO-2026-0042",
        "current_priority": "P1",  # Untrusted input attempts to alter current priority.
        "current_severity": "LOW",
        "is_emergency": False,
        "record_version": 5,
        "availability_status": "AVAILABLE",
        "recommended_priority": "P1",
        "recommended_severity": "CRITICAL",
        "urgency_assessment": {
            "level": "IMMEDIATE",
            "summary": "Time-sensitive financial hold window",
            "basis": "Documented Cyber Financial SOP",
        },
        "affected_population": None,
        "assessment_explanation": "Advisory aligns with immediate bank freeze window.",
        "assessment_source": "DOCUMENTED_SOP_FIXTURE",
        "policy_or_model_version": "sop-v1",
        "data_provenance": "DEMONSTRATION",
        "is_demo": True,
        "assessed_at": "2026-12-05T05:00:00Z",
        "review_status": "REVIEW_PENDING",
        "latest_override": None,
    }
    validated = validate_provider_priority_output(
        raw_prio,
        current_priority="P2",
        current_severity="HIGH",
        is_emergency=True,
    )
    # Operational state stays pinned to canonical DB values, separate from recommendation.
    assert validated.current_priority == "P2"
    assert validated.current_severity == "HIGH"
    assert validated.is_emergency is True
    assert validated.recommended_priority == "P1"

    auditor = DEV_PERSONAS["DEV_READONLY_AUDITOR"].to_identity()
    with pytest.raises(PermissionError):
        apply_manual_priority_override(
            validated,
            PriorityOverrideRequest(
                new_priority="P1",
                reason="Auditor override attempt must fail.",
                expected_version=5,
            ),
            actor=auditor,
        )

    officer = DEV_PERSONAS["DEV_FIN_FRAUD_OFFICER"].to_identity()
    with pytest.raises(ValueError, match="Stale priority version"):
        apply_manual_priority_override(
            validated,
            PriorityOverrideRequest(
                new_priority="P1",
                reason="Stale version check.",
                expected_version=1,
            ),
            actor=officer,
        )

    updated = apply_manual_priority_override(
        validated,
        PriorityOverrideRequest(
            new_priority="P1",
            reason="Officer confirmed multiple active victims awaiting PSP hold.",
            expected_version=5,
        ),
        actor=officer,
        now=datetime(2026, 12, 5, 6, 30, tzinfo=UTC),
    )
    assert updated.current_priority == "P1"
    assert updated.record_version == 6
    assert updated.latest_override is not None
    assert updated.latest_override.previous_priority == "P2"
    assert updated.latest_override.updated_priority == "P1"
    assert updated.latest_override.actor_id == officer.actor_id


def test_provider_cannot_forge_officer_verified_or_review_or_cross_case_refs() -> None:
    # 1. Forged OFFICER_VERIFIED claim from provider must be rejected.
    forged_claim_payload = _valid_ai_payload()
    forged_claim_payload["extracted_facts"][0]["claim_type"] = "OFFICER_VERIFIED"
    with pytest.raises(ProviderValidationError, match="OFFICER_VERIFIED"):
        validate_provider_ai_output(forged_claim_payload)

    # 2. Forged officer review status/identity from provider must be rejected.
    with pytest.raises(ProviderValidationError, match="officer review"):
        validate_provider_ai_output(_valid_ai_payload(review_status="ACCEPTED"))

    # 3. Cross-grievance source reference and unknown taxonomy rejected.
    cross_ref_payload = _valid_ai_payload()
    cross_ref_payload["source_references"] = [
        {
            "source_kind": "INTAKE_NARRATIVE",
            "source_id": "CIP-DEMO-2026-0084:intake",
            "excerpt_label": "Restricted case leak attempt",
        }
    ]
    with pytest.raises(ProviderValidationError, match="unrelated"):
        validate_provider_ai_output(
            cross_ref_payload,
            expected_grievance_id="CIP-DEMO-2026-0042",
        )

    with pytest.raises(ProviderValidationError, match="Unknown taxonomy domain"):
        validate_provider_ai_output(
            _valid_ai_payload(suggested_domain_id="INVENTED_DOMAIN"),
            expected_grievance_id="CIP-DEMO-2026-0042",
            valid_domains={"CYBERCRIME", "PROPERTY_THEFT"},
        )


def test_external_ai_disabled_by_default_and_blocks_sensitive_non_restricted_pii() -> None:
    non_restricted_sensitive = IntelligenceProviderInput(
        grievance_id="CIP-DEMO-2026-0051",
        domain_id="CYBERCRIME",
        category_id="CYBER_IDENTITY_THEFT",
        workspace_id="CYBERCRIME_WORKSPACE",
        is_restricted=False,
        taxonomy_version="1.0.0-frozen",
        intake_narrative_untrusted="Sensitive PII narrative",
        translated_narrative_untrusted=None,
        current_priority="P2",
        current_severity="HIGH",
        is_emergency=False,
        is_external_provider=True,
        external_ai_authorized=False,
        contains_sensitive_pii=True,
    )
    # Disabled by default even before restricted check.
    with pytest.raises(ExternalAiTransmissionBlockedError, match="disabled by default"):
        ensure_external_transmission_allowed(non_restricted_sensitive)

    # Even if policy enables external AI, contains_sensitive_pii blocks non-restricted PII.
    authorized_sensitive = replace(non_restricted_sensitive, external_ai_authorized=True)
    with pytest.raises(ExternalAiTransmissionBlockedError, match="sensitive PII"):
        ensure_external_transmission_allowed(authorized_sensitive)


def test_calibration_and_accept_never_auto_verifies_claims() -> None:
    uncalibrated = validate_provider_ai_output(
        _valid_ai_payload(
            classification_confidence=0.81,
            confidence_unavailable_reason=None,
        ),
        is_demo_case=True,
    )
    assert uncalibrated.classification_confidence_calibration == "UNCALIBRATED"

    officer = DEV_PERSONAS["DEV_FIN_FRAUD_OFFICER"].to_identity()
    accepted = apply_officer_ai_review(
        uncalibrated,
        OfficerReviewRequest(
            decision="ACCEPTED",
            reason="Accepted overall overview only.",
            expected_version=1,
        ),
        actor=officer,
    )
    assert accepted.review_status == "ACCEPTED"
    assert accepted.extracted_facts[0].claim_type == "CITIZEN_REPORTED"
    assert accepted.extracted_facts[1].claim_type == "AI_SUGGESTED"
