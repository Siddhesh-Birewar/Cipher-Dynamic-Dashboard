from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pytest
from ml.resolution_prediction.features import (
    EXCLUDED_GOVERNANCE_AND_METADATA_FIELDS,
    FEATURE_SCHEMA_VERSION,
    TRANSFORMER_VERSION,
    FeatureValidationError,
    IncompatibleTransformerError,
    LifecycleFeatureTransformer,
    build_and_export_feature_matrices,
    build_feature_registry,
    extract_raw_mode_inputs,
)
from ml.resolution_prediction.generator import generate_v2_cohort
from ml.resolution_prediction.leakage import LeakageViolationError
from ml.resolution_prediction.preprocessing import export_v2_artifacts
from ml.resolution_prediction.simulator_config import build_default_v2_simulator_config


def _base_intake_payload() -> dict[str, object]:
    return {
        "domain_id": "CYBERCRIME",
        "workspace_id": "CYBERCRIME_WORKSPACE",
        "category_id": "CYBER_FINANCIAL_FRAUD",
        "sub_cohort_tag": None,
        "severity_tier": "HIGH",
        "jurisdiction_tier": "METRO_CITY",
        "resolved_state": "Maharashtra",
        "prior_resolution_basis": "EXACT_CITY",
        "intake_channel": "HELPLINE_1930",
        "has_initial_evidence": True,
        "police_pendency_prior_pct": 83.9,
        "recovery_rate_prior_pct": 14.4,
    }


def _fit_sample_transformer(
    mode: str = "intake",
) -> tuple[LifecycleFeatureTransformer, list[dict]]:
    cfg = build_default_v2_simulator_config()
    bundle = generate_v2_cohort(cfg, num_cases=200)
    rows = bundle.intake_feature_rows if mode == "intake" else bundle.checkpoint_feature_rows
    train_rows = [extract_raw_mode_inputs(r, mode) for r in rows if r["split"] == "TRAIN"]
    tf = LifecycleFeatureTransformer.fit(
        train_rows,
        mode=mode,  # type: ignore[arg-type]
        source_dataset_hash="test_source_hash",
        config_hash=cfg.config_hash(),
        provenance={
            "source_type": "SYNTHETIC_CALIBRATED_V2",
            "is_training_eligible_operational": False,
        },
    )
    return tf, [r for r in rows if r["split"] == "VAL"]


def test_feature_registry_exclusions_and_governance_audit() -> None:
    reg = build_feature_registry()
    assert len(reg) == 21
    excluded = {e.name for e in reg if e.decision == "EXCLUDED"}
    assert excluded == EXCLUDED_GOVERNANCE_AND_METADATA_FIELDS


def test_train_only_fitting_and_access_control_exclusion() -> None:
    tf, _ = _fit_sample_transformer("intake")

    # Non-TRAIN rows strictly forbidden from .fit()
    bad_row = {**_base_intake_payload(), "split": "VAL"}
    with pytest.raises(LeakageViolationError):
        LifecycleFeatureTransformer.fit(
            [bad_row],
            mode="intake",
            source_dataset_hash="h",
            config_hash="c",
            provenance={"is_training_eligible_operational": False},
        )

    # Access-control metadata & excluded fields must never alter output vectors
    p1 = _base_intake_payload()
    p2 = {
        **p1,
        "is_restricted": True,
        "court_pendency_prior_pct": 91.1,
        "normalized_location_key": "Mumbai (Maharashtra)",
        "snapshot_index": 99,
        "has_conditional_mid_lifecycle_features": True,
    }
    v1, d1 = tf.transform_single(p1)
    v2, d2 = tf.transform_single(p2)
    assert np.array_equal(v1, v2)
    assert d1.is_supported_for_prediction and d2.is_supported_for_prediction


def test_parity_ordering_missingness_unknowns_and_invalid_inputs() -> None:
    tf, val_rows = _fit_sample_transformer("intake")
    batch_inputs = [extract_raw_mode_inputs(r, "intake") for r in val_rows[:12]]
    x_batch, diags_b = tf.transform_batch(batch_inputs)
    x_single = np.vstack([tf.transform_single(r)[0] for r in batch_inputs])
    assert float(np.max(np.abs(x_batch - x_single))) <= 1e-12

    # Online alias equivalence ('Web Portal' -> 'PORTAL')
    p_portal = {**_base_intake_payload(), "intake_channel": "PORTAL"}
    p_web = {**_base_intake_payload(), "intake_channel": "Web Portal"}
    v_portal = tf.transform_single(p_portal)[0]
    v_web = tf.transform_single(p_web)[0]
    assert float(np.max(np.abs(v_portal - v_web))) <= 1e-12

    # Missing priors & unseen/unknown categories keep deterministic dimensions & explicit flags
    p_unknown = {
        **_base_intake_payload(),
        "domain_id": "UNSEEN_DOMAIN",
        "resolved_state": "UnseenStateName",
        "intake_channel": "SOCIAL_BOT",
        "police_pendency_prior_pct": None,
        "recovery_rate_prior_pct": None,
    }
    vec_u, diag_u = tf.transform_single(p_unknown)
    assert vec_u.shape == (len(tf.feature_names),)
    assert diag_u.is_supported_for_prediction is False
    assert "domain_id" in diag_u.unknown_categorical_fields
    assert "intake_channel" in diag_u.unknown_categorical_fields
    assert vec_u[tf.feature_names.index("police_pendency_prior_is_missing")] == 1.0
    assert vec_u[tf.feature_names.index("recovery_rate_prior_is_missing")] == 1.0

    # Safeguarding unvalidated domain marked unsupported for live prediction
    p_pocso = {
        **_base_intake_payload(),
        "domain_id": "CHILD_PROTECTION",
        "workspace_id": "CHILD_PROTECTION",
        "category_id": "RESTRICTED_CSAM",
    }
    _, diag_pocso = tf.transform_single(p_pocso)
    assert diag_pocso.is_supported_for_prediction is False
    assert any(
        "SAFEGUARDING_UNVALIDATED_PENDING_T11" in r for r in diag_pocso.unsupported_reasons
    )

    # Invalid numeric values strictly rejected
    for bad_pct in (math.nan, math.inf, -0.5, 101.0):
        with pytest.raises(FeatureValidationError):
            tf.transform_single(
                {**_base_intake_payload(), "police_pendency_prior_pct": bad_pct}
            )


def test_future_data_target_rejection_and_serialization_safety(tmp_path: Path) -> None:
    tf_in, _ = _fit_sample_transformer("intake")
    tf_cp, _ = _fit_sample_transformer("checkpoint")

    # Target & latent truth fields strictly rejected
    for bad_col, val in (
        ("observed_duration_hours", 50.0),
        ("event_observed", True),
        ("latent_substantive_hours", 40.0),
        ("outcome_type", "SUBSTANTIVE_VERIFIED_RESOLUTION"),
    ):
        with pytest.raises(LeakageViolationError):
            tf_in.transform_single({**_base_intake_payload(), bad_col: val})

    # Checkpoint fields strictly rejected in intake mode
    with pytest.raises(LeakageViolationError):
        tf_in.transform_single(
            {**_base_intake_payload(), "elapsed_at_observation_hours": 24.0}
        )

    # Checkpoint validation rejects elapsed <= 0 or stage_count < 1
    with pytest.raises(FeatureValidationError):
        tf_cp.transform_single(
            {
                **_base_intake_payload(),
                "elapsed_at_observation_hours": 0.0,
                "stage_count_at_observation": 2,
                "evidence_supplemented_by_t0": False,
                "clarifications_requested_by_t0": 0,
            }
        )

    # JSON serialization, reload parity <= 1e-12, version & SHA rejection
    p_save = tf_in.save_json(tmp_path / "intake_tf.json")
    tf_reloaded = LifecycleFeatureTransformer.load_json(p_save)
    assert tf_reloaded.feature_names == tf_in.feature_names
    v_orig, _ = tf_in.transform_single(_base_intake_payload())
    v_rel, _ = tf_reloaded.transform_single(_base_intake_payload())
    assert float(np.max(np.abs(v_orig - v_rel))) <= 1e-12

    raw_json = json.loads(p_save.read_text(encoding="utf-8"))
    bad_ver_path = tmp_path / "bad_ver.json"
    bad_ver_path.write_text(
        json.dumps({**raw_json, "transformer_version": "0.0.1-old"}), encoding="utf-8"
    )
    with pytest.raises(IncompatibleTransformerError):
        LifecycleFeatureTransformer.load_json(bad_ver_path)

    tamper_path = tmp_path / "tamper.json"
    tamper_path.write_text(
        json.dumps({**raw_json, "train_row_count": raw_json["train_row_count"] + 1}),
        encoding="utf-8",
    )
    with pytest.raises(IncompatibleTransformerError, match="SHA-256"):
        LifecycleFeatureTransformer.load_json(tamper_path)


def test_feature_matrix_export_join_integrity_and_checkpoint_ipcw(tmp_path: Path) -> None:
    cfg = build_default_v2_simulator_config()
    bundle = generate_v2_cohort(cfg, num_cases=260)
    v2_1_dir = tmp_path / "v2_1"
    export_v2_artifacts(bundle, output_dir=v2_1_dir / "baseline", repro_command="pytest-t05")

    fman = build_and_export_feature_matrices(v2_1_root_dir=v2_1_dir)
    assert fman["transformer_version"] == TRANSFORMER_VERSION
    assert fman["feature_schema_version"] == FEATURE_SCHEMA_VERSION
    assert fman["provenance"]["is_training_eligible_operational"] is False
    assert fman["parity_checks"]["within_1e_12_tolerance"] is True

    # Verify 1:1 joins, split isolation, and checkpoint conditional IPCW estimand scope
    feat_dir = v2_1_dir / "features"
    seen_groups: dict[str, str] = {}
    for sp in ("TRAIN", "CAL", "VAL", "TEST"):
        spl = sp.lower()
        inf = pq.read_table(feat_dir / f"intake_{spl}_features.parquet").to_pylist()
        intarg = pq.read_table(feat_dir / f"intake_{spl}_targets.parquet").to_pylist()
        assert len(inf) == len(intarg) > 0
        assert [r["snapshot_id"] for r in inf] == [r["snapshot_id"] for r in intarg]
        for r in inf:
            gid = r["case_group_id"]
            if gid in seen_groups:
                assert seen_groups[gid] == sp
            seen_groups[gid] = sp

        cpt = pq.read_table(feat_dir / f"checkpoint_{spl}_targets.parquet").to_pylist()
        cpf = pq.read_table(feat_dir / f"checkpoint_{spl}_features.parquet").to_pylist()
        assert len(cpf) == len(cpt) > 0
        assert all(float(r["scheduled_landmark_hours"]) > 0.0 for r in cpf)
        assert all(
            r["ipcw_estimand_scope"] == "CONDITIONAL_LANDMARK_RESIDUAL_G_RATIO" for r in cpt
        )
