#!/usr/bin/env python3
"""Install and verify gitignored V2.1 runtime artifacts against a separately pinned digest."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _default_pin_path() -> Path:
    return REPO_ROOT / "scripts" / "resolution_prediction_release_pin.json"


def _default_target_root() -> Path:
    return REPO_ROOT / "ml" / "artifacts" / "resolution_prediction" / "v2_1"


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Install and verify CIPHER V2.1 runtime bundle and trusted release metadata."
        )
    )
    parser.add_argument(
        "--source-v2-1-dir",
        type=Path,
        default=None,
        help=(
            "Approved local/mounted v2_1 directory containing "
            "t12_runtime_bundle/ and t13_release/."
        ),
    )
    parser.add_argument(
        "--target-v2-1-dir",
        type=Path,
        default=_default_target_root(),
        help="Destination v2_1 root for t12_runtime_bundle/ and t13_release/.",
    )
    parser.add_argument(
        "--pin-config",
        type=Path,
        default=_default_pin_path(),
        help="Separately committed/mounted trusted release pin JSON.",
    )
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()

    from ml.resolution_prediction.runtime_engine import (
        HybridResolutionEngine,
        assert_safe_runtime_imports,
    )

    pin = json.loads(args.pin_config.read_text(encoding="utf-8"))
    expected_release_sha = str(pin["release_metadata_sha256"])

    target_root = args.target_v2_1_dir.resolve()
    bundle_dir = target_root / "t12_runtime_bundle"
    release_path = target_root / "t13_release" / "trusted_release_v2_1_t13.json"

    if not args.verify_only and args.source_v2_1_dir is not None:
        src_root = args.source_v2_1_dir.resolve()
        src_bundle = src_root / "t12_runtime_bundle"
        src_rel = src_root / "t13_release" / "trusted_release_v2_1_t13.json"
        if not src_bundle.is_dir() or not src_rel.is_file():
            raise FileNotFoundError(
                "Expected t12_runtime_bundle/ and "
                f"t13_release/trusted_release_v2_1_t13.json under {src_root}"
            )
        bundle_dir.mkdir(parents=True, exist_ok=True)
        release_path.parent.mkdir(parents=True, exist_ok=True)
        for name in ("runtime_bundle_v2_1_t12.json", "t12_runtime_manifest.json"):
            src_f = src_bundle / name
            if not src_f.is_file():
                raise FileNotFoundError(f"Missing required bundle file: {src_f}")
            shutil.copy2(src_f, bundle_dir / name)
        shutil.copy2(src_rel, release_path)

    rel_doc = json.loads(release_path.read_text(encoding="utf-8"))
    check_payload = {k: v for k, v in rel_doc.items() if k != "release_metadata_sha256"}
    canon = json.dumps(check_payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    recomputed_rel_sha = hashlib.sha256(canon.encode("utf-8")).hexdigest()
    if (
        recomputed_rel_sha != expected_release_sha
        or rel_doc.get("release_metadata_sha256") != expected_release_sha
    ):
        raise ValueError(
            "Trusted release digest mismatch against pinned configuration "
            f"(expected={expected_release_sha}, got={rel_doc.get('release_metadata_sha256')})"
        )

    engine = HybridResolutionEngine.from_bundle_dir(
        bundle_dir,
        trusted_release_path=release_path,
        require_trusted_release=True,
        allowed_root=target_root,
    )
    assert_safe_runtime_imports(("scipy", "sklearn", "pyarrow", "joblib", "xgboost", "dill"))
    print(
        json.dumps(
            {
                "status": "VERIFIED",
                "runtime_version": engine.runtime_version,
                "bundle_runtime_version": engine.bundle_runtime_version,
                "transformer_impl_version": engine.transformer_impl_version,
                "calibrator_version": engine.calibrator_version,
                "applicability_policy_version": engine.applicability_policy_version,
                "feature_contract_verified": engine.feature_contract_verified,
                "release_metadata_sha256": expected_release_sha,
                "bundle_dir": str(bundle_dir),
                "trusted_release_path": str(release_path),
                "operational_status": "UNAVAILABLE",
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
