"""Deterministic B07 Investigation Workflow & Explainable Recommendation Engine."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.schemas.workflow import (
    IntelligentRecommendationModel,
    WorkflowProvenanceLiteral,
    WorkflowStageStateModel,
)
from app.services.grievance_repo import StoredGrievance


@dataclass(frozen=True, slots=True)
class WorkflowStageDef:
    stage_id: str
    label: str
    order: int
    required: bool
    condition_rule: str
    depends_on_stages: tuple[str, ...]
    requires_approval: bool
    allowed_next_stages: tuple[str, ...]
    required_tasks: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class WorkflowDefinition:
    workflow_id: str
    workflow_version: str
    workflow_provenance: WorkflowProvenanceLiteral
    is_verified_official_procedure: bool
    provenance_notice: str
    domain_id: str
    category_id: str | None
    label: str
    stages: tuple[WorkflowStageDef, ...]


class InvestigationWorkflowEngine:
    """Loads versioned workflow specs, evaluates conditional stages, and builds M14 recs."""

    def __init__(self, config_path: Path) -> None:
        self._config_path = config_path
        self._workflows: list[WorkflowDefinition] = []
        self._by_id: dict[str, WorkflowDefinition] = {}
        self._load()

    def _load(self) -> None:
        if not self._config_path.exists():
            self._workflows = []
            self._by_id = {}
            return
        raw: dict[str, Any] = json.loads(self._config_path.read_text(encoding="utf-8"))
        provenance: WorkflowProvenanceLiteral = raw.get("workflow_provenance", "DEMONSTRATION")
        is_official = bool(raw.get("is_verified_official_procedure", False))
        notice = str(
            raw.get(
                "provenance_notice",
                "Demonstration investigation workflow; verify against official SOPs.",
            )
        )
        defs: list[WorkflowDefinition] = []
        for wf in raw.get("workflows", []):
            stages = tuple(
                WorkflowStageDef(
                    stage_id=str(st["stage_id"]),
                    label=str(st["label"]),
                    order=int(st["order"]),
                    required=bool(st.get("required", True)),
                    condition_rule=str(st.get("condition_rule", "ALWAYS")),
                    depends_on_stages=tuple(str(d) for d in st.get("depends_on_stages", [])),
                    requires_approval=bool(st.get("requires_approval", False)),
                    allowed_next_stages=tuple(
                        str(n) for n in st.get("allowed_next_stages", [])
                    ),
                    required_tasks=tuple(str(t) for t in st.get("required_tasks", [])),
                )
                for st in wf.get("stages", [])
            )
            item = WorkflowDefinition(
                workflow_id=str(wf["workflow_id"]),
                workflow_version=str(wf["workflow_version"]),
                workflow_provenance=provenance,
                is_verified_official_procedure=is_official,
                provenance_notice=notice,
                domain_id=str(wf["domain_id"]),
                category_id=(
                    str(wf["category_id"]) if wf.get("category_id") is not None else None
                ),
                label=str(wf["label"]),
                stages=stages,
            )
            defs.append(item)
        self._workflows = defs
        self._by_id = {d.workflow_id: d for d in defs}

    def get_by_id(self, workflow_id: str) -> WorkflowDefinition | None:
        return self._by_id.get(workflow_id)

    def resolve_workflow(
        self, *, domain_id: str, category_id: str | None
    ) -> WorkflowDefinition:
        """Select category-specific -> domain default -> generic fallback workflow."""
        if category_id is not None:
            for wf in self._workflows:
                if wf.domain_id == domain_id and wf.category_id == category_id:
                    return wf
        for wf in self._workflows:
            if wf.domain_id == domain_id and wf.category_id is None:
                return wf
        for wf in self._workflows:
            if wf.domain_id == "*":
                return wf
        raise RuntimeError("No fallback investigation workflow configured.")

    @staticmethod
    def evaluate_condition(rule: str, grievance: StoredGrievance) -> bool:
        if rule == "ALWAYS":
            return True
        if rule == "EMERGENCY_OR_HIGH_PRIORITY":
            return bool(grievance.is_emergency or grievance.priority in {"P1", "P2"})
        return True

    def build_stage_states(
        self,
        *,
        wf: WorkflowDefinition,
        grievance: StoredGrievance,
        current_stage_id: str,
        completed_stages: set[str],
        approved_checkpoints: set[str],
    ) -> tuple[list[WorkflowStageStateModel], float, str]:
        states: list[WorkflowStageStateModel] = []
        active_stages: list[WorkflowStageDef] = []
        for st in sorted(wf.stages, key=lambda s: s.order):
            active = self.evaluate_condition(st.condition_rule, grievance)
            if active:
                active_stages.append(st)
            states.append(
                WorkflowStageStateModel(
                    stage_id=st.stage_id,
                    label=st.label,
                    order=st.order,
                    required=st.required,
                    is_active_condition=active,
                    is_current=(st.stage_id == current_stage_id),
                    is_completed=(st.stage_id in completed_stages),
                    requires_approval=st.requires_approval,
                    checkpoint_approved=(st.stage_id in approved_checkpoints),
                    allowed_next_stages=list(st.allowed_next_stages),
                )
            )

        total_active = max(1, len(active_stages))
        done_active = sum(1 for st in active_stages if st.stage_id in completed_stages)
        progress_pct = round((done_active / total_active) * 100.0, 1)

        current_def = next((s for s in wf.stages if s.stage_id == current_stage_id), None)
        if current_def is None:
            next_action = "Initialize investigation workflow stage."
        elif current_def.requires_approval and current_stage_id not in approved_checkpoints:
            next_action = (
                f"Obtain supervisory checkpoint approval for '{current_def.label}' "
                "before advancing."
            )
        elif current_def.allowed_next_stages:
            next_candidates = [
                s
                for s in current_def.allowed_next_stages
                if any(
                    st.stage_id == s and self.evaluate_condition(st.condition_rule, grievance)
                    for st in wf.stages
                )
            ]
            next_label = (
                next_candidates[0] if next_candidates else current_def.allowed_next_stages[0]
            )
            next_action = (
                f"Complete required tasks in '{current_def.label}', then transition "
                f"to '{next_label}'."
            )
        else:
            next_action = "Submit and approve resolution proposal to close case."
        return states, progress_pct, next_action

    def generate_recommendations(
        self,
        *,
        grievance: StoredGrievance,
        current_stage_id: str,
        evidence_count: int,
        sla_state: str,
        confirmed_duplicate_count: int,
        review_map: dict[str, dict[str, Any]],
    ) -> list[IntelligentRecommendationModel]:
        """Deterministic, explainable M14 recommendations with zero fabricated confidence."""
        recs: list[IntelligentRecommendationModel] = []

        def _add(
            key: str,
            category: str,
            action: str,
            reason: str,
            source: str,
        ) -> None:
            rev = review_map.get(key)
            recs.append(
                IntelligentRecommendationModel(
                    recommendation_key=key,
                    category=category,  # type: ignore[arg-type]
                    suggested_action=action,
                    reason=reason,
                    source_provenance=source,
                    applicable_stage_id=current_stage_id,
                    availability_status="AVAILABLE",
                    confidence=None,
                    human_review_required=True,
                    review_decision=rev["decision"] if rev else None,
                    review_note=rev["reason"] if rev else None,
                    reviewed_by_name=rev["actor_name"] if rev else None,
                    reviewed_at=rev["reviewed_at"] if rev else None,
                )
            )

        if evidence_count == 0:
            _add(
                "REC_MISSING_EVIDENCE",
                "MISSING_EVIDENCE",
                "Request supporting documents or digital evidence from complainant",
                "No uploaded evidence attachments are currently linked to this grievance.",
                "RULE_BASED:EVIDENCE_INVENTORY",
            )
        if (
            grievance.domain_id == "CYBERCRIME"
            and grievance.category_id == "CYBER_FINANCIAL_FRAUD"
        ):
            _add(
                "REC_CYBER_BANK_COORD",
                "DEPARTMENT_COORDINATION",
                "Coordinate with Nodal Bank Fraud Desk and verify UTR lien reference",
                (
                    "Case is classified as CYBER_FINANCIAL_FRAUD requiring "
                    "timely financial trace."
                ),
                "RULE_BASED:DEMO_CYBER_PROCEDURE",
            )
        if sla_state in {"AT_RISK", "BREACHED"}:
            _add(
                "REC_SLA_PRIORITY_REVIEW",
                "INVESTIGATION_STEP",
                "Prioritize pending stage tasks or request supervisory SLA review",
                f"Current deterministic SLA state is {sla_state}.",
                "RULE_BASED:B06_SLA_MONITOR",
            )
        if confirmed_duplicate_count > 1:
            _add(
                "REC_DUPLICATE_COORD",
                "INVESTIGATION_STEP",
                "Cross-check findings across confirmed duplicate cluster before disposal",
                (
                    f"Case belongs to a confirmed duplicate cluster of "
                    f"{confirmed_duplicate_count} authorized records."
                ),
                "RULE_BASED:B05_DUPLICATE_LINK",
            )
        if grievance.assigned_officer_id is None:
            _add(
                "REC_ASSIGN_OFFICER",
                "DEPARTMENT_COORDINATION",
                "Assign an eligible active officer from the authorized jurisdiction",
                "Case currently has no assigned investigating officer.",
                "RULE_BASED:ASSIGNMENT_STATE",
            )
        _add(
            "REC_AUTHORIZED_SOP_REF",
            "AUTHORIZED_RESOURCE",
            f"Consult approved domain procedure guidelines for {grievance.domain_id}",
            "Procedural reference grounded in authorized domain workflow policy.",
            "RULE_BASED:WORKFLOW_POLICY_CATALOG",
        )
        return recs
