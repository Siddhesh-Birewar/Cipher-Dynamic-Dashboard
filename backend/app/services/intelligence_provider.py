import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from pydantic import ValidationError

from app.schemas.auth import AdministratorIdentity
from app.schemas.case_intelligence import (
    AiReviewHistoryItem,
    CaseAiIntelligenceResponse,
    CasePriorityAssessmentResponse,
    OfficerReviewRecord,
    OfficerReviewRequest,
    PriorityOverrideRecord,
    PriorityOverrideRequest,
    SourceReferenceItem,
)
from app.schemas.grievance import PriorityLiteral, SeverityLiteral

_GRIEVANCE_ID_REF_RE = re.compile(r"\bCIP-(?:DEMO-)?[0-9]{4}-[0-9]{4,}\b", re.IGNORECASE)


class ProviderValidationError(ValueError):
    """Raised when an untrusted AI provider output fails strict contract validation."""


class ExternalAiTransmissionBlockedError(PermissionError):
    """Raised if caller attempts to send sensitive data to unauthorized external AI."""


@dataclass(frozen=True, slots=True)
class IntelligenceProviderInput:
    """Bounded, untrusted input envelope passed to a replaceable AI provider."""

    grievance_id: str
    domain_id: str
    category_id: str
    workspace_id: str
    is_restricted: bool
    taxonomy_version: str
    intake_narrative_untrusted: str | None
    translated_narrative_untrusted: str | None
    current_priority: PriorityLiteral
    current_severity: SeverityLiteral
    is_emergency: bool
    is_external_provider: bool = False
    external_ai_authorized: bool = False
    contains_sensitive_pii: bool = False
    evidence_count: int = 0
    source_grievance_version: int = 1
    is_demo_case: bool = True


class CaseIntelligenceProvider(Protocol):
    """Replaceable interface supporting teammate classifiers or verified AI backends."""

    provider_id: str
    supports_restricted_cases: bool

    def assess_case(
        self, payload: IntelligenceProviderInput
    ) -> CaseAiIntelligenceResponse: ...

    def assess_priority(
        self, payload: IntelligenceProviderInput
    ) -> CasePriorityAssessmentResponse: ...


def ensure_external_transmission_allowed(payload: IntelligenceProviderInput) -> None:
    """Block unauthorized external transmission or sensitive PII egress."""
    if not payload.is_external_provider:
        return
    if not payload.external_ai_authorized:
        raise ExternalAiTransmissionBlockedError(
            "External AI transmission is disabled by default until explicit policy "
            "authorization and data-minimization contracts are enabled."
        )
    if payload.is_restricted:
        raise ExternalAiTransmissionBlockedError(
            "Restricted safeguarding records (WOMEN_SAFETY / CHILD_PROTECTION / "
            "SENSITIVE_CONTENT_REVIEW) must never leave the local security boundary."
        )
    if payload.contains_sensitive_pii:
        raise ExternalAiTransmissionBlockedError(
            "Records containing unredacted or flagged sensitive PII must never be "
            "transmitted to external AI services."
        )


def _validate_single_source_reference(
    ref: SourceReferenceItem | None,
    *,
    expected_grievance_id: str | None,
    evidence_count: int | None,
) -> None:
    if ref is None:
        return
    if (
        expected_grievance_id is not None
        and ref.referenced_grievance_id is not None
        and ref.referenced_grievance_id != expected_grievance_id
    ):
        raise ProviderValidationError(
            f"Source reference targets unrelated grievance '{ref.referenced_grievance_id}'."
        )
    if expected_grievance_id is not None:
        for text_blob in (ref.source_id, ref.excerpt_label):
            for match in _GRIEVANCE_ID_REF_RE.findall(text_blob):
                if match.upper() != expected_grievance_id.upper():
                    raise ProviderValidationError(
                        f"Source reference cites unrelated grievance '{match}'."
                    )
    if ref.source_kind == "EVIDENCE_REF" and evidence_count == 0:
        raise ProviderValidationError(
            "Source reference cites EVIDENCE_REF on a grievance with zero evidence records."
        )


def validate_provider_ai_output(
    raw: Any,
    *,
    expected_grievance_id: str | None = None,
    valid_domains: set[str] | None = None,
    valid_categories: set[str] | None = None,
    evidence_count: int | None = None,
    is_demo_case: bool | None = None,
) -> CaseAiIntelligenceResponse:
    """Strictly validate untrusted AI provider output and enforce factual grounding bounds."""
    try:
        parsed = CaseAiIntelligenceResponse.model_validate(raw)
    except ValidationError as exc:
        raise ProviderValidationError(
            f"Untrusted AI provider payload failed validation: {exc.error_count()} issue(s)."
        ) from exc

    if expected_grievance_id is not None and parsed.grievance_id != expected_grievance_id:
        raise ProviderValidationError(
            f"AI provider payload grievance_id '{parsed.grievance_id}' does not match "
            f"target '{expected_grievance_id}'."
        )

    # AI providers must NEVER assert officer-verified claim status or forge officer reviews.
    for fact in parsed.extracted_facts:
        if fact.claim_type == "OFFICER_VERIFIED":
            raise ProviderValidationError(
                "Untrusted AI provider cannot assert OFFICER_VERIFIED claim status on facts."
            )
        _validate_single_source_reference(
            fact.source_reference,
            expected_grievance_id=expected_grievance_id,
            evidence_count=evidence_count,
        )
    for entity in parsed.extracted_entities:
        if entity.claim_type == "OFFICER_VERIFIED":
            raise ProviderValidationError(
                "AI provider cannot assert OFFICER_VERIFIED claim status on entities."
            )
        _validate_single_source_reference(
            entity.source_reference,
            expected_grievance_id=expected_grievance_id,
            evidence_count=evidence_count,
        )
    for event in parsed.extracted_events:
        if event.claim_type == "OFFICER_VERIFIED":
            raise ProviderValidationError(
                "Untrusted AI provider cannot assert OFFICER_VERIFIED claim status on events."
            )
        _validate_single_source_reference(
            event.source_reference,
            expected_grievance_id=expected_grievance_id,
            evidence_count=evidence_count,
        )
    for src in parsed.source_references:
        _validate_single_source_reference(
            src,
            expected_grievance_id=expected_grievance_id,
            evidence_count=evidence_count,
        )

    if (
        parsed.review_status in {"ACCEPTED", "CORRECTED", "REJECTED"}
        or parsed.officer_review.reviewer_actor_id is not None
        or parsed.officer_review.corrected_summary_text is not None
        or parsed.officer_review.reviewed_at is not None
    ):
        raise ProviderValidationError(
            "Untrusted AI provider cannot forge officer review decisions or identity."
        )

    if (
        valid_domains is not None
        and parsed.suggested_domain_id is not None
        and parsed.suggested_domain_id not in valid_domains
    ):
        raise ProviderValidationError(
            f"Unknown taxonomy domain '{parsed.suggested_domain_id}' in provider output."
        )
    if (
        valid_categories is not None
        and parsed.suggested_category_id is not None
        and parsed.suggested_category_id not in valid_categories
    ):
        raise ProviderValidationError(
            f"Unknown taxonomy category '{parsed.suggested_category_id}' in provider output."
        )

    if is_demo_case is True and parsed.data_provenance == "VERIFIED_REAL":
        raise ProviderValidationError(
            "Demo fixture assessment cannot be labeled with VERIFIED_REAL provenance."
        )

    return parsed


def validate_provider_priority_output(
    raw: Any,
    *,
    current_priority: PriorityLiteral,
    current_severity: SeverityLiteral,
    is_emergency: bool,
    expected_grievance_id: str | None = None,
    is_demo_case: bool | None = None,
) -> CasePriorityAssessmentResponse:
    """Validate untrusted priority assessment without overriding operational values."""
    try:
        parsed = CasePriorityAssessmentResponse.model_validate(raw)
    except ValidationError as exc:
        raise ProviderValidationError(
            f"Priority assessment payload failed validation: {exc.error_count()} issue(s)."
        ) from exc

    if expected_grievance_id is not None and parsed.grievance_id != expected_grievance_id:
        raise ProviderValidationError(
            f"Priority assessment grievance_id '{parsed.grievance_id}' does not match "
            f"target '{expected_grievance_id}'."
        )
    if is_demo_case is True and parsed.data_provenance == "VERIFIED_REAL":
        raise ProviderValidationError(
            "Demo fixture priority assessment cannot carry VERIFIED_REAL provenance."
        )

    # Operational priority, severity, and emergency flags always come from canonical DB state,
    # and latest_override cannot be forged by the untrusted AI provider.
    return parsed.model_copy(
        update={
            "current_priority": current_priority,
            "current_severity": current_severity,
            "is_emergency": is_emergency,
            "latest_override": None,
            "override_history": [],
        }
    )


def redact_intelligence_for_actor(
    response: CaseAiIntelligenceResponse,
    *,
    actor: AdministratorIdentity,
    case_is_restricted: bool = False,
    underlying_has_sensitive_pii: bool = False,
) -> CaseAiIntelligenceResponse:
    """Redact sensitive summary, facts, entities, and source links when lacking clearance."""
    can_view_sensitive = (
        actor.permissions.can_view_sensitive_fields
        and actor.sensitive_clearance
        and "ROLE_READONLY_AUDITOR" not in actor.roles
    )
    if can_view_sensitive:
        return response

    mask_all_sensitive = case_is_restricted or underlying_has_sensitive_pii
    redacted_facts = [
        fact.model_copy(
            update={
                "statement": "[REDACTED — Sensitive clearance required]",
                "is_masked": True,
                "source_reference": None,
            }
        )
        if fact.is_sensitive_pii or (mask_all_sensitive and response.summary_has_sensitive_pii)
        else fact
        for fact in response.extracted_facts
    ]
    redacted_entities = [
        entity.model_copy(
            update={"display_value": "[REDACTED]", "is_masked": True, "source_reference": None}
        )
        if entity.is_sensitive_pii
        else entity
        for entity in response.extracted_entities
    ]
    redacted_sources = [
        src.model_copy(update={"excerpt_label": "[REDACTED SOURCE EXCERPT]"})
        if src.requires_sensitive_clearance or underlying_has_sensitive_pii
        else src
        for src in response.source_references
    ]
    should_mask_summary = response.summary_text is not None and (
        response.summary_has_sensitive_pii or underlying_has_sensitive_pii
    )
    redacted_summary = (
        "[REDACTED — Sensitive clearance required]"
        if should_mask_summary
        else response.summary_text
    )
    redacted_officer_review = (
        response.officer_review.model_copy(
            update={
                "previous_summary_reference": (
                    "[REDACTED]"
                    if response.officer_review.previous_summary_reference is not None
                    else None
                ),
                "corrected_summary_text": (
                    "[REDACTED — Sensitive clearance required]"
                    if response.officer_review.corrected_summary_text is not None
                    else None
                ),
            }
        )
        if should_mask_summary
        else response.officer_review
    )
    redacted_history = [
        item.model_copy(
            update={
                "corrected_summary_text": (
                    "[REDACTED — Sensitive clearance required]"
                    if should_mask_summary and item.corrected_summary_text is not None
                    else item.corrected_summary_text
                )
            }
        )
        for item in response.review_history
    ]
    return response.model_copy(
        update={
            "summary_text": redacted_summary,
            "summary_is_masked": should_mask_summary,
            "extracted_facts": redacted_facts,
            "extracted_entities": redacted_entities,
            "source_references": redacted_sources,
            "officer_review": redacted_officer_review,
            "review_history": redacted_history,
        }
    )


class UnavailableCaseIntelligenceProvider:
    """Authoritative default provider returning honest unavailable states."""

    provider_id = "NONE"
    supports_restricted_cases = False

    def assess_case(self, payload: IntelligenceProviderInput) -> CaseAiIntelligenceResponse:
        return CaseAiIntelligenceResponse(
            grievance_id=payload.grievance_id,
            assessment_id=None,
            assessment_version=0,
            source_grievance_version=payload.source_grievance_version,
            is_active=True,
            is_stale=False,
            availability_status="UNAVAILABLE",
            unavailable_reason=(
                "No validated AI summarization or classification provider is enabled in this "
                "baseline environment."
            ),
            provider_id=None,
            model_version=None,
            data_provenance="NONE",
            is_demo=payload.is_demo_case,
            assessed_at=None,
            created_at=None,
            classification_confidence=None,
            classification_confidence_calibration="UNAVAILABLE",
            review_status="NOT_ASSESSED",
            officer_review=OfficerReviewRecord(review_status="NOT_ASSESSED"),
        )

    def assess_priority(
        self, payload: IntelligenceProviderInput
    ) -> CasePriorityAssessmentResponse:
        return CasePriorityAssessmentResponse(
            grievance_id=payload.grievance_id,
            assessment_id=None,
            assessment_version=0,
            source_grievance_version=payload.source_grievance_version,
            is_active=True,
            is_stale=False,
            current_priority=payload.current_priority,
            current_severity=payload.current_severity,
            is_emergency=payload.is_emergency,
            record_version=payload.source_grievance_version,
            availability_status="UNAVAILABLE",
            unavailable_reason=(
                "No validated grievance priority policy model or external assessment "
                "provider is active; operational priority remains human-managed."
            ),
            data_provenance="NONE",
            is_demo=payload.is_demo_case,
            review_status="NOT_ASSESSED",
        )


def safe_assess_case(
    provider: CaseIntelligenceProvider,
    payload: IntelligenceProviderInput,
    *,
    actor: AdministratorIdentity,
    valid_domains: set[str] | None = None,
    valid_categories: set[str] | None = None,
) -> CaseAiIntelligenceResponse:
    """Invoke a replaceable provider safely with fail-closed validation and PII redaction."""
    try:
        ensure_external_transmission_allowed(payload)
        raw = provider.assess_case(payload)
        validated = validate_provider_ai_output(
            raw,
            expected_grievance_id=payload.grievance_id,
            valid_domains=valid_domains,
            valid_categories=valid_categories,
            evidence_count=payload.evidence_count,
            is_demo_case=payload.is_demo_case,
        )
        return redact_intelligence_for_actor(
            validated,
            actor=actor,
            case_is_restricted=payload.is_restricted,
            underlying_has_sensitive_pii=payload.contains_sensitive_pii,
        )
    except (ExternalAiTransmissionBlockedError, ProviderValidationError, Exception):
        return CaseAiIntelligenceResponse(
            grievance_id=payload.grievance_id,
            assessment_id=None,
            assessment_version=0,
            source_grievance_version=payload.source_grievance_version,
            is_active=True,
            is_stale=False,
            availability_status="PROVIDER_ERROR",
            unavailable_reason=(
                "AI intelligence provider failed validation or privacy guardrails and was "
                "blocked safely."
            ),
            provider_id=getattr(provider, "provider_id", None),
            data_provenance="NONE",
            is_demo=payload.is_demo_case,
            classification_confidence=None,
            classification_confidence_calibration="UNAVAILABLE",
            review_status="NOT_ASSESSED",
        )


def apply_officer_ai_review(
    current: CaseAiIntelligenceResponse,
    request: OfficerReviewRequest,
    *,
    actor: AdministratorIdentity,
    now: datetime | None = None,
) -> CaseAiIntelligenceResponse:
    """Apply authorized officer decision without altering original AI output or claims."""
    if not actor.permissions.can_update_status or "ROLE_READONLY_AUDITOR" in actor.roles:
        raise PermissionError("Read-only or non-mutating actors cannot review AI summaries.")
    if current.availability_status not in {"AVAILABLE", "RESTRICTED_REDACTION"}:
        raise ValueError("Cannot review an unavailable or unassessed AI intelligence record.")
    if request.assessment_id is not None and request.assessment_id != current.assessment_id:
        raise ValueError(
            f"Stale assessment ID '{request.assessment_id}'; active assessment is "
            f"'{current.assessment_id}'."
        )
    if (
        request.expected_assessment_version is not None
        and request.expected_assessment_version != current.assessment_version
    ):
        raise ValueError(
            f"Stale assessment version {request.expected_assessment_version}; active "
            f"version is {current.assessment_version}."
        )
    if current.record_version != request.expected_version:
        raise ValueError(
            f"Stale record version {request.expected_version}; "
            f"current is {current.record_version}."
        )
    ts = now or datetime.now(UTC)
    next_version = current.record_version + 1
    corrected_clean = (
        request.corrected_summary_text.strip()
        if request.decision == "CORRECTED" and request.corrected_summary_text
        else None
    )
    reason_clean = request.reason.strip()
    review = OfficerReviewRecord(
        assessment_id=current.assessment_id,
        assessment_version=current.assessment_version,
        review_status=request.decision,
        reviewer_actor_id=actor.actor_id,
        reviewer_name=actor.display_name,
        reviewed_at=ts,
        previous_summary_reference=current.summary_text,
        corrected_summary_text=corrected_clean,
        correction_reason=reason_clean,
        record_version=next_version,
    )
    history_item = AiReviewHistoryItem(
        review_event_id=f"air_{uuid.uuid4().hex[:14]}",
        assessment_id=current.assessment_id or "in_memory_assessment",
        assessment_version=current.assessment_version,
        actor_id=actor.actor_id,
        actor_name=actor.display_name,
        actor_role=actor.roles[0] if actor.roles else actor.role_label,
        previous_review_status=current.review_status,
        updated_review_status=request.decision,
        correction_reason=reason_clean,
        corrected_summary_text=corrected_clean,
        reviewed_at=ts,
    )
    # Note: Accepting an AI summary NEVER promotes CITIZEN_REPORTED / AI_SUGGESTED
    # extracted claims to OFFICER_VERIFIED.
    return current.model_copy(
        update={
            "review_status": request.decision,
            "record_version": next_version,
            "officer_review": review,
            "review_history": [history_item, *current.review_history],
        }
    )


def apply_manual_priority_override(
    current: CasePriorityAssessmentResponse,
    request: PriorityOverrideRequest,
    *,
    actor: AdministratorIdentity,
    now: datetime | None = None,
) -> CasePriorityAssessmentResponse:
    """Execute an authorized human priority override with version check & audit record."""
    if (
        not actor.permissions.can_update_status
        or not actor.permissions.can_escalate_cases
        or "ROLE_READONLY_AUDITOR" in actor.roles
    ):
        raise PermissionError("Actor lacks authority to override operational case priority.")
    if current.record_version != request.expected_version:
        raise ValueError(
            f"Stale priority version {request.expected_version}; "
            f"current is {current.record_version}."
        )
    ts = now or datetime.now(UTC)
    next_version = current.record_version + 1
    override_entry = PriorityOverrideRecord(
        override_id=f"ovr_{uuid.uuid4().hex[:14]}",
        assessment_id=current.assessment_id,
        previous_priority=current.current_priority,
        updated_priority=request.new_priority,
        actor_id=actor.actor_id,
        actor_name=actor.display_name,
        actor_role=actor.roles[0] if actor.roles else actor.role_label,
        reason=request.reason,
        overridden_at=ts,
        record_version=next_version,
    )
    return current.model_copy(
        update={
            "current_priority": request.new_priority,
            "record_version": next_version,
            "review_status": "CORRECTED",
            "latest_override": override_entry,
            "override_history": [override_entry, *current.override_history],
        }
    )
