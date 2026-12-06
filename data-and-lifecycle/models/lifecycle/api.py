"""View C Modeling — Step 4: FastAPI Serving Contract.

Loads LifecyclePredictor once via FastAPI's `lifespan` async context manager.
Synchronous (`def`) endpoints ensure CPU-bound inference runs in AnyIO's threadpool.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Literal, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from models.lifecycle.inference import LifecyclePredictor

DomainLiteral = Literal[
    "CYBERCRIME",
    "WOMEN_SAFETY",
    "PROPERTY_CRIME",
    "SENIOR_CITIZENS",
    "CHILD_PROTECTION",
]
JurisdictionLiteral = Literal["STATE_UT", "METRO_CITY"]
SeverityLiteral = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class LifecyclePredictRequest(BaseModel):
    domain_id: DomainLiteral
    jurisdiction_tier: JurisdictionLiteral
    state_or_city: str = Field(..., min_length=1)
    severity_tier: SeverityLiteral
    workspace_id: Optional[str] = None
    statutory_sla_hours: Optional[int] = Field(default=None, gt=0)
    pendency_rate_prior: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    recovery_rate_prior: Optional[float] = Field(default=None, ge=0.0, le=100.0)


class PriorsUsed(BaseModel):
    workspace_id: str
    statutory_sla_hours: int
    pendency_rate_prior: float
    recovery_rate_prior: Optional[float] = None


class ModelVersions(BaseModel):
    sla_model: str
    survival_model: str


class LifecyclePredictResponse(BaseModel):
    domain_id: DomainLiteral
    breach_probability: float
    risk_tier: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    expected_resolution_hours_median: float
    expected_resolution_hours_p75: float
    survival_breach_probability: float
    recommended_action: str
    priors_used: PriorsUsed
    model_versions: ModelVersions


class BatchPredictRequest(BaseModel):
    cases: list[LifecyclePredictRequest] = Field(..., min_length=1, max_length=100)


class BatchPredictResponse(BaseModel):
    count: int
    predictions: list[LifecyclePredictResponse]


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        app.state.predictor = LifecyclePredictor()
        app.state.load_error = None
    except Exception as exc:
        app.state.predictor = None
        app.state.load_error = str(exc)
    yield
    app.state.predictor = None


app = FastAPI(
    title="CIPHER View C — Lifecycle & SLA Prediction API",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health():
    predictor: LifecyclePredictor | None = getattr(app.state, "predictor", None)
    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail=f"Models not loaded: {getattr(app.state, 'load_error', 'unknown error')}",
        )
    return {
        "status": "ok",
        "models_loaded": True,
        "sla_model": predictor.sla_meta["model_name"],
        "survival_model": predictor.surv_meta["model_name"],
    }


@app.post("/api/v1/lifecycle/predict", response_model=LifecyclePredictResponse)
def predict_single(req: LifecyclePredictRequest):
    predictor: LifecyclePredictor | None = getattr(app.state, "predictor", None)
    if predictor is None:
        raise HTTPException(status_code=503, detail="Models not loaded")
    return predictor.predict(req.model_dump())


@app.post("/api/v1/lifecycle/predict/batch", response_model=BatchPredictResponse)
def predict_batch(req: BatchPredictRequest):
    predictor: LifecyclePredictor | None = getattr(app.state, "predictor", None)
    if predictor is None:
        raise HTTPException(status_code=503, detail="Models not loaded")
    preds = predictor.predict_batch([c.model_dump() for c in req.cases])
    return {"count": len(preds), "predictions": preds}
