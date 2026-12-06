"""View C Modeling — Step 4: LifecyclePredictor Inference Engine.

Strictly READ-ONLY on `datasets/`, `configs/`, and `models/lifecycle/artifacts/`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
ARTIFACTS_DIR = ROOT / "models" / "lifecycle" / "artifacts"
BENCHMARKS_JSON = ROOT / "configs" / "calibration" / "domain_sla_benchmarks.json"

CAT_FEATURES = ["domain_id", "workspace_id", "jurisdiction_tier", "state_or_city", "severity_tier"]
NUM_FEATURES = ["statutory_sla_hours", "pendency_rate_prior", "recovery_rate_prior"]
ALL_FEATURES = CAT_FEATURES + NUM_FEATURES


def assign_risk_tier(prob: float) -> str:
    if prob < 0.25:
        return "LOW"
    if prob < 0.50:
        return "MEDIUM"
    if prob < 0.75:
        return "HIGH"
    return "CRITICAL"


def recommend_action(risk_tier: str, domain_id: str) -> str:
    if risk_tier == "CRITICAL":
        if domain_id == "CYBERCRIME":
            return "Immediate supervisory escalation & 24h golden-hour CFCFRMS freeze alert."
        if domain_id in {"WOMEN_SAFETY", "CHILD_PROTECTION"}:
            return "Immediate supervisory escalation, statutory 24h protection/takedown SLA alert."
        return "Immediate supervisory escalation & priority SLA intervention."
    if risk_tier == "HIGH":
        return "Assign priority queue monitoring and schedule 48h SLA checkpoint."
    if risk_tier == "MEDIUM":
        return "Standard workflow tracking with automated mid-SLA reminder."
    return "Standard intake routing; routine SLA monitoring."


class LifecyclePredictor:
    """Loads Step 2 SLA classifier, Step 3 survival model, and NCRB/SLA benchmarks once."""

    def __init__(
        self,
        artifacts_dir: Path = ARTIFACTS_DIR,
        benchmarks_path: Path = BENCHMARKS_JSON,
    ) -> None:
        self.sla_model = joblib.load(artifacts_dir / "sla_breach_model.joblib")
        self.surv_bundle = joblib.load(artifacts_dir / "survival_model.joblib")
        self.sla_meta = json.loads((artifacts_dir / "sla_breach_metadata.json").read_text(encoding="utf-8"))
        self.surv_meta = json.loads((artifacts_dir / "survival_metadata.json").read_text(encoding="utf-8"))
        self.benchmarks = json.loads(benchmarks_path.read_text(encoding="utf-8"))

        self.surv_preprocessor = self.surv_bundle["preprocessor"]
        self.surv_feature_names = self.surv_bundle["feature_names"]
        self.surv_model = self.surv_bundle["model"]
        self.max_duration_cap = float(self.surv_bundle["max_duration_cap"])

    def _resolve_priors(self, payload: dict[str, Any]) -> dict[str, Any]:
        domain_id = payload["domain_id"]
        jur_tier = payload["jurisdiction_tier"]
        loc = payload["state_or_city"]
        d_cfg = self.benchmarks["domains"][domain_id]
        pri = d_cfg["ncrb_priors"]

        workspace_id = payload.get("workspace_id") or d_cfg.get("workspace_id") or "CYBERCRIME_CORE"
        statutory_sla = payload.get("statutory_sla_hours")
        if statutory_sla is None:
            statutory_sla = int(d_cfg["default_sla_hours"])
        else:
            statutory_sla = int(statutory_sla)

        pendency = payload.get("pendency_rate_prior")
        if pendency is None:
            state_map = pri.get("state_pendency_priors") or {}
            city_map = pri.get("city_pendency_priors") or {}
            fallback = (
                pri.get("ncrb_police_pendency_pct_metros")
                if jur_tier == "METRO_CITY"
                else pri.get("ncrb_police_pendency_pct_all_india")
            )
            if fallback is None:
                fallback = (
                    pri.get("ncrb_police_pendency_pct_all_india")
                    or pri.get("ncrb_court_pendency_pct_all_india")
                    or pri.get("ncrb_police_pendency_pct_metros")
                    or 50.0
                )
            if jur_tier == "METRO_CITY" and loc in city_map:
                pendency = float(city_map[loc])
            elif loc in state_map:
                pendency = float(state_map[loc])
            else:
                pendency = float(fallback)
        else:
            pendency = float(pendency)

        recovery = payload.get("recovery_rate_prior")
        if recovery is None:
            rec_states = pri.get("state_recovery_priors") or {}
            if domain_id == "PROPERTY_CRIME":
                recovery = float(rec_states.get(loc, pri.get("ncrb_recovery_rate_pct_all_india", 35.0)))
            elif domain_id == "CYBERCRIME":
                recovery = float(pri.get("ncrb_recovery_rate_pct", 14.4))
            else:
                recovery = None
        else:
            recovery = float(recovery)

        return {
            "domain_id": domain_id,
            "workspace_id": workspace_id,
            "jurisdiction_tier": jur_tier,
            "state_or_city": loc,
            "severity_tier": payload["severity_tier"],
            "statutory_sla_hours": statutory_sla,
            "pendency_rate_prior": round(pendency, 2),
            "recovery_rate_prior": None if recovery is None else round(recovery, 2),
        }

    def predict(self, payload: dict[str, Any]) -> dict[str, Any]:
        resolved = self._resolve_priors(payload)
        row_df = pd.DataFrame([resolved], columns=ALL_FEATURES)
        row_df["recovery_rate_prior"] = pd.to_numeric(row_df["recovery_rate_prior"], errors="coerce")

        # Step 2: Calibrated SLA breach classifier
        breach_prob = float(self.sla_model.predict_proba(row_df)[0, 1])
        breach_prob = round(min(max(breach_prob, 0.0), 1.0), 4)
        risk_tier = assign_risk_tier(breach_prob)

        # Step 3: Survival model (LogNormalAFTFitter)
        surv_arr = self.surv_preprocessor.transform(row_df)
        surv_X = pd.DataFrame(surv_arr, columns=self.surv_feature_names)

        med_raw = float(np.asarray(self.surv_model.predict_median(surv_X)).ravel()[0])
        p75_raw = float(np.asarray(self.surv_model.predict_percentile(surv_X, p=0.25)).ravel()[0])

        med_hrs = round(min(max(med_raw if np.isfinite(med_raw) else self.max_duration_cap, 1e-3), self.max_duration_cap), 2)
        p75_hrs = round(min(max(p75_raw if np.isfinite(p75_raw) else self.max_duration_cap, med_hrs), self.max_duration_cap), 2)

        sla_t = float(resolved["statutory_sla_hours"])
        sf = self.surv_model.predict_survival_function(surv_X, times=[sla_t])
        surv_prob = round(min(max(float(sf.iloc[0, 0]), 0.0), 1.0), 4)

        return {
            "domain_id": resolved["domain_id"],
            "breach_probability": breach_prob,
            "risk_tier": risk_tier,
            "expected_resolution_hours_median": med_hrs,
            "expected_resolution_hours_p75": p75_hrs,
            "survival_breach_probability": surv_prob,
            "recommended_action": recommend_action(risk_tier, resolved["domain_id"]),
            "priors_used": {
                "workspace_id": resolved["workspace_id"],
                "statutory_sla_hours": resolved["statutory_sla_hours"],
                "pendency_rate_prior": resolved["pendency_rate_prior"],
                "recovery_rate_prior": resolved["recovery_rate_prior"],
            },
            "model_versions": {
                "sla_model": self.sla_meta["model_name"],
                "survival_model": self.surv_meta["model_name"],
            },
        }

    def predict_batch(self, payloads: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [self.predict(p) for p in payloads]
