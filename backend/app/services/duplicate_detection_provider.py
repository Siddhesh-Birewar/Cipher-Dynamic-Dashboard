import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from pydantic import ValidationError

from app.core.authz import GrievanceAccessSubject, can_actor_access_grievance
from app.schemas.auth import AdministratorIdentity
from app.schemas.historical_duplicate import (
    CaseDuplicateDetectionResponse,
    DomainCategoryCompatibilityLiteral,
    DuplicateCandidateItemModel,
    DuplicateGeographicSignalModel,
    DuplicateReviewHistoryItemModel,
    DuplicateReviewRequest,
    DuplicateTemporalSignalModel,
    TemporalTimeBasisLiteral,
)
from app.services.location_service import APPROXIMATE_PRECISIONS, haversine_distance_meters

_WHITESPACE_RE = re.compile(r"\s+")
_UNSAFE_HTML_RE = re.compile(
    r"<\s*/?\s*script|javascript:|onerror\s*=|onload\s*=|<\s*iframe",
    re.IGNORECASE,
)


class DuplicateProviderValidationError(ValueError):
    """Raised when an untrusted duplicate provider violates structural or safety bounds."""


class ExternalDuplicateTransmissionBlockedError(PermissionError):
    """Raised when restricted or sensitive grievance data attempts unauthorized egress."""


def canonical_relationship_pair(grievance_id_a: str, grievance_id_b: str) -> tuple[str, str]:
    """Return lexicographically ordered pair while strictly rejecting self-links."""
    a = grievance_id_a.strip()
    b = grievance_id_b.strip()
    if not a or not b:
        raise ValueError("Both grievance IDs must be non-empty.")
    if a == b:
        raise ValueError(f"Self-link is forbidden for grievance '{a}'.")
    return (a, b) if a < b else (b, a)


def normalize_text_for_exact_match(text: str | None) -> str:
    """Normalize punctuation/case/whitespace deterministically for exact-text comparison."""
    if not text:
        return ""
    return _WHITESPACE_RE.sub(" ", text.strip().casefold())


def is_exact_normalized_text_match(text_a: str | None, text_b: str | None) -> bool:
    """Compare two normalized grievance texts safely without fabricated similarity scores."""
    norm_a = normalize_text_for_exact_match(text_a)
    norm_b = normalize_text_for_exact_match(text_b)
    return bool(norm_a and norm_b and norm_a == norm_b)


def compute_temporal_signal(
    ts_a: datetime | None,
    ts_b: datetime | None,
    *,
    time_basis: TemporalTimeBasisLiteral,
    window_days: int = 30,
) -> DuplicateTemporalSignalModel | None:
    """Reuse B04 timestamp discipline; returns None when timestamps are missing."""
    if ts_a is None or ts_b is None:
        return None
    delta_hours = abs((ts_a - ts_b).total_seconds()) / 3600.0
    return DuplicateTemporalSignalModel(
        delta_hours=round(delta_hours, 2),
        time_basis=time_basis,
        within_window=delta_hours <= float(window_days * 24),
    )


def compute_geographic_signal(
    *,
    lat_a: float | None,
    lng_a: float | None,
    precision_a: str,
    accuracy_a_meters: float | None,
    lat_b: float | None,
    lng_b: float | None,
    precision_b: str,
    accuracy_b_meters: float | None,
    radius_meters: float = 5000.0,
) -> DuplicateGeographicSignalModel | None:
    """Reuse B04 Haversine distance computation and uncertainty awareness."""
    if lat_a is None or lng_a is None or lat_b is None or lng_b is None:
        return None
    dist = haversine_distance_meters(lat_a, lng_a, lat_b, lng_b)
    uncertain = (
        precision_a in APPROXIMATE_PRECISIONS
        or precision_b in APPROXIMATE_PRECISIONS
        or dist > radius_meters
    )
    combined_acc = (accuracy_a_meters or 0.0) + (accuracy_b_meters or 0.0)
    note = (
        f"Approximate geometry (±{round(combined_acc)}m combined uncertainty)"
        if uncertain
        else None
    )
    return DuplicateGeographicSignalModel(
        distance_meters=round(dist, 1),
        precision_a=precision_a,
        precision_b=precision_b,
        is_uncertain_distance_match=uncertain,
        uncertainty_note=note,
    )


def compute_domain_category_compatibility(
    *,
    domain_a: str,
    category_a: str,
    domain_b: str,
    category_b: str,
) -> DomainCategoryCompatibilityLiteral:
    """Classify domain/category overlap without numeric heuristic weighting."""
    if domain_a == domain_b and category_a == category_b:
        return "EXACT_CATEGORY_MATCH"
    if domain_a == domain_b:
        return "SAME_DOMAIN_DIFFERENT_CATEGORY"
    return "CROSS_DOMAIN_RELATED"


def compute_authorized_duplicate_clusters(
    *,
    accessible_grievance_ids: set[str],
    confirmed_links: list[tuple[str, str]],
) -> dict[str, str]:
    """Derive connected-component cluster keys inside the caller's authorized subgraph.

    Restricted or unauthorized grievances omitted from accessible_grievance_ids can never join
    a component or leak cluster membership to an unauthorized caller.
    """
    parent: dict[str, str] = {gid: gid for gid in accessible_grievance_ids}

    def find(node: str) -> str:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra == rb:
            return
        # Deterministic canonical cluster ID = lexicographically smallest grievance_id.
        if ra < rb:
            parent[rb] = ra
        else:
            parent[ra] = rb

    for gid_a, gid_b in confirmed_links:
        if gid_a == gid_b:
            continue
        if gid_a in accessible_grievance_ids and gid_b in accessible_grievance_ids:
            union(gid_a, gid_b)

    return {gid: f"CLUSTER:{find(gid)}" for gid in accessible_grievance_ids}


def deduplicate_authorized_recurrence_incidents(
    *,
    active_grievance_id: str,
    authorized_nearby_ids: set[str],
    confirmed_duplicate_edges: list[tuple[str, str]],
) -> tuple[int, int, dict[str, str]]:
    """Collapse CONFIRMED_DUPLICATE clusters strictly inside the authorized spatial set.

    Returns (distinct_incident_count, raw_accessible_case_count, cluster_map).
    Edges touching any unauthorized or out-of-scope grievance are ignored before
    union-find so restricted links can never influence visible counts or leak existence.
    """
    scoped_ids = {active_grievance_id} | set(authorized_nearby_ids)
    cluster_map = compute_authorized_duplicate_clusters(
        accessible_grievance_ids=scoped_ids,
        confirmed_links=confirmed_duplicate_edges,
    )
    distinct_clusters = set(cluster_map.values())
    return len(distinct_clusters), len(scoped_ids), cluster_map


_REFERENCE_TOKEN_RE = re.compile(
    r"\b(?:UTR|TXN|FIR|IMEI|NPCI|REF|CASE)[-_:A-Z0-9]{4,32}\b",
    re.IGNORECASE,
)


def extract_authorized_reference_tokens(
    *,
    text: str | None,
    dynamic_fields: dict[str, Any] | None,
    can_view_sensitive: bool,
) -> set[str]:
    """Extract normalized operational reference tokens only for cleared callers."""
    if not can_view_sensitive:
        return set()
    tokens: set[str] = set()
    if text:
        for match in _REFERENCE_TOKEN_RE.findall(text):
            tokens.add(match.upper())
    if dynamic_fields:
        for key, value in dynamic_fields.items():
            if not isinstance(value, str):
                continue
            key_lower = key.lower()
            if any(k in key_lower for k in ("ref", "utr", "txn", "fir", "imei", "account")):
                cleaned = value.strip().upper()
                if len(cleaned) >= 4:
                    tokens.add(cleaned)
            for match in _REFERENCE_TOKEN_RE.findall(value):
                tokens.add(match.upper())
    return tokens


@dataclass(frozen=True, slots=True)
class DuplicateDetectionQuery:
    """Bounded query context passed to a replaceable duplicate-detection provider."""

    grievance_id: str
    source_grievance_version: int
    domain_id: str
    category_id: str
    workspace_id: str
    jurisdiction_id: str
    is_restricted: bool
    is_external_provider: bool = False
    external_detection_authorized: bool = False
    contains_sensitive_pii: bool = False
    is_demo_case: bool = True


class DuplicateCandidateProvider(Protocol):
    """Replaceable interface for operational duplicate/related candidate detection."""

    provider_id: str
    supports_restricted_cases: bool

    def detect_candidates(
        self, query: DuplicateDetectionQuery
    ) -> CaseDuplicateDetectionResponse: ...


class UnavailableDuplicateCandidateProvider:
    """Honest default returning UNAVAILABLE until teammate retrieval & B05 persistence ship."""

    provider_id = "NONE"
    supports_restricted_cases = False

    def detect_candidates(
        self, query: DuplicateDetectionQuery
    ) -> CaseDuplicateDetectionResponse:
        return CaseDuplicateDetectionResponse(
            grievance_id=query.grievance_id,
            source_grievance_version=query.source_grievance_version,
            availability_status="UNAVAILABLE",
            unavailable_reason=(
                "No live duplicate detection provider or persistent relationship store "
                "is active in this checkpoint baseline; review persistence awaits B05 "
                "shared contract approval."
            ),
            provider_id=None,
            model_version=None,
            retrieved_at=None,
            data_provenance="NONE",
            is_demo=query.is_demo_case,
            candidates=[],
            review_history=[],
        )


def _assert_no_unsafe_markup(value: str | None, *, field_name: str) -> None:
    if value and _UNSAFE_HTML_RE.search(value):
        raise DuplicateProviderValidationError(
            f"Untrusted HTML or script sequence detected in '{field_name}'."
        )


def ensure_external_duplicate_detection_allowed(
    query: DuplicateDetectionQuery,
    *,
    provider: DuplicateCandidateProvider,
) -> None:
    if query.is_restricted and not provider.supports_restricted_cases:
        raise ExternalDuplicateTransmissionBlockedError(
            "Duplicate provider does not support restricted safeguarding records."
        )
    if not query.is_external_provider:
        return
    if not query.external_detection_authorized:
        raise ExternalDuplicateTransmissionBlockedError(
            "External duplicate detection egress is disabled by default."
        )
    if query.is_restricted or query.contains_sensitive_pii:
        raise ExternalDuplicateTransmissionBlockedError(
            "Restricted cases and sensitive PII must never be sent externally for matching."
        )


def validate_provider_duplicate_output(
    raw: Any,
    *,
    expected_grievance_id: str,
    is_demo_case: bool,
    actor: AdministratorIdentity,
    subjects_by_id: dict[str, GrievanceAccessSubject],
    source_is_restricted: bool = False,
) -> CaseDuplicateDetectionResponse:
    """Validate duplicate candidates and strip unauthorized/forged entries pre-exposure."""
    try:
        parsed = CaseDuplicateDetectionResponse.model_validate(raw)
    except ValidationError as exc:
        raise DuplicateProviderValidationError(
            f"Duplicate payload failed schema validation: {exc.error_count()} issue(s)."
        ) from exc

    if parsed.grievance_id != expected_grievance_id:
        raise DuplicateProviderValidationError(
            f"Duplicate payload grievance_id '{parsed.grievance_id}' does not match "
            f"target '{expected_grievance_id}'."
        )
    if is_demo_case and parsed.data_provenance == "VERIFIED_REAL":
        raise DuplicateProviderValidationError(
            "Demo fixture duplicate response cannot claim VERIFIED_REAL provenance."
        )

    can_view_sensitive = (
        actor.permissions.can_view_sensitive_fields
        and actor.sensitive_clearance
        and "ROLE_READONLY_AUDITOR" not in actor.roles
    )

    seen_targets: set[str] = set()
    authorized_candidates: list[DuplicateCandidateItemModel] = []
    for cand in parsed.candidates:
        _assert_no_unsafe_markup(cand.excerpt_redacted, field_name="excerpt_redacted")
        _assert_no_unsafe_markup(cand.target_title, field_name="target_title")
        _assert_no_unsafe_markup(cand.last_review_reason, field_name="last_review_reason")

        if cand.target_grievance_id == expected_grievance_id:
            raise DuplicateProviderValidationError(
                "Candidate list must never link a grievance to itself."
            )
        if cand.target_grievance_id in seen_targets:
            raise DuplicateProviderValidationError(
                f"Duplicate candidate link for '{cand.target_grievance_id}' repeated."
            )
        seen_targets.add(cand.target_grievance_id)

        # Untrusted providers must NEVER assert confirmed human duplicate decisions.
        if (
            cand.relationship_type == "CONFIRMED_DUPLICATE"
            or cand.review_status in {"CONFIRMED_DUPLICATE", "CONFIRMED_RELATED", "DISMISSED"}
            or cand.last_reviewed_by_actor_id is not None
        ):
            raise DuplicateProviderValidationError(
                "Untrusted candidate provider cannot forge human review decisions."
            )

        target_subj = subjects_by_id.get(cand.target_grievance_id)
        if target_subj is None:
            continue
        allowed, _ = can_actor_access_grievance(actor, target_subj)
        if not allowed:
            # Strict omission without leaking existence or suppressed counts.
            continue

        updated_signals = cand.signals
        if not can_view_sensitive:
            # Withhold shared sensitive references & excerpts unless cleared.
            if target_subj.is_restricted or source_is_restricted:
                cand = cand.model_copy(
                    update={
                        "excerpt_redacted": "[REDACTED — Sensitive clearance required]",
                        "excerpt_is_redacted": True,
                    }
                )
            updated_signals = cand.signals.model_copy(
                update={"shared_authorized_references": []}
            )
        cand = cand.model_copy(update={"signals": updated_signals})
        authorized_candidates.append(cand)

    return parsed.model_copy(update={"candidates": authorized_candidates})


def safe_detect_duplicates(
    provider: DuplicateCandidateProvider,
    query: DuplicateDetectionQuery,
    *,
    actor: AdministratorIdentity,
    subjects_by_id: dict[str, GrievanceAccessSubject],
) -> CaseDuplicateDetectionResponse:
    """Invoke a duplicate candidate provider fail-closed with authorization & redaction."""
    try:
        ensure_external_duplicate_detection_allowed(query, provider=provider)
        raw = provider.detect_candidates(query)
        return validate_provider_duplicate_output(
            raw,
            expected_grievance_id=query.grievance_id,
            is_demo_case=query.is_demo_case,
            actor=actor,
            subjects_by_id=subjects_by_id,
            source_is_restricted=query.is_restricted,
        )
    except (
        ExternalDuplicateTransmissionBlockedError,
        DuplicateProviderValidationError,
        Exception,
    ):
        return CaseDuplicateDetectionResponse(
            grievance_id=query.grievance_id,
            source_grievance_version=query.source_grievance_version,
            availability_status="PROVIDER_ERROR",
            unavailable_reason=(
                "Duplicate candidate provider failed validation or privacy guardrails and was "
                "blocked safely."
            ),
            provider_id=getattr(provider, "provider_id", None),
            model_version=None,
            retrieved_at=None,
            data_provenance="NONE",
            is_demo=query.is_demo_case,
            candidates=[],
            review_history=[],
        )


def apply_human_duplicate_review(
    current: CaseDuplicateDetectionResponse,
    request: DuplicateReviewRequest,
    *,
    actor: AdministratorIdentity,
    source_subject: GrievanceAccessSubject,
    target_subject: GrievanceAccessSubject,
    require_explicit_duplicate_permission: bool = False,
    can_review_duplicates: bool | None = None,
    now: datetime | None = None,
) -> CaseDuplicateDetectionResponse:
    """Apply authorized human duplicate/related decision preserving original records."""
    if not actor.permissions.can_update_status or "ROLE_READONLY_AUDITOR" in actor.roles:
        raise PermissionError(
            "Read-only or non-mutating actors cannot review duplicate links."
        )
    if require_explicit_duplicate_permission and not bool(can_review_duplicates):
        raise PermissionError("Actor lacks explicit duplicate-relationship review permission.")

    allowed_src, _ = can_actor_access_grievance(actor, source_subject)
    allowed_tgt, _ = can_actor_access_grievance(actor, target_subject)
    if not (allowed_src and allowed_tgt):
        raise PermissionError(
            "Actor is not authorized to link across the target grievance pair."
        )

    low_id, high_id = canonical_relationship_pair(
        request.source_grievance_id, request.target_grievance_id
    )
    if request.source_grievance_id != current.grievance_id:
        raise ValueError("Review source_grievance_id must match the active response case.")
    if request.expected_source_version != current.source_grievance_version:
        raise ValueError(
            f"Stale source grievance version {request.expected_source_version}; "
            f"current is {current.source_grievance_version}."
        )

    idx = next(
        (
            i
            for i, c in enumerate(current.candidates)
            if c.canonical_low_grievance_id == low_id
            and c.canonical_high_grievance_id == high_id
        ),
        None,
    )
    if idx is None:
        raise ValueError(
            f"No candidate relationship exists between '{low_id}' and '{high_id}'."
        )

    existing = current.candidates[idx]
    if request.expected_target_version != existing.target_version:
        raise ValueError(
            f"Stale target grievance version {request.expected_target_version}; "
            f"current is {existing.target_version}."
        )
    if (
        request.expected_link_version is not None
        and request.expected_link_version != existing.link_version
    ):
        raise ValueError(
            f"Stale relationship link version {request.expected_link_version}; "
            f"current is {existing.link_version}."
        )

    ts = now or datetime.now(UTC)
    next_link_version = existing.link_version + 1
    link_id = existing.link_id or f"lnk_{uuid.uuid4().hex[:14]}"
    was_confirmed = existing.relationship_type == "CONFIRMED_DUPLICATE"
    is_reversal = was_confirmed and request.target_relationship_type != "CONFIRMED_DUPLICATE"

    if request.target_relationship_type == "CONFIRMED_DUPLICATE":
        new_review_status = "CONFIRMED_DUPLICATE"
    elif request.target_relationship_type == "RELATED_INCIDENT":
        new_review_status = "REVERSED" if is_reversal else "CONFIRMED_RELATED"
    elif request.target_relationship_type == "DISMISSED":
        new_review_status = "REVERSED" if is_reversal else "DISMISSED"
    elif is_reversal:
        new_review_status = "REVERSED"
    else:
        new_review_status = "UNREVIEWED_CANDIDATE"

    reason_clean = request.reason.strip()
    updated_candidate = existing.model_copy(
        update={
            "link_id": link_id,
            "relationship_type": request.target_relationship_type,
            "review_status": new_review_status,
            "link_version": next_link_version,
            "last_reviewed_by_actor_id": actor.actor_id,
            "last_reviewed_at": ts,
            "last_review_reason": reason_clean,
        }
    )
    updated_candidates = list(current.candidates)
    updated_candidates[idx] = updated_candidate

    history_item = DuplicateReviewHistoryItemModel(
        review_id=f"drw_{uuid.uuid4().hex[:14]}",
        link_id=link_id,
        previous_relationship_type=existing.relationship_type,
        new_relationship_type=request.target_relationship_type,
        actor_id=actor.actor_id,
        actor_name=actor.display_name,
        actor_role=actor.roles[0] if actor.roles else actor.role_label,
        reason=reason_clean,
        source_version_at_review=current.source_grievance_version,
        target_version_at_review=existing.target_version,
        link_version_after=next_link_version,
        reviewed_at=ts,
    )

    confirmed_pairs = [
        (c.canonical_low_grievance_id, c.canonical_high_grievance_id)
        for c in updated_candidates
        if c.relationship_type == "CONFIRMED_DUPLICATE"
    ]
    accessible_nodes = {current.grievance_id} | {
        c.target_grievance_id for c in updated_candidates
    }
    clusters = compute_authorized_duplicate_clusters(
        accessible_grievance_ids=accessible_nodes,
        confirmed_links=confirmed_pairs,
    )
    cluster_id = clusters.get(current.grievance_id)
    cluster_size = sum(1 for cid in clusters.values() if cid == cluster_id)
    updated_candidates = [
        c.model_copy(
            update={
                "cluster_id": clusters.get(c.target_grievance_id)
                if c.relationship_type == "CONFIRMED_DUPLICATE"
                else None
            }
        )
        for c in updated_candidates
    ]

    return current.model_copy(
        update={
            "confirmed_duplicate_cluster_id": cluster_id if cluster_size > 1 else None,
            "confirmed_duplicate_cluster_size": cluster_size,
            "candidates": updated_candidates,
            "review_history": [history_item, *current.review_history],
        }
    )
