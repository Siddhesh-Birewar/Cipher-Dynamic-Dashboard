from __future__ import annotations

import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from ml.resolution_prediction.applicability import run_t11_applicability_audit
from ml.resolution_prediction.baselines import run_t06_baselines
from ml.resolution_prediction.calibration import run_t10_calibration
from ml.resolution_prediction.cli import run_v2_generation
from ml.resolution_prediction.eda import run_full_eda_and_audit
from ml.resolution_prediction.features import build_and_export_feature_matrices
from ml.resolution_prediction.final_evaluation import (
    SealedTestAuthorizationError,
    SealedTestIntegrityError,
    _check_v2_1_pre_registered_hashes,
    run_t14_sealed_test_evaluation,
)
from ml.resolution_prediction.nonlinear import run_t07_experiments
from ml.resolution_prediction.runtime_engine import run_t12_runtime_packaging_and_benchmark
from ml.resolution_prediction.survival import run_t08_survival_experiments


def test_t14_refuses_unauthorized_sealed_test_access(tmp_path: Path) -> None:
    with pytest.raises(SealedTestAuthorizationError, match="authorize_sealed_test_evaluation"):
        run_t14_sealed_test_evaluation(
            v2_1_dir=tmp_path,
            metrics_output_path=tmp_path / "metrics.json",
            authorize_sealed_test_evaluation=False,
        )


def test_t14_hash_lock_detects_missing_or_tampered_artifact(tmp_path: Path) -> None:
    bdir = tmp_path / "baseline"
    bdir.mkdir(parents=True)
    (bdir / "dataset_manifest.json").write_text('{"tampered": true}\n', encoding="utf-8")
    with pytest.raises(SealedTestIntegrityError, match="SHA-256 lock mismatch"):
        _check_v2_1_pre_registered_hashes(tmp_path, release_pin_path=None)


def test_t14_end_to_end_mini_cohort_track_a_and_track_b_and_leakage_guards(
    tmp_path: Path,
) -> None:
    cohort_dir = tmp_path / "v2_1"
    run_v2_generation(output_dir=cohort_dir, baseline_cases=320, stress_cases=100)
    run_full_eda_and_audit(
        v2_baseline_dir=cohort_dir / "baseline",
        v2_1_root_dir=cohort_dir,
    )
    fdir = cohort_dir / "features"
    bdir = cohort_dir / "baselines"
    t7dir = cohort_dir / "t07_models"
    t8dir = cohort_dir / "t08_survival_models"
    caldir = cohort_dir / "t10_calibration"
    appdir = cohort_dir / "t11_applicability"
    rtdir = cohort_dir / "t12_runtime_bundle"

    build_and_export_feature_matrices(v2_1_root_dir=cohort_dir, output_dir=fdir)
    run_t06_baselines(features_dir=fdir, output_dir=bdir)
    run_t07_experiments(
        features_dir=fdir,
        baselines_dir=bdir,
        baseline_cases_path=cohort_dir / "baseline" / "baseline_cases.parquet",
        stress_dir=cohort_dir / "stress",
        output_dir=t7dir,
        quick=True,
    )
    run_t08_survival_experiments(
        features_dir=fdir,
        baselines_dir=bdir,
        baseline_cases_path=cohort_dir / "baseline" / "baseline_cases.parquet",
        stress_dir=cohort_dir / "stress",
        output_dir=t8dir,
        quick=True,
    )
    run_t10_calibration(
        features_dir=fdir,
        baselines_dir=bdir,
        t07_dir=t7dir,
        t08_dir=t8dir,
        baseline_cases_path=cohort_dir / "baseline" / "baseline_cases.parquet",
        output_dir=caldir,
        quick=True,
    )
    run_t11_applicability_audit(
        features_dir=fdir,
        baselines_dir=bdir,
        t08_dir=t8dir,
        calibration_dir=caldir,
        output_dir=appdir,
    )
    run_t12_runtime_packaging_and_benchmark(
        features_dir=fdir,
        baselines_dir=bdir,
        t08_dir=t8dir,
        calibration_dir=caldir,
        applicability_dir=appdir,
        output_dir=rtdir,
        quick=True,
    )

    metrics_out = tmp_path / "T14_FINAL_METRICS.json"
    rep = run_t14_sealed_test_evaluation(
        v2_1_dir=cohort_dir,
        metrics_output_path=metrics_out,
        authorize_sealed_test_evaluation=True,
        verify_v2_1_protocol_hashes=False,
        n_boot=25,
        boot_seed=202614,
    )

    assert metrics_out.exists()
    parsed = json.loads(metrics_out.read_text(encoding="utf-8"))
    assert parsed["operational_predictions_enabled"] is False
    assert parsed["test_refit_performed"] is False
    assert parsed["latent_truth_opened"] is False

    part = parsed["partition_and_leakage_audit"]
    assert all(v == 0 for v in part["case_group_id_pairwise_overlaps"].values())
    assert part["schema_and_alignment"]["intake"]["prohibited_feature_cols_found"] == 0
    assert part["schema_and_alignment"]["checkpoint"]["prohibited_feature_cols_found"] == 0

    for m in ("intake", "checkpoint"):
        tb = parsed["track_b_integrated_runtime"]["modes"][m]
        assert tb["operational_unavailable_rate"] == 1.0
        assert tb["safeguarding_leaks"] == 0
        assert tb["unsupported_2160h_leaks"] == 0
        assert tb["cybercrime_720h_leaks"] == 0
        assert tb["non_finite_json_count"] == 0
        assert tb["max_single_vs_batch_diff"] <= 1e-12
        assert tb["post_json_max_conservation_error"] <= 1e-10
        cr_pre = parsed["track_a_statistical_models"][m]["tracks_c_d_competing_risk"][
            "calibrated"
        ]["probability_consistency"]["max_conservation_error"]
        assert cr_pre <= 1e-10

    gates = rep["acceptance_gates"]
    assert gates["A_engineering_verification"]["leakage_security_and_abstention_ok"] is True
    assert gates["A_engineering_verification"]["single_vs_batch_parity_ok"] is True
    # Frozen T12/T13 RuntimeFeatureTransformer uses dict order on sorted
    # categorical_vocabularies keys; Gate A flags offline-vs-runtime drift cleanly.
    assert gates["A_engineering_verification"]["offline_vs_runtime_parity_ok"] is False
    assert gates["A_engineering_verification"]["status"] == "FAIL"
    assert gates["C_mathematical_probability_consistency"]["status"] == "PASS"
    assert gates["F_empirical_operational_validation"]["status"] == "BLOCKED"

    # Leakage guard check: introducing a prohibited column into test_features fails loudly
    in_feat_p = fdir / "intake_test_features.parquet"
    orig_t = pq.read_table(in_feat_p)
    tampered_t = orig_t.append_column(
        "observed_duration_hours", pa.array([1.0] * orig_t.num_rows, type=pa.float64())
    )
    pq.write_table(tampered_t, in_feat_p)
    with pytest.raises(SealedTestIntegrityError, match="SHA-256|Prohibited"):
        run_t14_sealed_test_evaluation(
            v2_1_dir=cohort_dir,
            metrics_output_path=metrics_out,
            authorize_sealed_test_evaluation=True,
            verify_v2_1_protocol_hashes=False,
            n_boot=10,
        )
