# T11 Gate Audit Report — `VAL` and `CAL` Deterministic Policy Verification (`2.1.0-t11`)

- **Policy Version:** `2.1.0-t11` (`policy_sha256: 86cdb6ca3f29357fe2587e71d8d3b635b1e64520361949c262ba7b90eb4a62bf`)
- **Audited Splits:** `VAL` and `CAL` ONLY (`TEST` remained **100% sealed**; `test_remained_sealed = true`)
- **Operational Status:** **`UNAVAILABLE`** (`effective_operational_counts` = `100% UNAVAILABLE` across all `10,483` audited `VAL`+`CAL` rows)
- **Safeguarding Leakage Check:** **`0` safeguarding mismatches** across all `4` split/mode combinations (`VAL` intake/checkpoint & `CAL` intake/checkpoint)

---

## 1. Aggregate Audit Counts (`VAL` and `CAL`)

| Split / Mode | Total Rows | Operational Status (`effective`) | Gate `AVAILABLE` | Gate `LIMITED` | Gate `UNAVAILABLE` (Safeguarding) | Safeguarding Mismatches |
|---|---:|---:|---:|---:|---:|---:|
| **`CAL` / Intake** | `3,750` | `3,750 UNAVAILABLE` | `1,185` (`31.6%`) | `1,604` (`42.8%`) | `961` (`25.6%`) | `0` |
| **`CAL` / Checkpoint** | `2,566` | `2,566 UNAVAILABLE` | `842` (`32.8%`) | `1,041` (`40.6%`) | `683` (`26.6%`) | `0` |
| **`VAL` / Intake** | `2,500` | `2,500 UNAVAILABLE` | `790` (`31.6%`) | `1,062` (`42.5%`) | `648` (`25.9%`) | `0` |
| **`VAL` / Checkpoint** | `1,667` | `1,667 UNAVAILABLE` | `538` (`32.3%`) | `689` (`41.3%`) | `440` (`26.4%`) | `0` |

---

## 2. Domain & Horizon Breakdown (`CAL` vs `VAL`)

### By Domain (`Gate Decision Counts`)
- **`CHILD_PROTECTION` & `WOMEN_SAFETY`:** **`100% UNAVAILABLE`** (`378 + 583 = 961` `CAL` intake, `281 + 402 = 683` `CAL` cp; `257 + 391 = 648` `VAL` intake, `186 + 254 = 440` `VAL` cp).
- **`CYBERCRIME`:** **`100% LIMITED`** (`1,310` `CAL` intake, `771` `CAL` cp; `852` `VAL` intake, `484` `VAL` cp) — driven deterministically by `PARTIAL_HORIZON_CYBERCRIME_CAPPED_AT_168H` (plus `SUBGROUP_*` cautions on non-financial fraud subcategories and interval suppression in checkpoint mode on `CYBER_HARASSMENT_SOCIAL` / `CYBER_SECURITY_ATTACKS`).
- **`PROPERTY_THEFT`:** `857 AVAILABLE / 71 LIMITED` (`CAL` intake), `611 / 83` (`CAL` cp); `574 / 66` (`VAL` intake), `405 / 78` (`VAL` cp).
- **`GENERAL_GRIEVANCES`:** `328 AVAILABLE / 223 LIMITED` (`CAL` intake), `231 / 187` (`CAL` cp); `216 / 144` (`VAL` intake), `133 / 127` (`VAL` cp). Notice structural `recovery_rate_prior_pct = None` caused `0` false rejections.

### Survival Ownership Routing & Horizon Counts
- **Checkpoint Survival Ownership (`CAL` / `VAL`):**
  - `t08_static_conditional_loglogistic` (`<= 252h`): `1,792` (`CAL`) / `1,141` (`VAL`)
  - `t08_checkpoint_dedicated_loglogistic` (`336h` late landmark): `91` (`CAL`) / `86` (`VAL`) with `LATE_LANDMARK_336H_CAUTION`
  - `NONE` (safeguarding abstained): `683` (`CAL`) / `440` (`VAL`)
- **Horizon Gates:**
  - `2160h`: **`100% UNSUPPORTED`** (`3,750` `CAL` intake, `2,566` `CAL` cp, `2,500` `VAL` intake, `1,667` `VAL` cp).
  - `720h`: Supported **only** for `PROPERTY_THEFT` and `GENERAL_GRIEVANCES` (`CAL` intake: `1,185 SUPPORTED + 294 LIMITED_CAUTION = 1,479`, `2,271 UNSUPPORTED` = `961` safeguarding + `1,310 CYBERCRIME`; `VAL` intake: `790 + 210 = 1,000`, `1,500 UNSUPPORTED`).
  - `24h`, `72h`, `168h`: Identical clean separation (`CAL` intake: `1,862 SUPPORTED`, `927 LIMITED_CAUTION`, `961 UNSUPPORTED`; `VAL` intake: `1,252 SUPPORTED`, `600 LIMITED_CAUTION`, `648 UNSUPPORTED`).
