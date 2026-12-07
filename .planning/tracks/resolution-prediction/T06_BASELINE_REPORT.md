# CIPHER Resolution Prediction V2 — T06 Empirical & Statistical Baselines Report (`2.1.0-t06`)

- **Branch:** `feature/resolution-prediction-v2`
- **Module:** [`ml/resolution_prediction/baselines.py`](../../../ml/resolution_prediction/baselines.py)
- **Source Features & Config:** `v2_1/features/` (`config_hash`: `a23e0f2e78c2115c18f4abf4b7bbdd1270ace54e33205ab57cd9187106668de7`, `source_feature_manifest_sha256`: `fc643b615ec9dfb9ba1768b819d2cd28bf6108b5cd47e2b80d8720faaf460b23`)
- **Partition Discipline:** `splits_loaded = ["TRAIN", "VAL"]`; `CAL` and `TEST` remained **100% untouched** (`cal_and_test_untouched = true`).
- **Provenance Constraint:** `is_synthetic: true`, `source_type: SYNTHETIC_CALIBRATED_V2`, `is_training_eligible_experimental: true`, `is_training_eligible_operational: false`.
- **Dependencies:** Solved purely in locked `numpy==2.5.5` + `pyarrow==20.0.0` + `pydantic==2.14.4` (`15` locked packages, zero `pickle`, zero new training packages needed in T06).

## 1. Feature Artifact & IPCW Verification

Before model training, `verify_and_load_feature_artifacts()` verified:
- Manifest SHA-256 digests and exact parity tolerance flags (`within_1e_12_tolerance = true`), plus `intake_transformer.json` and `checkpoint_transformer.json` internal `metadata_sha256` signatures.
- All durations and IPCW weights finite & non-negative (`TRAIN` intake `15,000` rows: `11,310` supported / `3,690` safeguarding unsupported; `TRAIN` checkpoint `10,197` rows: `7,593` supported / `2,604` safeguarding unsupported).
- Supervised Ridge fits strictly on `event_observed == True` & `weight > 0` (`ipcw_substantive_event_weight` mean `1.263` in supported intake; `landmark_cond_ipcw_event_weight` mean `1.257` in supported checkpoint).
- Logistic Regression per-horizon models fit strictly where `is_supported_for_prediction == True`, `horizon_supported == True`, and `horizon_ipcw_weight > 0`, estimating cause-specific non-resolution probability $P(\text{not substantively closed by } h \mid \text{no competing exit before } h, X)$. Intake `2160h` (`train_valid_count = 0`) is explicitly gated `supported = False` rather than extrapolated.

## 2. Duration Baseline Performance (`VAL`, Supported Domains Only)

### Intake Mode (`1,852` Supported `VAL` Cases; `1,236` Substantive Resolutions)

| Model / Ablation | Feature Count | `TRAIN` 5-Fold CV $\alpha$ | Uno IPCW C-index | Uno C ($\tau=720\text{h}$) | Harrell C-index | IPCW MAE (h) | IPCW `log1p` MAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Hierarchical KM `p50`** | `—` | `—` | `0.624132` | `0.625393` | `0.597384` | `157.4165` | `0.673170` |
| **Ridge `full`** | `72` | `100.0` | `0.702986` | `0.703409` | `0.685724` | `144.1232` | `0.610973` |
| Ridge `no_geography` | `48` | `100.0` | **`0.703055`** | **`0.703434`** | `0.685115` | **`144.0551`** | **`0.610116`** |
| Ridge `no_pendency_priors` | `63` | `10.0` | `0.685208` | `0.685801` | `0.664430` | `149.1039` | `0.633182` |
| Ridge `no_severity` | `65` | `100.0` | `0.681341` | `0.681505` | `0.655559` | `150.1523` | `0.640441` |
| Ridge `minimal_taxonomy_only` | `31` | `100.0` | `0.635885` | `0.636097` | `0.598037` | `156.7578` | `0.670299` |

### Checkpoint Conditional Mode (`1,227` Supported `VAL` Landmarks; `852` Substantive Resolutions)

| Model / Ablation | Feature Count | `TRAIN` 5-Fold CV $\alpha$ | Uno IPCW C-index | Uno C ($\tau=720\text{h}$) | Harrell C-index | IPCW MAE (h) | IPCW `log1p` MAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Hierarchical KM `p50`** | `—` | `—` | `0.605883` | `0.607078` | `0.576895` | `161.1238` | `0.828404` |
| **Ridge `full`** | `77` | `100.0` | `0.665857` | `0.666571` | `0.647838` | `151.7587` | `0.781295` |
| Ridge `no_geography` | `53` | `100.0` | **`0.666961`** | **`0.667593`** | **`0.647967`** | **`151.0770`** | **`0.776690`** |
| Ridge `no_pendency_priors` | `68` | `10.0` | `0.647635` | `0.648498` | `0.625549` | `155.6506` | `0.803574` |
| Ridge `no_severity` | `70` | `100.0` | `0.655335` | `0.655579` | `0.631827` | `155.0850` | `0.798240` |
| Ridge `minimal_taxonomy_only` | `32` | `100.0` | `0.620527` | `0.620836` | `0.586392` | `159.7857` | `0.825240` |

*Fallback Audit:* In `intake`, all `1,852` supported `VAL` cases resolved at `DOMAIN_CATEGORY` (`12` TRAIN strata); in `checkpoint`, `1,206` resolved at `DOMAIN_CATEGORY_LANDMARK` and `21` fell back cleanly to `DOMAIN_LANDMARK` (`59` TRAIN strata).

## 3. Horizon Breach Classification (`VAL` IPCW Metrics)

### Intake Mode (`closure_{h}h`, `2160h` Explicitly `UNSUPPORTED`)

| Horizon | `n_eval` | Weighted Breach Rate | KM AUROC | KM Brier (`BSS`) | Logistic `full` AUROC | Logistic `full` Brier (`BSS`) | `no_geography` AUROC | `no_pendency` AUROC | `no_severity` AUROC | `minimal_tax` AUROC |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`24h`** | `1,783` | `0.986537` | `0.683002` | `0.013203` (`+0.0060`) | `0.727745` | `0.013330` (`-0.0035`) | `0.722801` | `0.730371` | `0.682319` | `0.683002` |
| **`72h`** | `1,623` | `0.867085` | `0.623132` | `0.111910` (`+0.0290`) | `0.761913` | `0.102581` (`+0.1099`) | **`0.765090`** | `0.736596` | `0.707780` | `0.623132` |
| **`168h`** | `1,464` | `0.579070` | `0.638749` | `0.226678` (`+0.0700`) | **`0.740586`** | **`0.202017`** (`+0.1712`) | `0.739835` | `0.719924` | `0.700865` | `0.638749` |
| **`720h`**\* | `740` | `0.152089` | `0.497326` | `0.129672` (`+0.0010`) | **`0.755023`** | `0.117654` (`+0.0936`) | `0.750655` | `0.702572` | `0.699605` | `0.497326` |

*\*`720h` explicitly excludes `CYBERCRIME` (`CYBERCRIME_720H_UNSUPPORTED`). `2160h` has `train_valid_count = 0` (`supported = False`).*

### Checkpoint Conditional Mode (`residual_{h}h`)

| Horizon | `n_eval` | Weighted Breach Rate | KM AUROC | KM Brier (`BSS`) | Logistic `full` AUROC | Logistic `full` Brier (`BSS`) | `no_geography` AUROC | `no_pendency` AUROC | `no_severity` AUROC | `minimal_tax` AUROC |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`24h`** | `1,192` | `0.941571` | `0.702789` | `0.053360` (`+0.0302`) | **`0.801931`** | `0.051457` (`+0.0647`) | `0.790795` | `0.771221` | `0.796854` | `0.735879` |
| **`72h`** | `1,094` | `0.805818` | `0.642614` | `0.151271` (`+0.0358`) | `0.722739` | `0.141569` (`+0.0976`) | **`0.723793`** | `0.690447` | `0.705892` | `0.641632` |
| **`168h`** | `1,001` | `0.521567` | `0.609037` | `0.239617` (`+0.0404`) | `0.680921` | `0.224831` (`+0.0996`) | **`0.681849`** | `0.662926` | `0.660261` | `0.608365` |
| **`720h`**\* | `566` | `0.152222` | `0.493931` | `0.130878` (`-0.0055`) | **`0.760781`** | `0.117688` (`+0.0958`) | `0.760402` | `0.698422` | `0.710691` | `0.491303` |

*\*`720h` explicitly excludes `CYBERCRIME` and long-$t_0$ landmarks exceeding domain follow-up.*

## 4. Aalen-Johansen Competing-Risk Calibration & Safeguarding Abstention (`VAL`)

- **Out-of-Sample Aalen-Johansen CIF Accuracy (`ALL_SUPPORTED`):**
  - Intake `|TRAIN AJ CIF - VAL AJ CIF|`: `0.0010` (`24h`), `0.0019` (`72h`), `0.0049` (`168h`), `0.0153` (`720h`).
  - Checkpoint `|TRAIN AJ CIF - VAL AJ CIF|`: `0.0025` (`24h`), `0.0194` (`72h`), `0.0095` (`168h`), `0.0220` (`720h`).
  - Naive `1 - KM` overestimates substantive closure CIF on `VAL` by **`+3.24 pp` (`168h`) / `+9.70 pp` (`720h`)** at intake and **`+2.19 pp` (`168h`) / `+6.66 pp` (`720h`)** at checkpoint (`+7.60 pp` in `PROPERTY_THEFT`).
- **Honest Safeguarding Abstention:**
  - `intake` `VAL`: **`648 / 2,500` (`25.92%`)** (`CHILD_PROTECTION`, `WOMEN_SAFETY`) gated cleanly to `availability_status = "UNAVAILABLE"` with zero leaked predictions.
  - `checkpoint` `VAL`: **`440 / 1,667` (`26.39%`)** (`CHILD_PROTECTION`, `WOMEN_SAFETY`) gated cleanly to `availability_status = "UNAVAILABLE"` with zero leaked predictions.

## 5. Key Scientific Findings for `T07` / `T08`

1. **Non-linear signal potential:** Linear/penalized baselines achieve `0.703` Uno C-index (`intake`) and `0.666` (`checkpoint`), improving `+0.079` and `+0.060` over KM strata medians, while still showing residual non-linear error (`ipcw_mae_hours`: `144.1h` / `151.8h`).
2. **Feature ablation takeaways:** `severity_tier` and continuous `police_pendency_prior_pct` / `recovery_rate_prior_pct` carry the dominant linear lift (`-0.022` to `-0.040` AUROC / C-index when removed). Once those continuous priors are present, state OHE columns (`no_geography` vs `full`) add slight noise rather than gain (`no_geography` improves Ridge C-index slightly to `0.7031` intake / `0.6670` checkpoint).
3. **Extreme-prevalence calibration gap (`24h`):** At `24h` (`98.65%` breach prevalence in intake), uncalibrated L2 logits achieve `0.7277` AUROC (`+0.0447` over KM) yet `-0.0035` Brier Skill Score — reinforcing why `T10` out-of-sample `CAL` calibration is mandatory before surfacing probabilities.

## 6. Saved Versioned Artifacts (`v2_1/baselines/`)

| Artifact | Rows / Bytes | SHA-256 |
|---|---|---|
| `intake_baselines_v2_1_t06.json` | `136,381` B | `3c9a5043b757dbb72a381679e12df56fc5b1f42ab8df977616c8f624fda2c2ee` |
| `checkpoint_baselines_v2_1_t06.json` | `187,390` B | `e6fe711f52ddf9ebc9c0bdf61d65897d278fa9cadcb61dff3841839b6edfb8c3` |
| `intake_val_baseline_predictions.parquet` | `2,500` rows (`99,426` B) | `002991cfde38e84c89da2f6e8f6fd801bca140a8156f82d6550fad08572d13ec` |
| `checkpoint_val_baseline_predictions.parquet` | `1,667` rows (`80,960` B) | `34887c6ae02d5f6233eaed12640a83dfba261c342459e7365da38e24e0165fa3` |
| `baseline_eval_val_report.json` | Full `VAL` JSON | Verified (`cal_and_test_untouched = true`) |
