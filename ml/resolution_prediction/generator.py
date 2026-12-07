from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from ml.resolution_prediction.benchmarks import (
    VersionedBenchmarkRegistry,
    build_default_benchmark_registry,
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
    SplitLiteral,
)
from ml.resolution_prediction.simulator_config import (
    BaselineEventDistributionSpec,
    HazardFamilyLiteral,
    StressTestScenarioSpec,
    V2SimulatorConfig,
)
from ml.resolution_prediction.sla_targets import evaluate_sla_status
from ml.resolution_prediction.taxonomy import (
    CanonicalDomainLiteral,
    map_canonical_taxonomy,
    resolve_location_and_priors,
)

GENERATOR_VERSION = "2.1.0-t04"
PROSPECTIVE_LANDMARK_HOURS: tuple[float, ...] = (6.0, 24.0, 72.0, 168.0, 336.0)

_SPLIT_WINDOWS_UTC: dict[SplitLiteral, tuple[datetime, datetime, datetime]] = {
    "TRAIN": (
        datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
        datetime(2026, 6, 30, 23, 59, 59, tzinfo=UTC),
        datetime(2026, 8, 31, 23, 59, 59, tzinfo=UTC),
    ),
    "CAL": (
        datetime(2026, 9, 1, 0, 0, tzinfo=UTC),
        datetime(2026, 10, 31, 23, 59, 59, tzinfo=UTC),
        datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC),
    ),
    "VAL": (
        datetime(2027, 1, 1, 0, 0, tzinfo=UTC),
        datetime(2027, 2, 15, 23, 59, 59, tzinfo=UTC),
        datetime(2027, 4, 15, 23, 59, 59, tzinfo=UTC),
    ),
    "TEST": (
        datetime(2027, 4, 16, 0, 0, tzinfo=UTC),
        datetime(2027, 6, 30, 23, 59, 59, tzinfo=UTC),
        datetime(2027, 9, 15, 23, 59, 59, tzinfo=UTC),
    ),
}

# Synthetic taxonomy category mixes per canonical domain (explicit simulation assumptions).
_DOMAIN_CATEGORY_CATALOG: dict[
    CanonicalDomainLiteral, list[tuple[str, str, str | None, float]]
] = {
    "CYBERCRIME": [
        ("CYBERCRIME_WORKSPACE", "CYBER_FINANCIAL_FRAUD", None, 0.62),
        ("CYBERCRIME_WORKSPACE", "CYBER_IDENTITY_THEFT", None, 0.12),
        ("CYBERCRIME_WORKSPACE", "CYBER_SECURITY_ATTACKS", None, 0.08),
        ("CYBERCRIME_WORKSPACE", "CYBER_HARASSMENT_SOCIAL", None, 0.08),
        ("CYBERCRIME_WORKSPACE", "CYBER_OTHER", None, 0.10),
    ],
    "WOMEN_SAFETY": [
        ("WOMEN_SAFETY", "RESTRICTED_WOMEN_HARASSMENT_ONLINE", None, 0.35),
        ("SENSITIVE_CONTENT_REVIEW", "RESTRICTED_ONLINE_SEXUAL_ABUSE", None, 0.25),
        ("SENSITIVE_CONTENT_REVIEW", "RESTRICTED_SEXUALLY_OBSCENE", None, 0.20),
        ("SENSITIVE_CONTENT_REVIEW", "RESTRICTED_SEXUALLY_EXPLICIT", None, 0.20),
    ],
    "CHILD_PROTECTION": [
        ("CHILD_PROTECTION", "RESTRICTED_CSAM", None, 1.0),
    ],
    "PROPERTY_THEFT": [
        ("GENERAL_GRIEVANCES", "PROPERTY_THEFT_OTHER", None, 1.0),
    ],
    "GENERAL_GRIEVANCES": [
        ("GENERAL_GRIEVANCES", "SENIOR_CITIZENS", "SENIOR_CITIZENS", 0.55),
        ("GENERAL_GRIEVANCES", "UNCLASSIFIED", "STANDARD", 0.45),
    ],
}

# Milestone policy mapping derived strictly from benchmarks.py (threshold overrides allowed for
# intervention testing without ever touching latent closure/milestone draws).
_PRIMARY_MILESTONE_BY_CATEGORY: dict[str, tuple[str, str, float | None, bool, str]] = {
    "CYBER_FINANCIAL_FRAUD": (
        "M_CYBER_GOLDEN_FREEZE_24H",
        "BM_CYBER_GOLDEN_FREEZE_24H",
        24.0,
        True,
        "UNVERIFIED_SIMULATION_ASSUMPTION",
    ),
    "CYBER_IDENTITY_THEFT": (
        "M_CYBER_EFIR_72H",
        "BM_CYBER_EFIR_72H",
        72.0,
        True,
        "UNVERIFIED_SIMULATION_ASSUMPTION",
    ),
    "CYBER_SECURITY_ATTACKS": (
        "M_CYBER_EFIR_72H",
        "BM_CYBER_EFIR_72H",
        72.0,
        True,
        "UNVERIFIED_SIMULATION_ASSUMPTION",
    ),
    "CYBER_HARASSMENT_SOCIAL": (
        "M_CYBER_EFIR_72H",
        "BM_CYBER_EFIR_72H",
        72.0,
        True,
        "UNVERIFIED_SIMULATION_ASSUMPTION",
    ),
    "CYBER_OTHER": (
        "M_CYBER_EFIR_72H",
        "BM_CYBER_EFIR_72H",
        72.0,
        True,
        "UNVERIFIED_SIMULATION_ASSUMPTION",
    ),
    "RESTRICTED_WOMEN_HARASSMENT_ONLINE": (
        "M_NCII_TAKEDOWN_24H",
        "BM_MEITY_IT_RULES_NCII_24H",
        24.0,
        True,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
    "RESTRICTED_ONLINE_SEXUAL_ABUSE": (
        "M_NCII_TAKEDOWN_24H",
        "BM_MEITY_IT_RULES_NCII_24H",
        24.0,
        True,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
    "RESTRICTED_SEXUALLY_EXPLICIT": (
        "M_NCII_TAKEDOWN_24H",
        "BM_MEITY_IT_RULES_NCII_24H",
        24.0,
        True,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
    "RESTRICTED_SEXUALLY_OBSCENE": (
        "M_NCII_TAKEDOWN_24H",
        "BM_MEITY_IT_RULES_NCII_24H",
        None,
        False,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
    "RESTRICTED_CSAM": (
        "M_POCSO_CWC_REPORT_24H",
        "BM_POCSO_19_6_CWC_24H",
        24.0,
        True,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
    "PROPERTY_THEFT_OTHER": (
        "M_PROP_SCENE_VIDEO_24H",
        "BM_PROP_SCENE_VIDEO_24H",
        24.0,
        True,
        "UNVERIFIED_SIMULATION_ASSUMPTION",
    ),
    "SENIOR_CITIZENS": (
        "M_SENIOR_BEAT_CHECK_168H",
        "BM_SENIOR_BEAT_CHECK_168H",
        168.0,
        True,
        "NEEDS_DOCUMENT_OCR_VERIFICATION",
    ),
    "UNCLASSIFIED": (
        "M_CPGRAMS_21D",
        "BM_CPGRAMS_DARPG_GUIDELINE_21D",
        504.0,
        True,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
}

_SECONDARY_PROGRESS_MILESTONE: dict[
    CanonicalDomainLiteral, tuple[str, str, float, bool, str]
] = {
    "CYBERCRIME": (
        "M_BNSS_PROGRESS_90D",
        "BM_BNSS_193_3_II_PROGRESS_90D",
        2160.0,
        True,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
    "WOMEN_SAFETY": (
        "M_BNSS_PROGRESS_90D",
        "BM_BNSS_193_3_II_PROGRESS_90D",
        2160.0,
        True,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
    "CHILD_PROTECTION": (
        "M_BNSS_PROGRESS_90D",
        "BM_BNSS_193_3_II_PROGRESS_90D",
        2160.0,
        True,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
    "PROPERTY_THEFT": (
        "M_BNSS_PROGRESS_90D",
        "BM_BNSS_193_3_II_PROGRESS_90D",
        2160.0,
        True,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
    "GENERAL_GRIEVANCES": (
        "M_MWPSC_TRIBUNAL_90D",
        "BM_MWPSC_5_4_TRIBUNAL_90D",
        2160.0,
        True,
        "VERIFIED_FROM_AUTHORITATIVE_SOURCE",
    ),
}


@dataclass(frozen=True)
class SimulatedCohortBundle:
    """In-memory deterministic V2 cohort separated into observable vs latent tables."""

    scenario_id: str
    config_hash: str
    seed: int
    hazard_family: HazardFamilyLiteral
    case_rows: list[dict[str, Any]]
    intake_snapshots: list[LifecycleSnapshotRecord]
    checkpoint_snapshots: list[LifecycleSnapshotRecord]
    intake_feature_rows: list[dict[str, Any]]
    checkpoint_feature_rows: list[dict[str, Any]]
    milestone_target_rows: list[dict[str, Any]]
    lifecycle_event_rows: list[dict[str, Any]]
    diagnostic_truth_rows: list[dict[str, Any]]


def sample_event_time_hours(
    rng: np.random.Generator,
    *,
    family: HazardFamilyLiteral,
    spec: BaselineEventDistributionSpec,
    linear_predictor: float,
    size: int = 1,
) -> np.ndarray:
    """Draw strictly positive event durations independently of SLA policy thresholds.

    All four distributions preserve exact covariate acceleration m_i = median * exp(eta):
    - LOGNORMAL: T = m_i * exp(sigma * Z), exact median m_i.
    - WEIBULL: T = lambda_i * (-ln U)**(1/k), lambda_i = m_i / (ln 2)**(1/k), median m_i.
    - MIXTURE_LOGNORMAL: mixture (1-p)*LogNormal(m_i, sigma) + p*LogNormal(mult*m_i, tail_s).
    - PIECEWISE_EXPONENTIAL: hazard h_j*ln(2)/m_i on [0,b1), [b1,b2), [b2,inf); exact inv-CDF.
    """
    eff_median = spec.closure_median_hours * math.exp(linear_predictor)

    if family == "LOGNORMAL":
        z = rng.standard_normal(size=size)
        return np.maximum(0.05, eff_median * np.exp(spec.closure_log_sigma * z))

    if family == "WEIBULL":
        k = spec.weibull_shape_k
        lam = eff_median / (math.log(2.0) ** (1.0 / k))
        u = np.clip(rng.random(size=size), 1e-12, 1.0 - 1e-12)
        return np.maximum(0.05, lam * ((-np.log(u)) ** (1.0 / k)))

    if family == "MIXTURE_LOGNORMAL":
        is_tail = rng.random(size=size) < spec.mixture_tail_prob
        z = rng.standard_normal(size=size)
        primary = eff_median * np.exp(spec.closure_log_sigma * z)
        tail = (eff_median * spec.mixture_tail_multiplier) * np.exp(
            spec.mixture_tail_log_sigma * z
        )
        return np.maximum(0.05, np.where(is_tail, tail, primary))

    # PIECEWISE_EXPONENTIAL with breakpoints (b1, b2) and multipliers (h1, h2, h3)
    b1, b2 = spec.piecewise_breakpoints_hours
    h1, h2, h3 = spec.piecewise_hazard_multipliers
    base_rate = math.log(2.0) / eff_median
    r1, r2, r3 = base_rate * h1, base_rate * h2, base_rate * h3
    cum_h_b1 = r1 * b1
    cum_h_b2 = cum_h_b1 + r2 * (b2 - b1)

    u = np.clip(rng.random(size=size), 1e-12, 1.0 - 1e-12)
    target_h = -np.log(u)
    t_out = np.empty(size, dtype=np.float64)
    in_seg1 = target_h <= cum_h_b1
    in_seg2 = (~in_seg1) & (target_h <= cum_h_b2)
    in_seg3 = ~(in_seg1 | in_seg2)
    t_out[in_seg1] = target_h[in_seg1] / r1
    t_out[in_seg2] = b1 + (target_h[in_seg2] - cum_h_b1) / r2
    t_out[in_seg3] = b2 + (target_h[in_seg3] - cum_h_b2) / r3
    return np.maximum(0.05, t_out)


def _location_pools(
    registry: VersionedBenchmarkRegistry,
    weighting_mode: str,
) -> dict[tuple[CanonicalDomainLiteral, str], tuple[list[str], np.ndarray]]:
    """Build deterministic location key pools & explicit synthetic sampling weights."""
    pools: dict[tuple[CanonicalDomainLiteral, str], tuple[list[str], np.ndarray]] = {}
    for dom, pri in registry.domain_priors.items():
        states = sorted(
            set(pri.police_state_pendency_pct.keys())
            | set(pri.court_state_pendency_pct.keys())
        )
        if not states:
            states = ["Maharashtra", "Delhi", "Karnataka", "Tamil Nadu", "Uttar Pradesh"]
        if weighting_mode == "UNIFORM_SENSITIVITY":
            sw = np.full(len(states), 1.0 / len(states), dtype=np.float64)
        else:
            # Explicit synthetic concentration assumption (NOT empirical census data)
            ranks = np.arange(1, len(states) + 1, dtype=np.float64)
            raw_w = 1.0 / (ranks**0.65)
            sw = raw_w / raw_w.sum()
        pools[(dom, "STATE_UT")] = (states, sw)

        cities = sorted(pri.police_city_pendency_pct.keys())
        if not cities:
            # GENERAL_GRIEVANCES has empty city_pendency_priors in NCRB -> use canonical metros
            cities = [
                "Mumbai (Maharashtra)",
                "Delhi City",
                "Bengaluru (Karnataka)",
                "Chennai (Tamil Nadu)",
                "Kolkata (West Bengal)",
                "Hyderabad (Telangana)",
                "Pune (Maharashtra)",
            ]
        if weighting_mode == "UNIFORM_SENSITIVITY":
            cw = np.full(len(cities), 1.0 / len(cities), dtype=np.float64)
        else:
            ranks = np.arange(1, len(cities) + 1, dtype=np.float64)
            raw_w = 1.0 / (ranks**0.55)
            cw = raw_w / raw_w.sum()
        pools[(dom, "METRO_CITY")] = (cities, cw)
    return pools


def _assign_clusters_and_splits(
    rng: np.random.Generator,
    *,
    num_cases: int,
    split_ratios: dict[SplitLiteral, float],
) -> tuple[list[str], list[SplitLiteral], list[datetime], list[datetime]]:
    """Partition cases into non-overlapping registration & ascertainment windows by cluster."""
    groups: list[list[int]] = []
    idx = 0
    while idx < num_cases:
        remaining = num_cases - idx
        roll = rng.random()
        g_size = (
            1 if remaining == 1 or roll < 0.90 else (2 if remaining == 2 or roll < 0.98 else 3)
        )
        groups.append(list(range(idx, idx + g_size)))
        idx += g_size

    split_order: list[SplitLiteral] = ["TRAIN", "CAL", "VAL", "TEST"]
    base_start = _SPLIT_WINDOWS_UTC["TRAIN"][0]

    case_group_ids = [""] * num_cases
    case_splits: list[SplitLiteral] = ["TRAIN"] * num_cases
    case_regs: list[datetime] = [base_start] * num_cases
    case_cutoffs: list[datetime] = [base_start] * num_cases

    # Allocate duplicate clusters sequentially across strictly non-overlapping cohorts
    cursor = 0
    split_idx = 0
    target_cutoffs = []
    acc = 0.0
    for sp in split_order:
        acc += split_ratios[sp]
        target_cutoffs.append(round(acc * num_cases))

    for g_num, member_indices in enumerate(groups):
        while split_idx < 3 and cursor >= target_cutoffs[split_idx]:
            split_idx += 1
        sp = split_order[split_idx]
        t_start, t_end, asc_cutoff = _SPLIT_WINDOWS_UTC[sp]
        span_sec = max(60.0, (t_end - t_start).total_seconds() - 120.0)
        anchor_offset = rng.uniform(30.0, span_sec)
        gid = f"GRP-V2-{g_num + 1:06d}"
        for m_offset_idx, c_idx in enumerate(member_indices):
            jitter_sec = m_offset_idx * float(rng.uniform(120.0, 1800.0))
            reg_ts = min(
                t_end - timedelta(seconds=1),
                t_start + timedelta(seconds=anchor_offset + jitter_sec),
            )
            case_group_ids[c_idx] = gid
            case_splits[c_idx] = sp
            case_regs[c_idx] = reg_ts
            case_cutoffs[c_idx] = asc_cutoff
        cursor += len(member_indices)

    return case_group_ids, case_splits, case_regs, case_cutoffs


def generate_v2_cohort(
    config: V2SimulatorConfig,
    *,
    num_cases: int | None = None,
    scenario: StressTestScenarioSpec | None = None,
    sla_override_hours: dict[str, float] | None = None,
    registry: VersionedBenchmarkRegistry | None = None,
    include_snapshots: bool = True,
) -> SimulatedCohortBundle:
    """Deterministically generate a complete V2 synthetic cohort and lifecycle history.

    Parameters
    ----------
    config:
        Validated V2SimulatorConfig (never mutates V1 or frozen taxonomy).
    num_cases:
        Defaults to config.total_rows_planned (25,000 baseline; smaller for CI/stress).
    scenario:
        Optional stress test override (changes hazard family, censor scale, missingness).
    sla_override_hours:
        Optional milestone deadline overrides to verify intervention invariance
        (independent RNG streams ensure latent event draws never change).
    """
    n = num_cases if num_cases is not None else config.total_rows_planned
    reg = registry or build_default_benchmark_registry()
    hazard_family = scenario.hazard_family if scenario else config.hazard_family
    censor_mult = scenario.censor_window_multiplier if scenario else 1.0
    missing_spec = scenario.missing_data if scenario else config.missing_data
    scenario_id = scenario.scenario_id if scenario else "BASELINE_NON_INFORMATIVE"
    sla_overrides = sla_override_hours or {}

    # SeedSequence child streams isolate covariate, event, competing, censor, milestone RNGs
    root_ss = np.random.SeedSequence(config.reproducible_seed)
    c_cov, c_sub, c_comp, c_cens, c_mile, c_chk = root_ss.spawn(6)
    rng_cov = np.random.default_rng(c_cov)
    rng_sub = np.random.default_rng(c_sub)
    rng_comp = np.random.default_rng(c_comp)
    rng_cens = np.random.default_rng(c_cens)
    rng_mile = np.random.default_rng(c_mile)
    rng_chk = np.random.default_rng(c_chk)

    case_group_ids, case_splits, case_regs, case_cutoffs = _assign_clusters_and_splits(
        rng_cov, num_cases=n, split_ratios=config.split_ratios
    )

    domains = list(config.domain_proportions.keys())
    dom_weights = np.array([config.domain_proportions[d] for d in domains], dtype=np.float64)
    sampled_dom_indices = rng_cov.choice(len(domains), size=n, p=dom_weights)

    pools_weighted = _location_pools(reg, "SYNTHETIC_WEIGHTED_ASSUMPTION")
    pools_uniform = _location_pools(reg, "UNIFORM_SENSITIVITY")

    channels = ["PORTAL", "HELPLINE_1930", "HELPLINE_112", "STATION_DESK"]
    channel_probs = np.array([0.48, 0.24, 0.14, 0.14], dtype=np.float64)

    comp_rates = config.competing_risks
    comp_probs_vec = np.array(
        [
            comp_rates.duplicate_closure_prob,
            comp_rates.citizen_withdrawal_prob,
            comp_rates.jurisdiction_transfer_prob,
            comp_rates.administrative_disposal_prob,
        ],
        dtype=np.float64,
    )
    comp_total_prob = float(comp_probs_vec.sum())
    comp_types = [
        "DUPLICATE_CLOSURE",
        "CITIZEN_WITHDRAWAL",
        "JURISDICTION_TRANSFER",
        "ADMINISTRATIVE_DISPOSAL",
    ]
    comp_rel_probs = (
        comp_probs_vec / comp_total_prob
        if comp_total_prob > 0.0
        else np.array([1.0, 0.0, 0.0, 0.0])
    )

    case_rows: list[dict[str, Any]] = []
    intake_snapshots: list[LifecycleSnapshotRecord] = []
    checkpoint_snapshots: list[LifecycleSnapshotRecord] = []
    intake_feature_rows: list[dict[str, Any]] = []
    checkpoint_feature_rows: list[dict[str, Any]] = []
    milestone_target_rows: list[dict[str, Any]] = []
    lifecycle_event_rows: list[dict[str, Any]] = []
    diagnostic_truth_rows: list[dict[str, Any]] = []

    cfg_hash = config.config_hash()

    for i in range(n):
        case_id = f"CIP-V2-{i + 1:06d}"
        gid = case_group_ids[i]
        split = case_splits[i]
        reg_ts = case_regs[i]
        asc_cutoff_ts = case_cutoffs[i]
        dom: CanonicalDomainLiteral = domains[int(sampled_dom_indices[i])]

        # Category & frozen taxonomy mapping
        cat_choices = _DOMAIN_CATEGORY_CATALOG[dom]
        cat_weights = np.array([c[3] for c in cat_choices], dtype=np.float64)
        cat_idx = int(rng_cov.choice(len(cat_choices), p=cat_weights))
        ws_id, cat_id, sub_tag, _ = cat_choices[cat_idx]
        tax_res = map_canonical_taxonomy(
            raw_domain_id=dom,
            category_id=cat_id,
            raw_workspace_id=ws_id,
            sub_cohort_tag=sub_tag,
        )

        # Severity & channel & initial evidence
        sev_spec = config.severity_distributions[dom]
        sev_levels = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        sev_probs = np.array([sev_spec.LOW, sev_spec.MEDIUM, sev_spec.HIGH, sev_spec.CRITICAL])
        severity = sev_levels[int(rng_cov.choice(4, p=sev_probs))]
        channel = channels[int(rng_cov.choice(4, p=channel_probs))]
        has_initial_evidence = bool(rng_cov.random() < (0.68 if dom == "CYBERCRIME" else 0.52))

        # Jurisdiction & location resolution with controlled missingness noise
        geo_spec = config.geography[dom]
        tier: str = (
            "METRO_CITY" if rng_cov.random() < geo_spec.metro_city_probability else "STATE_UT"
        )
        loc_pool, loc_probs = (
            pools_uniform[(dom, tier)]
            if geo_spec.territory_weighting == "UNIFORM_SENSITIVITY"
            else pools_weighted[(dom, tier)]
        )
        raw_loc = loc_pool[int(rng_cov.choice(len(loc_pool), p=loc_probs))]

        inject_unmapped = rng_chk.random() < missing_spec.unmapped_city_alias_prob
        drop_optional = rng_chk.random() < missing_spec.drop_optional_prior_prob

        if inject_unmapped:
            # Explicit aggregate fallback test under MISSING_PRIORS_STRESS
            loc_res = resolve_location_and_priors(
                reg,
                domain_id=dom,
                jurisdiction_tier=tier,  # type: ignore[arg-type]
                location_name=f"Unmapped_{raw_loc}",
                allow_tier_aggregate_fallback=True,
            )
            police_prior = loc_res.police_pendency_prior_pct
            court_prior = loc_res.court_pendency_prior_pct
            recovery_prior = loc_res.recovery_rate_prior_pct
            prior_basis = loc_res.prior_resolution_basis
        else:
            loc_res = resolve_location_and_priors(
                reg,
                domain_id=dom,
                jurisdiction_tier=tier,  # type: ignore[arg-type]
                location_name=raw_loc,
                allow_tier_aggregate_fallback=True,
            )
            police_prior = None if drop_optional else loc_res.police_pendency_prior_pct
            court_prior = None if drop_optional else loc_res.court_pendency_prior_pct
            recovery_prior = None if drop_optional else loc_res.recovery_rate_prior_pct
            prior_basis = (
                "MISSING"
                if (drop_optional and loc_res.prior_resolution_basis != "MISSING")
                else loc_res.prior_resolution_basis
            )

        # Latent linear predictor eta_i from intake covariates (NEVER references SLA!)
        eff = config.covariate_effects
        centered_pendency = (police_prior - 55.0) if police_prior is not None else 0.0
        is_helpline = channel in {"HELPLINE_1930", "HELPLINE_112"}
        eta = (
            eff.severity_log_shifts[severity]  # type: ignore[index]
            + eff.police_pendency_slope_per_pct * centered_pendency
            + (eff.metro_tier_log_shift if tier == "METRO_CITY" else 0.0)
            + (eff.has_evidence_log_shift if has_initial_evidence else 0.0)
            + (eff.helpline_channel_log_shift if is_helpline else 0.0)
        )

        # Draw latent substantive resolution time T_sub_i cleanly from rng_sub
        base_dist = config.baseline_event_distributions[dom]
        t_sub = float(
            sample_event_time_hours(
                rng_sub,
                family=hazard_family,
                spec=base_dist,
                linear_predictor=eta,
                size=1,
            )[0]
        )

        # Draw latent competing risk cleanly from rng_comp
        comp_triggered = rng_comp.random() < comp_total_prob
        if comp_triggered:
            comp_type = comp_types[int(rng_comp.choice(len(comp_types), p=comp_rel_probs))]
            # Competing exits tend to occur earlier (e.g. duplicate triage or early withdrawal)
            comp_scale = base_dist.closure_median_hours * (
                0.15 if comp_type == "DUPLICATE_CLOSURE" else 0.45
            )
            t_comp = float(max(0.25, comp_scale * math.exp(0.85 * rng_comp.standard_normal())))
        else:
            comp_type = None
            t_comp = math.inf

        # Draw independent administrative censoring horizon C_i capped strictly by split cutoff
        win = config.observation_windows[dom]
        c_min = win.censor_min_hours * censor_mult
        c_max = win.censor_max_hours * censor_mult
        max_asc_hours = max(0.05, (asc_cutoff_ts - reg_ts).total_seconds() / 3600.0)
        t_cens = float(min(rng_cens.uniform(c_min, c_max), max_asc_hours))

        t_exit = min(t_sub, t_comp)
        obs_duration = float(min(t_exit, t_cens))

        if t_cens < t_exit:
            outcome_type = "UNRESOLVED_OBSERVATION"
            event_observed = False
            is_competing = False
            censor_mech = "NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF"
            closure_event_at = None
            closure_elapsed = None
        elif t_comp < t_sub:
            assert comp_type is not None
            outcome_type = comp_type
            event_observed = False
            is_competing = True
            censor_mech = "INFORMATIVE_COMPETING_RISK"
            closure_elapsed = t_comp
            closure_event_at = reg_ts + timedelta(hours=t_comp)
        else:
            outcome_type = "SUBSTANTIVE_VERIFIED_RESOLUTION"
            event_observed = True
            is_competing = False
            censor_mech = "NOT_CENSORED_EVENT_OBSERVED"
            closure_elapsed = t_sub
            closure_event_at = reg_ts + timedelta(hours=t_sub)

        obs_cutoff_ts = reg_ts + timedelta(hours=t_cens)

        # Generate intermediate milestones independently using rng_mile (NOT SLA-driven!)
        m_specs = [
            _PRIMARY_MILESTONE_BY_CATEGORY[tax_res.category_id],
            _SECONDARY_PROGRESS_MILESTONE[dom],
        ]
        milestone_records: list[MilestoneEventRecord] = []
        milestone_latents: dict[str, float] = {}

        for m_id, bm_id, default_sla, is_app, bm_status in m_specs:
            sla_hr = sla_overrides.get(m_id, default_sla)
            # Independent milestone lognormal draw (not clipped to closure time!)
            m_median = (
                base_dist.milestone_median_hours
                if m_id != m_specs[1][0]
                else base_dist.closure_median_hours * 1.15
            )
            t_mile = float(
                max(
                    0.1,
                    m_median
                    * math.exp(
                        0.45 * eta
                        + base_dist.milestone_log_sigma * float(rng_mile.standard_normal())
                    ),
                )
            )
            milestone_latents[m_id] = round(t_mile, 4)

            if not is_app:
                m_state = "NOT_APPLICABLE"
                m_occ_at = None
                m_occ_h = None
                completed_before = None
                sla_res = evaluate_sla_status(
                    target_id=m_id,
                    sla_hours=None,
                    observation_elapsed_hours=t_cens,
                    event_observed=False,
                    is_applicable=False,
                )
            else:
                if t_mile <= min(t_cens, t_exit):
                    m_occ_h = t_mile
                    m_occ_at = reg_ts + timedelta(hours=t_mile)
                    completed_before = t_mile <= t_exit
                    sla_res = evaluate_sla_status(
                        target_id=m_id,
                        sla_hours=sla_hr,
                        observation_elapsed_hours=t_cens,
                        event_observed=True,
                        event_elapsed_hours=t_mile,
                        is_applicable=True,
                        is_cancelled_or_competing=is_competing,
                        competing_event_elapsed_hours=(
                            closure_elapsed if is_competing else None
                        ),
                        competing_reason=outcome_type if is_competing else None,
                    )
                    m_state = (
                        "TRIGGERED_MET"
                        if sla_res.status == "MET"
                        else (
                            "TRIGGERED_BREACHED"
                            if sla_res.status == "BREACHED"
                            else "NOT_APPLICABLE"
                        )
                    )
                elif is_competing:
                    m_occ_h = None
                    m_occ_at = None
                    completed_before = False
                    m_state = "CANCELLED_BY_COMPETING_EVENT"
                    sla_res = evaluate_sla_status(
                        target_id=m_id,
                        sla_hours=sla_hr,
                        observation_elapsed_hours=t_cens,
                        event_observed=False,
                        is_applicable=True,
                        is_cancelled_or_competing=True,
                        competing_event_elapsed_hours=closure_elapsed,
                        competing_reason=outcome_type,
                    )
                else:
                    # Milestone uncompleted before cutoff or substantive closure
                    obs_limit = t_cens if outcome_type == "UNRESOLVED_OBSERVATION" else t_exit
                    m_occ_h = None
                    m_occ_at = None
                    completed_before = False
                    sla_res = evaluate_sla_status(
                        target_id=m_id,
                        sla_hours=sla_hr,
                        observation_elapsed_hours=obs_limit,
                        event_observed=False,
                        is_applicable=True,
                    )
                    m_state = (
                        "MISSED_PAST_DEADLINE"
                        if sla_res.status == "BREACHED"
                        else "PENDING_WITHIN_DEADLINE"
                    )

            milestone_records.append(
                MilestoneEventRecord(
                    milestone_id=m_id,
                    benchmark_id=bm_id,
                    deadline_hours=sla_hr,
                    state=m_state,  # type: ignore[arg-type]
                    occurred_at=m_occ_at,
                    occurred_elapsed_hours=m_occ_h,
                    completed_before_closure=completed_before,
                )
            )
            milestone_target_rows.append(
                {
                    "case_id": case_id,
                    "split": split,
                    "domain_id": tax_res.domain_id,
                    "category_id": tax_res.category_id,
                    "milestone_id": m_id,
                    "benchmark_id": bm_id,
                    "benchmark_verification_status": bm_status,
                    "deadline_hours": sla_hr,
                    "milestone_state": m_state,
                    "sla_status": sla_res.status,
                    "policy_status": sla_res.policy_status,
                    "binary_breach_label": sla_res.binary_breach_label,
                    "occurred_elapsed_hours": m_occ_h,
                    "observation_elapsed_hours": t_cens,
                }
            )

        # Prospective progression draws (not conditioned on future Y_i; censored by obs)
        case_events: list[tuple[float, str, dict[str, Any]]] = [
            (0.0, "CASE_REGISTERED", {"has_initial_evidence": has_initial_evidence})
        ]
        assign_h = float(rng_chk.uniform(0.25, 6.0))
        if assign_h < obs_duration:
            case_events.append((assign_h, "OFFICER_ASSIGNED", {"tier": tier}))
        evid_add_h = float(rng_chk.uniform(4.0, 96.0))
        has_extra_evid = (not has_initial_evidence) and (rng_chk.random() < 0.45)
        if has_extra_evid and evid_add_h < obs_duration:
            case_events.append((evid_add_h, "EVIDENCE_SUPPLEMENTED", {}))
        clar_h = float(rng_chk.uniform(12.0, 140.0))
        if rng_chk.random() < 0.28 and clar_h < obs_duration:
            case_events.append((clar_h, "CITIZEN_CLARIFICATION_REQUESTED", {}))
            wait_end_h = clar_h + float(rng_chk.uniform(6.0, 48.0))
            if wait_end_h < obs_duration:
                case_events.append((wait_end_h, "CITIZEN_CLARIFICATION_RECEIVED", {}))
        for mrec in milestone_records:
            m_elap = mrec.occurred_elapsed_hours
            if m_elap is not None and m_elap <= obs_duration:
                case_events.append(
                    (
                        m_elap,
                        f"MILESTONE_{mrec.state}",
                        {"milestone_id": mrec.milestone_id},
                    )
                )
        if outcome_type != "UNRESOLVED_OBSERVATION" and closure_elapsed is not None:
            case_events.append(
                (
                    closure_elapsed,
                    f"CLOSURE_{outcome_type}",
                    {"event_observed": event_observed},
                )
            )

        case_events.sort(key=lambda e: e[0])
        for seq_no, (ev_h, ev_type, _) in enumerate(case_events):
            lifecycle_event_rows.append(
                {
                    "case_id": case_id,
                    "case_group_id": gid,
                    "split": split,
                    "sequence_no": seq_no,
                    "event_type": ev_type,
                    "event_at": reg_ts + timedelta(hours=ev_h),
                    "elapsed_hours": round(ev_h, 4),
                    "source_type": "SYNTHETIC_CALIBRATED_V2",
                }
            )

        # Primary case row (covariates + observed survival/censoring targets, ZERO truth)
        case_rows.append(
            {
                "case_id": case_id,
                "case_group_id": gid,
                "split": split,
                "registered_at": reg_ts,
                "ascertainment_cutoff_at": asc_cutoff_ts,
                "observed_end_at": reg_ts + timedelta(hours=obs_duration),
                "domain_id": tax_res.domain_id,
                "workspace_id": tax_res.workspace_id,
                "category_id": tax_res.category_id,
                "sub_cohort_tag": tax_res.sub_cohort_tag,
                "is_restricted": tax_res.is_restricted,
                "taxonomy_version": tax_res.taxonomy_version,
                "jurisdiction_tier": tier,
                "normalized_location_key": loc_res.normalized_location_key,
                "resolved_state": loc_res.resolved_state,
                "severity_tier": severity,
                "intake_channel": channel,
                "has_initial_evidence": has_initial_evidence,
                "police_pendency_prior_pct": police_prior,
                "court_pendency_prior_pct": court_prior,
                "recovery_rate_prior_pct": recovery_prior,
                "prior_resolution_basis": prior_basis,
                "outcome_type": outcome_type,
                "event_observed": event_observed,
                "is_informative_competing_risk": is_competing,
                "censoring_mechanism": censor_mech,
                "censor_time_hours": round(t_cens, 4),
                "observed_duration_hours": round(obs_duration, 4),
                "source_id": "CIPHER_SYNTHETIC_V2",
                "source_type": "SYNTHETIC_CALIBRATED_V2",
                "is_demo": False,
                "is_synthetic": True,
                "is_training_eligible_operational": False,
                "is_training_eligible_experimental": True,
                "config_hash": cfg_hash,
                "scenario_id": scenario_id,
            }
        )

        # Separate diagnostic truth table (NEVER joined into training/inference feature tables)
        diagnostic_truth_rows.append(
            {
                "case_id": case_id,
                "case_group_id": gid,
                "split": split,
                "scenario_id": scenario_id,
                "hazard_family": hazard_family,
                "latent_linear_predictor": round(eta, 6),
                "latent_substantive_hours": round(t_sub, 4),
                "latent_competing_hours": None if math.isinf(t_comp) else round(t_comp, 4),
                "latent_competing_type": comp_type,
                "latent_censor_hours": round(t_cens, 4),
                "primary_milestone_latent_hours": milestone_latents[m_specs[0][0]],
                "secondary_milestone_latent_hours": milestone_latents[m_specs[1][0]],
            }
        )

        # Intake snapshot t_0 = 0 (causally strictly registered_at)
        intake_feature_rows.append(
            {
                "snapshot_id": f"{case_id}_S0",
                "case_id": case_id,
                "case_group_id": gid,
                "split": split,
                "snapshot_index": 0,
                "elapsed_at_observation_hours": 0.0,
                "domain_id": tax_res.domain_id,
                "workspace_id": tax_res.workspace_id,
                "category_id": tax_res.category_id,
                "sub_cohort_tag": tax_res.sub_cohort_tag,
                "is_restricted": tax_res.is_restricted,
                "jurisdiction_tier": tier,
                "normalized_location_key": loc_res.normalized_location_key,
                "resolved_state": loc_res.resolved_state,
                "severity_tier": severity,
                "intake_channel": channel,
                "has_initial_evidence": has_initial_evidence,
                "police_pendency_prior_pct": police_prior,
                "court_pendency_prior_pct": court_prior,
                "recovery_rate_prior_pct": recovery_prior,
                "prior_resolution_basis": prior_basis,
                "stage_count_at_observation": 1,
                "has_conditional_mid_lifecycle_features": False,
                "observed_residual_hours": round(obs_duration, 4),
                "event_observed": event_observed,
                "censoring_mechanism": censor_mech,
                "outcome_type": outcome_type,
                "source_type": "SYNTHETIC_CALIBRATED_V2",
            }
        )

        # Prospective independent landmark scheduling (NEVER conditioned on obs_duration!)
        scheduled_landmark_h = float(rng_chk.choice(PROSPECTIVE_LANDMARK_HOURS))
        cp_h: float | None = (
            scheduled_landmark_h if obs_duration > scheduled_landmark_h else None
        )
        if cp_h is not None:
            events_by_cp = [e for e in case_events if e[0] <= cp_h]
            cp_feature_row = {
                "snapshot_id": f"{case_id}_S1",
                "case_id": case_id,
                "case_group_id": gid,
                "split": split,
                "snapshot_index": 1,
                "elapsed_at_observation_hours": round(cp_h, 4),
                "domain_id": tax_res.domain_id,
                "workspace_id": tax_res.workspace_id,
                "category_id": tax_res.category_id,
                "sub_cohort_tag": tax_res.sub_cohort_tag,
                "is_restricted": tax_res.is_restricted,
                "jurisdiction_tier": tier,
                "normalized_location_key": loc_res.normalized_location_key,
                "resolved_state": loc_res.resolved_state,
                "severity_tier": severity,
                "intake_channel": channel,
                "has_initial_evidence": has_initial_evidence,
                "police_pendency_prior_pct": police_prior,
                "court_pendency_prior_pct": court_prior,
                "recovery_rate_prior_pct": recovery_prior,
                "prior_resolution_basis": prior_basis,
                "stage_count_at_observation": len(events_by_cp),
                "evidence_supplemented_by_t0": any(
                    e[1] == "EVIDENCE_SUPPLEMENTED" for e in events_by_cp
                ),
                "clarifications_requested_by_t0": sum(
                    1 for e in events_by_cp if e[1] == "CITIZEN_CLARIFICATION_REQUESTED"
                ),
                "has_conditional_mid_lifecycle_features": True,
                "observed_residual_hours": round(obs_duration - cp_h, 4),
                "event_observed": event_observed,
                "censoring_mechanism": censor_mech,
                "outcome_type": outcome_type,
                "source_type": "SYNTHETIC_CALIBRATED_V2",
            }
            checkpoint_feature_rows.append(cp_feature_row)

        if include_snapshots:
            shared_tax = CanonicalTaxonomyDescriptor(
                domain_id=tax_res.domain_id,
                workspace_id=tax_res.workspace_id,
                category_id=tax_res.category_id,
                sub_cohort_tag=tax_res.sub_cohort_tag,
                is_restricted=tax_res.is_restricted,
                taxonomy_version=tax_res.taxonomy_version,
            )
            shared_cov = IntakeTimeCovariates(
                jurisdiction_tier=tier,  # type: ignore[arg-type]
                normalized_location_key=loc_res.normalized_location_key,
                resolved_state=loc_res.resolved_state,
                severity_tier=severity,  # type: ignore[arg-type]
                intake_channel=channel,  # type: ignore[arg-type]
                has_initial_evidence=has_initial_evidence,
                police_pendency_prior_pct=police_prior,
                court_pendency_prior_pct=court_prior,
                recovery_rate_prior_pct=recovery_prior,
            )
            shared_prov = DataProvenanceDescriptor(
                source_id="CIPHER_SYNTHETIC_V2",
                source_type="SYNTHETIC_CALIBRATED_V2",
                is_demo=False,
                is_synthetic=True,
                is_training_eligible_operational=False,
                is_training_eligible_experimental=True,
            )
            shared_split = DatasetSplitAssignment(
                split=split,
                split_cohort_label=f"2026-S{1 if split in {'TRAIN', 'CAL'} else 2}",
                is_reserved_final_eval=(split == "TEST"),
            )
            shared_est = EstimandSpecification(
                target_name="CAUSE_SPECIFIC_SUBSTANTIVE_CLOSURE_SURVIVAL"
            )
            full_closure = ClosureEventRecord(
                outcome_type=outcome_type,  # type: ignore[arg-type]
                event_at=closure_event_at,
                event_elapsed_hours=closure_elapsed,
                is_substantive_resolution=event_observed,
                is_informative_competing_risk=is_competing,
            )
            full_cens = CensoringRecord(
                censor_time_hours=t_cens,
                observed_duration_hours=obs_duration,
                event_observed=event_observed,
                censoring_mechanism=censor_mech,  # type: ignore[arg-type]
            )
            intake_snapshots.append(
                LifecycleSnapshotRecord(
                    identity=CaseIdentityRecord(
                        case_id=case_id,
                        case_group_id=gid,
                        snapshot_id=f"{case_id}_S0",
                    ),
                    taxonomy=shared_tax,
                    intake_covariates=shared_cov,
                    window=ObservationTimestampWindow(
                        registered_at=reg_ts,
                        observation_at=obs_cutoff_ts,
                        elapsed_at_observation_hours=t_cens,
                        snapshot_index=0,
                    ),
                    closure=full_closure,
                    milestones=milestone_records,
                    censoring=full_cens,
                    provenance=shared_prov,
                    split_assignment=shared_split,
                    feature_availability=FeatureAvailabilityFlags(
                        feature_available_at=reg_ts,
                        prior_resolution_basis=prior_basis,  # type: ignore[arg-type]
                        has_police_pendency_prior=police_prior is not None,
                        has_court_pendency_prior=court_prior is not None,
                        has_conditional_mid_lifecycle_features=False,
                        stage_count_at_observation=1,
                    ),
                    estimand=shared_est,
                )
            )
            if cp_h is not None:
                # At checkpoint cutoff reg_ts + cp_h, future closure > cp_h is hidden
                cp_obs_ts = reg_ts + timedelta(hours=cp_h)
                cp_milestones = [
                    MilestoneEventRecord(
                        milestone_id=m.milestone_id,
                        benchmark_id=m.benchmark_id,
                        deadline_hours=m.deadline_hours,
                        state=(
                            m.state
                            if (
                                m.occurred_elapsed_hours is not None
                                and m.occurred_elapsed_hours <= cp_h
                            )
                            or m.state == "NOT_APPLICABLE"
                            else (
                                "MISSED_PAST_DEADLINE"
                                if (m.deadline_hours is not None and cp_h > m.deadline_hours)
                                else "PENDING_WITHIN_DEADLINE"
                            )
                        ),
                        occurred_at=(
                            m.occurred_at
                            if (
                                m.occurred_elapsed_hours is not None
                                and m.occurred_elapsed_hours <= cp_h
                            )
                            else None
                        ),
                        occurred_elapsed_hours=(
                            m.occurred_elapsed_hours
                            if (
                                m.occurred_elapsed_hours is not None
                                and m.occurred_elapsed_hours <= cp_h
                            )
                            else None
                        ),
                        completed_before_closure=(
                            True
                            if (
                                m.occurred_elapsed_hours is not None
                                and m.occurred_elapsed_hours <= cp_h
                            )
                            else (None if m.state == "NOT_APPLICABLE" else False)
                        ),
                    )
                    for m in milestone_records
                ]
                checkpoint_snapshots.append(
                    LifecycleSnapshotRecord(
                        identity=CaseIdentityRecord(
                            case_id=case_id,
                            case_group_id=gid,
                            snapshot_id=f"{case_id}_S1",
                        ),
                        taxonomy=shared_tax,
                        intake_covariates=shared_cov,
                        window=ObservationTimestampWindow(
                            registered_at=reg_ts,
                            observation_at=cp_obs_ts,
                            elapsed_at_observation_hours=cp_h,
                            snapshot_index=1,
                        ),
                        closure=ClosureEventRecord(
                            outcome_type="UNRESOLVED_OBSERVATION",
                            is_substantive_resolution=False,
                            is_informative_competing_risk=False,
                        ),
                        milestones=cp_milestones,
                        censoring=CensoringRecord(
                            censor_time_hours=cp_h,
                            observed_duration_hours=cp_h,
                            event_observed=False,
                            censoring_mechanism="NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF",
                        ),
                        provenance=shared_prov,
                        split_assignment=shared_split,
                        feature_availability=FeatureAvailabilityFlags(
                            feature_available_at=cp_obs_ts,
                            prior_resolution_basis=prior_basis,  # type: ignore[arg-type]
                            has_police_pendency_prior=police_prior is not None,
                            has_court_pendency_prior=court_prior is not None,
                            has_conditional_mid_lifecycle_features=True,
                            stage_count_at_observation=sum(
                                1 for e in case_events if e[0] <= cp_h
                            ),
                        ),
                        estimand=shared_est,
                    )
                )

    return SimulatedCohortBundle(
        scenario_id=scenario_id,
        config_hash=cfg_hash,
        seed=config.reproducible_seed,
        hazard_family=hazard_family,
        case_rows=case_rows,
        intake_snapshots=intake_snapshots,
        checkpoint_snapshots=checkpoint_snapshots,
        intake_feature_rows=intake_feature_rows,
        checkpoint_feature_rows=checkpoint_feature_rows,
        milestone_target_rows=milestone_target_rows,
        lifecycle_event_rows=lifecycle_event_rows,
        diagnostic_truth_rows=diagnostic_truth_rows,
    )
