# CIPHER V2 Empirical Validation & Operational Authorization Requirements

- **Status:** **MANDATORY PRE-CONDITION BEFORE ENABLING OPERATIONAL PREDICTIONS** (`T12`–`T14`)
- **Current Authorization State:** `operational_predictions_enabled = False` (`UNAVAILABLE`). Synthetic `v2_1` calibration (`T10`) and applicability gates (`T11`) **do not** authorize real-world operational grievance deployment.

---

## 1. Two-Stage Release Gate Architecture

| Stage | Scope | Mandatory Hard Criteria | Approver Required |
|---|---|---|---|
| **Stage A: Research Validation (`T14` Sealed `TEST`)** | Synthetic `v2_1` `TEST` split (`single-shot` once) | 1. Exact reproduction of frozen `2.1.0-t12` bundle SHA-256 without refitting.<br>2. Supported `168h` target primary `ECE <= 0.05` (`BSS > 0`), `|S_all + sum F_k - 1| < 1e-10`, zero monotonicity/quantile-ordering violations.<br>3. `0` safeguarding leaks (`CHILD_PROTECTION`, `WOMEN_SAFETY`, `RESTRICTED_*` = `100% UNAVAILABLE`).<br>4. Honest `null` on `2160h`, `CYBERCRIME 720h`, `>336h` checkpoints, and unattained competing CIF quantiles.<br>5. Explicit disclosure that finite-sample interval guarantees are **not established**. | Automated `T14` verification + research review |
| **Stage B: Operational Shadow Validation (Post-`T14`, Pre-Production)** | Live operational CIPHER lifecycles (`provenance="OPERATIONAL"`) | 1. **Zero Synthetic Contamination:** Retrain/calibrate strictly on verified operational records (`is_training_eligible=True`), excluding all `v2`/`v2_1`/`DEMO_SIMULATION` records.<br>2. **Minimum Prospective Sample:** `>= 500` uncensored/IPCW-eligible operational complaints (`ESS >= 200`) **per target domain** observed over full horizon support.<br>3. **Shadow-Mode Drift & Calibration Check:** Shadow `168h ECE <= 0.05` across operational strata (`METRO_CITY`, `STATE_UT`, severity tiers) with updated domain censoring KM $\hat{G}_{\text{OP}}$.<br>4. **Statutory Safeguard Review:** Dedicated governance approval before ever removing `CHILD_PROTECTION` / `WOMEN_SAFETY` hard abstention. | Engineering + Domain Safeguarding Governance Sign-Off |

---

## 2. Explicit Prohibitions Enforced in Code (`T12`)

- Flipping `operational_predictions_enabled=True` in JSON triggers `OperationalAuthorizationError` inside `HybridResolutionEngine`.
- Supplying `allow_operational_override=True` raises `OperationalAuthorizationError`.
- Fallback strata from `T06` must preserve `source_type = "SYNTHETIC_CALIBRATED_V2"`, `is_synthetic = True`, and `is_training_eligible_operational = False` so synthetic experimental estimates can never be misrepresented as live historical citizen service metrics.
