from __future__ import annotations

import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from app.core.config import REPO_ROOT, Settings
from app.schemas.config_engine import (
    PredictionAvailabilityLiteral,
    ResearchDurationDistribution,
    ResearchModelOwnershipSpec,
    ResearchPreviewContract,
    ResearchProvenanceSpec,
    ResearchQuantileInterval,
    ResolutionPredictionContract,
)
from app.schemas.system import DependencyHealth
from app.services.grievance_repo import (
    GrievanceRepository,
    StoredCaseLocationRecord,
    StoredEvidenceRecord,
    StoredGrievance,
)

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

if TYPE_CHECKING:
    from ml.resolution_prediction.applicability import ApplicabilityInput
    from ml.resolution_prediction.benchmarks import VersionedBenchmarkRegistry
    from ml.resolution_prediction.runtime_engine import (
        HybridPredictionResult,
        HybridResolutionEngine,
    )

SUPPORTED_DOMAIN_IDS: frozenset[str] = frozenset(
    {"CYBERCRIME", "PROPERTY_THEFT", "GENERAL_GRIEVANCES"}
)
SAFEGUARDING_DOMAIN_IDS: frozenset[str] = frozenset({"CHILD_PROTECTION", "WOMEN_SAFETY"})
TERMINAL_CASE_STATUSES: frozenset[str] = frozenset({"RESOLVED", "CLOSED"})
TRUSTED_SYNTHETIC_DEMO_PROVENANCE: frozenset[str] = frozenset(
    {
        "CIPHER_D05_DEV_FIXTURE",
        "CIPHER_D05_DEV_SEED",
        "CIPHER_SYNTHETIC_V2",
        "CIPHER_B01_DEV_FIXTURE",
    }
)
ALL_PREVIEW_HORIZONS_HOURS: tuple[int, ...] = (24, 72, 168, 720, 2160)

_CHANNEL_MAP: dict[str, str] = {
    "PORTAL": "PORTAL",
    "WEB PORTAL": "PORTAL",
    "WEB_PORTAL": "PORTAL",
    "CITIZEN WEB PORTAL": "PORTAL",
    "HELPLINE_1930": "HELPLINE_1930",
    "1930": "HELPLINE_1930",
    "HELPLINE 1930": "HELPLINE_1930",
    "HELPLINE_112": "HELPLINE_112",
    "112": "HELPLINE_112",
    "HELPLINE 112": "HELPLINE_112",
    "STATION_DESK": "STATION_DESK",
    "POLICE STATION": "STATION_DESK",
    "SPECIAL CELL INTAKE": "STATION_DESK",
    "OTHER": "OTHER",
}


@dataclass(frozen=True, slots=True)
class CausalExtractionOutcome:
    """Typed result from causal database feature extraction before inference."""

    eligible: bool
    mode: Literal["intake", "checkpoint"]
    case_version: int
    observation_at_utc: datetime
    record_provenance: Literal["OPERATIONAL", "SYNTHETIC_DEMO"]
    snapshot_sha256: str
    abstention_reason: str | None = None
    applicability_input: ApplicabilityInput | None = None


@dataclass(frozen=True, slots=True)
class InternalPredictionEvaluation:
    """Typed internal service response documenting orchestrator & API contract boundaries."""

    contract: ResolutionPredictionContract
    snapshot_sha256: str
    case_version: int
    observation_at_utc: datetime
    mode: Literal["intake", "checkpoint"]
    db_retrieval_ms: float
    inference_ms: float
    prediction_provenance: Literal["OPERATIONAL", "SYNTHETIC_DEMO"]
    model_version: str | None
    runtime_bundle_sha256: str | None
    calibrator_version: str | None
    applicability_policy_version: str | None
    audit_log_payload: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ResearchPreviewEvaluation:
    """Typed internal response carrying strict ResearchPreviewContract and timings."""

    contract: ResearchPreviewContract
    snapshot_sha256: str
    mode: Literal["intake", "checkpoint"]
    db_retrieval_ms: float
    inference_ms: float
    audit_log_payload: dict[str, Any]


def _normalize_intake_channel(raw: str | None) -> str:
    if not raw:
        return "OTHER"
    return _CHANNEL_MAP.get(raw.strip().upper(), "OTHER")


def _compute_snapshot_hash(payload: dict[str, Any]) -> str:
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def _detect_post_intake_mutation(
    *,
    item: StoredGrievance,
    repo: GrievanceRepository,
    obs_at: datetime,
) -> str | None:
    """Return abstention code if mutable severity/classification state cannot be trusted."""
    if item.version > 1:
        return "CAUSAL_ORIGINAL_INTAKE_SNAPSHOT_MUTATED"
    _, overrides = repo.get_active_priority_assessment(item.grievance_id)
    if overrides:
        return "CAUSAL_PRIORITY_OR_SEVERITY_MUTATED"
    for evt in item.timeline:
        if evt.created_at > item.submitted_at and evt.event_type in {
            "CASE_RECLASSIFIED",
            "SEVERITY_UPDATED",
            "PRIORITY_OVERRIDDEN",
            "STATUS_CHANGED",
        }:
            return "CAUSAL_POST_INTAKE_STATE_MUTATION"
    if obs_at < item.updated_at and item.version > 1:
        return "CAUSAL_HISTORICAL_RECORD_VERSION_UNAVAILABLE"
    return None


def _is_available_evidence_at(ev: StoredEvidenceRecord, cutoff: datetime) -> bool:
    return (
        ev.uploaded_at <= cutoff
        and ev.quarantine_state != "QUARANTINED"
        and ev.availability_status != "MISSING_OBJECT"
    )


class ResolutionPredictionService:
    """Lifecycle-managed wrapper around HybridResolutionEngine with strict causal adapter."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._engine: HybridResolutionEngine | None = None
        self._benchmark_registry: VersionedBenchmarkRegistry | None = None
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="cipher-respred")
        self._init_duration_ms: float = 0.0
        self._startup_status: Literal["ready", "disabled", "unavailable"] = "disabled"
        self._startup_error_code: str | None = None
        self._bundle_sha256: str | None = None
        self._release_sha256: str | None = None

    @property
    def settings(self) -> Settings:
        """Expose immutable application configuration used by this service."""
        return self._settings

    @property
    def is_ready(self) -> bool:
        return self._engine is not None and self._startup_status == "ready"

    @property
    def init_duration_ms(self) -> float:
        return self._init_duration_ms

    @property
    def bundle_sha256(self) -> str | None:
        return self._bundle_sha256

    @property
    def release_sha256(self) -> str | None:
        return self._release_sha256

    def _resolve_expected_release_sha256(self, bundle_dir: Path) -> str | None:
        explicit = (self._settings.resolution_prediction_expected_release_sha256 or "").strip()
        if explicit:
            return explicit
        pin_path = self._settings.resolution_prediction_release_pin_path.resolve()
        if pin_path.is_relative_to(bundle_dir.resolve()):
            raise ValueError("Trusted release pin path cannot reside inside bundle_dir.")
        if not pin_path.is_file():
            return None
        pin = json.loads(pin_path.read_text(encoding="utf-8"))
        val = str(pin.get("release_metadata_sha256", "")).strip()
        return val or None

    def initialize(self) -> None:
        """Load runtime bundle once at startup; degrade cleanly on missing/bad artifacts."""
        started = time.perf_counter()
        if not self._settings.resolution_prediction_enabled:
            self._startup_status = "disabled"
            self._startup_error_code = "MODULE_DISABLED_BY_CONFIG"
            self._init_duration_ms = round((time.perf_counter() - started) * 1000.0, 3)
            return

        try:
            from ml.resolution_prediction.benchmarks import build_default_benchmark_registry
            from ml.resolution_prediction.runtime_engine import (
                HybridResolutionEngine,
                assert_safe_runtime_imports,
            )

            bundle_dir = self._settings.resolution_prediction_bundle_dir.resolve()
            rel_path = self._settings.resolution_prediction_trusted_release_path.resolve()
            allowed_root = self._settings.resolution_prediction_allowed_root.resolve()
            if not bundle_dir.is_dir() or not rel_path.is_file():
                self._startup_status = "unavailable"
                self._startup_error_code = "MISSING_RUNTIME_ARTIFACTS"
                self._init_duration_ms = round((time.perf_counter() - started) * 1000.0, 3)
                return

            expected_sha = self._resolve_expected_release_sha256(bundle_dir)
            if not expected_sha:
                self._startup_status = "unavailable"
                self._startup_error_code = "MISSING_TRUSTED_RELEASE_DIGEST"
                self._init_duration_ms = round((time.perf_counter() - started) * 1000.0, 3)
                return

            rel_doc = json.loads(rel_path.read_text(encoding="utf-8"))
            check_payload = {
                k: v for k, v in rel_doc.items() if k != "release_metadata_sha256"
            }
            recomputed = _compute_snapshot_hash(check_payload)
            if (
                recomputed != expected_sha
                or rel_doc.get("release_metadata_sha256") != expected_sha
            ):
                self._startup_status = "unavailable"
                self._startup_error_code = "UNTRUSTED_RELEASE_DIGEST_MISMATCH"
                self._init_duration_ms = round((time.perf_counter() - started) * 1000.0, 3)
                return

            engine = HybridResolutionEngine.from_bundle_dir(
                bundle_dir,
                trusted_release_path=rel_path,
                require_trusted_release=True,
                allowed_root=allowed_root,
            )
            if (
                not getattr(engine, "feature_contract_verified", False)
                or getattr(engine, "transformer_impl_version", None) != "2.1.2-t14-r1"
            ):
                self._engine = None
                self._startup_status = "unavailable"
                self._startup_error_code = "RUNTIME_FEATURE_PARITY_UNVERIFIED"
                return
            assert_safe_runtime_imports(
                ("scipy", "sklearn", "pyarrow", "joblib", "xgboost", "dill")
            )
            self._benchmark_registry = build_default_benchmark_registry()
            self._engine = engine
            self._bundle_sha256 = str(engine.bundle.get("bundle_sha256"))
            self._release_sha256 = expected_sha
            self._startup_status = "ready"
            self._startup_error_code = None
        except Exception as exc:  # noqa: BLE001 - startup must degrade cleanly
            self._engine = None
            self._startup_status = "unavailable"
            self._startup_error_code = f"INVALID_RUNTIME_BUNDLE:{type(exc).__name__}"
        finally:
            self._init_duration_ms = round((time.perf_counter() - started) * 1000.0, 3)

    def shutdown(self) -> None:
        """Dispose engine handle and worker pool cleanly during FastAPI shutdown."""
        self._engine = None
        self._benchmark_registry = None
        self._startup_status = "disabled"
        self._executor.shutdown(wait=True)

    def get_readiness_dependency(self) -> DependencyHealth:
        """Return sanitized runtime dependency status safe for /health/ready."""
        if self._engine is not None and self._startup_status == "ready":
            cal_ver = self._engine.bundle["calibrators"]["calibrator_version"]
            return DependencyHealth(
                status="ok",
                detail=(
                    f"Runtime {self._engine.runtime_version} (cal={cal_ver}) "
                    "loaded with operational predictions UNAVAILABLE."
                ),
            )
        reason = self._startup_error_code or "RUNTIME_ENGINE_UNAVAILABLE"
        return DependencyHealth(
            status="unavailable",
            detail=(
                f"Optional resolution prediction engine unavailable ({reason}); "
                "operational predictions remain UNAVAILABLE."
            ),
        )

    def _resolve_causal_priors(
        self,
        *,
        domain_id: str,
        loc_rec: StoredCaseLocationRecord | None,
        obs_at: datetime,
    ) -> tuple[str, str | None, str, float | None, float | None]:
        """Resolve server-side geographic priors strictly from recorded <= obs_at location."""
        tier = "STATE_UT"
        resolved_state: str | None = None
        basis = "MISSING"
        police_pct: float | None = None
        recovery_pct: float | None = None

        if loc_rec is None or loc_rec.recorded_at > obs_at:
            return tier, resolved_state, basis, police_pct, recovery_pct

        is_metro = (loc_rec.jurisdiction_type or "").upper() in {
            "METRO_CITY",
            "METROPOLITAN_CITY",
        }
        tier = "METRO_CITY" if is_metro else "STATE_UT"
        if self._benchmark_registry is None or domain_id not in SUPPORTED_DOMAIN_IDS:
            return tier, resolved_state, basis, police_pct, recovery_pct

        from ml.resolution_prediction.taxonomy import (
            AmbiguousGeographyError,
            MissingGeographyError,
            resolve_location_and_priors,
        )

        cand = loc_rec.city_or_tehsil or loc_rec.jurisdiction_label or ""
        try:
            pri = resolve_location_and_priors(
                self._benchmark_registry,
                domain_id=domain_id,  # type: ignore[arg-type]
                jurisdiction_tier="METRO_CITY" if is_metro else "STATE_UT",
                location_name=cand,
                allow_tier_aggregate_fallback=False,
            )
            return (
                pri.jurisdiction_tier,
                pri.resolved_state,
                pri.prior_resolution_basis,
                pri.police_pendency_prior_pct,
                pri.recovery_rate_prior_pct,
            )
        except (MissingGeographyError, AmbiguousGeographyError, KeyError, ValueError):
            return tier, resolved_state, basis, police_pct, recovery_pct

    def extract_causal_snapshot(
        self,
        *,
        item: StoredGrievance,
        repo: GrievanceRepository,
        requested_mode: Literal["intake", "checkpoint"] | None = None,
        observation_at: datetime | None = None,
        force_operational_provenance: bool = True,
    ) -> CausalExtractionOutcome:
        """Build causal T05 input strictly from immutable intake & <= observation_at data."""
        obs_at = observation_at or item.updated_at
        mode: Literal["intake", "checkpoint"] = requested_mode or (
            "checkpoint" if obs_at > item.submitted_at else "intake"
        )
        provenance: Literal["OPERATIONAL", "SYNTHETIC_DEMO"] = (
            "OPERATIONAL"
            if force_operational_provenance or not item.is_demo
            else "SYNTHETIC_DEMO"
        )

        def _abstain(reason: str) -> CausalExtractionOutcome:
            snap_hash = _compute_snapshot_hash(
                {
                    "grievance_id": item.grievance_id,
                    "version": item.version,
                    "mode": mode,
                    "obs_at": obs_at.isoformat(),
                    "abstain": reason,
                    "provenance": provenance,
                }
            )
            return CausalExtractionOutcome(
                eligible=False,
                mode=mode,
                case_version=item.version,
                observation_at_utc=obs_at,
                record_provenance=provenance,
                snapshot_sha256=snap_hash,
                abstention_reason=reason,
            )

        if item.status in TERMINAL_CASE_STATUSES:
            return _abstain("TERMINAL_CASE_CLOSED_OR_RESOLVED")
        if obs_at < item.submitted_at:
            return _abstain("CAUSAL_OBSERVATION_BEFORE_INTAKE")
        if mode == "checkpoint" and obs_at <= item.submitted_at:
            return _abstain("CAUSAL_CHECKPOINT_REQUIRES_ELAPSED_TIME")

        intake_rec = repo.get_intake_by_grievance_id(item.grievance_id)
        if intake_rec is None:
            return _abstain("HISTORICAL_INTAKE_SNAPSHOT_UNAVAILABLE")

        lifecycle_events = repo.get_lifecycle_events(item.grievance_id)
        valid_events = [
            e for e in lifecycle_events if e.occurred_at <= obs_at and e.observed_at <= obs_at
        ]
        if not any(e.event_kind == "REGISTERED" for e in valid_events):
            return _abstain("CAUSAL_REGISTRATION_EVENT_UNAVAILABLE")

        mutation_issue = (
            _detect_post_intake_mutation(item=item, repo=repo, obs_at=obs_at)
            if mode == "intake" or obs_at < item.updated_at
            else None
        )
        if mutation_issue is not None:
            return _abstain(mutation_issue)

        evidence_items = repo.list_evidence_attachments(item.grievance_id)
        if item.evidence_count > 0 and not evidence_items:
            return _abstain("CAUSAL_EVIDENCE_TIMESTAMPS_UNAVAILABLE")

        initial_ev = [
            ev for ev in evidence_items if _is_available_evidence_at(ev, item.submitted_at)
        ]
        has_initial_evidence = len(initial_ev) > 0

        loc_rec = repo.get_location_record(item.grievance_id)
        tier, resolved_state, basis, police_pct, recovery_pct = self._resolve_causal_priors(
            domain_id=item.domain_id,
            loc_rec=loc_rec,
            obs_at=obs_at,
        )

        channel_norm = _normalize_intake_channel(item.intake_channel)
        is_terminal = item.status in TERMINAL_CASE_STATUSES

        from ml.resolution_prediction.applicability import ApplicabilityInput

        kwargs: dict[str, Any] = {
            "grievance_id": item.grievance_id,
            "mode": mode,
            "domain_id": item.domain_id,
            "workspace_id": item.workspace_id,
            "category_id": item.category_id,
            "sub_cohort_tag": None,
            "severity_tier": item.severity,
            "jurisdiction_tier": tier,
            "resolved_state": resolved_state,
            "prior_resolution_basis": basis,
            "intake_channel": channel_norm,
            "has_initial_evidence": has_initial_evidence,
            "police_pendency_prior_pct": police_pct,
            "recovery_rate_prior_pct": recovery_pct,
            "case_status": item.status,
            "is_terminal": is_terminal,
            "record_provenance": provenance,
        }
        if mode == "checkpoint":
            elapsed_h = round((obs_at - item.submitted_at).total_seconds() / 3600.0, 6)
            stages = {e.workflow_stage_id for e in valid_events if e.workflow_stage_id}
            if obs_at >= item.updated_at and item.workflow_stage_id:
                stages.add(item.workflow_stage_id)
            clar_cnt = sum(1 for e in valid_events if "CLARIFICATION" in e.event_kind.upper())
            supp_ev = [
                ev
                for ev in evidence_items
                if ev.uploaded_at > item.submitted_at and _is_available_evidence_at(ev, obs_at)
            ]
            kwargs["elapsed_at_observation_hours"] = elapsed_h
            kwargs["stage_count_at_observation"] = max(1, len(stages))
            kwargs["evidence_supplemented_by_t0"] = len(supp_ev) > 0
            kwargs["clarifications_requested_by_t0"] = clar_cnt

        app_in = ApplicabilityInput(**kwargs)
        snap_hash = _compute_snapshot_hash(
            {
                "case_version": item.version,
                "obs_at": obs_at.isoformat(),
                "input": app_in.model_dump(mode="json"),
            }
        )
        return CausalExtractionOutcome(
            eligible=True,
            mode=mode,
            case_version=item.version,
            observation_at_utc=obs_at,
            record_provenance=provenance,
            snapshot_sha256=snap_hash,
            applicability_input=app_in,
        )

    def _run_engine_bounded(
        self,
        *,
        app_in: ApplicabilityInput,
        include_research_diagnostics: bool = False,
        research_authorization: Any = None,
        secret_override: bytes | None = None,
    ) -> HybridPredictionResult:
        engine = self._engine
        if engine is None:
            raise RuntimeError("Resolution prediction runtime engine is not initialized.")

        def _invoke() -> HybridPredictionResult:
            return engine.predict_single(
                app_in,
                include_research_diagnostics=include_research_diagnostics,
                research_authorization=research_authorization,
                research_hmac_secret=secret_override,
            )

        future = self._executor.submit(_invoke)
        return future.result(timeout=self._settings.resolution_prediction_timeout_seconds)

    def evaluate_operational(
        self,
        *,
        item: StoredGrievance,
        repo: GrievanceRepository,
        requested_mode: Literal["intake", "checkpoint"] | None = None,
        observation_at: datetime | None = None,
    ) -> InternalPredictionEvaluation:
        """Evaluate operational ResolutionPredictionContract (strictly UNAVAILABLE)."""
        t0_db = time.perf_counter()
        causal = self.extract_causal_snapshot(
            item=item,
            repo=repo,
            requested_mode=requested_mode,
            observation_at=observation_at,
            force_operational_provenance=True,
        )
        db_ms = round((time.perf_counter() - t0_db) * 1000.0, 4)

        is_safeguarding = item.is_restricted or item.domain_id in SAFEGUARDING_DOMAIN_IDS
        supported_domain = (item.domain_id in SUPPORTED_DOMAIN_IDS) and not is_safeguarding

        cal_ver: str | None = None
        pol_ver: str | None = None
        model_ver: str | None = None
        if self._engine is not None:
            cal_ver = str(self._engine.bundle["calibrators"]["calibrator_version"])
            pol_ver = str(
                self._engine.bundle.get("applicability_policy", {}).get(
                    "policy_version", "2.1.0-t11"
                )
            )
            model_ver = f"{self._engine.runtime_version}|cal={cal_ver}"

        t0_inf = time.perf_counter()
        audit_log_payload: dict[str, Any] = {
            "grievance_id": item.grievance_id,
            "mode": causal.mode,
            "availability_status": "UNAVAILABLE",
            "prediction_source": "NONE",
            "supported_domain": supported_domain,
            "model_version": model_ver,
        }

        if self._engine is None or not causal.eligible or causal.applicability_input is None:
            inf_ms = round((time.perf_counter() - t0_inf) * 1000.0, 4)
            tail = (
                "SAFEGUARDING_DOMAIN_EXCLUDED"
                if is_safeguarding
                else (
                    causal.abstention_reason
                    or self._startup_error_code
                    or "RUNTIME_ENGINE_UNAVAILABLE"
                )
            )
            reason = f"OPERATIONAL_PREDICTIONS_DISABLED_PENDING_EMPIRICAL_VALIDATION|{tail}"
            audit_log_payload["unavailable_reason"] = reason
            contract = ResolutionPredictionContract(
                grievance_id=item.grievance_id,
                availability_status="UNAVAILABLE",
                prediction_source="NONE",
                supported_domain=supported_domain,
                estimated_remaining_duration_hours=None,
                prediction_range_hours=None,
                model_version=model_ver,
                prediction_timestamp=datetime.now(UTC),
                uncertainty_info=(
                    "Operational predictions disabled until prospective validation and "
                    "T14 sealed TEST sign-off; statutory SLA breach prediction UNIMPLEMENTED."
                ),
                sla_breach_probability=None,
                unavailable_reason=reason,
                is_demo=item.is_demo,
            )
        else:
            try:
                from ml.resolution_prediction.runtime_engine import (
                    sanitize_operational_log_record,
                )

                pred = self._run_engine_bounded(
                    app_in=causal.applicability_input,
                    include_research_diagnostics=False,
                )
                inf_ms = round((time.perf_counter() - t0_inf) * 1000.0, 4)
                oc = pred.operational_contract
                audit_log_payload = sanitize_operational_log_record(pred)
                contract = ResolutionPredictionContract(
                    grievance_id=item.grievance_id,
                    availability_status="UNAVAILABLE",
                    prediction_source="NONE",
                    supported_domain=oc.supported_domain and not item.is_restricted,
                    estimated_remaining_duration_hours=None,
                    prediction_range_hours=None,
                    model_version=oc.model_version,
                    prediction_timestamp=datetime.fromisoformat(oc.prediction_timestamp),
                    uncertainty_info=oc.uncertainty_info,
                    sla_breach_probability=None,
                    unavailable_reason=(
                        "OPERATIONAL_PREDICTIONS_DISABLED_PENDING_EMPIRICAL_VALIDATION|"
                        "GATE_UNAVAILABLE:SAFEGUARDING_DOMAIN_EXCLUDED"
                        if is_safeguarding
                        else oc.unavailable_reason
                    ),
                    is_demo=item.is_demo,
                )
            except (FuturesTimeoutError, Exception) as exc:  # noqa: BLE001
                inf_ms = round((time.perf_counter() - t0_inf) * 1000.0, 4)
                reason = (
                    "OPERATIONAL_PREDICTIONS_DISABLED_PENDING_EMPIRICAL_VALIDATION|"
                    f"RUNTIME_EXECUTION_FAILED:{type(exc).__name__}"
                )
                audit_log_payload["unavailable_reason"] = reason
                contract = ResolutionPredictionContract(
                    grievance_id=item.grievance_id,
                    availability_status="UNAVAILABLE",
                    prediction_source="NONE",
                    supported_domain=False if is_safeguarding else supported_domain,
                    estimated_remaining_duration_hours=None,
                    prediction_range_hours=None,
                    model_version=model_ver,
                    prediction_timestamp=datetime.now(UTC),
                    uncertainty_info=(
                        "Operational prediction abstained safely on bounded runtime failure."
                    ),
                    sla_breach_probability=None,
                    unavailable_reason=reason,
                    is_demo=item.is_demo,
                )

        return InternalPredictionEvaluation(
            contract=contract,
            snapshot_sha256=causal.snapshot_sha256,
            case_version=causal.case_version,
            observation_at_utc=causal.observation_at_utc,
            mode=causal.mode,
            db_retrieval_ms=db_ms,
            inference_ms=inf_ms,
            prediction_provenance="OPERATIONAL",
            model_version=model_ver,
            runtime_bundle_sha256=self._bundle_sha256,
            calibrator_version=cal_ver,
            applicability_policy_version=pol_ver,
            audit_log_payload=audit_log_payload,
        )

    def _assert_research_preview_gates(self, item: StoredGrievance) -> None:
        """Enforce non-prod environment, feature toggle, and verified synthetic provenance."""
        if self._settings.env in {"staging", "production"}:
            raise PermissionError("Synthetic research preview is forbidden in staging/prod.")
        if not self._settings.research_preview_enabled:
            raise PermissionError(
                "Synthetic research preview is disabled in this environment."
            )
        if not item.is_demo or item.demo_provenance not in TRUSTED_SYNTHETIC_DEMO_PROVENANCE:
            raise PermissionError(
                "Synthetic research diagnostics are strictly forbidden for OPERATIONAL or "
                "untrusted cases."
            )

    def _run_research_inference(
        self,
        *,
        item: StoredGrievance,
        actor_id: str,
        causal: CausalExtractionOutcome,
    ) -> HybridPredictionResult:
        """Mint context-bound short-lived HMAC token and run bounded research inference."""
        from ml.resolution_prediction.runtime_engine import (
            mint_server_research_authorization,
            verify_server_research_authorization,
        )

        if causal.applicability_input is None:
            raise RuntimeError("Missing applicability input for research inference.")
        secret_raw = (self._settings.research_preview_hmac_secret or "").strip()
        secret_bytes = secret_raw.encode("utf-8") if secret_raw else None
        env_literal: Literal["dev", "test", "research_sandbox"] = (
            "test" if self._settings.env == "test" else "dev"
        )
        token = mint_server_research_authorization(
            environment=env_literal,
            issued_by=f"backend-service:{actor_id}",
            grievance_id=item.grievance_id,
            snapshot_sha256=causal.snapshot_sha256,
            operation="research_preview",
            ttl_seconds=60,
            secret_override=secret_bytes,
        )
        verify_server_research_authorization(
            token,
            expected_grievance_id=item.grievance_id,
            expected_snapshot_sha256=causal.snapshot_sha256,
            expected_operation="research_preview",
            secret_override=secret_bytes,
        )
        return self._run_engine_bounded(
            app_in=causal.applicability_input,
            include_research_diagnostics=True,
            research_authorization=token,
            secret_override=secret_bytes,
        )

    def _bundle_versions(self) -> tuple[str | None, str | None, str | None, str | None]:
        """Return (runtime_version, calibrator_version, policy_version, model_version)."""
        if self._engine is None:
            return None, None, None, None
        cal_ver = str(self._engine.bundle["calibrators"]["calibrator_version"])
        pol_ver = str(
            self._engine.bundle.get("applicability_policy", {}).get(
                "policy_version", "2.1.0-t11"
            )
        )
        rt_ver = str(self._engine.runtime_version)
        return rt_ver, cal_ver, pol_ver, f"{rt_ver}|cal={cal_ver}"

    def evaluate_authorized_synthetic_preview(
        self,
        *,
        item: StoredGrievance,
        repo: GrievanceRepository,
        actor_id: str,
        requested_mode: Literal["intake", "checkpoint"] | None = None,
        observation_at: datetime | None = None,
    ) -> HybridPredictionResult:
        """Server-only preview adapter gated behind non-prod config and authorization."""
        self._assert_research_preview_gates(item)
        if self._engine is None:
            raise RuntimeError("Resolution prediction runtime engine is unavailable.")

        causal = self.extract_causal_snapshot(
            item=item,
            repo=repo,
            requested_mode=requested_mode,
            observation_at=observation_at,
            force_operational_provenance=False,
        )
        if not causal.eligible or causal.applicability_input is None:
            raise ValueError(
                f"Causal feature snapshot incomplete for preview: {causal.abstention_reason}"
            )
        return self._run_research_inference(item=item, actor_id=actor_id, causal=causal)

    def _build_unavailable_preview_contract(
        self,
        *,
        item: StoredGrievance,
        causal: CausalExtractionOutcome,
        reason_code: str,
    ) -> ResearchPreviewContract:
        rt_ver, cal_ver, pol_ver, model_ver = self._bundle_versions()
        supported_domain = (item.domain_id in SUPPORTED_DOMAIN_IDS) and (
            not item.is_restricted and item.domain_id not in SAFEGUARDING_DOMAIN_IDS
        )
        empty_h = {str(h): None for h in ALL_PREVIEW_HORIZONS_HOURS}
        return ResearchPreviewContract(
            grievance_id=item.grievance_id,
            case_version=causal.case_version,
            observation_at=causal.observation_at_utc,
            prediction_mode=causal.mode,
            availability_status="UNAVAILABLE",
            authorized_for_operational_use=False,
            is_demo_record=item.is_demo,
            supported_domain=supported_domain,
            provenance=ResearchProvenanceSpec(
                demo_provenance_tag=item.demo_provenance,
                fallback_origin="ABSTENTION_NO_RESEARCH_OUTPUT",
            ),
            reason_codes=[reason_code],
            caution_codes=[],
            supported_horizons_hours=[],
            unsupported_horizons_hours=list(ALL_PREVIEW_HORIZONS_HOURS),
            max_supported_horizon_hours=None,
            model_version=model_ver,
            runtime_version=rt_ver,
            calibrator_version=cal_ver,
            applicability_policy_version=pol_ver,
            bundle_sha256=self._bundle_sha256,
            model_ownership=ResearchModelOwnershipSpec(prediction_source="NONE"),
            cause_specific_survival_probs=dict(empty_h),
            overall_event_free_survival=dict(empty_h),
            substantive_resolution_cif=dict(empty_h),
            duplicate_closure_cif=dict(empty_h),
            withdrawal_cif=dict(empty_h),
            transfer_cif=dict(empty_h),
            cause_specific_quantiles=ResearchDurationDistribution(
                available=False,
                unavailable_reason=reason_code,
                experimental_notice=(
                    "Cause-specific survival quantiles unavailable for this observation."
                ),
            ),
            observable_cif_quantiles=ResearchDurationDistribution(
                available=False,
                unavailable_reason=reason_code,
                experimental_notice=(
                    "Observable competing-risk CIF subdistribution quantiles unavailable."
                ),
            ),
            uncertainty_intervals={},
            synthetic_aalen_johansen_cif=None,
            sla_breach_probability=None,
            statutory_sla_breach_prediction="UNIMPLEMENTED",
            estimand_notice=(
                "NON-OPERATIONAL RESEARCH OUTPUT ONLY. Preview abstained cleanly before "
                "numerical estimation."
            ),
        )

    def build_authorized_research_preview_contract(
        self,
        *,
        item: StoredGrievance,
        repo: GrievanceRepository,
        actor_id: str,
        requested_mode: Literal["intake", "checkpoint"] | None = None,
        observation_at: datetime | None = None,
    ) -> ResearchPreviewEvaluation:
        """Evaluate synthetic preview and map strictly to ResearchPreviewContract."""
        self._assert_research_preview_gates(item)
        t0_db = time.perf_counter()
        causal = self.extract_causal_snapshot(
            item=item,
            repo=repo,
            requested_mode=requested_mode,
            observation_at=observation_at,
            force_operational_provenance=False,
        )
        db_ms = round((time.perf_counter() - t0_db) * 1000.0, 4)

        t0_inf = time.perf_counter()
        if (
            self._engine is None
            or not getattr(self._engine, "feature_contract_verified", False)
            or getattr(self._engine, "transformer_impl_version", None) != "2.1.2-t14-r1"
            or not causal.eligible
            or causal.applicability_input is None
        ):
            reason = (
                "RUNTIME_FEATURE_PARITY_CONTAINED"
                if (
                    self._engine is not None
                    and not getattr(self._engine, "feature_contract_verified", False)
                )
                else (
                    causal.abstention_reason
                    or (self._startup_error_code or "RUNTIME_ENGINE_UNAVAILABLE")
                )
            )
            contract = self._build_unavailable_preview_contract(
                item=item,
                causal=causal,
                reason_code=reason,
            )
            inf_ms = round((time.perf_counter() - t0_inf) * 1000.0, 4)
            return ResearchPreviewEvaluation(
                contract=contract,
                snapshot_sha256=causal.snapshot_sha256,
                mode=causal.mode,
                db_retrieval_ms=db_ms,
                inference_ms=inf_ms,
                audit_log_payload={
                    "grievance_id": item.grievance_id,
                    "mode": causal.mode,
                    "availability_status": contract.availability_status,
                    "is_demo": True,
                },
            )

        pred = self._run_research_inference(item=item, actor_id=actor_id, causal=causal)
        inf_ms = round((time.perf_counter() - t0_inf) * 1000.0, 4)
        rd = pred.research_diagnostics
        dec = pred.applicability
        if rd is None or dec.gate_decision_status == "UNAVAILABLE":
            reason = dec.primary_reason_code or "GATE_UNAVAILABLE"
            contract = self._build_unavailable_preview_contract(
                item=item,
                causal=causal,
                reason_code=reason,
            )
            return ResearchPreviewEvaluation(
                contract=contract,
                snapshot_sha256=causal.snapshot_sha256,
                mode=causal.mode,
                db_retrieval_ms=db_ms,
                inference_ms=inf_ms,
                audit_log_payload={
                    "grievance_id": item.grievance_id,
                    "mode": causal.mode,
                    "availability_status": contract.availability_status,
                    "is_demo": True,
                },
            )

        rt_ver, cal_ver, pol_ver, model_ver = self._bundle_versions()
        sup_h: list[int] = []
        unsup_h: list[int] = []
        for h_int in ALL_PREVIEW_HORIZONS_HOURS:
            hk = str(h_int)
            h_dec = dec.horizons.get(hk)
            has_val = rd.cause_specific_survival_probs.get(hk) is not None
            if has_val and h_dec is not None and h_dec.status != "UNSUPPORTED":
                sup_h.append(h_int)
            else:
                unsup_h.append(h_int)

        def _hmap(src: dict[str, float | None] | None) -> dict[str, float | None]:
            return {
                str(h): (None if h in unsup_h or src is None else src.get(str(h)))
                for h in ALL_PREVIEW_HORIZONS_HOURS
            }

        cifs = rd.competing_risk_cif_by_cause
        avail_status: PredictionAvailabilityLiteral = (
            "LIMITED" if dec.gate_decision_status == "LIMITED" else "AVAILABLE"
        )
        intervals_out = {
            lbl: ResearchQuantileInterval(
                interval_label=iv.interval_label,
                nominal_coverage=iv.nominal_coverage,
                available=iv.available,
                lower_hours=iv.lower_hours,
                median_hours=iv.median_hours,
                upper_hours=iv.upper_hours,
                calibrator_method=iv.calibrator_method,
                unavailable_reason=iv.unavailable_reason,
            )
            for lbl, iv in rd.uncertainty_intervals.items()
        }
        iqr = intervals_out.get("p25-p75")
        i80 = intervals_out.get("p10-p90")
        q_avail = bool((iqr and iqr.available) or (i80 and i80.available))
        cs_quantiles = ResearchDurationDistribution(
            available=q_avail,
            distribution_owner=dec.ownership.interval_owner,
            p10_hours=i80.lower_hours if (i80 and i80.available) else None,
            p25_hours=iqr.lower_hours if (iqr and iqr.available) else None,
            p50_hours=(
                iqr.median_hours
                if (iqr and iqr.available)
                else (i80.median_hours if (i80 and i80.available) else None)
            ),
            p75_hours=iqr.upper_hours if (iqr and iqr.available) else None,
            p90_hours=i80.upper_hours if (i80 and i80.available) else None,
            max_horizon_hours=rd.max_supported_horizon_hours,
            unavailable_reason=(
                None
                if q_avail
                else (
                    (iqr.unavailable_reason if iqr else None)
                    or (i80.unavailable_reason if i80 else None)
                    or ",".join(dec.ownership.interval_suppression_reasons)
                    or "QUANTILES_SUPPRESSED_BY_POLICY"
                )
            ),
            experimental_notice=(
                "Counterfactual cause-specific survival quantiles assuming competing exits "
                "are absent; NOT observable closure time."
            ),
        )
        obs_quantiles = ResearchDurationDistribution(
            available=False,
            distribution_owner=dec.ownership.competing_cif_owner,
            max_horizon_hours=rd.max_supported_horizon_hours,
            unavailable_reason="OBSERVABLE_SUBDISTRIBUTION_QUANTILES_NOT_CAL_ESTIMATED",
            experimental_notice=(
                "Observable competing-risk CIF subdistribution quantiles are not separately "
                "estimated; inspect observable cause-specific CIF horizon probabilities."
            ),
        )

        contract = ResearchPreviewContract(
            grievance_id=item.grievance_id,
            case_version=causal.case_version,
            observation_at=causal.observation_at_utc,
            prediction_mode=causal.mode,
            availability_status=avail_status,
            authorized_for_operational_use=False,
            is_demo_record=item.is_demo,
            supported_domain=dec.supported_domain and not item.is_restricted,
            provenance=ResearchProvenanceSpec(
                demo_provenance_tag=item.demo_provenance,
                fallback_origin=rd.provenance.fallback_origin,
                stratum_key=rd.provenance.stratum_key,
                stratum_level=rd.provenance.stratum_level,
                stratum_n_train=rd.provenance.stratum_n_train,
            ),
            reason_codes=list(dec.reason_codes),
            caution_codes=list(dec.caution_flags),
            supported_horizons_hours=sup_h,
            unsupported_horizons_hours=unsup_h,
            max_supported_horizon_hours=rd.max_supported_horizon_hours,
            model_version=model_ver,
            runtime_version=rt_ver,
            calibrator_version=cal_ver,
            applicability_policy_version=pol_ver,
            bundle_sha256=self._bundle_sha256,
            model_ownership=ResearchModelOwnershipSpec(
                prediction_source=dec.ownership.prediction_source,
                survival_curve_owner=dec.ownership.survival_curve_owner,
                survival_calibrator_method=dec.ownership.survival_calibrator_method,
                competing_cif_owner=dec.ownership.competing_cif_owner,
                interval_owner=dec.ownership.interval_owner,
                interval_calibrator_method=dec.ownership.interval_calibrator_method,
                interval_suppression_reasons=list(dec.ownership.interval_suppression_reasons),
                use_empirical_fallback_only=dec.ownership.use_empirical_fallback_only,
            ),
            cause_specific_survival_probs=_hmap(rd.cause_specific_survival_probs),
            overall_event_free_survival=_hmap(rd.competing_risk_overall_survival),
            substantive_resolution_cif=_hmap(cifs.get("SUBSTANTIVE_VERIFIED_RESOLUTION")),
            duplicate_closure_cif=_hmap(cifs.get("DUPLICATE_CLOSURE")),
            withdrawal_cif=_hmap(cifs.get("CITIZEN_WITHDRAWAL")),
            transfer_cif=_hmap(cifs.get("JURISDICTION_TRANSFER")),
            cause_specific_quantiles=cs_quantiles,
            observable_cif_quantiles=obs_quantiles,
            uncertainty_intervals=intervals_out,
            synthetic_aalen_johansen_cif=(
                _hmap(rd.empirical_aj_cif_substantive)
                if rd.empirical_aj_cif_substantive
                else None
            ),
            sla_breach_probability=None,
            statutory_sla_breach_prediction="UNIMPLEMENTED",
            estimand_notice=rd.estimand_notice,
        )
        return ResearchPreviewEvaluation(
            contract=contract,
            snapshot_sha256=causal.snapshot_sha256,
            mode=causal.mode,
            db_retrieval_ms=db_ms,
            inference_ms=inf_ms,
            audit_log_payload={
                "grievance_id": item.grievance_id,
                "mode": causal.mode,
                "availability_status": contract.availability_status,
                "supported_horizons": sup_h,
                "is_demo": True,
            },
        )
