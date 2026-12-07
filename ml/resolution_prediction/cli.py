from __future__ import annotations

import argparse
import json
from pathlib import Path

from ml.resolution_prediction.applicability import run_t11_applicability_audit
from ml.resolution_prediction.baselines import run_t06_baselines
from ml.resolution_prediction.calibration import run_t10_calibration
from ml.resolution_prediction.comparison import run_t09_unified_comparison
from ml.resolution_prediction.eda import run_full_eda_and_audit
from ml.resolution_prediction.features import build_and_export_feature_matrices
from ml.resolution_prediction.final_evaluation import run_t14_sealed_test_evaluation
from ml.resolution_prediction.generator import generate_v2_cohort
from ml.resolution_prediction.nonlinear import run_t07_experiments
from ml.resolution_prediction.preprocessing import (
    export_v2_artifacts,
    inspect_bounded_nyc311_structural_sample,
    verify_artifact_manifest,
)
from ml.resolution_prediction.runtime_engine import run_t12_runtime_packaging_and_benchmark
from ml.resolution_prediction.simulator_config import build_default_v2_simulator_config
from ml.resolution_prediction.survival import run_t08_survival_experiments


def run_v2_generation(
    *,
    output_dir: Path,
    baseline_cases: int | None = None,
    stress_cases: int = 500,
    check_nyc311: bool = False,
) -> dict[str, object]:
    """Generate baseline (25k default) + 4 stress cohorts and optionally inspect NYC 311."""
    cfg = build_default_v2_simulator_config()
    n_base = baseline_cases if baseline_cases is not None else cfg.total_rows_planned
    baseline_dir = output_dir / "baseline"
    repro_cmd = (
        f"uv run python -m ml.resolution_prediction.cli generate --output-dir {output_dir}"
    )

    baseline_bundle = generate_v2_cohort(cfg, num_cases=n_base)
    baseline_manifest_path = export_v2_artifacts(
        baseline_bundle, output_dir=baseline_dir, repro_command=repro_cmd
    )
    verified_baseline = verify_artifact_manifest(baseline_dir)

    stress_summaries: dict[str, object] = {}
    for scen in cfg.stress_scenarios:
        s_dir = output_dir / "stress" / scen.scenario_id.lower()
        s_bundle = generate_v2_cohort(
            cfg,
            num_cases=stress_cases,
            scenario=scen,
        )
        export_v2_artifacts(
            s_bundle,
            output_dir=s_dir,
            repro_command=f"{repro_cmd} --stress-cases {stress_cases}",
        )
        s_manifest = verify_artifact_manifest(s_dir)
        stress_summaries[scen.scenario_id] = {
            "manifest_path": str(s_dir / "dataset_manifest.json"),
            "counts": s_manifest["counts"],
            "hazard_family": s_manifest["hazard_family"],
        }

    result: dict[str, object] = {
        "baseline_manifest": str(baseline_manifest_path),
        "baseline_summary": verified_baseline,
        "stress_scenarios": stress_summaries,
    }
    if check_nyc311:
        nyc_report = inspect_bounded_nyc311_structural_sample(limit=100)
        nyc_path = output_dir / "nyc311_structural_benchmark_check.json"
        nyc_path.write_text(json.dumps(nyc_report, indent=2) + "\n", encoding="utf-8")
        result["nyc311_structural_check"] = nyc_report
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="CIPHER V2 Lifecycle Generator (T03)")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Generate baseline + stress V2 datasets")
    gen.add_argument(
        "--output-dir",
        type=Path,
        default=(
            Path(__file__).resolve().parents[1]
            / "artifacts"
            / "resolution_prediction"
            / "v2_1"
        ),
    )
    gen.add_argument("--baseline-cases", type=int, default=None)
    gen.add_argument("--stress-cases", type=int, default=500)
    gen.add_argument("--check-nyc311", action="store_true")

    eda_cmd = sub.add_parser("eda", help="Run T04 statistical EDA and bias audit")
    eda_cmd.add_argument(
        "--v2-dir",
        type=Path,
        default=(
            Path(__file__).resolve().parents[1]
            / "artifacts"
            / "resolution_prediction"
            / "v2"
            / "baseline"
        ),
    )
    eda_cmd.add_argument(
        "--v2-1-dir",
        type=Path,
        default=(
            Path(__file__).resolve().parents[1]
            / "artifacts"
            / "resolution_prediction"
            / "v2_1"
        ),
    )

    feat_cmd = sub.add_parser("features", help="Build T05 train/inference feature matrices")
    feat_cmd.add_argument(
        "--v2-1-dir",
        type=Path,
        default=(
            Path(__file__).resolve().parents[1]
            / "artifacts"
            / "resolution_prediction"
            / "v2_1"
        ),
    )
    feat_cmd.add_argument("--output-dir", type=Path, default=None)

    base_cmd = sub.add_parser("baselines", help="Run T06 empirical and linear baseline models")
    base_cmd.add_argument(
        "--features-dir",
        type=Path,
        default=(
            Path(__file__).resolve().parents[1]
            / "artifacts"
            / "resolution_prediction"
            / "v2_1"
            / "features"
        ),
    )
    base_cmd.add_argument("--output-dir", type=Path, default=None)

    nl_cmd = sub.add_parser(
        "nonlinear", help="Run T07 GBDT, RF, XGBoost & Quantile experiments"
    )
    _v2_1_default = (
        Path(__file__).resolve().parents[1] / "artifacts" / "resolution_prediction" / "v2_1"
    )
    nl_cmd.add_argument("--features-dir", type=Path, default=_v2_1_default / "features")
    nl_cmd.add_argument("--baselines-dir", type=Path, default=_v2_1_default / "baselines")
    nl_cmd.add_argument(
        "--baseline-cases",
        type=Path,
        default=_v2_1_default / "baseline" / "baseline_cases.parquet",
    )
    nl_cmd.add_argument("--stress-dir", type=Path, default=_v2_1_default / "stress")
    nl_cmd.add_argument("--output-dir", type=Path, default=_v2_1_default / "t07_models")
    nl_cmd.add_argument("--quick", action="store_true")

    surv_cmd = sub.add_parser("survival", help="Run T08 survival and competing-risk models")
    surv_cmd.add_argument("--features-dir", type=Path, default=_v2_1_default / "features")
    surv_cmd.add_argument("--baselines-dir", type=Path, default=_v2_1_default / "baselines")
    surv_cmd.add_argument(
        "--baseline-cases",
        type=Path,
        default=_v2_1_default / "baseline" / "baseline_cases.parquet",
    )
    surv_cmd.add_argument("--stress-dir", type=Path, default=_v2_1_default / "stress")
    surv_cmd.add_argument(
        "--output-dir", type=Path, default=_v2_1_default / "t08_survival_models"
    )
    surv_cmd.add_argument("--quick", action="store_true")

    comp_cmd = sub.add_parser(
        "compare", help="Run T09 unified model comparison and Pareto selection"
    )
    comp_cmd.add_argument("--features-dir", type=Path, default=_v2_1_default / "features")
    comp_cmd.add_argument("--baselines-dir", type=Path, default=_v2_1_default / "baselines")
    comp_cmd.add_argument("--t07-dir", type=Path, default=_v2_1_default / "t07_models")
    comp_cmd.add_argument(
        "--t08-dir", type=Path, default=_v2_1_default / "t08_survival_models"
    )
    comp_cmd.add_argument(
        "--baseline-cases",
        type=Path,
        default=_v2_1_default / "baseline" / "baseline_cases.parquet",
    )
    comp_cmd.add_argument("--stress-dir", type=Path, default=_v2_1_default / "stress")
    comp_cmd.add_argument("--output-dir", type=Path, default=_v2_1_default / "t09_comparison")
    comp_cmd.add_argument("--quick", action="store_true")

    cal_cmd = sub.add_parser(
        "calibrate",
        help="Run T10 CAL probability calibration and censor-aware uncertainty estimation",
    )
    cal_cmd.add_argument("--features-dir", type=Path, default=_v2_1_default / "features")
    cal_cmd.add_argument("--baselines-dir", type=Path, default=_v2_1_default / "baselines")
    cal_cmd.add_argument("--t07-dir", type=Path, default=_v2_1_default / "t07_models")
    cal_cmd.add_argument("--t08-dir", type=Path, default=_v2_1_default / "t08_survival_models")
    cal_cmd.add_argument(
        "--baseline-cases",
        type=Path,
        default=_v2_1_default / "baseline" / "baseline_cases.parquet",
    )
    cal_cmd.add_argument("--output-dir", type=Path, default=_v2_1_default / "t10_calibration")
    cal_cmd.add_argument("--quick", action="store_true")

    app_cmd = sub.add_parser(
        "applicability",
        help="Run T11 domain applicability policy freeze & VAL/CAL honest abstention audit",
    )
    app_cmd.add_argument("--features-dir", type=Path, default=_v2_1_default / "features")
    app_cmd.add_argument("--baselines-dir", type=Path, default=_v2_1_default / "baselines")
    app_cmd.add_argument("--t08-dir", type=Path, default=_v2_1_default / "t08_survival_models")
    app_cmd.add_argument(
        "--calibration-dir", type=Path, default=_v2_1_default / "t10_calibration"
    )
    app_cmd.add_argument(
        "--output-dir", type=Path, default=_v2_1_default / "t11_applicability"
    )

    rt_cmd = sub.add_parser(
        "runtime",
        help="Run T12 pure-JSON runtime bundle packaging, parity checks & latency benchmark",
    )
    rt_cmd.add_argument("--features-dir", type=Path, default=_v2_1_default / "features")
    rt_cmd.add_argument("--baselines-dir", type=Path, default=_v2_1_default / "baselines")
    rt_cmd.add_argument("--t08-dir", type=Path, default=_v2_1_default / "t08_survival_models")
    rt_cmd.add_argument(
        "--calibration-dir", type=Path, default=_v2_1_default / "t10_calibration"
    )
    rt_cmd.add_argument(
        "--applicability-dir", type=Path, default=_v2_1_default / "t11_applicability"
    )
    rt_cmd.add_argument(
        "--output-dir", type=Path, default=_v2_1_default / "t12_runtime_bundle"
    )
    rt_cmd.add_argument("--quick", action="store_true")

    t14_cmd = sub.add_parser(
        "t14-eval",
        help="Run authorized T14 single-shot independent sealed TEST evaluation",
    )
    t14_cmd.add_argument("--v2-1-dir", type=Path, default=_v2_1_default)
    t14_cmd.add_argument(
        "--metrics-out",
        type=Path,
        default=Path(__file__).resolve().parents[2]
        / ".planning"
        / "tracks"
        / "resolution-prediction"
        / "T14_FINAL_METRICS.json",
    )
    t14_cmd.add_argument(
        "--release-pin",
        type=Path,
        default=Path(__file__).resolve().parents[2]
        / "scripts"
        / "resolution_prediction_release_pin.json",
    )
    t14_cmd.add_argument("--n-boot", type=int, default=500)
    t14_cmd.add_argument("--boot-seed", type=int, default=202614)
    t14_cmd.add_argument(
        "--authorize-sealed-test",
        action="store_true",
        help="Explicit safeguard flag required to open sealed TEST outcomes",
    )

    args = parser.parse_args()
    if args.command == "generate":
        res = run_v2_generation(
            output_dir=args.output_dir,
            baseline_cases=args.baseline_cases,
            stress_cases=args.stress_cases,
            check_nyc311=args.check_nyc311,
        )
        summary = {"status": "OK", "baseline_manifest": res["baseline_manifest"]}
        print(json.dumps(summary, indent=2))
    elif args.command == "eda":
        rep = run_full_eda_and_audit(
            v2_baseline_dir=args.v2_dir,
            v2_1_root_dir=args.v2_1_dir,
        )
        print(
            json.dumps(
                {
                    "status": "OK",
                    "t04_dataset_id": rep["t04_after_audit"]["dataset_id"],
                    "plots": rep["plots_generated"],
                },
                indent=2,
            )
        )
    elif args.command == "features":
        fman = build_and_export_feature_matrices(
            v2_1_root_dir=args.v2_1_dir,
            output_dir=args.output_dir,
        )
        print(
            json.dumps(
                {
                    "status": "OK",
                    "transformer_version": fman["transformer_version"],
                    "shapes": fman["shapes"],
                    "parity": fman["parity_checks"],
                },
                indent=2,
            )
        )
    elif args.command == "baselines":
        brep = run_t06_baselines(
            features_dir=args.features_dir,
            output_dir=args.output_dir,
        )
        print(
            json.dumps(
                {
                    "status": "OK",
                    "model_version": brep["model_version"],
                    "splits_loaded": brep["splits_loaded"],
                    "preserved_untouched_splits": brep["preserved_untouched_splits"],
                },
                indent=2,
            )
        )
    elif args.command == "nonlinear":
        nrep = run_t07_experiments(
            features_dir=args.features_dir,
            baselines_dir=args.baselines_dir,
            baseline_cases_path=args.baseline_cases,
            stress_dir=args.stress_dir,
            output_dir=args.output_dir,
            quick=args.quick,
        )
        print(
            json.dumps(
                {
                    "status": "OK",
                    "model_version": nrep["model_version"],
                    "artifact_count": nrep["artifact_count"],
                    "total_artifact_bytes": nrep["total_artifact_bytes"],
                    "splits_loaded": nrep["splits_loaded"],
                    "preserved_untouched_splits": nrep["preserved_untouched_splits"],
                },
                indent=2,
            )
        )
    elif args.command == "survival":
        srep = run_t08_survival_experiments(
            features_dir=args.features_dir,
            baselines_dir=args.baselines_dir,
            baseline_cases_path=args.baseline_cases,
            stress_dir=args.stress_dir,
            output_dir=args.output_dir,
            quick=args.quick,
        )
        print(
            json.dumps(
                {
                    "status": "OK",
                    "model_version": srep["model_version"],
                    "artifact_count": srep["artifact_count"],
                    "total_artifact_bytes": srep["total_artifact_bytes"],
                    "splits_loaded": srep["splits_loaded"],
                    "preserved_untouched_splits": srep["preserved_untouched_splits"],
                },
                indent=2,
            )
        )
    elif args.command == "compare":
        crep = run_t09_unified_comparison(
            features_dir=args.features_dir,
            baselines_dir=args.baselines_dir,
            t07_dir=args.t07_dir,
            t08_dir=args.t08_dir,
            baseline_cases_path=args.baseline_cases,
            stress_dir=args.stress_dir,
            output_dir=args.output_dir,
            quick=args.quick,
        )
        print(
            json.dumps(
                {
                    "status": "OK",
                    "comparison_version": crep["comparison_version"],
                    "splits_loaded": crep["splits_loaded"],
                    "preserved_untouched_splits": crep["preserved_untouched_splits"],
                    "cal_and_test_untouched": crep["cal_and_test_untouched"],
                    "t10_shortlist": crep["pareto_selection"][
                        "t10_calibration_frozen_shortlist"
                    ],
                },
                indent=2,
            )
        )
    elif args.command == "calibrate":
        cal_rep = run_t10_calibration(
            features_dir=args.features_dir,
            baselines_dir=args.baselines_dir,
            t07_dir=args.t07_dir,
            t08_dir=args.t08_dir,
            baseline_cases_path=args.baseline_cases,
            output_dir=args.output_dir,
            quick=args.quick,
        )
        print(
            json.dumps(
                {
                    "status": "OK",
                    "calibrator_version": cal_rep["calibrator_version"],
                    "splits_loaded": cal_rep["splits_loaded"],
                    "preserved_untouched_splits": cal_rep["preserved_untouched_splits"],
                    "test_remained_sealed": cal_rep["test_remained_sealed"],
                    "operational_status": cal_rep["operational_status"],
                    "conditional_vs_dedicated": cal_rep["conditional_vs_dedicated_decision"],
                },
                indent=2,
            )
        )
    elif args.command == "applicability":
        app_rep = run_t11_applicability_audit(
            features_dir=args.features_dir,
            baselines_dir=args.baselines_dir,
            t08_dir=args.t08_dir,
            calibration_dir=args.calibration_dir,
            output_dir=args.output_dir,
        )
        print(
            json.dumps(
                {
                    "status": "OK",
                    "policy_version": app_rep["policy_version"],
                    "splits_audited": app_rep["splits_audited"],
                    "preserved_untouched_splits": app_rep["preserved_untouched_splits"],
                    "test_remained_sealed": app_rep["test_remained_sealed"],
                    "operational_status": app_rep["operational_status"],
                },
                indent=2,
            )
        )
    elif args.command == "runtime":
        rt_rep = run_t12_runtime_packaging_and_benchmark(
            features_dir=args.features_dir,
            baselines_dir=args.baselines_dir,
            t08_dir=args.t08_dir,
            calibration_dir=args.calibration_dir,
            applicability_dir=args.applicability_dir,
            output_dir=args.output_dir,
            quick=args.quick,
        )
        print(
            json.dumps(
                {
                    "status": "OK",
                    "runtime_version": rt_rep["runtime_version"],
                    "bundle_size_bytes": rt_rep["bundle_size_bytes"],
                    "size_reduction_ratio": rt_rep["size_reduction_ratio"],
                    "cold_load_ms": rt_rep["cold_load_ms"],
                    "test_remained_sealed": rt_rep["test_remained_sealed"],
                    "operational_status": rt_rep["operational_status"],
                    "parity": rt_rep["parity_verification"],
                    "latency_ms": rt_rep["latency_benchmarks_ms"],
                },
                indent=2,
            )
        )
    elif args.command == "t14-eval":
        t14_rep = run_t14_sealed_test_evaluation(
            v2_1_dir=args.v2_1_dir,
            metrics_output_path=args.metrics_out,
            authorize_sealed_test_evaluation=args.authorize_sealed_test,
            release_pin_path=args.release_pin,
            n_boot=args.n_boot,
            boot_seed=args.boot_seed,
        )
        print(
            json.dumps(
                {
                    "status": "OK",
                    "evaluation_version": t14_rep["evaluation_version"],
                    "metrics_output_path": t14_rep["metrics_output_path"],
                    "metrics_sha256": t14_rep["metrics_sha256"],
                    "acceptance_gates": t14_rep["acceptance_gates"],
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
