"""Isolated B05 Historical Case Memory & Duplicate Detection Service Orchestrator.

Prepared cleanly within the Individual Case Intelligence ownership scope. Shared API
endpoints (`/historical-cases`, `/duplicates`, `/duplicates/review`), Alembic revision
`0007_case_historical_duplicates`, `can_review_duplicates` persona flags, and
`location_service.py` recurrence wiring remain gated on shared-contract approval.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.audit import InMemoryAuditLog
from app.core.authz import authorize_case_read, can_actor_access_grievance
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.historical_duplicate import (
    CaseDuplicateDetectionResponse,
    CaseHistoricalMemoryResponse,
    DuplicateCandidateItemModel,
    DuplicateMatchingSignalsModel,
    DuplicateRelationshipTypeLiteral,
    DuplicateReviewHistoryItemModel,
    DuplicateReviewRequest,
    DuplicateReviewStatusLiteral,
    DuplicateSemanticSignalModel,
    HistoricalRetrievalFilterModel,
)
from app.services.duplicate_detection_provider import (
    DuplicateCandidateProvider,
    DuplicateDetectionQuery,
    UnavailableDuplicateCandidateProvider,
    apply_human_duplicate_review,
    canonical_relationship_pair,
    compute_authorized_duplicate_clusters,
    compute_domain_category_compatibility,
    compute_geographic_signal,
    compute_temporal_signal,
    extract_authorized_reference_tokens,
    is_exact_normalized_text_match,
    safe_detect_duplicates,
)
from app.services.grievance_repo import (
    GrievanceRepository,
    StoredGrievance,
    VersionConflictError,
)
from app.services.historical_case_provider import (
    HistoricalCaseProvider,
    HistoricalRetrievalQuery,
    UnavailableHistoricalCaseProvider,
    safe_retrieve_historical_cases,
)


@dataclass(slots=True)
class StoredDuplicateLink:
    """Canonical pair relationship state mirroring proposed 0007 schema."""

    link_id: str
    canonical_low_grievance_id: str
    canonical_high_grievance_id: str
    relationship_type: DuplicateRelationshipTypeLiteral
    review_status: DuplicateReviewStatusLiteral
    candidate_provenance: str
    link_version: int
    source_grievance_version_snapshot: int
    target_grievance_version_snapshot: int
    last_reviewed_by_actor_id: str | None = None
    last_reviewed_at: datetime | None = None
    last_review_reason: str | None = None
    signals_snapshot: dict[str, Any] = field(default_factory=dict)


class InMemoryDuplicateRelationshipStore:
    """Canonical pair & append-only human review store preserving original grievances."""

    def __init__(self) -> None:
        self._links: dict[tuple[str, str], StoredDuplicateLink] = {}
        self._reviews: dict[tuple[str, str], list[DuplicateReviewHistoryItemModel]] = {}

    def get_link(self, grievance_id_a: str, grievance_id_b: str) -> StoredDuplicateLink | None:
        pair = canonical_relationship_pair(grievance_id_a, grievance_id_b)
        return self._links.get(pair)

    def list_links_for_grievance(self, grievance_id: str) -> list[StoredDuplicateLink]:
        return [link for pair, link in self._links.items() if grievance_id in pair]

    def list_reviews_for_grievance(
        self, grievance_id: str
    ) -> list[DuplicateReviewHistoryItemModel]:
        items: list[DuplicateReviewHistoryItemModel] = []
        for pair, reviews in self._reviews.items():
            if grievance_id in pair:
                items.extend(reviews)
        items.sort(key=lambda r: r.reviewed_at, reverse=True)
        return items

    def get_confirmed_duplicate_pairs(
        self, accessible_grievance_ids: set[str]
    ) -> list[tuple[str, str]]:
        """Return active CONFIRMED_DUPLICATE pairs strictly inside caller's scope."""
        return [
            pair
            for pair, link in self._links.items()
            if link.relationship_type == "CONFIRMED_DUPLICATE"
            and pair[0] in accessible_grievance_ids
            and pair[1] in accessible_grievance_ids
        ]

    def upsert_review(
        self,
        *,
        source_grievance_id: str,
        target_grievance_id: str,
        target_relationship_type: DuplicateRelationshipTypeLiteral,
        review_status: DuplicateReviewStatusLiteral,
        actor: AdministratorIdentity,
        reason: str,
        source_version: int,
        target_version: int,
        expected_link_version: int | None,
        candidate_provenance: str,
        signals_snapshot: dict[str, Any],
        reviewed_at: datetime,
        data_provenance: str = "NONE",
        audit_entry: Any | None = None,
    ) -> tuple[StoredDuplicateLink, DuplicateReviewHistoryItemModel]:
        _ = (data_provenance, audit_entry)
        low_id, high_id = canonical_relationship_pair(source_grievance_id, target_grievance_id)
        pair = (low_id, high_id)
        existing = self._links.get(pair)
        current_version = existing.link_version if existing is not None else 1
        if expected_link_version is not None and expected_link_version != current_version:
            raise VersionConflictError(
                f"Expected link version {expected_link_version}, found {current_version}."
            )
        next_version = current_version + 1
        link_id = existing.link_id if existing is not None else f"lnk_{uuid.uuid4().hex[:14]}"
        previous_type = existing.relationship_type if existing is not None else None

        updated = StoredDuplicateLink(
            link_id=link_id,
            canonical_low_grievance_id=low_id,
            canonical_high_grievance_id=high_id,
            relationship_type=target_relationship_type,
            review_status=review_status,
            candidate_provenance=candidate_provenance,
            link_version=next_version,
            source_grievance_version_snapshot=source_version,
            target_grievance_version_snapshot=target_version,
            last_reviewed_by_actor_id=actor.actor_id,
            last_reviewed_at=reviewed_at,
            last_review_reason=reason,
            signals_snapshot=dict(signals_snapshot),
        )
        review_item = DuplicateReviewHistoryItemModel(
            review_id=f"drw_{uuid.uuid4().hex[:14]}",
            link_id=link_id,
            previous_relationship_type=previous_type,
            new_relationship_type=target_relationship_type,
            actor_id=actor.actor_id,
            actor_name=actor.display_name,
            actor_role=actor.roles[0] if actor.roles else actor.role_label,
            reason=reason,
            source_version_at_review=source_version,
            target_version_at_review=target_version,
            link_version_after=next_version,
            reviewed_at=reviewed_at,
        )
        self._links[pair] = updated
        self._reviews.setdefault(pair, []).insert(0, review_item)
        return updated, review_item


class CaseHistoricalDuplicateService:
    """Isolated B05 M09 + M10 orchestration enforcing RBAC/ABAC and human governance."""

    def __init__(
        self,
        *,
        repo: GrievanceRepository,
        audit_log: InMemoryAuditLog,
        historical_provider: HistoricalCaseProvider | None = None,
        semantic_duplicate_provider: DuplicateCandidateProvider | None = None,
        relationship_store: Any | None = None,
        temporal_window_hours: float = 72.0,
        geographic_window_meters: float = 2000.0,
    ) -> None:
        self._repo = repo
        self._audit_log = audit_log
        self._historical_provider: HistoricalCaseProvider = (
            historical_provider or UnavailableHistoricalCaseProvider()
        )
        self._semantic_provider: DuplicateCandidateProvider = (
            semantic_duplicate_provider or UnavailableDuplicateCandidateProvider()
        )
        self._store = relationship_store or InMemoryDuplicateRelationshipStore()
        self._temporal_window_hours = temporal_window_hours
        self._geographic_window_meters = geographic_window_meters

    def _require_existing(self, grievance_id: str) -> StoredGrievance:
        item = self._repo.get_by_id(grievance_id)
        if item is None:
            raise AppError(
                status_code=404,
                code="CASE_NOT_FOUND",
                title="Case Not Found",
                message=f"Grievance '{grievance_id}' was not found.",
            )
        return item

    @staticmethod
    def _has_sensitive_clearance(actor: AdministratorIdentity) -> bool:
        return bool(
            actor.sensitive_clearance
            and actor.permissions.can_view_sensitive_fields
            and "ROLE_READONLY_AUDITOR" not in actor.roles
        )

    def _get_narrative_text(self, item: StoredGrievance) -> str:
        intake = self._repo.get_intake_by_grievance_id(item.grievance_id)
        if intake is not None and intake.original_complaint_text:
            return intake.original_complaint_text
        return f"{item.title} {item.summary}"

    def get_historical_cases(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        filters: HistoricalRetrievalFilterModel | None = None,
        request_id: str = "req_b05_hist",
    ) -> CaseHistoricalMemoryResponse:
        item = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=item,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        self._audit_log.record(
            event_type="HISTORICAL_CASES_ACCESSED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance_id}:historical-cases",
            outcome="SUCCESS",
            reason_code="AUTHORIZED_HISTORICAL_RETRIEVAL",
            request_id=request_id,
        )
        applied = filters or HistoricalRetrievalFilterModel()
        intake = self._repo.get_intake_by_grievance_id(item.grievance_id)
        has_pii = bool(intake is not None and intake.narrative_has_sensitive_pii)
        can_view_sensitive = self._has_sensitive_clearance(actor)

        query = HistoricalRetrievalQuery(
            grievance_id=item.grievance_id,
            domain_id=item.domain_id,
            category_id=item.category_id,
            workspace_id=item.workspace_id,
            jurisdiction_id=item.jurisdiction_id,
            is_restricted=item.is_restricted,
            query_narrative_untrusted=(
                item.summary if not can_view_sensitive else self._get_narrative_text(item)
            ),
            filters=applied,
            allowed_workspaces=tuple(actor.workspace_ids),
            allowed_domains=tuple(actor.allowed_domains),
            allowed_categories=tuple(actor.allowed_categories),
            allowed_jurisdictions=tuple(actor.jurisdiction_scopes),
            actor_sensitive_clearance=can_view_sensitive,
            is_external_provider=getattr(self._historical_provider, "is_external", False),
            external_retrieval_authorized=False,
            contains_sensitive_pii=has_pii,
            is_demo_case=item.is_demo,
        )
        subjects = {g.grievance_id: g for g in self._repo.list_all()}
        return safe_retrieve_historical_cases(
            self._historical_provider,
            query,
            actor=actor,
            operational_subjects_by_id=subjects,
        )

    def get_duplicate_candidates(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        request_id: str = "req_b05_dup",
        emit_audit: bool = True,
    ) -> CaseDuplicateDetectionResponse:
        source = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=source,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        if emit_audit:
            self._audit_log.record(
                event_type="DUPLICATE_CANDIDATES_ACCESSED",
                actor_id=actor.actor_id,
                persona_id=actor.persona_id,
                target_resource=f"grievance:{grievance_id}:duplicates",
                outcome="SUCCESS",
                reason_code="AUTHORIZED_DUPLICATE_DETECTION",
                request_id=request_id,
            )
        can_view_sensitive = self._has_sensitive_clearance(actor)
        source_text = self._get_narrative_text(source)
        source_tokens = extract_authorized_reference_tokens(
            text=source_text,
            dynamic_fields=source.dynamic_fields,
            can_view_sensitive=can_view_sensitive,
        )
        source_loc = self._repo.get_location_record(source.grievance_id)
        source_time = (
            source_loc.incident_occurred_at
            if source_loc is not None and source_loc.incident_occurred_at is not None
            else source.submitted_at
        )
        time_basis = (
            "INCIDENT_OCCURRED_AT"
            if source_loc is not None and source_loc.incident_occurred_at is not None
            else "REGISTERED_AT"
        )

        all_cases = self._repo.list_all()

        # Optional semantic enrichment (fail-closed if unavailable)
        semantic_by_target: dict[str, DuplicateSemanticSignalModel] = {}
        if not isinstance(self._semantic_provider, UnavailableDuplicateCandidateProvider):
            sem_query = DuplicateDetectionQuery(
                grievance_id=source.grievance_id,
                source_grievance_version=source.version,
                domain_id=source.domain_id,
                category_id=source.category_id,
                workspace_id=source.workspace_id,
                jurisdiction_id=source.jurisdiction_id,
                is_restricted=source.is_restricted,
                is_external_provider=getattr(self._semantic_provider, "is_external", False),
                external_detection_authorized=False,
                is_demo_case=source.is_demo,
            )
            subjects_map = {g.grievance_id: g for g in all_cases}
            sem_resp = safe_detect_duplicates(
                self._semantic_provider,
                sem_query,
                actor=actor,
                candidate_subjects_by_id=subjects_map,
            )
            for cand in sem_resp.candidates:
                if cand.signals.semantic_similarity is not None:
                    semantic_by_target[cand.target_grievance_id] = (
                        cand.signals.semantic_similarity
                    )

        authorized_others: list[StoredGrievance] = []
        for other in all_cases:
            if other.grievance_id == source.grievance_id:
                continue
            if can_actor_access_grievance(actor, other)[0]:
                authorized_others.append(other)

        accessible_ids = {source.grievance_id} | {o.grievance_id for o in authorized_others}
        confirmed_pairs = self._store.get_confirmed_duplicate_pairs(accessible_ids)
        clusters = compute_authorized_duplicate_clusters(
            accessible_grievance_ids=accessible_ids,
            confirmed_links=confirmed_pairs,
        )

        candidates: list[DuplicateCandidateItemModel] = []
        for other in authorized_others:
            other_text = self._get_narrative_text(other)
            exact_match = is_exact_normalized_text_match(
                source_text, other_text
            ) or is_exact_normalized_text_match(source.summary, other.summary)
            other_tokens = extract_authorized_reference_tokens(
                text=other_text,
                dynamic_fields=other.dynamic_fields,
                can_view_sensitive=can_view_sensitive,
            )
            shared_refs = sorted(source_tokens & other_tokens)
            other_loc = self._repo.get_location_record(other.grievance_id)
            other_time = (
                other_loc.incident_occurred_at
                if other_loc is not None and other_loc.incident_occurred_at is not None
                else other.submitted_at
            )
            temporal_sig = compute_temporal_signal(
                source_time,
                other_time,
                time_basis=time_basis,
                window_days=max(1, int(self._temporal_window_hours // 24) or 1),
            )
            geo_sig = None
            if source_loc is not None and other_loc is not None:
                geo_sig = compute_geographic_signal(
                    lat_a=source_loc.latitude,
                    lng_a=source_loc.longitude,
                    precision_a=source_loc.coordinate_precision,
                    accuracy_a_meters=source_loc.accuracy_radius_meters,
                    lat_b=other_loc.latitude,
                    lng_b=other_loc.longitude,
                    precision_b=other_loc.coordinate_precision,
                    accuracy_b_meters=other_loc.accuracy_radius_meters,
                    radius_meters=self._geographic_window_meters,
                )
            compat = compute_domain_category_compatibility(
                domain_a=source.domain_id,
                category_a=source.category_id,
                domain_b=other.domain_id,
                category_b=other.category_id,
            )
            sem_sig = semantic_by_target.get(other.grievance_id)
            stored_link = self._store.get_link(source.grievance_id, other.grievance_id)

            near_geo = bool(
                geo_sig is not None
                and geo_sig.distance_meters <= self._geographic_window_meters
            )
            strong_signal = (
                exact_match
                or bool(shared_refs)
                or sem_sig is not None
                or (
                    compat == "EXACT_CATEGORY_MATCH"
                    and temporal_sig is not None
                    and temporal_sig.within_window
                    and near_geo
                )
            )
            if not strong_signal and stored_link is None:
                continue

            low_id, high_id = canonical_relationship_pair(
                source.grievance_id, other.grievance_id
            )
            rel_type: DuplicateRelationshipTypeLiteral = (
                stored_link.relationship_type
                if stored_link is not None
                else (
                    "POTENTIAL_DUPLICATE"
                    if (exact_match or bool(shared_refs) or sem_sig is not None)
                    else "RELATED_INCIDENT"
                )
            )
            rev_status: DuplicateReviewStatusLiteral = (
                stored_link.review_status
                if stored_link is not None
                else "UNREVIEWED_CANDIDATE"
            )
            excerpt = (
                "[Redacted summary — sensitive clearance required]"
                if (other.is_restricted and not can_view_sensitive)
                else other.summary[:400]
            )
            candidates.append(
                DuplicateCandidateItemModel(
                    link_id=stored_link.link_id if stored_link is not None else None,
                    canonical_low_grievance_id=low_id,
                    canonical_high_grievance_id=high_id,
                    target_grievance_id=other.grievance_id,
                    target_case_reference=other.case_reference,
                    target_title=other.title,
                    target_domain_id=other.domain_id,
                    target_category_label=other.category_label,
                    target_status=other.status,
                    target_priority=other.priority,
                    target_jurisdiction_id=other.jurisdiction_id,
                    target_version=other.version,
                    excerpt_redacted=excerpt,
                    excerpt_is_redacted=bool(other.is_restricted and not can_view_sensitive),
                    relationship_type=rel_type,
                    review_status=rev_status,
                    candidate_provenance=(
                        "RAG_SEMANTIC_PROVIDER"
                        if sem_sig is not None
                        else "RULE_BASED_SIGNALS"
                    ),
                    link_version=stored_link.link_version if stored_link is not None else 1,
                    cluster_id=(
                        clusters.get(other.grievance_id)
                        if rel_type == "CONFIRMED_DUPLICATE"
                        else None
                    ),
                    signals=DuplicateMatchingSignalsModel(
                        exact_normalized_text_match=exact_match,
                        shared_authorized_references=shared_refs,
                        semantic_similarity=sem_sig,
                        temporal_proximity=temporal_sig,
                        geographic_proximity=geo_sig,
                        domain_category_compatibility=compat,
                    ),
                    last_reviewed_by_actor_id=(
                        stored_link.last_reviewed_by_actor_id
                        if stored_link is not None
                        else None
                    ),
                    last_reviewed_at=(
                        stored_link.last_reviewed_at if stored_link is not None else None
                    ),
                    last_review_reason=(
                        stored_link.last_review_reason if stored_link is not None else None
                    ),
                    can_open_target=True,
                )
            )

        cluster_id = clusters.get(source.grievance_id)
        cluster_size = sum(1 for cid in clusters.values() if cid == cluster_id)
        visible_reviews = [
            r
            for r in self._store.list_reviews_for_grievance(source.grievance_id)
            if any(c.link_id == r.link_id for c in candidates)
        ]

        return CaseDuplicateDetectionResponse(
            grievance_id=source.grievance_id,
            source_grievance_version=source.version,
            availability_status="AVAILABLE",
            unavailable_reason=None,
            provider_id="CIPHER_DETERMINISTIC_DUPLICATE_ENGINE",
            model_version="b05-deterministic-v1",
            retrieved_at=datetime.now(UTC),
            data_provenance="DEMONSTRATION" if source.is_demo else "VERIFIED_REAL",
            is_demo=source.is_demo,
            confirmed_duplicate_cluster_id=cluster_id if cluster_size > 1 else None,
            confirmed_duplicate_cluster_size=cluster_size,
            candidates=candidates,
            review_history=visible_reviews,
        )

    def review_duplicate_relationship(
        self,
        *,
        actor: AdministratorIdentity,
        grievance_id: str,
        payload: DuplicateReviewRequest,
        can_review_duplicates: bool | None = None,
        request_id: str = "req_b05_rev",
    ) -> CaseDuplicateDetectionResponse:
        effective_can_review = (
            bool(actor.permissions.can_review_duplicates)
            if can_review_duplicates is None
            else can_review_duplicates
        )
        source = self._require_existing(grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=source,
            audit_log=self._audit_log,
            request_id=request_id,
        )
        target = self._require_existing(payload.target_grievance_id)
        authorize_case_read(
            actor=actor,
            grievance=target,
            audit_log=self._audit_log,
            request_id=request_id,
        )

        current = self.get_duplicate_candidates(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
        )
        now = datetime.now(UTC)
        try:
            updated_response = apply_human_duplicate_review(
                current,
                payload,
                actor=actor,
                source_subject=source,
                target_subject=target,
                require_explicit_duplicate_permission=True,
                can_review_duplicates=effective_can_review,
                now=now,
            )
        except PermissionError as exc:
            raise AppError(
                status_code=403,
                code="FORBIDDEN_DUPLICATE_REVIEW",
                title="Duplicate Review Not Permitted",
                message=str(exc),
            ) from exc
        except ValueError as exc:
            msg = str(exc)
            if "Stale " in msg:
                raise AppError(
                    status_code=409,
                    code="VERSION_CONFLICT",
                    title="Case or Link Modified Concurrently",
                    message=msg,
                ) from exc
            raise AppError(
                status_code=422,
                code="INVALID_DUPLICATE_REVIEW",
                title="Invalid Duplicate Review Request",
                message=msg,
            ) from exc

        low_id, high_id = canonical_relationship_pair(source.grievance_id, target.grievance_id)
        matched = next(
            c
            for c in updated_response.candidates
            if c.canonical_low_grievance_id == low_id
            and c.canonical_high_grievance_id == high_id
        )
        audit_entry = self._audit_log.build_entry(
            event_type="DUPLICATE_RELATIONSHIP_REVIEWED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{source.grievance_id}:duplicates:{target.grievance_id}",
            outcome="SUCCESS",
            reason_code=f"DUPLICATE_REVIEW_{matched.relationship_type}",
            request_id=request_id,
            created_at=now,
        )
        try:
            self._store.upsert_review(
                source_grievance_id=source.grievance_id,
                target_grievance_id=target.grievance_id,
                target_relationship_type=matched.relationship_type,
                review_status=matched.review_status,
                actor=actor,
                reason=payload.reason.strip(),
                source_version=source.version,
                target_version=target.version,
                expected_link_version=payload.expected_link_version,
                candidate_provenance=matched.candidate_provenance,
                signals_snapshot=matched.signals.model_dump(mode="json"),
                reviewed_at=now,
                data_provenance="DEMONSTRATION" if source.is_demo else "VERIFIED_REAL",
                audit_entry=audit_entry,
            )
        except VersionConflictError as exc:
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                title="Link Modified Concurrently",
                message=str(exc),
            ) from exc

        self._audit_log.append_committed_entry(audit_entry)

        return self.get_duplicate_candidates(
            actor=actor,
            grievance_id=grievance_id,
            request_id=request_id,
            emit_audit=False,
        )
