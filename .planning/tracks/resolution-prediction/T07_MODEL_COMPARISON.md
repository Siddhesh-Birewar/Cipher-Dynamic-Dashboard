# CIPHER Resolution Prediction V2 — T06 vs T07 Model Comparison (`VAL`, `full` & Ablations)

All metrics below compare **T06 (`2.1.0-t06`)** and **T07 (`2.1.0-t07`)** on the identical supported `VAL` evaluation cohorts (`1,852` supported intake cases with `1,236` substantive resolutions; `1,227` supported checkpoint landmarks with `852` substantive resolutions). `CAL` (`3,750` / `2,566`) and `TEST` (`3,750` / `2,519`) remained untouched.

## 1. Side-by-Side Model Comparison (`full` Feature Configuration)

### Intake Mode (`t0 = 0`, `72` Features)

| Model | Uno C ($\tau=720\text{h}$) | Harrell C | IPCW MAE (h) | IPCW MedAE (h) | `log1p` MAE | `72h` AUROC | `168h` AUROC (`Brier`) | `720h`\* AUROC | Inf Time (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **T06 Hier. KM `p50`** | `0.6254` | `0.5974` | `157.42` | `—` | `0.6732` | `0.6231` | `0.6387` (`0.2267`) | `0.4973` | `—` |
| **T06 IPCW Ridge / Logit** | `0.7034` | `0.6857` | **`144.12`** | `—` | `0.6110` | **`0.7619`** | **`0.7406`** (**`0.2020`**) | `0.7550` | `<1.0` |
| **T07 RandomForest** | `0.7006` | `0.6770` | `146.44` | `92.67` | `0.6205` | `0.7463` | `0.7344` (`0.2051`) | `0.7553` | `27.17` |
| **T07 HistGradientBoosting** | `0.7045` | `0.6862` | `144.16` | `91.37` | **`0.6108`** | `0.7530` | `0.7366` (`0.2034`) | `0.7407` | `7.44` |
| **T07 Quantile HGB (`p50`)** | `0.6987` | `0.6825` | `145.10` | `94.27` | `0.6144` | `—` | `—` | `—` | `—` |
| **T07 XGBoost (`hist`, JSON)** | **`0.7050`** | **`0.6865`** | `144.14` | **`91.14`** | **`0.6108`** | `0.7611` | `0.7372` (`0.2034`) | **`0.7574`** | **`2.15`** |

### Conditional Checkpoint Mode (`t0 > 0`, `77` Features)

| Model | Uno C ($\tau=720\text{h}$) | Harrell C | IPCW MAE (h) | IPCW MedAE (h) | `log1p` MAE | `24h` AUROC | `168h` AUROC (`Brier`) | `720h`\* AUROC | Inf Time (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **T06 Hier. KM `p50`** | `0.6071` | `0.5769` | `161.12` | `—` | `0.8284` | `0.7028` | `0.6090` (`0.2396`) | `0.4939` | `—` |
| **T06 IPCW Ridge / Logit** | `0.6666` | `0.6478` | `151.76` | `—` | `0.7813` | **`0.8019`** | **`0.6809`** (**`0.2248`**) | **`0.7608`** | `<1.0` |
| **T07 RandomForest** | `0.6672` | `0.6399` | `152.59` | **`93.92`** | `0.7874` | `0.7605` | `0.6721` (`0.2283`) | `0.7347` | `26.27` |
| **T07 HistGradientBoosting** | `0.6648` | `0.6453` | `150.90` | `95.30` | `0.7802` | `0.7556` | `0.6700` (`0.2287`) | `0.7387` | `9.25` |
| **T07 Quantile HGB (`p50`)** | `0.6642` | `0.6441` | **`150.46`** | `100.58` | **`0.7764`** | `—` | `—` | `—` | `—` |
| **T07 XGBoost (`hist`, JSON)** | **`0.6685`** | **`0.6480`** | `150.64` | `94.54` | `0.7786` | `0.7747` | `0.6769` (`0.2263`) | `0.7543` | **`1.69`** |

*\*`720h` excludes `CYBERCRIME` and long-$t_0$ checkpoints where censoring support ends before $t_0+720\text{h}$. `2160h` remains unsupported everywhere.*

## 2. Bootstrap Statistical Uncertainty vs T06 Linear Baselines (`B = 200` `case_group_id` Clusters)

| Mode & Candidate vs T06 | $\Delta$ Uno C ($\tau=720\text{h}$) [95% CI] | $\Delta$ IPCW MAE (h) [95% CI] | $\Delta$ `168h` AUROC [95% CI] | $\Delta$ `168h` Brier [95% CI] |
|---|---:|---:|---:|---:|
| Intake **`XGB`** vs T06 | `+0.0016` `[-0.0010, +0.0040]` | `+0.02` `[-0.76, +0.88]` | `-0.0034` `[-0.0083, +0.0010]` | `+0.0014` `[-0.0001, +0.0031]` |
| Intake **`HGB`** vs T06 | `+0.0011` `[-0.0019, +0.0044]` | `-0.00` `[-0.99, +1.07]` | `-0.0040` `[-0.0104, +0.0038]` | `+0.0013` `[-0.0011, +0.0034]` |
| Intake **`RF`** vs T06 | `-0.0029` `[-0.0080, +0.0019]` | `+2.32` `[+0.80, +3.95]` | `-0.0064` `[-0.0157, +0.0036]` | `+0.0031` `[-0.0002, +0.0061]` |
| Checkpoint **`XGB`** vs T06 | `+0.0016` `[-0.0054, +0.0084]` | `-1.11` `[-2.88, +0.79]` | `-0.0047` `[-0.0143, +0.0044]` | `+0.0016` `[-0.0006, +0.0042]` |
| Checkpoint **`HGB`** vs T06 | `-0.0021` `[-0.0107, +0.0064]` | `-0.84` `[-2.84, +1.30]` | `-0.0121` `[-0.0250, +0.0000]` | `+0.0042` `[+0.0011, +0.0080]` |

## 3. Staged Feature Ablations (`XGBoost` vs `T06 Ridge/Logistic` on `VAL`)

| Ablation | Intake Uno C (`XGB` / `Ridge`) | Intake `168h` AUROC (`XGB` / `Logit`) | Checkpoint Uno C (`XGB` / `Ridge`) | Checkpoint `168h` AUROC (`XGB` / `Logit`) |
|---|---|---|---|---|
| `full` | `0.7050` / `0.7034` | `0.7372` / `0.7406` | `0.6685` / `0.6666` | `0.6769` / `0.6809` |
| `no_geography` | `0.7048` / `0.7031` | `0.7367` / `0.7398` | `0.6681` / `0.6676` | `0.6745` / **`0.6818`** |
| `no_severity` | `0.6831` / `0.6815` | `0.7005` / `0.7009` | `0.6577` / `0.6556` | `0.6516` / `0.6603` |
| `no_pendency_priors` | `0.6863` / `0.6858` | `0.7181` / `0.7199` | `0.6493` / `0.6485` | `0.6594` / `0.6629` |
| `minimal_taxonomy_only` | `0.6361` / `0.6361` | `0.6387` / `0.6387` | `0.6184` / `0.6208` | `0.6031` / `0.6084` |

*(Note: removing explicit state OHE in `no_geography` preserves `police_pendency_prior_pct` and `recovery_rate_prior_pct`, so indirect geographic influence remains intact through macro priors.)*

## 4. Scientific Conclusion & `T08` / `T09` Recommendations

1. **Do nonlinear models give a decisive improvement over T06 linear baselines?** **No for point discrimination/binary horizons on the current log-additive synthetic hazard; partially yes for checkpoint tail/quantile intervals.** Every 95% cluster-bootstrap CI for $\Delta$ Uno C and $\Delta$ `168h` AUROC between `XGB`/`HGB` and `T06 Ridge/Logistic` includes zero, while `T06 Logistic` slightly beats tree ensembles on discrete `168h` Brier/AUROC.
2. **Where nonlinear GBDT adds real value:**
   - **Conditional Checkpoint Tail & Non-Linear Landmarks:** `XGBoost` improves long-landmark (`336h`) concordance (`0.6023` vs `0.5812`) and `PROPERTY_THEFT` residual accuracy, while `Quantile HGB` produces low-crossing uncalibrated `p25–p75` intervals (`0.0%`–`0.08%` crossing, `48%–49%` IPCW substantive IQR hit rate) needed for `T10` conformal calibration.
   - **Fast Portable Deployment Format:** `XGBoost` (`hist`) trains in `~0.07–0.13s`, predicts in `1.7–2.2 ms` (`~10x` faster than `RandomForest`), exhibits `0.0%` horizon monotonicity violations, and serializes natively to JSON (`~130–168 KB`, zero `joblib`/`pickle`).
3. **Recommended Candidates Forward to `T08`/`T09`:**
   - **Retain `T06 Ridge & Logistic` (`no_geography` / `full`)** as the parsimonious parametric-linear benchmark.
   - **Retain `XGBoost` (native JSON) + `Quantile HGB`** as the lightweight nonlinear tree/interval benchmark alongside `T08` unified survival models (Cox/AFT/Spline/GBSA) that directly solve conditional survival curves $S(t_0 + \Delta \mid T > t_0)$ and competing-risks cumulative incidence without fitting separate disjoint classifiers per horizon.
