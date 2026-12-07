from datetime import UTC, datetime, timedelta

import pytest
from ml.resolution_prediction.benchmarks import (
    BenchmarkEntry,
    build_default_benchmark_registry,
)
from ml.resolution_prediction.data_registry import (
    INDIAN_DATASET_SEARCH_STATEMENT,
    DatasetEligibilityError,
    assert_dataset_eligible,
    build_dataset_source_registry,
)
from ml.resolution_prediction.leakage import (
    CensorAwareUncertaintyPlan,
    LeakageViolationError,
    TemporalSplitBoundaries,
    assert_clean_feature_columns,
    validate_snapshot_partition_isolation,
)
from ml.resolution_prediction.schemas import (
    CanonicalTaxonomyDescriptor,
    CaseIdentityRecord,
    CensoringRecord,
    ClosureEventRecord,
    DataProvenanceDescriptor,
    DatasetSplitAssignment,
    EstimandSpecification,
    FeatureAvailabilityFlags,
    IntakeTimeCovariates,
    LifecycleSnapshotRecord,
    MilestoneEventRecord,
    ObservationTimestampWindow,
)
from ml.resolution_prediction.simulator_config import build_default_v2_simulator_config
from ml.resolution_prediction.sla_targets import evaluate_sla_status
from ml.resolution_prediction.taxonomy import (
    AmbiguousGeographyError,
    MissingGeographyError,
    TaxonomyMappingError,
    map_canonical_taxonomy,
    resolve_location_and_priors,
)
from pydantic import ValidationError


def _sample_snapshot(
    *,
    case_id: str = "CIP-SIM-0001",
    group_id: str = "GRP-0001",
    split: str = "TRAIN",
    registered_at: datetime | None = None,
    observation_at: datetime | None = None,
) -> LifecycleSnapshotRecord:
    reg = registered_at or datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
    obs = observation_at or (reg + timedelta(hours=24))
    return LifecycleSnapshotRecord(
        identity=CaseIdentityRecord(
            case_id=case_id,
            case_group_id=group_id,
            snapshot_id=f"{case_id}_S0",
        ),
        taxonomy=CanonicalTaxonomyDescriptor(
            domain_id="CYBERCRIME",
            workspace_id="CYBERCRIME_WORKSPACE",
            category_id="CYBER_FINANCIAL_FRAUD",
            is_restricted=False,
            taxonomy_version="1.0.0-frozen",
        ),
        intake_covariates=IntakeTimeCovariates(
            jurisdiction_tier="METRO_CITY",
            normalized_location_key="Mumbai (Maharashtra)",
            resolved_state="Maharashtra",
            severity_tier="HIGH",
            intake_channel="PORTAL",
            has_initial_evidence=True,
            police_pendency_prior_pct=83.9,
            court_pendency_prior_pct=None,
            recovery_rate_prior_pct=14.4,
        ),
        window=ObservationTimestampWindow(
            registered_at=reg,
            observation_at=obs,
            elapsed_at_observation_hours=24.0,
            snapshot_index=0,
        ),
        closure=ClosureEventRecord(
            outcome_type="UNRESOLVED_OBSERVATION",
            is_substantive_resolution=False,
            is_informative_competing_risk=False,
        ),
        milestones=[
            MilestoneEventRecord(
                milestone_id="M_CYBER_GOLDEN_FREEZE_24H",
                benchmark_id="BM_CYBER_GOLDEN_FREEZE_24H",
                deadline_hours=24.0,
                state="TRIGGERED_MET",
                occurred_at=reg + timedelta(hours=6),
                occurred_elapsed_hours=6.0,
                completed_before_closure=True,
            )
        ],
        censoring=CensoringRecord(
            censor_time_hours=24.0,
            observed_duration_hours=24.0,
            event_observed=False,
            censoring_mechanism="NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF",
        ),
        provenance=DataProvenanceDescriptor(
            source_id="CIPHER_SYNTHETIC_V2",
            source_type="SYNTHETIC_CALIBRATED_V2",
            is_demo=False,
            is_synthetic=True,
            is_training_eligible_operational=False,
            is_training_eligible_experimental=True,
        ),
        split_assignment=DatasetSplitAssignment(
            split=split,  # type: ignore[arg-type]
            split_cohort_label="2026-Q1",
            is_reserved_final_eval=(split == "TEST"),
        ),
        feature_availability=FeatureAvailabilityFlags(
            feature_available_at=reg,
            prior_resolution_basis="EXACT_CITY",
            has_police_pendency_prior=True,
            has_court_pendency_prior=False,
        ),
        estimand=EstimandSpecification(
            target_name="CAUSE_SPECIFIC_SUBSTANTIVE_CLOSURE_SURVIVAL"
        ),
    )


def test_taxonomy_mapping_rejects_invalid_and_preserves_applicability() -> None:
    cyber = map_canonical_taxonomy(
        raw_domain_id="CYBERCRIME",
        category_id="CYBER_FINANCIAL_FRAUD",
        raw_workspace_id="CYBERCRIME_CORE",
    )
    assert cyber.workspace_id == "CYBERCRIME_WORKSPACE"
    assert cyber.empirical_prediction_ready is False

    prop = map_canonical_taxonomy(
        raw_domain_id="PROPERTY_CRIME",
        category_id="PROPERTY_THEFT_OTHER",
        raw_workspace_id="GENERAL_GRIEVANCES",
    )
    assert prop.domain_id == "PROPERTY_THEFT"

    senior = map_canonical_taxonomy(
        raw_domain_id="SENIOR_CITIZENS",
        category_id="SENIOR_CITIZENS",
    )
    assert senior.domain_id == "GENERAL_GRIEVANCES"
    assert senior.sub_cohort_tag == "SENIOR_CITIZENS"

    with pytest.raises(TaxonomyMappingError):
        map_canonical_taxonomy(raw_domain_id="UNKNOWN_DOMAIN", category_id="CYBER_OTHER")
    with pytest.raises(TaxonomyMappingError):
        map_canonical_taxonomy(
            raw_domain_id="CYBERCRIME",
            category_id="CYBER_FINANCIAL_FRAUD",
            raw_workspace_id="WOMEN_SAFETY",
        )
    with pytest.raises(TaxonomyMappingError):
        map_canonical_taxonomy(
            raw_domain_id="WOMEN_SAFETY",
            category_id="RESTRICTED_ONLINE_SEXUAL_ABUSE",
            raw_workspace_id="WOMEN_SAFETY",
        )


def test_geography_aliases_disambiguation_and_police_court_separation() -> None:
    reg = build_default_benchmark_registry()

    # Bare Mumbai hits exact 'Mumbai (Maharashtra)' 83.9%, NOT fallback 60.0%
    mumbai = resolve_location_and_priors(
        reg,
        domain_id="CYBERCRIME",
        jurisdiction_tier="METRO_CITY",
        location_name="Mumbai",
    )
    assert mumbai.normalized_location_key == "Mumbai (Maharashtra)"
    assert mumbai.police_pendency_prior_pct == 83.9
    assert mumbai.prior_resolution_basis == "EXACT_CITY"

    # Dirty footnote key 'Manipur *' cleaned in Property Theft
    manipur = resolve_location_and_priors(
        reg,
        domain_id="PROPERTY_THEFT",
        jurisdiction_tier="STATE_UT",
        location_name="Manipur *",
    )
    assert manipur.normalized_location_key == "Manipur"
    assert manipur.police_pendency_prior_pct == 95.4

    # Ambiguous city requires explicit state_hint disambiguation
    with pytest.raises(AmbiguousGeographyError):
        resolve_location_and_priors(
            reg,
            domain_id="CYBERCRIME",
            jurisdiction_tier="STATE_UT",
            location_name="Aurangabad",
        )
    with pytest.raises(AmbiguousGeographyError):
        resolve_location_and_priors(
            reg,
            domain_id="CYBERCRIME",
            jurisdiction_tier="METRO_CITY",
            location_name="Mumbai",
            state_hint="Karnataka",
        )

    # Unknown location raises MissingGeographyError unless explicit fallback opted in
    with pytest.raises(MissingGeographyError):
        resolve_location_and_priors(
            reg,
            domain_id="CYBERCRIME",
            jurisdiction_tier="METRO_CITY",
            location_name="NonexistentCity",
        )

    # Child Protection STATE_UT keeps court pendency separate from missing police prior
    cp_state = resolve_location_and_priors(
        reg,
        domain_id="CHILD_PROTECTION",
        jurisdiction_tier="STATE_UT",
        location_name="Maharashtra",
    )
    assert cp_state.police_pendency_prior_pct is None
    assert cp_state.court_pendency_prior_pct == 95.7
    assert cp_state.prior_resolution_basis == "MISSING"

    # Cannot disguise court pendency as police pendency
    with pytest.raises(ValidationError):
        BenchmarkEntry(
            benchmark_id="BAD_COURT",
            source_document="Test",
            table_or_section="Sec 1",
            publication_year=2024,
            geography="India",
            domain_applicability=["CHILD_PROTECTION"],
            prior_kind="COURT_DISPOSAL_PENDENCY",
            event_definition="Police investigation cases pending disposal.",
            value=90.0,
            unit="PERCENTAGE",
            verification_status="UNVERIFIED_SIMULATION_ASSUMPTION",
            known_limitations="Test invalid entry.",
        )


def test_sla_boundary_early_censoring_missing_and_competing_milestones() -> None:
    # Exact boundary equality -> MET
    met_exact = evaluate_sla_status(
        target_id="M_24H",
        sla_hours=24.0,
        observation_elapsed_hours=48.0,
        event_observed=True,
        event_elapsed_hours=24.0,
    )
    assert met_exact.status == "MET" and met_exact.binary_breach_label is False

    # Strictly above -> BREACHED
    breached_obs = evaluate_sla_status(
        target_id="M_24H",
        sla_hours=24.0,
        observation_elapsed_hours=48.0,
        event_observed=True,
        event_elapsed_hours=24.01,
    )
    assert breached_obs.status == "BREACHED" and breached_obs.binary_breach_label is True

    # Open case observed early (<= SLA) -> UNKNOWN (fixes V1 False corruption!)
    early_cens = evaluate_sla_status(
        target_id="D_72H",
        sla_hours=72.0,
        observation_elapsed_hours=25.11,
        event_observed=False,
    )
    assert early_cens.status == "UNKNOWN" and early_cens.binary_breach_label is None

    # Open case still open past deadline -> BREACHED
    late_cens = evaluate_sla_status(
        target_id="D_72H",
        sla_hours=72.0,
        observation_elapsed_hours=90.0,
        event_observed=False,
    )
    assert late_cens.status == "BREACHED" and late_cens.binary_breach_label is True

    # Missing / inapplicable milestone -> NOT_APPLICABLE
    inapp = evaluate_sla_status(
        target_id="M_OPT",
        sla_hours=None,
        observation_elapsed_hours=10.0,
        event_observed=False,
        is_applicable=False,
    )
    assert inapp.status == "NOT_APPLICABLE" and inapp.binary_breach_label is None

    # Cancelled/competing pre-emption before deadline -> NOT_APPLICABLE (not MET!)
    preempted = evaluate_sla_status(
        target_id="M_24H",
        sla_hours=24.0,
        observation_elapsed_hours=12.0,
        event_observed=False,
        is_cancelled_or_competing=True,
        competing_reason="DUPLICATE_CLOSURE",
    )
    assert preempted.status == "NOT_APPLICABLE"


def test_competing_risks_timestamps_provenance_and_cross_split_leakage() -> None:
    reg = datetime(2026, 1, 10, 9, 0, tzinfo=UTC)

    # Competing closure cannot pretend to be non-informative censoring
    with pytest.raises(ValidationError):
        ClosureEventRecord(
            outcome_type="DUPLICATE_CLOSURE",
            event_at=reg + timedelta(hours=5),
            event_elapsed_hours=5.0,
            is_substantive_resolution=False,
            is_informative_competing_risk=False,
        )

    # Invalid chronology & future-event leakage rejected
    with pytest.raises(ValidationError):
        ObservationTimestampWindow(
            registered_at=reg,
            observation_at=reg - timedelta(hours=1),
            elapsed_at_observation_hours=0.0,
            snapshot_index=0,
        )
    with pytest.raises(ValidationError):
        bad_snap = _sample_snapshot(
            registered_at=reg, observation_at=reg + timedelta(hours=10)
        )
        # Feature timestamp after observation_at
        LifecycleSnapshotRecord.model_validate(
            {
                **bad_snap.model_dump(),
                "feature_availability": {
                    **bad_snap.feature_availability.model_dump(),
                    "feature_available_at": reg + timedelta(hours=11),
                },
            }
        )

    # Provenance & eligibility boundaries
    with pytest.raises(ValidationError):
        DataProvenanceDescriptor(
            source_id="CIPHER_SYNTHETIC_V2",
            source_type="SYNTHETIC_CALIBRATED_V2",
            is_demo=False,
            is_synthetic=True,
            is_training_eligible_operational=True,
        )
    with pytest.raises(DatasetEligibilityError):
        assert_dataset_eligible("CIPHER_SYNTHETIC_V2", "OPERATIONAL_TRAINING")
    with pytest.raises(DatasetEligibilityError):
        assert_dataset_eligible("NYC_311", "OPERATIONAL_EVALUATION")
    with pytest.raises(DatasetEligibilityError):
        assert_dataset_eligible("CIPHER_SYNTHETIC_V1", "SYNTHETIC_EXPERIMENTAL_TRAINING")
    assert_dataset_eligible("NYC_311", "EXTERNAL_STRUCTURAL_BENCHMARKING")
    assert_dataset_eligible("CIPHER_OPERATIONAL", "OPERATIONAL_TRAINING")
    assert (
        "No suitable open case-level Indian lifecycle dataset"
        in INDIAN_DATASET_SEARCH_STATEMENT
    )
    reg_sources = build_dataset_source_registry()
    assert len(reg_sources) == 7

    # Cross-split case_id and case_group_id isolation + forbidden features
    with pytest.raises(LeakageViolationError):
        assert_clean_feature_columns(["domain_id", "latent_true_duration_hours"])

    s_train = _sample_snapshot(case_id="CASE_1", group_id="GRP_1", split="TRAIN")
    s_val_same_case = _sample_snapshot(
        case_id="CASE_1",
        group_id="GRP_1",
        split="VAL",
        registered_at=datetime(2026, 2, 10, 9, 0, tzinfo=UTC),
    )
    with pytest.raises(LeakageViolationError):
        validate_snapshot_partition_isolation([s_train, s_val_same_case])

    s_cal_same_group = _sample_snapshot(
        case_id="CASE_2",
        group_id="GRP_1",
        split="CAL",
        registered_at=datetime(2026, 2, 1, 9, 0, tzinfo=UTC),
    )
    with pytest.raises(LeakageViolationError):
        validate_snapshot_partition_isolation([s_train, s_cal_same_group])

    bounds = TemporalSplitBoundaries(
        train_end_utc=datetime(2026, 1, 31, tzinfo=UTC),
        cal_end_utc=datetime(2026, 2, 15, tzinfo=UTC),
        val_end_utc=datetime(2026, 2, 28, tzinfo=UTC),
        test_end_utc=datetime(2026, 3, 31, tzinfo=UTC),
    )
    s_ok_test = _sample_snapshot(
        case_id="CASE_9",
        group_id="GRP_9",
        split="TEST",
        registered_at=datetime(2026, 3, 5, tzinfo=UTC),
    )
    counts = validate_snapshot_partition_isolation([s_train, s_ok_test], boundaries=bounds)
    assert counts["TRAIN"] == 1 and counts["TEST"] == 1

    # Confirm censor-aware uncertainty explicitly rejects naive conformal guarantee
    uncertainty_plan = CensorAwareUncertaintyPlan()
    assert uncertainty_plan.ordinary_conformal_valid_under_censoring is False


def test_simulator_config_reproducibility_and_sla_independence() -> None:
    cfg1 = build_default_v2_simulator_config()
    cfg2 = build_default_v2_simulator_config()
    assert cfg1.config_hash() == cfg2.config_hash()
    assert cfg1.prohibit_sla_derived_duration is True
    assert len(cfg1.stress_scenarios) == 4
