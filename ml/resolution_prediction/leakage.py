from collections.abc import Iterable
from datetime import datetime
from typing import Literal

from ml.resolution_prediction.schemas import LifecycleSnapshotRecord, SplitLiteral
from pydantic import BaseModel, ConfigDict

FORBIDDEN_TRAINING_FEATURE_NAMES: frozenset[str] = frozenset(
    {
        "case_id",
        "case_group_id",
        "snapshot_id",
        "observed_duration_hours",
        "observed_residual_hours",
        "censor_time_hours",
        "residual_censor_time_hours",
        "event_observed",
        "latent_true_duration_hours",
        "latent_substantive_hours",
        "latent_competing_hours",
        "latent_censor_hours",
        "latent_linear_predictor",
        "resolution_hours",
        "elapsed_hours",
        "event_at",
        "closure_event_at",
        "observed_end_at",
        "ascertainment_cutoff_at",
        "verified_resolved_at",
        "sla_breached",
        "sla_status",
        "binary_breach_label",
        "split",
        "source_type",
        "outcome_type",
        "censoring_mechanism",
    }
)


class LeakageViolationError(ValueError):
    """Raised whenever feature, temporal, or cross-split case isolation fails."""


class TemporalSplitBoundaries(BaseModel):
    """Ordered UTC cutoff boundaries separating Train, Calibration, Validation, and Test."""

    model_config = ConfigDict(extra="forbid")

    train_end_utc: datetime
    cal_end_utc: datetime
    val_end_utc: datetime
    test_end_utc: datetime
    train_ascertainment_utc: datetime | None = None
    cal_ascertainment_utc: datetime | None = None
    val_ascertainment_utc: datetime | None = None
    test_ascertainment_utc: datetime | None = None

    def validate_order(self) -> None:
        if not (self.train_end_utc < self.cal_end_utc < self.val_end_utc < self.test_end_utc):
            raise LeakageViolationError(
                "Temporal split boundaries must strictly satisfy "
                "train_end < cal_end < val_end < test_end."
            )
        if (
            self.train_ascertainment_utc is not None
            and self.cal_ascertainment_utc is not None
            and self.val_ascertainment_utc is not None
            and self.test_ascertainment_utc is not None
            and not (
                self.train_end_utc
                <= self.train_ascertainment_utc
                < self.cal_end_utc
                <= self.cal_ascertainment_utc
                < self.val_end_utc
                <= self.val_ascertainment_utc
                < self.test_end_utc
                <= self.test_ascertainment_utc
            )
        ):
            raise LeakageViolationError(
                "Split ascertainment cutoffs must stay strictly before subsequent splits."
            )


class CensorAwareUncertaintyPlan(BaseModel):
    """Formal V2 uncertainty strategy rejecting naive unweighted conformal claims."""

    model_config = ConfigDict(extra="forbid")

    ordinary_conformal_valid_under_censoring: Literal[False] = False
    rationale: str = (
        "Standard split conformal intervals on uncensored cases alone suffer selection bias "
        "(missing long-horizon censored T > C) and fail finite-sample coverage guarantees."
    )
    planned_calibration_split: Literal["CAL"] = "CAL"
    planned_methods: tuple[str, ...] = (
        "IPCW-Weighted Conformalized Survival Prediction (Candès et al. / Gui et al.)",
        "Doubly-Robust Survival Calibration checked via Integrated Brier Score & Uno C-index",
    )
    required_diagnostics: tuple[str, ...] = (
        "Per-domain IPCW empirical coverage vs nominal (50%, 80%)",
        "Subgroup coverage across STATE_UT vs METRO_CITY",
        "Abstention on failed T11 coverage gates (availability_status='UNAVAILABLE')",
    )


def assert_clean_feature_columns(feature_names: Iterable[str]) -> None:
    """Block post-observation, target, or latent simulated columns from entering features."""
    bad = sorted(set(feature_names).intersection(FORBIDDEN_TRAINING_FEATURE_NAMES))
    if bad:
        raise LeakageViolationError(
            f"Forbidden target/latent/future feature columns detected: {bad}"
        )


def validate_snapshot_partition_isolation(
    snapshots: Iterable[LifecycleSnapshotRecord],
    *,
    boundaries: TemporalSplitBoundaries | None = None,
) -> dict[SplitLiteral, int]:
    """Verify causal boundaries and zero cross-split case_id or case_group_id leakage."""
    case_splits: dict[str, SplitLiteral] = {}
    group_splits: dict[str, SplitLiteral] = {}
    counts: dict[SplitLiteral, int] = {"TRAIN": 0, "CAL": 0, "VAL": 0, "TEST": 0}

    if boundaries is not None:
        boundaries.validate_order()

    for snap in snapshots:
        split = snap.split_assignment.split
        counts[split] += 1

        cid = snap.identity.case_id
        gid = snap.identity.case_group_id
        if cid in case_splits and case_splits[cid] != split:
            raise LeakageViolationError(
                f"Multi-snapshot leakage: case_id '{cid}' appears in both "
                f"'{case_splits[cid]}' and '{split}'."
            )
        if gid in group_splits and group_splits[gid] != split:
            raise LeakageViolationError(
                f"Duplicate/cluster leakage: case_group_id '{gid}' spans both "
                f"'{group_splits[gid]}' and '{split}'."
            )
        case_splits[cid] = split
        group_splits[gid] = split

        if boundaries is not None:
            reg = snap.window.registered_at
            obs_ts = snap.window.observation_at
            if split == "TRAIN":
                if reg > boundaries.train_end_utc:
                    raise LeakageViolationError(
                        f"TRAIN record '{cid}' registered after train_end_utc."
                    )
                if (
                    boundaries.train_ascertainment_utc is not None
                    and obs_ts > boundaries.train_ascertainment_utc
                ):
                    raise LeakageViolationError(
                        f"TRAIN '{cid}' observation exceeds train_ascertainment_utc."
                    )
            if split == "CAL":
                cal_lower = boundaries.train_ascertainment_utc or boundaries.train_end_utc
                if not (cal_lower < reg <= boundaries.cal_end_utc):
                    raise LeakageViolationError(
                        f"CAL record '{cid}' falls outside (prior_cutoff, cal_end_utc]."
                    )
                if (
                    boundaries.cal_ascertainment_utc is not None
                    and obs_ts > boundaries.cal_ascertainment_utc
                ):
                    raise LeakageViolationError(
                        f"CAL record '{cid}' observation extends past cal_ascertainment_utc."
                    )
            if split == "VAL":
                val_lower = boundaries.cal_ascertainment_utc or boundaries.cal_end_utc
                if not (val_lower < reg <= boundaries.val_end_utc):
                    raise LeakageViolationError(
                        f"VAL record '{cid}' falls outside (prior_cutoff, val_end_utc]."
                    )
                if (
                    boundaries.val_ascertainment_utc is not None
                    and obs_ts > boundaries.val_ascertainment_utc
                ):
                    raise LeakageViolationError(
                        f"VAL record '{cid}' observation extends past val_ascertainment_utc."
                    )
            if split == "TEST":
                test_lower = boundaries.val_ascertainment_utc or boundaries.val_end_utc
                if not (test_lower < reg <= boundaries.test_end_utc):
                    raise LeakageViolationError(
                        f"TEST record '{cid}' falls outside (prior_cutoff, test_end_utc]."
                    )
                if (
                    boundaries.test_ascertainment_utc is not None
                    and obs_ts > boundaries.test_ascertainment_utc
                ):
                    raise LeakageViolationError(
                        f"TEST record '{cid}' observation extends past test_ascertainment_utc."
                    )

    return counts
