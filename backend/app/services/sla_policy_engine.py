"""Deterministic, configuration-driven B06 SLA policy & calculation engine."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from app.schemas.sla import (
    ExtendedSlaStateLiteral,
    SlaEscalationTriggerLiteral,
    SlaPolicyProvenanceLiteral,
    SlaPolicySummaryModel,
)


@dataclass(frozen=True, slots=True)
class SlaPolicyRule:
    policy_id: str
    policy_version: str
    policy_provenance: SlaPolicyProvenanceLiteral
    is_verified_official_policy: bool
    provenance_notice: str
    domain_id: str
    category_id: str | None
    effective_from: datetime
    clock_start_trigger: str
    resolution_deadline_hours: int
    warning_threshold_pct: float
    unassigned_warning_hours: float
    pause_allowed: bool
    allowed_pause_statuses: tuple[str, ...]
    max_extension_hours: int
    max_extensions_count: int
    stage_deadlines_hours: dict[str, int]

    def to_summary(self) -> SlaPolicySummaryModel:
        return SlaPolicySummaryModel(
            policy_id=self.policy_id,
            policy_version=self.policy_version,
            policy_provenance=self.policy_provenance,
            is_verified_official_policy=self.is_verified_official_policy,
            provenance_notice=self.provenance_notice,
            effective_from=self.effective_from,
            resolution_deadline_hours=self.resolution_deadline_hours,
            warning_threshold_pct=self.warning_threshold_pct,
            pause_allowed=self.pause_allowed,
            max_extension_hours=self.max_extension_hours,
            max_extensions_count=self.max_extensions_count,
        )


@dataclass(frozen=True, slots=True)
class SlaComputationResult:
    policy: SlaPolicyRule | None
    sla_state: ExtendedSlaStateLiteral
    availability_status: str
    unavailable_reason: str | None
    clock_started_at: datetime | None
    original_deadline_at: datetime | None
    effective_deadline_at: datetime | None
    current_stage_deadline_at: datetime | None
    stage_overdue: bool
    elapsed_hours: float | None
    remaining_hours: float | None
    overdue_hours: float
    time_consumed_pct: float | None
    total_paused_hours: float
    eligible_escalation_triggers: tuple[tuple[SlaEscalationTriggerLiteral, str, str], ...]


TERMINAL_COMPLETED_STATUSES = frozenset({"RESOLVED", "CLOSED"})


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class SlaPolicyEngine:
    """Loads versioned SLA policies and computes deterministic UTC deadline states."""

    def __init__(self, policy_path: Path) -> None:
        self._policy_path = policy_path
        self._policies: list[SlaPolicyRule] = []
        self._load()

    def _load(self) -> None:
        if not self._policy_path.exists():
            self._policies = []
            return
        raw: dict[str, Any] = json.loads(self._policy_path.read_text(encoding="utf-8"))
        provenance: SlaPolicyProvenanceLiteral = raw.get("policy_provenance", "DEMONSTRATION")
        is_official = bool(raw.get("is_verified_official_policy", False))
        notice = str(
            raw.get(
                "provenance_notice",
                "Demonstration SLA policy; not a verified statutory deadline.",
            )
        )
        rules: list[SlaPolicyRule] = []
        for entry in raw.get("policies", []):
            eff = datetime.fromisoformat(str(entry["effective_from"]).replace("Z", "+00:00"))
            rules.append(
                SlaPolicyRule(
                    policy_id=str(entry["policy_id"]),
                    policy_version=str(entry["policy_version"]),
                    policy_provenance=provenance,
                    is_verified_official_policy=is_official,
                    provenance_notice=notice,
                    domain_id=str(entry["domain_id"]),
                    category_id=(
                        str(entry["category_id"])
                        if entry.get("category_id") is not None
                        else None
                    ),
                    effective_from=_ensure_utc(eff),
                    clock_start_trigger=str(entry.get("clock_start_trigger", "SUBMITTED_AT")),
                    resolution_deadline_hours=int(entry["resolution_deadline_hours"]),
                    warning_threshold_pct=float(entry["warning_threshold_pct"]),
                    unassigned_warning_hours=float(entry.get("unassigned_warning_hours", 6.0)),
                    pause_allowed=bool(entry.get("pause_allowed", False)),
                    allowed_pause_statuses=tuple(
                        str(s) for s in entry.get("allowed_pause_statuses", [])
                    ),
                    max_extension_hours=int(entry.get("max_extension_hours", 0)),
                    max_extensions_count=int(entry.get("max_extensions_count", 0)),
                    stage_deadlines_hours={
                        str(k): int(v)
                        for k, v in entry.get("stage_deadlines_hours", {}).items()
                    },
                )
            )
        self._policies = rules

    def resolve_policy(
        self,
        *,
        domain_id: str,
        category_id: str | None,
        as_of: datetime,
    ) -> SlaPolicyRule | None:
        """Select category-specific policy first, then domain default; None if missing."""
        as_of_utc = _ensure_utc(as_of)
        exact = [
            p
            for p in self._policies
            if p.domain_id == domain_id
            and p.category_id == category_id
            and category_id is not None
            and p.effective_from <= as_of_utc
        ]
        if exact:
            return sorted(exact, key=lambda p: p.effective_from, reverse=True)[0]
        domain_defaults = [
            p
            for p in self._policies
            if p.domain_id == domain_id
            and p.category_id is None
            and p.effective_from <= as_of_utc
        ]
        if domain_defaults:
            return sorted(domain_defaults, key=lambda p: p.effective_from, reverse=True)[0]
        return None

    def compute(
        self,
        *,
        domain_id: str,
        category_id: str | None,
        status: str,
        workflow_stage_id: str | None,
        assigned_officer_id: str | None,
        submitted_at: datetime,
        now: datetime,
        is_paused: bool = False,
        paused_at: datetime | None = None,
        total_paused_seconds: int = 0,
        total_extension_hours: int = 0,
        completed_at: datetime | None = None,
    ) -> SlaComputationResult:
        """Compute deterministic SLA state, deadlines, and escalation eligibility."""
        started_utc = _ensure_utc(submitted_at)
        now_utc = _ensure_utc(now)
        policy = self.resolve_policy(
            domain_id=domain_id,
            category_id=category_id,
            as_of=started_utc,
        )
        if policy is None:
            return SlaComputationResult(
                policy=None,
                sla_state="UNAVAILABLE",
                availability_status="UNAVAILABLE",
                unavailable_reason=(
                    f"No configured SLA policy exists for domain '{domain_id}' "
                    f"(category '{category_id or 'NONE'}')."
                ),
                clock_started_at=started_utc,
                original_deadline_at=None,
                effective_deadline_at=None,
                current_stage_deadline_at=None,
                stage_overdue=False,
                elapsed_hours=None,
                remaining_hours=None,
                overdue_hours=0.0,
                time_consumed_pct=None,
                total_paused_hours=round(total_paused_seconds / 3600.0, 2),
                eligible_escalation_triggers=(),
            )

        active_pause_seconds = 0.0
        if is_paused and paused_at is not None:
            paused_utc = _ensure_utc(paused_at)
            active_pause_seconds = max(0.0, (now_utc - paused_utc).total_seconds())

        cumulative_paused_seconds = float(max(0, total_paused_seconds)) + active_pause_seconds
        original_deadline = started_utc + timedelta(hours=policy.resolution_deadline_hours)
        effective_deadline = (
            original_deadline
            + timedelta(seconds=cumulative_paused_seconds)
            + timedelta(hours=max(0, total_extension_hours))
        )

        # Stage-specific deadline (if configured for current workflow_stage_id)
        stage_hours = (
            policy.stage_deadlines_hours.get(workflow_stage_id)
            if workflow_stage_id is not None
            else None
        )
        stage_deadline = (
            started_utc
            + timedelta(hours=stage_hours)
            + timedelta(seconds=cumulative_paused_seconds)
            if stage_hours is not None
            else None
        )

        eval_time = (
            _ensure_utc(completed_at)
            if status in TERMINAL_COMPLETED_STATUSES and completed_at is not None
            else now_utc
        )
        raw_elapsed_sec = max(0.0, (eval_time - started_utc).total_seconds())
        active_elapsed_sec = max(0.0, raw_elapsed_sec - cumulative_paused_seconds)
        elapsed_hours = round(active_elapsed_sec / 3600.0, 2)

        total_budget_sec = max(
            1.0,
            (policy.resolution_deadline_hours + max(0, total_extension_hours)) * 3600.0,
        )
        remaining_sec = (effective_deadline - eval_time).total_seconds()
        remaining_hours = round(remaining_sec / 3600.0, 2)
        overdue_hours = round(max(0.0, -remaining_sec) / 3600.0, 2)
        consumed_pct = round(min(999.9, (active_elapsed_sec / total_budget_sec) * 100.0), 1)
        stage_overdue = bool(
            stage_deadline is not None
            and not is_paused
            and status not in TERMINAL_COMPLETED_STATUSES
            and eval_time > stage_deadline
        )

        if status in TERMINAL_COMPLETED_STATUSES:
            sla_state: ExtendedSlaStateLiteral = "COMPLETED"
        elif is_paused:
            sla_state = "PAUSED"
        elif remaining_sec < 0:
            sla_state = "BREACHED"
        elif consumed_pct >= policy.warning_threshold_pct:
            sla_state = "AT_RISK"
        else:
            sla_state = "ON_TRACK"

        triggers: list[tuple[SlaEscalationTriggerLiteral, str, str]] = []
        if sla_state not in {"COMPLETED", "PAUSED"}:
            deadline_key = effective_deadline.strftime("%Y%m%dT%H%M")
            if sla_state == "BREACHED":
                triggers.append(
                    (
                        "BREACHED_DEADLINE",
                        f"BREACHED_DEADLINE:{deadline_key}",
                        (
                            f"Effective SLA deadline breached by {overdue_hours:.1f}h "
                            f"under {policy.policy_id}."
                        ),
                    )
                )
            elif sla_state == "AT_RISK":
                triggers.append(
                    (
                        "APPROACHING_DEADLINE",
                        f"APPROACHING_DEADLINE:{deadline_key}",
                        (
                            f"SLA time consumed ({consumed_pct:.1f}%) reached warning "
                            f"threshold ({policy.warning_threshold_pct:.0f}%)."
                        ),
                    )
                )
            if stage_overdue and workflow_stage_id and stage_deadline is not None:
                stage_key = stage_deadline.strftime("%Y%m%dT%H%M")
                triggers.append(
                    (
                        "STAGE_DELAY",
                        f"STAGE_DELAY:{workflow_stage_id}:{stage_key}",
                        f"Stage '{workflow_stage_id}' exceeded its configured deadline.",
                    )
                )
            if (
                assigned_officer_id is None
                and remaining_hours <= policy.unassigned_warning_hours
                and remaining_hours >= 0
            ):
                triggers.append(
                    (
                        "UNASSIGNED_APPROACHING",
                        f"UNASSIGNED_APPROACHING:{deadline_key}",
                        (
                            f"Unassigned case has {remaining_hours:.1f}h remaining "
                            "before effective deadline."
                        ),
                    )
                )

        return SlaComputationResult(
            policy=policy,
            sla_state=sla_state,
            availability_status="AVAILABLE",
            unavailable_reason=None,
            clock_started_at=started_utc,
            original_deadline_at=original_deadline,
            effective_deadline_at=effective_deadline,
            current_stage_deadline_at=stage_deadline,
            stage_overdue=stage_overdue,
            elapsed_hours=elapsed_hours,
            remaining_hours=remaining_hours,
            overdue_hours=overdue_hours,
            time_consumed_pct=consumed_pct,
            total_paused_hours=round(cumulative_paused_seconds / 3600.0, 2),
            eligible_escalation_triggers=tuple(triggers),
        )
