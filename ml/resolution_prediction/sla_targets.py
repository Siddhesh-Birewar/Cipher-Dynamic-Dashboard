from typing import Literal

from pydantic import BaseModel, ConfigDict

SlaStatusLiteral = Literal["MET", "BREACHED", "UNKNOWN", "NOT_APPLICABLE"]


class SlaEvaluationResult(BaseModel):
    """Explicit SLA compliance classification with censoring & competing-event awareness."""

    model_config = ConfigDict(extra="forbid")

    target_id: str
    status: SlaStatusLiteral
    sla_hours: float | None
    binary_breach_label: bool | None
    boundary_rule: str = "event_elapsed_hours <= sla_hours -> MET; > sla_hours -> BREACHED"
    reason: str


def evaluate_sla_status(
    *,
    target_id: str,
    sla_hours: float | None,
    observation_elapsed_hours: float,
    event_observed: bool,
    event_elapsed_hours: float | None = None,
    is_applicable: bool = True,
    is_cancelled_or_competing: bool = False,
    competing_reason: str | None = None,
) -> SlaEvaluationResult:
    """Determine MET / BREACHED / UNKNOWN / NOT_APPLICABLE cleanly for milestones or closure.

    Boundary semantics:
    - Exact equality (event_elapsed_hours == sla_hours) counts as MET (inclusive deadline).
    - Right-censored open cases observed strictly at or before deadline
      (observation_elapsed_hours <= sla_hours) return UNKNOWN (binary_breach_label=None),
      NEVER false 'False'.
    - Still-open cases observed strictly past deadline (observation_elapsed_hours > sla_hours)
      are known BREACHED because T > observation_elapsed_hours > sla_hours.
    - Inapplicable or competing-event pre-empted milestones remain explicit instead of
      masquerading as MET or BREACHED.
    """
    if observation_elapsed_hours < 0:
        raise ValueError("observation_elapsed_hours must be non-negative.")
    if not is_applicable or sla_hours is None:
        return SlaEvaluationResult(
            target_id=target_id,
            status="NOT_APPLICABLE",
            sla_hours=sla_hours,
            binary_breach_label=None,
            reason="Milestone or target deadline is not applicable to this domain/category.",
        )
    if sla_hours <= 0:
        raise ValueError("Applicable sla_hours must be strictly positive.")

    if is_cancelled_or_competing:
        if (event_elapsed_hours is not None and event_elapsed_hours > sla_hours) or (
            event_elapsed_hours is None and observation_elapsed_hours > sla_hours
        ):
            return SlaEvaluationResult(
                target_id=target_id,
                status="BREACHED",
                sla_hours=sla_hours,
                binary_breach_label=True,
                reason=(
                    f"Target event had already missed {sla_hours}h deadline before competing "
                    f"interruption ({competing_reason or 'competing closure'})."
                ),
            )
        return SlaEvaluationResult(
            target_id=target_id,
            status="NOT_APPLICABLE",
            sla_hours=sla_hours,
            binary_breach_label=None,
            reason=(
                f"Milestone pre-empted before deadline by competing event "
                f"({competing_reason or 'cancelled/duplicate/transfer'})."
            ),
        )

    if event_observed:
        if event_elapsed_hours is None or event_elapsed_hours < 0:
            raise ValueError("Observed event requires non-negative event_elapsed_hours.")
        if event_elapsed_hours <= sla_hours:
            return SlaEvaluationResult(
                target_id=target_id,
                status="MET",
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
            sla_hours=sla_hours,
            binary_breach_label=True,
            reason=(
                f"Target event completed at {event_elapsed_hours}h > {sla_hours}h deadline."
            ),
        )

    # Event not yet observed at observation_elapsed_hours
    if observation_elapsed_hours > sla_hours:
        return SlaEvaluationResult(
            target_id=target_id,
            status="BREACHED",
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
        sla_hours=sla_hours,
        binary_breach_label=None,
        reason=(
            f"Right-censored early at {observation_elapsed_hours}h <= {sla_hours}h deadline; "
            "future compliance cannot be asserted."
        ),
    )
