from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Protocol

import httpx
from pydantic import ValidationError

from app.core.authz import GrievanceAccessSubject, can_actor_access_grievance
from app.schemas.auth import AdministratorIdentity
from app.schemas.historical_duplicate import (
    CaseHistoricalMemoryResponse,
    HistoricalCaseMatchItemModel,
    HistoricalComparisonRowModel,
    HistoricalRetrievalFilterModel,
    HistoricalSimilarityIndicatorModel,
)

if TYPE_CHECKING:
    from app.services.grievance_repo import GrievanceRepository, StoredGrievance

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


_TOKEN_RE = re.compile(r"[a-z0-9]{3,}", re.IGNORECASE)
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "was",
        "are",
        "have",
        "has",
        "not",
        "via",
        "case",
        "grievance",
    }
)


def _tokenize_for_lexical_similarity(text: str | None) -> set[str]:
    if not text:
        return set()
    return {t.lower() for t in _TOKEN_RE.findall(text) if t.lower() not in _STOPWORDS}


def _lexical_jaccard_score(text_a: str | None, text_b: str | None) -> float:
    toks_a = _tokenize_for_lexical_similarity(text_a)
    toks_b = _tokenize_for_lexical_similarity(text_b)
    if not toks_a or not toks_b:
        return 0.0
    union = toks_a | toks_b
    return round(len(toks_a & toks_b) / len(union), 4) if union else 0.0


def _extract_verified_resolution(item: StoredGrievance) -> tuple[bool, str | None]:
    """Return (outcome_available, resolution_summary) ONLY for genuinely resolved cases."""
    if item.status not in {"RESOLVED", "CLOSED"}:
        return False, None
    for evt in sorted(item.timeline, key=lambda e: e.created_at, reverse=True):
        if evt.metadata.get("to_status") in {"RESOLVED", "CLOSED"} or evt.event_type in {
            "CASE_RESOLVED",
            "CASE_CLOSED",
        }:
            summary = evt.description.strip()
            if summary:
                return True, summary[:800]
    return False, None


class RepositoryHistoricalCaseProvider:
    """Authorized operational precedent provider querying resolved repository grievances."""

    provider_id = "CIPHER_OPERATIONAL_PRECEDENT_REPO"
    supports_workspace_filtering = True
    supports_restricted_cases = True
    is_external = False

    def __init__(self, repo: GrievanceRepository) -> None:
        self._repo = repo

    def retrieve_similar_cases(
        self, query: HistoricalRetrievalQuery
    ) -> CaseHistoricalMemoryResponse:
        now = datetime.now(UTC)
        source = self._repo.get_by_id(query.grievance_id)
        if source is None:
            return UnavailableHistoricalCaseProvider().retrieve_similar_cases(query)

        if query.filters.source_kind in {"DATASET_CORPUS", "SOP_DOCUMENT"}:
            return CaseHistoricalMemoryResponse(
                grievance_id=query.grievance_id,
                availability_status="AVAILABLE",
                unavailable_reason=None,
                provider_id=self.provider_id,
                model_version="b05-lexical-v1",
                retrieved_at=now,
                data_provenance="DEMONSTRATION" if query.is_demo_case else "VERIFIED_REAL",
                is_demo=query.is_demo_case,
                opa_workspace_enforced=True,
                applied_filters=query.filters,
                matches=[],
                sop_references=[],
            )

        cutoff = (
            now - timedelta(days=query.filters.time_window_days)
            if query.filters.time_window_days is not None
            else None
        )
        scored: list[tuple[float, HistoricalCaseMatchItemModel]] = []
        for candidate in self._repo.list_all():
            if candidate.grievance_id == query.grievance_id:
                continue
            if candidate.workspace_id not in query.allowed_workspaces:
                continue
            if candidate.domain_id not in query.allowed_domains:
                continue
            if candidate.category_id not in query.allowed_categories:
                continue
            if (
                "ALL" not in query.allowed_jurisdictions
                and candidate.jurisdiction_id not in query.allowed_jurisdictions
            ):
                continue
            if candidate.is_restricted and not query.actor_sensitive_clearance:
                continue
            if query.filters.domain_id and candidate.domain_id != query.filters.domain_id:
                continue
            if (
                query.filters.category_id
                and candidate.category_id != query.filters.category_id
            ):
                continue
            if (
                query.filters.jurisdiction_scope == "SAME_JURISDICTION"
                and candidate.jurisdiction_id != query.jurisdiction_id
            ):
                continue
            if cutoff is not None and candidate.submitted_at < cutoff:
                continue

            outcome_ok, res_summary = _extract_verified_resolution(candidate)
            if query.filters.verified_resolution_only and not outcome_ok:
                continue

            cand_text = f"{candidate.title} {candidate.summary}"
            score = _lexical_jaccard_score(query.query_narrative_untrusted, cand_text)
            if score <= 0.0 and candidate.category_id != query.category_id:
                continue

            excerpt = (
                "[Redacted summary — sensitive clearance required]"
                if (candidate.is_restricted and not query.actor_sensitive_clearance)
                else candidate.summary[:500]
            )
            comp_rows = [
                HistoricalComparisonRowModel(
                    field_label="Domain & Category",
                    active_case_value=f"{source.domain_label} / {source.category_label}",
                    active_claim_status="SYSTEM_METADATA",
                    candidate_value=f"{candidate.domain_label} / {candidate.category_label}",
                    candidate_provenance="VERIFIED_OPERATIONAL",
                    comparison_note=(
                        "Exact category match"
                        if candidate.category_id == source.category_id
                        else "Same-domain or related precedent"
                    ),
                ),
                HistoricalComparisonRowModel(
                    field_label="Operational Status",
                    active_case_value=source.status,
                    active_claim_status="SYSTEM_METADATA",
                    candidate_value=candidate.status,
                    candidate_provenance="VERIFIED_OPERATIONAL",
                    comparison_note=(
                        "Verified operational resolution recorded"
                        if outcome_ok
                        else "No verified resolution summary recorded"
                    ),
                ),
                HistoricalComparisonRowModel(
                    field_label="Jurisdiction",
                    active_case_value=source.jurisdiction_id,
                    active_claim_status="SYSTEM_METADATA",
                    candidate_value=candidate.jurisdiction_id,
                    candidate_provenance="VERIFIED_OPERATIONAL",
                    comparison_note=(
                        "Same jurisdiction"
                        if candidate.jurisdiction_id == source.jurisdiction_id
                        else "Cross-jurisdiction authorized precedent"
                    ),
                ),
            ]
            match_item = HistoricalCaseMatchItemModel(
                match_id=f"hist_op_{candidate.grievance_id}",
                source_record_id=candidate.grievance_id,
                source_kind="OPERATIONAL_CASE",
                source_dataset_or_system="CIPHER Operational Grievance Repository",
                data_provenance="DEMONSTRATION" if candidate.is_demo else "VERIFIED_REAL",
                domain_id=candidate.domain_id,
                category_id=candidate.category_id,
                workspace_id=candidate.workspace_id,
                jurisdiction_id=candidate.jurisdiction_id,
                relevant_excerpt=excerpt,
                excerpt_is_redacted=bool(
                    candidate.is_restricted and not query.actor_sensitive_clearance
                ),
                similarity=HistoricalSimilarityIndicatorModel(
                    score=score,
                    score_semantics="LEXICAL_BM25_RANK",
                    model_version="b05-lexical-v1",
                    retrieved_at=now,
                    interpretation_note=(
                        "Lexical token overlap reflects text similarity only; "
                        "not a calibrated probability of identical resolution."
                    ),
                ),
                outcome_available=outcome_ok,
                resolution_status=(
                    "VERIFIED_OPERATIONAL_RESOLUTION" if outcome_ok else "NOT_RECORDED"
                ),
                resolution_summary=res_summary,
                resolution_provenance=("CIPHER_OPERATIONAL_TIMELINE" if outcome_ok else None),
                referenced_grievance_id=candidate.grievance_id,
                referenced_case_reference=candidate.case_reference,
                can_open_reference=True,
                recorded_at=candidate.submitted_at,
                comparison_rows=comp_rows,
            )
            scored.append((score, match_item))

        scored.sort(key=lambda pair: (-pair[0], pair[1].source_record_id))
        limited = [item for _, item in scored[: query.filters.limit]]
        return CaseHistoricalMemoryResponse(
            grievance_id=query.grievance_id,
            availability_status="AVAILABLE",
            unavailable_reason=None,
            provider_id=self.provider_id,
            model_version="b05-lexical-v1",
            retrieved_at=now,
            data_provenance="DEMONSTRATION" if query.is_demo_case else "VERIFIED_REAL",
            is_demo=query.is_demo_case,
            opa_workspace_enforced=True,
            applied_filters=query.filters,
            matches=limited,
            sop_references=[],
        )


class HttpViewBHistoricalCaseProvider:
    """Fail-closed HTTP adapter for Teammate 2 View B RAG + OPA service."""

    provider_id = "TEAMMATE_VIEW_B_RAG_HTTP"
    supports_workspace_filtering = True
    supports_restricted_cases = False
    is_external = True

    def __init__(
        self,
        *,
        base_url: str | None = None,
        timeout_seconds: float = 5.0,
        max_response_bytes: int = 512_000,
    ) -> None:
        self._base_url = base_url.rstrip("/") if base_url else None
        self._timeout_seconds = timeout_seconds
        self._max_response_bytes = max_response_bytes

    def retrieve_similar_cases(
        self, query: HistoricalRetrievalQuery
    ) -> CaseHistoricalMemoryResponse:
        if not self._base_url:
            return UnavailableHistoricalCaseProvider().retrieve_similar_cases(query)

        payload = {
            "grievance_id": query.grievance_id,
            "domain_id": query.domain_id,
            "category_id": query.category_id,
            "workspace_id": query.workspace_id,
            "jurisdiction_id": query.jurisdiction_id,
            "allowed_workspaces": list(query.allowed_workspaces),
            "allowed_domains": list(query.allowed_domains),
            "allowed_categories": list(query.allowed_categories),
            "query_text": (query.query_narrative_untrusted or "")[:2000],
            "filters": query.filters.model_dump(mode="json"),
        }
        with httpx.Client(timeout=self._timeout_seconds) as client:
            resp = client.post(f"{self._base_url}/api/v1/retrieve", json=payload)
            resp.raise_for_status()
            if len(resp.content) > self._max_response_bytes:
                raise HistoricalProviderValidationError(
                    "View B RAG response exceeded maximum allowed payload bytes."
                )
            return CaseHistoricalMemoryResponse.model_validate(resp.json())


class CompositeHistoricalCaseProvider:
    """Combines operational precedent repository with optional View B RAG/SOP provider."""

    provider_id = "CIPHER_COMPOSITE_HISTORICAL_PROVIDER"
    supports_workspace_filtering = True
    supports_restricted_cases = True
    is_external = False

    def __init__(
        self,
        *,
        operational_provider: HistoricalCaseProvider,
        view_b_provider: HistoricalCaseProvider | None = None,
    ) -> None:
        self._operational = operational_provider
        self._view_b = view_b_provider

    def retrieve_similar_cases(
        self, query: HistoricalRetrievalQuery
    ) -> CaseHistoricalMemoryResponse:
        op_res = self._operational.retrieve_similar_cases(query)
        merged_matches = list(op_res.matches)
        merged_sops = list(op_res.sop_references)

        if (
            self._view_b is not None
            and not query.is_restricted
            and not query.contains_sensitive_pii
            and query.filters.source_kind != "OPERATIONAL_CASE"
        ):
            try:
                vb_res = self._view_b.retrieve_similar_cases(query)
                if vb_res.availability_status == "AVAILABLE":
                    merged_matches.extend(vb_res.matches)
                    merged_sops.extend(vb_res.sop_references)
            except Exception:
                pass

        return op_res.model_copy(
            update={
                "provider_id": self.provider_id,
                "matches": merged_matches[: query.filters.limit],
                "sop_references": merged_sops[:12],
            }
        )
