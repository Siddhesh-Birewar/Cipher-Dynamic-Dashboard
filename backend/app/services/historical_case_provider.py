import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import ValidationError

from app.core.authz import GrievanceAccessSubject, can_actor_access_grievance
from app.schemas.auth import AdministratorIdentity
from app.schemas.historical_duplicate import (
    CaseHistoricalMemoryResponse,
    HistoricalRetrievalFilterModel,
)

_UNSAFE_HTML_RE = re.compile(
    r"<\s*/?\s*script|javascript:|onerror\s*=|onload\s*=|<\s*iframe",
    re.IGNORECASE,
)


class HistoricalProviderValidationError(ValueError):
    """Raised when an untrusted historical retrieval provider violates contract rules."""


class ExternalHistoricalTransmissionBlockedError(PermissionError):
    """Raised if restricted or sensitive data attempts external retrieval egress."""


@dataclass(frozen=True, slots=True)
class HistoricalRetrievalQuery:
    """Bounded, policy-scoped query envelope passed to replaceable retrieval providers."""

    grievance_id: str
    domain_id: str
    category_id: str
    workspace_id: str
    jurisdiction_id: str
    is_restricted: bool
    query_narrative_untrusted: str | None
    filters: HistoricalRetrievalFilterModel = field(
        default_factory=HistoricalRetrievalFilterModel
    )
    allowed_workspaces: tuple[str, ...] = ()
    allowed_domains: tuple[str, ...] = ()
    allowed_categories: tuple[str, ...] = ()
    allowed_jurisdictions: tuple[str, ...] = ()
    actor_sensitive_clearance: bool = False
    is_external_provider: bool = False
    external_retrieval_authorized: bool = False
    contains_sensitive_pii: bool = False
    is_demo_case: bool = True


class HistoricalCaseProvider(Protocol):
    """Replaceable interface compatible with teammate RAG Case Memory + OPA services."""

    provider_id: str
    supports_workspace_filtering: bool
    supports_restricted_cases: bool

    def retrieve_similar_cases(
        self, query: HistoricalRetrievalQuery
    ) -> CaseHistoricalMemoryResponse: ...


class UnavailableHistoricalCaseProvider:
    """Authoritative default returning honest unavailable states until RAG service connects."""

    provider_id = "NONE"
    supports_workspace_filtering = True
    supports_restricted_cases = False

    def retrieve_similar_cases(
        self, query: HistoricalRetrievalQuery
    ) -> CaseHistoricalMemoryResponse:
        return CaseHistoricalMemoryResponse(
            grievance_id=query.grievance_id,
            availability_status="UNAVAILABLE",
            unavailable_reason=(
                "No live RAG historical retrieval provider or indexed View B vector store "
                "is connected in this baseline; teammate 99,214-record case memory and "
                "12-document SOP index remain pending approved integration."
            ),
            provider_id=None,
            model_version=None,
            retrieved_at=None,
            data_provenance="NONE",
            is_demo=query.is_demo_case,
            opa_workspace_enforced=False,
            applied_filters=query.filters,
            matches=[],
            sop_references=[],
        )


def ensure_external_historical_retrieval_allowed(
    query: HistoricalRetrievalQuery,
    *,
    provider: HistoricalCaseProvider,
) -> None:
    """Fail closed before sending queries to an unauthorized or non-isolated provider."""
    if query.is_restricted and not provider.supports_restricted_cases:
        raise ExternalHistoricalTransmissionBlockedError(
            "Historical provider does not support restricted safeguarding cases."
        )
    if not provider.supports_workspace_filtering and not query.is_external_provider:
        raise ExternalHistoricalTransmissionBlockedError(
            "Historical provider cannot enforce mandatory RBAC/ABAC workspace isolation."
        )
    if not query.is_external_provider:
        return
    if not query.external_retrieval_authorized:
        raise ExternalHistoricalTransmissionBlockedError(
            "External historical retrieval is disabled by default."
        )
    if query.is_restricted:
        raise ExternalHistoricalTransmissionBlockedError(
            "Restricted safeguarding records must never leave the local security boundary."
        )
    if query.contains_sensitive_pii:
        raise ExternalHistoricalTransmissionBlockedError(
            "Unredacted or flagged sensitive PII must never leave for external retrieval."
        )
    if not provider.supports_workspace_filtering:
        raise ExternalHistoricalTransmissionBlockedError(
            "External historical provider lacks verified workspace isolation support."
        )


def _assert_no_unsafe_markup(value: str | None, *, field_name: str) -> None:
    if value and _UNSAFE_HTML_RE.search(value):
        raise HistoricalProviderValidationError(
            f"Untrusted HTML or script sequence detected in '{field_name}'."
        )


def validate_provider_historical_output(
    raw: Any,
    *,
    expected_grievance_id: str,
    is_demo_case: bool,
    actor: AdministratorIdentity,
    operational_subjects_by_id: dict[str, GrievanceAccessSubject] | None = None,
    filters: HistoricalRetrievalFilterModel | None = None,
) -> CaseHistoricalMemoryResponse:
    """Strictly validate untrusted retrieval output and apply pre-exposure authorization."""
    try:
        parsed = CaseHistoricalMemoryResponse.model_validate(raw)
    except ValidationError as exc:
        raise HistoricalProviderValidationError(
            f"Historical payload failed schema validation: {exc.error_count()} issue(s)."
        ) from exc

    if parsed.grievance_id != expected_grievance_id:
        raise HistoricalProviderValidationError(
            f"Historical provider grievance_id '{parsed.grievance_id}' does not match "
            f"target '{expected_grievance_id}'."
        )

    if is_demo_case and parsed.data_provenance == "VERIFIED_REAL":
        raise HistoricalProviderValidationError(
            "Demo fixture retrieval response cannot be tagged with VERIFIED_REAL provenance."
        )

    _assert_no_unsafe_markup(parsed.unavailable_reason, field_name="unavailable_reason")

    can_view_sensitive = (
        actor.permissions.can_view_sensitive_fields
        and actor.sensitive_clearance
        and "ROLE_READONLY_AUDITOR" not in actor.roles
    )
    active_filters = filters or parsed.applied_filters

    filtered_matches = []
    for match in parsed.matches:
        _assert_no_unsafe_markup(match.relevant_excerpt, field_name="relevant_excerpt")
        _assert_no_unsafe_markup(match.resolution_summary, field_name="resolution_summary")
        _assert_no_unsafe_markup(match.precedent_notes, field_name="precedent_notes")

        if is_demo_case and match.data_provenance == "VERIFIED_REAL":
            raise HistoricalProviderValidationError(
                "Demo historical match cannot carry VERIFIED_REAL provenance."
            )

        # Fail closed on unauthorized operational cases BEFORE exposing any metadata/count.
        if match.source_kind == "OPERATIONAL_CASE":
            if match.referenced_grievance_id is None or operational_subjects_by_id is None:
                # Never expose unverified/unmapped operational references.
                continue
            subject = operational_subjects_by_id.get(match.referenced_grievance_id)
            if subject is None or subject.is_restricted:
                if subject is None:
                    continue
                allowed, _ = can_actor_access_grievance(actor, subject)
                if not allowed:
                    continue
            else:
                allowed, _ = can_actor_access_grievance(actor, subject)
                if not allowed:
                    continue
        else:
            # Dataset corpus rows carrying workspace/sensitivity tags must match caller scope.
            if match.workspace_id and match.workspace_id not in actor.workspace_ids:
                continue
            if (
                any(
                    "RESTRICTED" in flag.upper() or "CONFIDENTIAL" in flag.upper()
                    for flag in match.sensitivity_flags
                )
                and not can_view_sensitive
            ):
                continue

        # Honor caller filter requests consistently server-side even if provider over-returned.
        if active_filters.domain_id and match.domain_id != active_filters.domain_id:
            continue
        if active_filters.category_id and match.category_id != active_filters.category_id:
            continue
        if (
            active_filters.source_kind in {"OPERATIONAL_CASE", "DATASET_CORPUS"}
            and match.source_kind != active_filters.source_kind
        ):
            continue
        if active_filters.source_kind == "SOP_DOCUMENT":
            continue
        if active_filters.verified_resolution_only and not match.outcome_available:
            continue

        # Sensitive excerpt/comparison redaction when actor lacks clearance.
        has_sensitive_flag = any(
            "SENSITIVE" in flag.upper() or "CONFIDENTIAL" in flag.upper()
            for flag in match.sensitivity_flags
        )
        if has_sensitive_flag and not can_view_sensitive:
            match = match.model_copy(
                update={
                    "relevant_excerpt": "[REDACTED — Sensitive clearance required]",
                    "excerpt_is_redacted": True,
                    "comparison_rows": [],
                }
            )

        filtered_matches.append(match)
        if len(filtered_matches) >= active_filters.limit:
            break

    filtered_sops = []
    if (
        active_filters.source_kind in {"ALL", "SOP_DOCUMENT"}
        and not active_filters.verified_resolution_only
    ):
        for sop in parsed.sop_references:
            _assert_no_unsafe_markup(sop.excerpt, field_name="sop_excerpt")
            if (
                active_filters.domain_id
                and sop.domain.upper() != active_filters.domain_id.upper()
            ):
                continue
            filtered_sops.append(sop)
            if len(filtered_sops) >= active_filters.limit:
                break

    return parsed.model_copy(
        update={
            "applied_filters": active_filters,
            "matches": filtered_matches,
            "sop_references": filtered_sops,
        }
    )


def safe_retrieve_historical_cases(
    provider: HistoricalCaseProvider,
    query: HistoricalRetrievalQuery,
    *,
    actor: AdministratorIdentity,
    operational_subjects_by_id: dict[str, GrievanceAccessSubject] | None = None,
) -> CaseHistoricalMemoryResponse:
    """Invoke a historical retrieval provider fail-closed with authorization & redaction."""
    try:
        ensure_external_historical_retrieval_allowed(query, provider=provider)
        raw = provider.retrieve_similar_cases(query)
        return validate_provider_historical_output(
            raw,
            expected_grievance_id=query.grievance_id,
            is_demo_case=query.is_demo_case,
            actor=actor,
            operational_subjects_by_id=operational_subjects_by_id,
            filters=query.filters,
        )
    except (
        ExternalHistoricalTransmissionBlockedError,
        HistoricalProviderValidationError,
        Exception,
    ):
        return CaseHistoricalMemoryResponse(
            grievance_id=query.grievance_id,
            availability_status="PROVIDER_ERROR",
            unavailable_reason=(
                "Historical retrieval provider failed contract validation or security/OPA "
                "isolation guardrails and was blocked safely."
            ),
            provider_id=getattr(provider, "provider_id", None),
            model_version=None,
            retrieved_at=None,
            data_provenance="NONE",
            is_demo=query.is_demo_case,
            opa_workspace_enforced=False,
            applied_filters=query.filters,
            matches=[],
            sop_references=[],
        )
