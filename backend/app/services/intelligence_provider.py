from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from pydantic import ValidationError

from app.schemas.auth import AdministratorIdentity
from app.schemas.case_intelligence import (
    CaseAiIntelligenceResponse,
    CasePriorityAssessmentResponse,
    OfficerReviewRecord,
    OfficerReviewRequest,
    PriorityOverrideRecord,
    PriorityOverrideRequest,
)
from app.schemas.grievance import PriorityLiteral, SeverityLiteral


class ProviderValidationError(ValueError):
    """Raised when an untrusted AI provider output fails strict contract validation."""


class ExternalAiTransmissionBlockedError(PermissionError):
    """Raised if caller attempts to send restricted or unredacted PII to external AI APIs."""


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
    """Block transmitting restricted cases or unredacted narratives to external AI services."""
    if payload.is_external_provider and payload.is_restricted:
        raise ExternalAiTransmissionBlockedError(
            "Restricted safeguarding records (WOMEN_SAFETY / CHILD_PROTECTION / "
            "SENSITIVE_CONTENT_REVIEW) must never leave the local security boundary."
        )


def validate_provider_ai_output(raw: Any) -> CaseAiIntelligenceResponse:
    """Strictly validate untrusted AI provider output against CaseAiIntelligenceResponse."""
    try:
        return CaseAiIntelligenceResponse.model_validate(raw)
    except ValidationError as exc:
        raise ProviderValidationError(
            f"Untrusted AI provider payload failed validation: {exc.error_count()} issue(s)."
        ) from exc


def validate_provider_priority_output(
    raw: Any,
    *,
    current_priority: PriorityLiteral,
    current_severity: SeverityLiteral,
    is_emergency: bool,
) -> CasePriorityAssessmentResponse:
    """Validate untrusted priority assessment without overriding operational values."""
    try:
        parsed = CasePriorityAssessmentResponse.model_validate(raw)
    except ValidationError as exc:
        raise ProviderValidationError(
            f"Priority assessment payload failed validation: {exc.error_count()} issue(s)."
        ) from exc

    # Operational priority, severity, and emergency flags always come from canonical DB state.
    return parsed.model_copy(
        update={
            "current_priority": current_priority,
            "current_severity": current_severity,
            "is_emergency": is_emergency,
        }
    )


def redact_intelligence_for_actor(
    response: CaseAiIntelligenceResponse,
    *,
    actor: AdministratorIdentity,
) -> CaseAiIntelligenceResponse:
    """Redact sensitive facts, entities, and source links when caller lacks clearance."""
    can_view_sensitive = (
        actor.permissions.can_view_sensitive_fields
        and actor.sensitive_clearance
        and "ROLE_READONLY_AUDITOR" not in actor.roles
    )
    if can_view_sensitive:
        return response

    redacted_facts = [
        fact.model_copy(
            update={
                "statement": "[REDACTED — Sensitive clearance required]",
                "is_masked": True,
                "source_reference": None,
            }
        )
        if fact.is_sensitive_pii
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
        if src.requires_sensitive_clearance
        else src
        for src in response.source_references
    ]
    return response.model_copy(
        update={
            "extracted_facts": redacted_facts,
            "extracted_entities": redacted_entities,
            "source_references": redacted_sources,
        }
    )


class UnavailableCaseIntelligenceProvider:
    """Authoritative default provider returning honest unavailable states."""

    provider_id = "NONE"
    supports_restricted_cases = False

    def assess_case(self, payload: IntelligenceProviderInput) -> CaseAiIntelligenceResponse:
        return CaseAiIntelligenceResponse(
            grievance_id=payload.grievance_id,
            availability_status="UNAVAILABLE",
            unavailable_reason=(
                "No validated AI summarization or classification provider is enabled in this "
                "baseline environment."
            ),
            provider_id=None,
            model_version=None,
            data_provenance="NONE",
            is_demo=True,
            assessed_at=None,
            review_status="NOT_ASSESSED",
            officer_review=OfficerReviewRecord(review_status="NOT_ASSESSED"),
        )

    def assess_priority(
        self, payload: IntelligenceProviderInput
    ) -> CasePriorityAssessmentResponse:
        return CasePriorityAssessmentResponse(
            grievance_id=payload.grievance_id,
            current_priority=payload.current_priority,
            current_severity=payload.current_severity,
            is_emergency=payload.is_emergency,
            availability_status="UNAVAILABLE",
            unavailable_reason=(
                "No validated grievance priority policy model or external assessment "
                "provider is active; operational priority remains human-managed."
            ),
            data_provenance="NONE",
            is_demo=True,
            review_status="NOT_ASSESSED",
        )


def safe_assess_case(
    provider: CaseIntelligenceProvider,
    payload: IntelligenceProviderInput,
    *,
    actor: AdministratorIdentity,
) -> CaseAiIntelligenceResponse:
    """Invoke a replaceable provider safely with fail-closed validation and PII redaction."""
    try:
        ensure_external_transmission_allowed(payload)
        raw = provider.assess_case(payload)
        validated = validate_provider_ai_output(raw)
        return redact_intelligence_for_actor(validated, actor=actor)
    except (ExternalAiTransmissionBlockedError, ProviderValidationError, Exception):
        return CaseAiIntelligenceResponse(
            grievance_id=payload.grievance_id,
            availability_status="PROVIDER_ERROR",
            unavailable_reason=(
                "AI intelligence provider failed validation or privacy guardrails and was "
                "blocked safely."
            ),
            provider_id=getattr(provider, "provider_id", None),
            data_provenance="NONE",
            is_demo=True,
            review_status="NOT_ASSESSED",
        )


def apply_officer_ai_review(
    current: CaseAiIntelligenceResponse,
    request: OfficerReviewRequest,
    *,
    actor: AdministratorIdentity,
    now: datetime | None = None,
) -> CaseAiIntelligenceResponse:
    """Apply an authorized officer decision without mutating original AI output."""
    if not actor.permissions.can_update_status or "ROLE_READONLY_AUDITOR" in actor.roles:
        raise PermissionError("Read-only or non-mutating actors cannot review AI summaries.")
    if current.record_version != request.expected_version:
        raise ValueError(
            f"Stale record version {request.expected_version}; "
            f"current is {current.record_version}."
        )
    ts = now or datetime.now(UTC)
    next_version = current.record_version + 1
    review = OfficerReviewRecord(
        review_status=request.decision,
        reviewer_actor_id=actor.actor_id,
        reviewer_name=actor.display_name,
        reviewed_at=ts,
        previous_summary_reference=current.summary_text,
        corrected_summary_text=(
            request.corrected_summary_text.strip()
            if request.decision == "CORRECTED" and request.corrected_summary_text
            else None
        ),
        correction_reason=request.reason.strip(),
        record_version=next_version,
    )
    return current.model_copy(
        update={
            "review_status": request.decision,
            "record_version": next_version,
            "officer_review": review,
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
        previous_priority=current.current_priority,
        updated_priority=request.new_priority,
        actor_id=actor.actor_id,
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
        }
    )
