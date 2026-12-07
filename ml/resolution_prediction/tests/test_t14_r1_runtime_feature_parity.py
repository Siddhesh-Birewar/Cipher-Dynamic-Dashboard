from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from ml.resolution_prediction.features import LifecycleFeatureTransformer
from ml.resolution_prediction.runtime_engine import (
    RUNTIME_IMPLEMENTATION_VERSION,
    T12_VERSION,
    HybridResolutionEngine,
    OperationalAuthorizationError,
    mint_server_research_authorization,
)
from ml.resolution_prediction.runtime_transforms import (
    IncompatibleTransformerError,
    RuntimeFeatureTransformer,
    SerializedTransformerMetadata,
    _normalize_channel,
)


def _sample_train_rows() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    cp_rows = [
        {
            "domain_id": "CYBERCRIME",
            "workspace_id": "CYBERCRIME_WORKSPACE",
            "category_id": "UPI_SCAM",
            "sub_cohort_tag": "STANDARD",
            "severity_tier": "HIGH",
            "jurisdiction_tier": "METROPOLITAN_CITY",
            "resolved_state": "Maharashtra",
            "prior_resolution_basis": "EXACT_CITY",
            "intake_channel": "1930",
            "has_initial_evidence": True,
            "police_pendency_prior_pct": 33.4,
            "recovery_rate_prior_pct": 21.0,
            "elapsed_at_observation_hours": 12.0,
            "stage_count_at_observation": 2,
            "evidence_supplemented_by_t0": False,
            "clarifications_requested_by_t0": 0,
        },
        {
            "domain_id": "PROPERTY_THEFT",
            "workspace_id": "GENERAL_GRIEVANCES",
            "category_id": "PROPERTY_THEFT_OTHER",
            "sub_cohort_tag": None,
            "severity_tier": "MEDIUM",
            "jurisdiction_tier": "STATE_UT",
            "resolved_state": "Karnataka",
            "prior_resolution_basis": "EXACT_STATE",
            "intake_channel": "PORTAL",
            "has_initial_evidence": False,
            "police_pendency_prior_pct": 40.0,
            "recovery_rate_prior_pct": 35.0,
            "elapsed_at_observation_hours": 48.0,
            "stage_count_at_observation": 4,
            "evidence_supplemented_by_t0": True,
            "clarifications_requested_by_t0": 2,
        },
        {
            "domain_id": "GENERAL_CRIMINAL",
            "workspace_id": "GENERAL_GRIEVANCES",
            "category_id": "OTHER_CRIMINAL",
            "sub_cohort_tag": "HIGH_VALUE",
            "severity_tier": "CRITICAL",
            "jurisdiction_tier": "DISTRICT_POLICE",
            "resolved_state": "Uttar Pradesh",
            "prior_resolution_basis": "MISSING",
            "intake_channel": "112",
            "has_initial_evidence": False,
            "police_pendency_prior_pct": None,
            "recovery_rate_prior_pct": None,
            "elapsed_at_observation_hours": 336.0,
            "stage_count_at_observation": 5,
            "evidence_supplemented_by_t0": True,
            "clarifications_requested_by_t0": 1,
        },
    ]
    in_rows = [
        {k: v for k, v in r.items() if not str(k).endswith(("hours", "observation", "_by_t0"))}
        for r in cp_rows
    ]
    return in_rows, cp_rows


def _expected_matrix_independent(
    meta: SerializedTransformerMetadata, rows: list[dict[str, Any]]
) -> np.ndarray:
    """Build feature matrix directly from canonical output_feature_names."""
    n = len(rows)
    d = len(meta.output_feature_names)
    mat = np.zeros((n, d), dtype=np.float64)
    col_idx = {name: i for i, name in enumerate(meta.output_feature_names)}
    state_vocab = set(meta.categorical_vocabularies["resolved_state"]) - {
        "__MISSING__",
        "__OTHER_STATE__",
    }

    for r_idx, raw in enumerate(rows):
        dom_tok = (
            str(raw["domain_id"]).strip().upper()
            if raw.get("domain_id") is not None
            else "__UNKNOWN__"
        )
        ws_tok = (
            str(raw["workspace_id"]).strip().upper()
            if raw.get("workspace_id") is not None
            else "__UNKNOWN__"
        )
        cat_tok = (
            str(raw["category_id"]).strip().upper()
            if raw.get("category_id") is not None
            else "__UNKNOWN__"
        )
        sub_raw = raw.get("sub_cohort_tag")
        sub_miss = 1.0 if sub_raw is None or str(sub_raw).strip() == "" else 0.0
        sub_tok = "__MISSING__" if sub_miss else str(sub_raw).strip().upper()
        sev_tok = (
            str(raw["severity_tier"]).strip().upper()
            if raw.get("severity_tier") is not None
            else "__UNKNOWN__"
        )
        jur_tok = (
            str(raw["jurisdiction_tier"]).strip().upper()
            if raw.get("jurisdiction_tier") is not None
            else "__UNKNOWN__"
        )
        st_raw = raw.get("resolved_state")
        st_miss = 1.0 if st_raw is None or str(st_raw).strip() == "" else 0.0
        if st_miss:
            st_tok = "__MISSING__"
        elif str(st_raw).strip() in state_vocab:
            st_tok = str(st_raw).strip()
        else:
            st_tok = "__OTHER_STATE__"
        pb_tok = (
            str(raw["prior_resolution_basis"]).strip().upper()
            if raw.get("prior_resolution_basis") is not None
            else "__UNKNOWN__"
        )
        cat_vals = {
            "domain_id": dom_tok,
            "workspace_id": ws_tok,
            "category_id": cat_tok,
            "sub_cohort_tag": sub_tok,
            "severity_tier": sev_tok,
            "jurisdiction_tier": jur_tok,
            "resolved_state": st_tok,
            "prior_resolution_basis": pb_tok,
            "intake_channel": _normalize_channel(raw.get("intake_channel")),
        }
        for col, tok in cat_vals.items():
            vlist = meta.categorical_vocabularies[col]
            key = (
                tok
                if tok in vlist
                else ("__UNKNOWN__" if "__UNKNOWN__" in vlist else "__OTHER_STATE__")
            )
            mat[r_idx, col_idx[f"{col}__{key}"]] = 1.0

        pol = raw.get("police_pendency_prior_pct")
        rec = raw.get("recovery_rate_prior_pct")
        vals = {
            "sub_cohort_tag_is_missing": sub_miss,
            "resolved_state_is_missing": st_miss,
            "severity_is_unknown": 1.0 if sev_tok in {"UNKNOWN", "__UNKNOWN__"} else 0.0,
            "has_initial_evidence": 1.0 if bool(raw.get("has_initial_evidence")) else 0.0,
            "police_pendency_prior_is_missing": 1.0 if pol is None else 0.0,
            "recovery_rate_prior_is_missing": 1.0 if rec is None else 0.0,
            "police_pendency_prior_z": (
                (float(pol) - float(meta.numeric_stats["police_pendency_prior_pct"]["mean"]))
                / float(meta.numeric_stats["police_pendency_prior_pct"]["std"])
                if pol is not None
                else 0.0
            ),
            "recovery_rate_prior_z": (
                (float(rec) - float(meta.numeric_stats["recovery_rate_prior_pct"]["mean"]))
                / float(meta.numeric_stats["recovery_rate_prior_pct"]["std"])
                if rec is not None
                else 0.0
            ),
        }
        if meta.mode == "checkpoint":
            elap = float(raw["elapsed_at_observation_hours"])
            stg = float(raw["stage_count_at_observation"])
            clar = float(raw["clarifications_requested_by_t0"])
            vals.update(
                {
                    "elapsed_log1p_z": (
                        math.log1p(elap) - float(meta.numeric_stats["elapsed_log1p"]["mean"])
                    )
                    / float(meta.numeric_stats["elapsed_log1p"]["std"]),
                    "stage_count_z": (stg - float(meta.numeric_stats["stage_count"]["mean"]))
                    / float(meta.numeric_stats["stage_count"]["std"]),
                    "evidence_supplemented_by_t0": (
                        1.0 if bool(raw["evidence_supplemented_by_t0"]) else 0.0
                    ),
                    "clarifications_count_z": (
                        clar - float(meta.numeric_stats["clarifications_count"]["mean"])
                    )
                    / float(meta.numeric_stats["clarifications_count"]["std"]),
                    "clarifications_has_any": 1.0 if clar > 0.0 else 0.0,
                }
            )
        for fname, val in vals.items():
            mat[r_idx, col_idx[fname]] = val
    return mat


def _legacy_buggy_dict_order_encode(
    meta: SerializedTransformerMetadata, row: dict[str, Any]
) -> np.ndarray:
    """Reproduce the pre-T14-R1 col_offsets bug to prove this suite catches it."""
    x = np.zeros(len(meta.output_feature_names), dtype=np.float64)
    col_offsets: dict[str, int] = {}
    cursor = 0
    for col, vocab_list in meta.categorical_vocabularies.items():
        col_offsets[col] = cursor
        cursor += len(vocab_list)
    for col, vocab_list in meta.categorical_vocabularies.items():
        val = row.get(col)
        key = "__MISSING__" if val is None else str(val).strip().upper()
        if key not in vocab_list:
            key = "__UNKNOWN__" if "__UNKNOWN__" in vocab_list else "__OTHER_STATE__"
        x[col_offsets[col] + vocab_list.index(key)] = 1.0
    return x


def test_t14_r1_canonical_indexing_and_dict_order_invariance() -> None:
    """Verify invariance across JSON key sorting and random metadata permutations."""
    in_rows, cp_rows = _sample_train_rows()

    for mode, train_rows in (("intake", in_rows), ("checkpoint", cp_rows)):
        off_tf = LifecycleFeatureTransformer.fit(
            train_rows,
            mode=mode,
            source_dataset_hash="src-hash",
            config_hash="cfg-hash",
            provenance={"synthetic": True},
        )
        base_dict = off_tf.metadata.model_dump()
        ref_x, _ = off_tf.transform_batch(train_rows, strict_input_only=True)
        ind_x = _expected_matrix_independent(off_tf.metadata, train_rows)
        assert np.array_equal(ref_x, ind_x)

        # Demonstrate why T14 Gate A failed: sort_keys=True breaks legacy col_offsets!
        alpha_sorted = json.loads(json.dumps(base_dict, sort_keys=True))
        alpha_meta = SerializedTransformerMetadata.model_validate(alpha_sorted)
        assert list(alpha_meta.categorical_vocabularies.keys()) == sorted(
            base_dict["categorical_vocabularies"].keys()
        )
        assert list(alpha_meta.categorical_vocabularies.keys()) != list(
            base_dict["categorical_vocabularies"].keys()
        )
        buggy_vec = _legacy_buggy_dict_order_encode(alpha_meta, train_rows[0])
        n_cat = sum(len(v) for v in alpha_meta.categorical_vocabularies.values())
        assert not np.array_equal(buggy_vec[:n_cat], ref_x[0, :n_cat])

        # Permutations: original, alphabetical, reversed, plus 5 seeded shuffles
        cat_keys = list(base_dict["categorical_vocabularies"].keys())
        num_keys = list(base_dict["numeric_stats"].keys())
        permutations: list[tuple[list[str], list[str]]] = [
            (cat_keys, num_keys),
            (sorted(cat_keys), sorted(num_keys)),
            (list(reversed(cat_keys)), list(reversed(num_keys))),
        ]
        rng = random.Random(20261401)
        for _ in range(5):
            ck = list(cat_keys)
            nk = list(num_keys)
            rng.shuffle(ck)
            rng.shuffle(nk)
            permutations.append((ck, nk))

        probe_rows = list(train_rows) + [
            {
                **train_rows[0],
                "category_id": "BRAND_NEW_UNSEEN_CAT",
                "resolved_state": "Mizoram_UNSEEN",
                "police_pendency_prior_pct": None,
                "recovery_rate_prior_pct": None,
                "prior_resolution_basis": "MISSING",
            }
        ]
        expected_probe, _ = off_tf.transform_batch(probe_rows, strict_input_only=True)

        for ck, nk in permutations:
            reordered = json.loads(json.dumps(base_dict))
            reordered["categorical_vocabularies"] = {
                k: list(reversed(base_dict["categorical_vocabularies"][k])) for k in ck
            }
            reordered["numeric_stats"] = {k: base_dict["numeric_stats"][k] for k in nk}
            for sort_keys in (False, True):
                payload = json.loads(json.dumps(reordered, sort_keys=sort_keys))
                rt_tf = RuntimeFeatureTransformer(
                    SerializedTransformerMetadata.model_validate(payload)
                )
                assert rt_tf.verify_canonical_feature_contract() is True
                got_x, _ = rt_tf.transform_batch(probe_rows, strict_input_only=True)
                assert np.array_equal(got_x, expected_probe)
                for idx_row, row in enumerate(probe_rows):
                    s_x, _ = rt_tf.transform_single(row, strict_input_only=True)
                    assert np.array_equal(s_x, expected_probe[idx_row])
                for ab in (
                    "full",
                    "no_geography",
                    "no_severity",
                    "no_pendency_priors",
                    "minimal_taxonomy_only",
                ):
                    assert rt_tf.ablation_indices(ab) == off_tf.ablation_indices(ab)


def test_t14_r1_metadata_validation_rejects_malformed_contracts() -> None:
    """Fail closed on duplicate, missing, extra, or corrupt metadata."""
    in_rows, _ = _sample_train_rows()
    off_tf = LifecycleFeatureTransformer.fit(
        in_rows,
        mode="intake",
        source_dataset_hash="src-hash",
        config_hash="cfg-hash",
        provenance={"synthetic": True},
    )
    base = off_tf.metadata.model_dump()

    # 1. Duplicate feature name
    dup = json.loads(json.dumps(base))
    dup["output_feature_names"][1] = dup["output_feature_names"][0]
    with pytest.raises(IncompatibleTransformerError, match="Duplicate"):
        RuntimeFeatureTransformer(SerializedTransformerMetadata.model_validate(dup))

    # 2. Missing expected canonical column
    missing = json.loads(json.dumps(base))
    missing["output_feature_names"] = missing["output_feature_names"][:-1]
    with pytest.raises(IncompatibleTransformerError, match="(?i)missing required"):
        RuntimeFeatureTransformer(SerializedTransformerMetadata.model_validate(missing))

    # 3. Extra unknown feature name
    extra = json.loads(json.dumps(base))
    extra["output_feature_names"].append("unexpected_rogue_feature")
    with pytest.raises(IncompatibleTransformerError, match="Unexpected feature"):
        RuntimeFeatureTransformer(SerializedTransformerMetadata.model_validate(extra))

    # 4. Bad numeric std <= 0
    bad_std = json.loads(json.dumps(base))
    bad_std["numeric_stats"]["police_pendency_prior_pct"]["std"] = 0.0
    with pytest.raises(IncompatibleTransformerError, match="Invalid numeric_stats"):
        RuntimeFeatureTransformer(SerializedTransformerMetadata.model_validate(bad_std))

    # 5. Missing __UNKNOWN__ sentinel in categorical vocab
    no_unk = json.loads(json.dumps(base))
    no_unk["categorical_vocabularies"]["category_id"] = [
        t for t in no_unk["categorical_vocabularies"]["category_id"] if t != "__UNKNOWN__"
    ]
    with pytest.raises(IncompatibleTransformerError, match="missing mandatory '__UNKNOWN__'"):
        RuntimeFeatureTransformer(SerializedTransformerMetadata.model_validate(no_unk))


def test_t14_r1_containment_and_operational_gate() -> None:
    """Fail closed on unverified contract while keeping operational UNAVAILABLE."""
    repo_root = Path(__file__).resolve().parents[3]
    bundle_dir = repo_root / "ml/artifacts/resolution_prediction/v2_1/t12_runtime_bundle"
    rel_path = (
        repo_root
        / "ml/artifacts/resolution_prediction/v2_1/t13_release/trusted_release_v2_1_t13.json"
    )
    if not (bundle_dir / "runtime_bundle_v2_1_t12.json").exists():
        pytest.skip("Packaged T12/T13 bundle artifacts not present in workspace")

    eng = HybridResolutionEngine.from_bundle_dir(
        bundle_dir, trusted_release_path=rel_path, require_trusted_release=True
    )
    assert eng.feature_contract_verified is True
    assert eng.runtime_version == RUNTIME_IMPLEMENTATION_VERSION
    assert eng.bundle_runtime_version == T12_VERSION
    assert eng.runtime_version != eng.bundle_runtime_version

    row = {
        "grievance_id": "T14-R1-TEST-001",
        "mode": "intake",
        "domain_id": "PROPERTY_THEFT",
        "workspace_id": "GENERAL_GRIEVANCES",
        "category_id": "PROPERTY_THEFT_OTHER",
        "severity_tier": "MEDIUM",
        "jurisdiction_tier": "STATE_UT",
        "resolved_state": "Maharashtra",
        "prior_resolution_basis": "EXACT_STATE",
        "intake_channel": "PORTAL",
        "has_initial_evidence": True,
        "police_pendency_prior_pct": 30.0,
        "recovery_rate_prior_pct": 40.0,
        "record_provenance": "SYNTHETIC_DEMO",
    }
    auth = mint_server_research_authorization(environment="test")

    # Operational contract remains UNAVAILABLE even after T14-R1 fix
    op_res = eng.predict_single(row, include_research_diagnostics=False)
    assert op_res.operational_contract.availability_status == "UNAVAILABLE"
    assert op_res.operational_contract.sla_breach_probability is None
    assert op_res.research_diagnostics is None

    # Authorized research succeeds and maintains strict CR conservation
    res = eng.predict_single(
        row, include_research_diagnostics=True, research_authorization=auth
    )
    assert res.research_diagnostics is not None
    parsed = json.loads(res.model_dump_json())["research_diagnostics"]
    for hk in ("24", "72", "168", "720"):
        s_all = parsed["competing_risk_overall_survival"][hk]
        cif_sum = sum(
            float(parsed["competing_risk_cif_by_cause"][c][hk])
            for c in parsed["competing_risk_cif_by_cause"]
        )
        assert abs(float(s_all) + cif_sum - 1.0) <= 1e-10

    # Simulated containment block if feature contract verification flag drops
    eng.feature_contract_verified = False
    try:
        with pytest.raises(OperationalAuthorizationError, match="Containment gate active"):
            eng.predict_single(
                row, include_research_diagnostics=True, research_authorization=auth
            )
    finally:
        eng.feature_contract_verified = True


def test_t14_r1_packaged_bundle_offline_feature_parity() -> None:
    """Verify packaged JSON bundle matches frozen T05 transformers cleanly."""
    repo_root = Path(__file__).resolve().parents[3]
    art = repo_root / "ml/artifacts/resolution_prediction/v2_1"
    bundle_path = art / "t12_runtime_bundle/runtime_bundle_v2_1_t12.json"
    if not bundle_path.exists():
        pytest.skip("Packaged T12 bundle not present in workspace")

    eng = HybridResolutionEngine.from_bundle_dir(art / "t12_runtime_bundle")

    # Verify exact 0.0 feature parity against T05 transformers on sorted-key bundle
    for mode in ("intake", "checkpoint"):
        off_tf_path = art / f"features/{mode}_transformer.json"
        if not off_tf_path.exists():
            continue
        off_tf = LifecycleFeatureTransformer.load_json(off_tf_path)
        rt_tf = eng.transformers[mode]
        _, cp_rows = _sample_train_rows()
        rows = (
            [
                {
                    k: v
                    for k, v in r.items()
                    if not str(k).endswith(("hours", "observation", "_by_t0"))
                }
                for r in cp_rows
            ]
            if mode == "intake"
            else cp_rows
        )
        x_off, _ = off_tf.transform_batch(rows, strict_input_only=True)
        x_rt, _ = rt_tf.transform_batch(rows, strict_input_only=True)
        assert np.array_equal(x_off, x_rt)
