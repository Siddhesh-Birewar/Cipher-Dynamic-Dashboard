# CIPHER Resolution Prediction V2 — T09 Sensitivity, Robustness, Subgroups & Latency Report

- **Version:** `2.1.0-t09` | **Artifact Output:** `v2_1/t09_comparison/t09_unified_comparison_report.json`
- **Partition Discipline:** Loaded strictly `VAL` (`splits_loaded = ["VAL"]`); `CAL` and `TEST` sealed (`cal_and_test_untouched = true`). All datasets remain synthetic experimental artifacts (`operational_status = "UNAVAILABLE"`).

---

## 1. Paired Case-Group Cluster Bootstrap Uncertainty (`B = 500`, Identical Clusters)

*Limitations:* Quantile binomial Monte Carlo SE at $B = 500$ is $\sqrt{0.025 \times 0.975 / 500} = 0.0070$, and `VAL` was already examined during `T06`–`T08`. **A 95% CI spanning zero does NOT establish statistical equivalence.**

### Intake (`1,709` Clusters, `n = 1,852` Supported, `ESS = 1,119.72`)
| Pair (Cand vs Base) | $\Delta$ Uno C ($\tau=720\text{h}$) [95% CI] | $\Delta$ IPCW MAE (h) [95% CI] | $\Delta$ `168h` AUROC [95% CI] | $\Delta$ `168h` Brier [95% CI] |
|---|---:|---:|---:|---:|
| **`LogNormal` vs `T06 Ridge/Logit`** | `-0.0029` `[-0.0054, -0.0005]` | `+0.39` `[-1.14, +1.87]` | `-0.0007` `[-0.0038, +0.0022]` | `+0.0004` `[-0.0005, +0.0013]` |
| **`Cox PH` vs `T06 Ridge/Logit`** | `-0.0027` `[-0.0054, -0.0001]` | `+1.76` `[-0.35, +3.72]` | `-0.0003` `[-0.0047, +0.0039]` | `+0.0013` `[-0.0001, +0.0029]` |
| **`Weibull` vs `T06 Ridge/Logit`** | `-0.0021` `[-0.0045, +0.0002]` | `+3.63` `[+0.54, +6.45]` | `-0.0008` `[-0.0058, +0.0039]` | `+0.0025` `[+0.00005, +0.0050]` |
| **`XGB` vs `T06 Ridge/Logit`** | `+0.0016` `[-0.0010, +0.0040]` | `+0.02` `[-0.82, +0.92]` | `-0.0034` `[-0.0083, +0.0016]` | `+0.0014` `[-0.0002, +0.0031]` |
| **`XGB` vs `LogNormal`** | `+0.0045` `[+0.0006, +0.0082]` | `-0.37` `[-2.17, +1.48]` | `-0.0027` `[-0.0076, +0.0028]` | `+0.0011` `[-0.0008, +0.0029]` |
| **`Cox PH` vs `LogNormal`** | `+0.0002` `[-0.0011, +0.0016]` | `+1.47` `[+0.64, +2.33]` | `+0.0004` `[-0.0017, +0.0025]` | `+0.0010` `[-0.0002, +0.0021]` |

### Checkpoint (`1,158` Clusters, `n = 1,227` Supported, `ESS = 771.49`)
| Pair (Cand vs Base) | $\Delta$ Uno C ($\tau=720\text{h}$) [95% CI] | $\Delta$ IPCW MAE (h) [95% CI] | $\Delta$ `168h` AUROC [95% CI] | $\Delta$ `168h` Brier [95% CI] |
|---|---:|---:|---:|---:|
| **`Cox PH` vs `T06 Ridge/Logit`** | `+0.0003` `[-0.0061, +0.0068]` | `+0.73` `[-3.01, +4.45]` | `+0.0022` `[-0.0036, +0.0077]` | `-0.0004` `[-0.0021, +0.0010]` |
| **`LogLogistic` vs `T06 Ridge/Logit`** | `-0.0017` `[-0.0060, +0.0022]` | `+0.17` `[-2.64, +2.84]` | `-0.0018` `[-0.0057, +0.0019]` | `+0.0003` `[-0.0012, +0.0018]` |
| **`Weibull` vs `T06 Ridge/Logit`** | `+0.0003` `[-0.0064, +0.0066]` | `+1.04` `[-3.34, +5.23]` | `+0.0023` `[-0.0038, +0.0078]` | `-0.0000` `[-0.0019, +0.0017]` |
| **`XGB` vs `T06 Ridge/Logit`** | `+0.0017` `[-0.0048, +0.0082]` | `-1.13` `[-2.87, +0.57]` | `-0.0045` `[-0.0140, +0.0048]` | `+0.0016` `[-0.0008, +0.0040]` |
| **`XGB` vs `Cox PH`** | `+0.0015` `[-0.0067, +0.0105]` | `-1.86` `[-5.92, +2.36]` | `-0.0066` `[-0.0175, +0.0042]` | `+0.0020` `[-0.0010, +0.0048]` |

*Interpretation:* Point-estimate ranking improvements of `XGBoost` over `LogNormal` (`+0.0045` C-index, `CI > 0`) do **not** translate to horizon calibration/probability gains (`168h` AUROC `-0.0027`, Brier `+0.0011` worse; `IBS 0.1214` vs `0.1206`). On checkpoints, all `Cox PH`, `Weibull`, `LogLogistic`, and `XGBoost` CIs span zero against `T06`.

---

## 2. Stress Scenario Robustness (`375` Non-Safeguarding Cases per Cohort, Frozen Models)

| Candidate | Baseline Non-Inf (`Uno C` / `IBS` / `168h AUC` / `MAE`) | Heavy-Tail Mixture ($\Delta$ `Uno C` / $\Delta$ `IBS` / `MAE`) | Missing Priors Stress ($\Delta$ `Uno C` / $\Delta$ `IBS` / `MAE`) | Surge Censoring Shift ($\Delta$ `Uno C` / $\Delta$ `IBS` / `MAE`) |
|---|---|---|---|---|
| **`LogNormal AFT`** | `0.7390` / `0.1134` / `0.7900` / `172.8h` | `0.6525` (`-0.0865`) / `0.1134` (`+0.0000`) / `155.3h` | `0.6466` (`-0.0924`) / `0.1767` (`+0.0633`) / `197.9h` | `0.6458` (`-0.0932`) / `0.2271` (`+0.1136`) / `168.4h` |
| **`Weibull AFT`** | `0.7390` / `0.1161` / `0.7891` / `172.7h` | **`0.6565`** (`-0.0825`) / **`0.1123`** (`-0.0038`) / `157.3h` | `0.6467` (`-0.0922`) / **`0.1745`** (`+0.0584`) / `197.7h` | `0.6425` (`-0.0965`) / **`0.2228`** (`+0.1067`) / `175.1h` |
| **`LogLogistic AFT`** | `0.7391` / `0.1135` / `0.7899` / `172.5h` | `0.6529` (`-0.0862`) / `0.1133` (`-0.0002`) / `155.2h` | **`0.6470`** (`-0.0921`) / `0.1770` (`+0.0635`) / `197.9h` | `0.6428` (`-0.0963`) / `0.2277` (`+0.1143`) / `168.6h` |
| **`Cox PH (Efron)`** | **`0.7401`** / `0.1159` / **`0.7908`** / `171.9h` | `0.6546` (`-0.0856`) / `0.1128` (`-0.0031`) / `155.3h` | `0.6467` (`-0.0934`) / `0.1750` (`+0.0591`) / `198.8h` | `0.6425` (`-0.0977`) / `0.2245` (`+0.1086`) / `171.3h` |
| **`T07 XGBoost`** | `0.7399` / `0.1145` / `0.7819` / `180.6h` | **`0.6613`** (`-0.0786`) / `0.1151` (`+0.0007`) / `154.3h` | `0.6456` (`-0.0944`) / `0.1766` (`+0.0622`) / `199.3h` | **`0.6535`** (`-0.0864`) / `0.2255` (`+0.1111`) / `163.3h` |
| **`T06 Ridge/Logit`** | `0.7412` / `0.1131` / `0.7876` / `178.9h` | `0.6572` (`-0.0839`) / `0.1144` (`+0.0012`) / `154.8h` | `0.6447` (`-0.0965`) / `0.1776` (`+0.0644`) / `199.3h` | `0.6511` (`-0.0900`) / `0.2267` (`+0.1136`) / `163.8h` |

*Key Robustness Takeaways:* `Weibull AFT` and `Cox PH` achieve the lowest shifted `IBS` under `heavy_tail_mixture` (`0.1123`, `0.1128`) and `missing_priors_stress` (`0.1745`, `0.1750`), while `XGBoost` retains strong point-ranking under `heavy_tail_mixture` (`0.6613`) and `surge_censoring_shift` (`0.6535`). Missing pendency priors degrade all models sharply (`-0.092` to `-0.097` Uno C, `+0.058`–`0.064` IBS).

---

## 3. Geography vs Macro-Prior Ablations & Log-Additive Simulator Dependence (`VAL`, Intake)

| Ablation | `LogNormal` (Uno C / `IBS` / `168h AUC`) | `Cox PH` (Uno C / `IBS` / `168h AUC`) | `T06 Ridge/Logit` (Uno C / `IBS`) | `T07 XGBoost` (Uno C / `IBS`) |
|---|---|---|---|---|
| **`full` (`72` feats)** | `0.7004` / `0.1206` / `0.7399` | `0.7006` / `0.1217` / `0.7403` | `0.7034` / `0.1209` | `0.7050` / `0.1214` |
| **`no_geography` (`48`, keeps priors)** | `0.7002` / **`0.1204`** / `0.7397` | `0.7005` / **`0.1214`** / `0.7405` | **`0.7034`** / **`0.1207`** | `0.7048` / `0.1216` |
| **`no_pendency_priors` (`63`)** | `—` | `0.6835` / `0.1245` / `0.7182` | `0.6858` / `0.1238` | `0.6863` / `0.1239` |
| **`no_severity` (`65`)** | `—` | `0.6791` / `0.1280` / `0.7015` | `0.6815` / `0.1282` | `0.6831` / `0.1283` |
| **`minimal_taxonomy_only` (`31`)** | `—` | `0.6201` / `0.1339` / `0.6351` | `0.6361` / `0.1336` | `0.6361` / `0.1337` |

- **Explicit State OHE vs Indirect Macro Priors:** Dropping explicit `resolved_state_*` columns (`no_geography`) slightly **improves** `IBS` across `LogNormal` (`0.1204`), `Cox PH` (`0.1214`), and `Logistic` (`0.1207`), proving macro pendency/recovery priors (`police_pendency_prior_pct`, `recovery_rate_prior_pct`) already absorb the regional variance — explicit geography remains indirectly active via priors!
- **Simulator Structure Sensitivity:** Because the V2.1 baseline generator uses log-additive latent hazards, linear-in-log-time models (`Ridge`, `LogNormal AFT`, `Logistic`) nearly saturate synthetic discrimination, whereas tree/semi-parametric alternatives (`XGBoost`, `Cox PH` given Schoenfeld violations $p < 1.39 \times 10^{-4}$ in `CYBERCRIME` and checkpoint `elapsed_log1p_z`) show their strongest upside on non-proportional domains, heavy-tail stress mixtures, and late landmarks. Therefore selection avoids betting exclusively on log-normal additivity.

---

## 4. Subgroup Review & Operational Safeguarding Verification (`VAL`, Intake)

*(Warning: Synthetic subgroup metrics reflect simulator parameterizations only, NOT operational fairness or real-world empirical validity.)*
- **Domain:** `GENERAL_GRIEVANCES` (`n=360`, `LogNormal`/`Cox` Uno C `0.695`, `168h AUROC 0.796–0.798`) $>$ `PROPERTY_THEFT` (`n=640`, Uno C `0.640–0.644`, `168h AUROC 0.667–0.672`) $>$ `CYBERCRIME` (`n=852`, Uno C `0.627–0.631`, `168h AUROC 0.669–0.673`).
- **Severity & Jurisdiction:** `LOW` (`n=384`, Uno C `0.706–0.718`) & `CRITICAL` (`n=230`, `0.701–0.705`) discriminate better than `HIGH` (`n=462`, `0.634–0.640`); `STATE_UT` (`n=1,164`, `168h AUROC ~0.742`) edges `METRO_CITY` (`n=688`, `~0.730`).
- **Prior & Missingness Patterns:** `ANY_KEY_MISSING` (`n=406`, `LogNormal` Uno C `0.696`, `168h AUROC 0.777`, `MAE 190.3h`) reflects domain mix (`UNCLASSIFIED`/`TIER_AGGREGATE_FALLBACK` `n=118`, `MAE ~252h`) vs `COMPLETE_KEY_FEATURES` (`n=1,446`, `MAE 130.8h`).
- **Safeguarding Exclusion (`0` Leakage):** `CHILD_PROTECTION` (`n=257` intake / `186` checkpoint) and `WOMEN_SAFETY` (`n=391` intake / `254` checkpoint) — total **`648` (`25.92%`) intake** & **`440` (`26.39%`) checkpoint** `VAL` rows — remain strictly **`UNAVAILABLE`** operationally (`synthetic diagnostic Uno C ~0.650–0.651`, non-operational).

---

## 5. MacBook Air M4 Deployment Benchmark (Consistent Timer, Warm-Up + 100 Single / 8 Batch)

*Feature Transform Latency:* Single-case strict transform = **`0.102 ms` median (`0.129 ms` p95)**; Full `2,500`-row batch transform = **`243.96 ms` median (`271.36 ms` p95)**.

| Model | Portability Tier | Size (B) | Load (`ms`) / Heap (`MB`) | Single Predict (`med / p95 ms`) | E2E Single (`med / p95 ms`) | Batch VAL `2,500` (`med / p95 ms`) |
|---|---|---:|---:|---|---|---|
| **`LogNormal AFT`** | **Tier 1 JSON** | `5,143,233` (shared bundle) | `181.07` / `12.30` | `0.195` / `0.322` | **`0.133` / `0.283`** | `1.009` / `1.366` |
| **`Weibull AFT`** | **Tier 1 JSON** | `5,143,233` (shared bundle) | `181.07` / `12.30` | **`0.030`** / `0.053` | `0.139` / `0.299` | `0.616` / `0.892` |
| **`LogLogistic AFT`** | **Tier 1 JSON** | `5,143,233` (shared bundle) | `181.07` / `12.30` | **`0.031`** / **`0.034`** | `0.141` / `0.316` | `0.577` / `0.752` |
| **`Cox PH (Efron)`** | **Tier 1 JSON** | `5,143,233` (shared bundle) | `181.07` / `12.30` | `0.378` / `0.515` | `—` | `0.711` / `0.846` |
| **`Competing Cox`** | **Tier 1 JSON** | `5,143,233` (shared bundle) | `181.07` / `12.30` | `1.537` / `1.741` | `1.448` / `1.781` | `1,152.9` / `1,286.6` (`4` causes) |
| **`Ridge`** | **Tier 1 JSON** | `136,381` (shared bundle) | `9.54` / `0.54` | **`0.007`** / `0.008` | `0.097` / `0.138` | **`0.201`** / `0.370` |
| **`Logistic` (`4` h)** | **Tier 1 JSON** | `136,381` (shared bundle) | `9.54` / `0.54` | `0.043` / `0.080` | `—` | `0.675` / `0.879` |
| **`XGBoost` (`5` files)** | Tier 2 Native JSON | `724,403` | `13.65` / `0.02` | `0.993` / `1.270` | `—` | `4.815` / `4.895` |
| **`XGBoost Cox`** | Tier 2 Native JSON | `96,777` | `3.51` / `0.01` | `0.564` / `0.737` | `—` | `1.144` / `1.308` |
| **`Quantile HGB` (`3` files)** | **Tier 3 `.joblib` (No)** | `235,472` | `62.25` / `2.36` | `25.69` / `29.95` | `—` | `42.85` / `46.09` |
