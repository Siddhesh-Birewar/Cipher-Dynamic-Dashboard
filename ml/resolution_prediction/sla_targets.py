import math
from typing import Literal

from pydantic import BaseModel, ConfigDict

SlaStatusLiteral = Literal["MET", "BREACHED", "UNKNOWN", "NOT_APPLICABLE"]
PolicyStatusLiteral = Literal["POLICY_APPLICABLE", "POLICY_UNKNOWN", "POLICY_NOT_APPLICABLE"]


class SlaEvaluationResult(BaseModel):
    """Explicit SLA compliance classification with censoring & competing-event awareness."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    target_id: str
    status: SlaStatusLiteral
    policy_status: PolicyStatusLiteral = "POLICY_APPLICABLE"
    sla_hours: float | None
    binary_breach_label: bool | None
    boundary_rule: str = "event_elapsed_hours <= sla_hours -> MET; > sla_hours -> BREACHED"
    reason: str


def _validate_non_negative_finite(name: str, value: float | None) -> None:
    if value is None:
        return
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and non-negative (got {value}).")


def evaluate_sla_status(
    *,
    target_id: str,
    sla_hours: float | None,
    observation_elapsed_hours: float,
    event_observed: bool,
    event_elapsed_hours: float | None = None,
    is_applicable: bool = True,
    is_cancelled_or_competing: bool = False,
    competing_event_elapsed_hours: float | None = None,
    competing_reason: str | None = None,
) -> SlaEvaluationResult:
    """Determine MET / BREACHED / UNKNOWN / NOT_APPLICABLE cleanly for milestones or closure.

    Boundary & competing-event semantics:
    - Exact equality (event_elapsed_hours == sla_hours) counts as MET (inclusive).
    - Inapplicable milestones return status='NOT_APPLICABLE' (POLICY_NOT_APPLICABLE).
    - Applicable milestones missing a policy threshold (sla_hours is None) return
      status='UNKNOWN' (policy_status='POLICY_UNKNOWN').
    - Observed milestones completed before a competing interruption preserve MET / BREACHED.
    - Right-censored open cases observed <= deadline return UNKNOWN (never False).
    - Uncompleted cases interrupted <= deadline return NOT_APPLICABLE; > deadline BREACHED.
    """
    _validate_non_negative_finite("observation_elapsed_hours", observation_elapsed_hours)
    _validate_non_negative_finite("event_elapsed_hours", event_elapsed_hours)
    _validate_non_negative_finite(
        "competing_event_elapsed_hours", competing_event_elapsed_hours
    )
    if sla_hours is not None and (not math.isfinite(sla_hours) or sla_hours <= 0):
        raise ValueError(f"Applicable sla_hours must be finite & positive (got {sla_hours}).")
    if event_elapsed_hours is not None and (
        event_elapsed_hours > observation_elapsed_hours + 1e-6
    ):
        raise ValueError(
            "Observed event_elapsed_hours cannot exceed observation_elapsed_hours."
        )
    if competing_event_elapsed_hours is not None and (
        competing_event_elapsed_hours > observation_elapsed_hours + 1e-6
    ):
        raise ValueError(
            "competing_event_elapsed_hours cannot exceed observation_elapsed_hours."
        )

    if not is_applicable:
        return SlaEvaluationResult(
            target_id=target_id,
            status="NOT_APPLICABLE",
            policy_status="POLICY_NOT_APPLICABLE",
            sla_hours=sla_hours,
            binary_breach_label=None,
            reason="Milestone or target deadline is not applicable to this domain/category.",
        )
    if sla_hours is None:
        return SlaEvaluationResult(
            target_id=target_id,
            status="UNKNOWN",
            policy_status="POLICY_UNKNOWN",
            sla_hours=None,
            binary_breach_label=None,
            reason=(
                "Applicable target lacks a verified or specified SLA threshold "
                "(unknown policy deadline)."
            ),
        )

    if event_observed:
        if event_elapsed_hours is None:
            raise ValueError("Observed event requires non-negative event_elapsed_hours.")
        if (
            competing_event_elapsed_hours is not None
            and event_elapsed_hours > competing_event_elapsed_hours + 1e-6
        ):
            raise ValueError(
                "Observed milestone event cannot occur after competing interruption."
            )
        if event_elapsed_hours <= sla_hours:
            return SlaEvaluationResult(
                target_id=target_id,
                status="MET",
                policy_status="POLICY_APPLICABLE",
                sla_hours=sla_hours,
                binary_breach_label=False,
                reason=(
                    f"Target event completed at {event_elapsed_hours}h <= "
                    f"{sla_hours}h deadline."
                ),
            )
        return SlaEvaluationResult(
            target_id=target_id,
            status="BREACHED",
            policy_status="POLICY_APPLICABLE",
            sla_hours=sla_hours,
            binary_breach_label=True,
            reason=(
                f"Target event completed at {event_elapsed_hours}h > {sla_hours}h deadline."
            ),
        )

    if is_cancelled_or_competing:
        interrupt_hours = (
            competing_event_elapsed_hours
            if competing_event_elapsed_hours is not None
            else observation_elapsed_hours
        )
        if interrupt_hours > sla_hours:
            return SlaEvaluationResult(
                target_id=target_id,
                status="BREACHED",
                policy_status="POLICY_APPLICABLE",
                sla_hours=sla_hours,
                binary_breach_label=True,
                reason=(
                    f"Target missed {sla_hours}h deadline before competing interruption "
                    f"at {interrupt_hours}h ({competing_reason or 'competing closure'})."
                ),
            )
        return SlaEvaluationResult(
            target_id=target_id,
            status="NOT_APPLICABLE",
            policy_status="POLICY_APPLICABLE",
            sla_hours=sla_hours,
            binary_breach_label=None,
            reason=(
                f"Milestone pre-empted at {interrupt_hours}h <= {sla_hours}h by competing "
                f"event ({competing_reason or 'cancelled/duplicate/transfer'})."
            ),
        )

    # Event not yet observed at observation_elapsed_hours
    if observation_elapsed_hours > sla_hours:
        return SlaEvaluationResult(
            target_id=target_id,
            status="BREACHED",
            policy_status="POLICY_APPLICABLE",
            sla_hours=sla_hours,
            binary_breach_label=True,
            reason=(
                f"Target event still uncompleted at {observation_elapsed_hours}h > "
                f"{sla_hours}h deadline."
            ),
        )

    return SlaEvaluationResult(
        target_id=target_id,
        status="UNKNOWN",
        policy_status="POLICY_APPLICABLE",
        sla_hours=sla_hours,
        binary_breach_label=None,
        reason=(
            f"Right-censored early at {observation_elapsed_hours}h <= {sla_hours}h deadline; "
            "future compliance cannot be asserted."
        ),
    )
