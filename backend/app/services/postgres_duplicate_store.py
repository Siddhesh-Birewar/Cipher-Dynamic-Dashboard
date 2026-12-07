"""PostgreSQL-backed canonical pair & append-only review store for B05 duplicates."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal, cast

from sqlalchemy import or_, select

from app.core.database import DatabaseManager
from app.models.grievance import (
    AuditLogModel,
    GrievanceRelationshipLinkModel,
    GrievanceRelationshipReviewModel,
)
from app.schemas.auth import AdministratorIdentity
from app.schemas.historical_duplicate import (
    DuplicateRelationshipTypeLiteral,
    DuplicateReviewHistoryItemModel,
    DuplicateReviewStatusLiteral,
)
from app.services.case_historical_duplicate_service import StoredDuplicateLink
from app.services.duplicate_detection_provider import canonical_relationship_pair
from app.services.grievance_repo import VersionConflictError


class PostgresDuplicateRelationshipStore:
    """Transactional PostgreSQL persistence for B05 duplicate links & review history."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db_manager = db_manager

    @staticmethod
    def _to_stored_link(row: GrievanceRelationshipLinkModel) -> StoredDuplicateLink:
        return StoredDuplicateLink(
            link_id=row.link_id,
            canonical_low_grievance_id=row.canonical_low_grievance_id,
            canonical_high_grievance_id=row.canonical_high_grievance_id,
            relationship_type=cast(DuplicateRelationshipTypeLiteral, row.relationship_type),
            review_status=cast(DuplicateReviewStatusLiteral, row.review_status),
            candidate_provenance=row.candidate_provenance,
            link_version=row.link_version,
            source_grievance_version_snapshot=row.source_grievance_version_snapshot,
            target_grievance_version_snapshot=row.target_grievance_version_snapshot,
            last_reviewed_by_actor_id=row.last_reviewed_by_actor_id,
            last_reviewed_at=row.last_reviewed_at,
            last_review_reason=row.last_review_reason,
            signals_snapshot=dict(row.signals_snapshot_json or {}),
        )

    @staticmethod
    def _to_review_item(
        row: GrievanceRelationshipReviewModel,
    ) -> DuplicateReviewHistoryItemModel:
        prev_type = (
            cast(DuplicateRelationshipTypeLiteral, row.previous_relationship_type)
            if row.previous_relationship_type is not None
            else None
        )
        return DuplicateReviewHistoryItemModel(
            review_id=row.review_id,
            link_id=row.link_id,
            previous_relationship_type=prev_type,
            new_relationship_type=cast(
                DuplicateRelationshipTypeLiteral, row.new_relationship_type
            ),
            actor_id=row.actor_id,
            actor_name=row.actor_id,
            actor_role=row.actor_role,
            reason=row.reason,
            source_version_at_review=row.source_version_at_review,
            target_version_at_review=row.target_version_at_review,
            link_version_after=row.link_version_after,
            reviewed_at=row.reviewed_at,
        )

    def get_link(self, grievance_id_a: str, grievance_id_b: str) -> StoredDuplicateLink | None:
        low_id, high_id = canonical_relationship_pair(grievance_id_a, grievance_id_b)
        with self._db_manager.session_factory() as session:
            row = session.scalar(
                select(GrievanceRelationshipLinkModel).where(
                    GrievanceRelationshipLinkModel.canonical_low_grievance_id == low_id,
                    GrievanceRelationshipLinkModel.canonical_high_grievance_id == high_id,
                )
            )
            return self._to_stored_link(row) if row is not None else None

    def list_links_for_grievance(self, grievance_id: str) -> list[StoredDuplicateLink]:
        with self._db_manager.session_factory() as session:
            rows = session.scalars(
                select(GrievanceRelationshipLinkModel).where(
                    or_(
                        GrievanceRelationshipLinkModel.canonical_low_grievance_id
                        == grievance_id,
                        GrievanceRelationshipLinkModel.canonical_high_grievance_id
                        == grievance_id,
                    )
                )
            ).all()
            return [self._to_stored_link(row) for row in rows]

    def list_reviews_for_grievance(
        self, grievance_id: str
    ) -> list[DuplicateReviewHistoryItemModel]:
        with self._db_manager.session_factory() as session:
            link_ids = session.scalars(
                select(GrievanceRelationshipLinkModel.link_id).where(
                    or_(
                        GrievanceRelationshipLinkModel.canonical_low_grievance_id
                        == grievance_id,
                        GrievanceRelationshipLinkModel.canonical_high_grievance_id
                        == grievance_id,
                    )
                )
            ).all()
            if not link_ids:
                return []
            rows = session.scalars(
                select(GrievanceRelationshipReviewModel)
                .where(GrievanceRelationshipReviewModel.link_id.in_(list(link_ids)))
                .order_by(GrievanceRelationshipReviewModel.reviewed_at.desc())
            ).all()
            return [self._to_review_item(row) for row in rows]

    def get_confirmed_duplicate_pairs(
        self, accessible_grievance_ids: set[str]
    ) -> list[tuple[str, str]]:
        if len(accessible_grievance_ids) < 2:
            return []
        ids = list(accessible_grievance_ids)
        with self._db_manager.session_factory() as session:
            rows = session.execute(
                select(
                    GrievanceRelationshipLinkModel.canonical_low_grievance_id,
                    GrievanceRelationshipLinkModel.canonical_high_grievance_id,
                ).where(
                    GrievanceRelationshipLinkModel.relationship_type == "CONFIRMED_DUPLICATE",
                    GrievanceRelationshipLinkModel.canonical_low_grievance_id.in_(ids),
                    GrievanceRelationshipLinkModel.canonical_high_grievance_id.in_(ids),
                )
            ).all()
            return [(row[0], row[1]) for row in rows]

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
        data_provenance: Literal[
            "NONE", "DEMONSTRATION", "SYNTHETIC", "VERIFIED_REAL"
        ] = "NONE",
        audit_entry: Any | None = None,
    ) -> tuple[StoredDuplicateLink, DuplicateReviewHistoryItemModel]:
        low_id, high_id = canonical_relationship_pair(source_grievance_id, target_grievance_id)
        actor_role = actor.roles[0] if actor.roles else actor.role_label
        with self._db_manager.session_factory() as session:
            existing = session.scalar(
                select(GrievanceRelationshipLinkModel)
                .where(
                    GrievanceRelationshipLinkModel.canonical_low_grievance_id == low_id,
                    GrievanceRelationshipLinkModel.canonical_high_grievance_id == high_id,
                )
                .with_for_update()
            )
            current_version = existing.link_version if existing is not None else 1
            if expected_link_version is not None and expected_link_version != current_version:
                raise VersionConflictError(
                    f"Expected link version {expected_link_version}, found {current_version}."
                )
            next_version = current_version + 1
            previous_type = existing.relationship_type if existing is not None else None

            if existing is None:
                link_id = f"lnk_{uuid.uuid4().hex[:14]}"
                existing = GrievanceRelationshipLinkModel(
                    link_id=link_id,
                    canonical_low_grievance_id=low_id,
                    canonical_high_grievance_id=high_id,
                    relationship_type=target_relationship_type,
                    review_status=review_status,
                    candidate_provenance=candidate_provenance,
                    data_provenance=data_provenance,
                    signals_snapshot_json=dict(signals_snapshot),
                    source_grievance_version_snapshot=source_version,
                    target_grievance_version_snapshot=target_version,
                    link_version=next_version,
                    last_reviewed_by_actor_id=actor.actor_id,
                    last_reviewed_at=reviewed_at,
                    last_review_reason=reason,
                    created_at=reviewed_at,
                    updated_at=reviewed_at,
                )
                session.add(existing)
                session.flush()
            else:
                link_id = existing.link_id
                existing.relationship_type = target_relationship_type
                existing.review_status = review_status
                existing.candidate_provenance = candidate_provenance
                existing.data_provenance = data_provenance
                existing.signals_snapshot_json = dict(signals_snapshot)
                existing.source_grievance_version_snapshot = source_version
                existing.target_grievance_version_snapshot = target_version
                existing.link_version = next_version
                existing.last_reviewed_by_actor_id = actor.actor_id
                existing.last_reviewed_at = reviewed_at
                existing.last_review_reason = reason
                existing.updated_at = reviewed_at

            review_row = GrievanceRelationshipReviewModel(
                review_id=f"drw_{uuid.uuid4().hex[:14]}",
                link_id=link_id,
                initiated_from_grievance_id=source_grievance_id,
                previous_relationship_type=previous_type,
                new_relationship_type=target_relationship_type,
                actor_id=actor.actor_id,
                actor_role=actor_role,
                reason=reason,
                source_version_at_review=source_version,
                target_version_at_review=target_version,
                link_version_after=next_version,
                reviewed_at=reviewed_at,
            )
            session.add(review_row)

            if audit_entry is not None:
                session.add(
                    AuditLogModel(
                        audit_id=audit_entry.audit_id,
                        event_type=audit_entry.event_type,
                        actor_id=audit_entry.actor_id,
                        persona_id=audit_entry.persona_id,
                        target_resource=audit_entry.target_resource,
                        outcome=audit_entry.outcome,
                        reason_code=audit_entry.reason_code,
                        request_id=audit_entry.request_id,
                        details_json={
                            "link_id": link_id,
                            "target_grievance_id": target_grievance_id,
                            "new_relationship_type": target_relationship_type,
                            "link_version_after": next_version,
                        },
                        created_at=audit_entry.created_at,
                    )
                )

            session.commit()
            stored_link = self._to_stored_link(existing)
            review_item = self._to_review_item(review_row)
            review_item.actor_name = actor.display_name
            return stored_link, review_item
