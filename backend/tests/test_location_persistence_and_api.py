import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.core.config import Settings
from app.core.config_registry import BackendConfigRegistry
from app.core.database import create_database_manager
from app.db.seed import seed_development_data
from app.main import create_app
from app.services.location_service import compute_bounding_box, haversine_distance_meters

REPO_ROOT = Path(__file__).resolve().parents[2]


def _login(client: TestClient, persona_id: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert resp.status_code == 200, resp.text
    csrf_token = resp.json()["csrf_token"]
    assert isinstance(csrf_token, str) and len(csrf_token) > 10
    return csrf_token


def _collect_all_keys(obj: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(str(k))
            keys.update(_collect_all_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            keys.update(_collect_all_keys(item))
    return keys


def test_haversine_accuracy_boundaries_and_antimeridian_wraparound() -> None:
    assert haversine_distance_meters(19.07602, 72.87771, 19.07602, 72.87771) == 0.0

    # 1 degree latitude on WGS84 sphere is ~111.195 km.
    deg_lat_dist = haversine_distance_meters(0.0, 0.0, 1.0, 0.0)
    assert 111_000.0 <= deg_lat_dist <= 111_400.0

    # Antimeridian wraparound (+179.95 to -179.95 at equator is 0.1 deg ~ 11.12 km).
    wrap_dist = haversine_distance_meters(0.0, 179.95, 0.0, -179.95)
    assert 11_000.0 <= wrap_dist <= 11_250.0

    # Polar distance (-90 to +90 is half circumference ~ 20,015 km).
    pole_dist = haversine_distance_meters(-90.0, 0.0, 90.0, 0.0)
    assert 20_000_000.0 <= pole_dist <= 20_030_000.0

    # Bounding box splits across antimeridian and covers all longitudes at high latitude.
    min_lat, max_lat, lon_ranges = compute_bounding_box(0.0, 179.95, 20_000.0)
    assert min_lat < 0.0 < max_lat
    assert len(lon_ranges) == 2

    _, hi_max_lat, hi_ranges = compute_bounding_box(89.95, 45.0, 20_000.0)
    assert hi_max_lat == 90.0
    assert hi_ranges == [(-180.0, 180.0)]


def test_location_api_privacy_redaction_cross_jurisdiction_filters_and_recurrence(
    client: TestClient,
) -> None:
    # Unauthenticated request rejected.
    unauth = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/location")
    assert unauth.status_code == 401

    # Standard officer (no sensitive clearance): exact coords and street address NEVER leaked!
    _login(client, "DEV_CYBER_ADMIN")
    res = client.get(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location",
        params={"radius_meters": 5000, "time_window_days": 30},
    )
    assert res.status_code == 200
    assert "no-store" in res.headers["cache-control"]
    body = res.json()

    # Zero hidden restricted count anywhere in response JSON.
    assert "suppressed_restricted_count" not in _collect_all_keys(body)
    assert body["external_geocoding_enabled"] is False
    assert body["external_map_tiles_enabled"] is False

    # Exact coords and street address redacted to coarse grid for non-clearance actor.
    assert body["location_summary"]["precise_location_label"] is None
    assert body["location_summary"]["complainant_location_note"] is None
    assert body["coordinates"]["precision"] == "COARSE_GRID"
    assert body["coordinates"]["coordinates_visibility"] == "COARSE_ONLY"
    assert body["coordinates"]["latitude"] == pytest.approx(19.08)
    assert body["coordinates"]["longitude"] == pytest.approx(72.88)

    # Restricted case CIP-DEMO-2026-0084 (~150m away) MUST NEVER appear in nearby items!
    nearby_ids = {item["grievance_id"] for item in body["nearby_incidents"]["items"]}
    assert "CIP-DEMO-2026-0084" not in nearby_ids
    assert {"CIP-DEMO-2026-0043", "CIP-DEMO-2026-0051", "CIP-DEMO-2026-0060"}.issubset(
        nearby_ids
    )
    # Cross-jurisdiction DIST-02 case 0078 must NOT leak to DIST-01-scoped DEV_CYBER_ADMIN.
    assert "CIP-DEMO-2026-0078" not in nearby_ids

    # Approximate uncertainty match is flagged explicitly.
    approx_match = next(
        i
        for i in body["nearby_incidents"]["items"]
        if i["grievance_id"] == "CIP-DEMO-2026-0043"
    )
    assert approx_match["is_uncertain_distance_match"] is True
    assert "Approximate geometry" in (approx_match["uncertainty_note"] or "")

    # Descriptive recurrence pattern observed (excluding current case!).
    assert body["recurrence"]["status"] == "RECURRENT_LOCATION_PATTERN"
    assert body["recurrence"]["matched_incident_count"] == len(nearby_ids)
    assert body["recurrence"]["requires_human_confirmation"] is True
    assert body["recurrence"]["never_auto_escalates"] is True

    # Narrow category_filter drops matched count below threshold -> NONE_DETECTED.
    cat_res = client.get(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location",
        params={"radius_meters": 5000, "category_filter": "CYBER_FINANCIAL_FRAUD"},
    )
    assert cat_res.status_code == 200
    cat_body = cat_res.json()
    assert {i["grievance_id"] for i in cat_body["nearby_incidents"]["items"]} == {
        "CIP-DEMO-2026-0043"
    }
    assert cat_body["recurrence"]["status"] == "NONE_DETECTED"

    # Wider time window (90d) includes older resolved case CIP-DEMO-2026-0071 (-45 days).
    win_res = client.get(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location",
        params={"radius_meters": 5000, "time_window_days": 90},
    )
    assert "CIP-DEMO-2026-0071" in {
        i["grievance_id"] for i in win_res.json()["nearby_incidents"]["items"]
    }

    # Restricted case access returns 404 masking to unauthorized personas.
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0084/location").status_code == 404


def test_cross_jurisdiction_online_only_missing_coords_and_time_basis(
    client: TestClient,
) -> None:
    _login(client, "DEV_FIN_FRAUD_OFFICER")

    # Radius 5 km omits DIST-02 CIP-DEMO-2026-0078 (~19 km away); 25 km includes it!
    near_5 = client.get(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location",
        params={"radius_meters": 5000},
    ).json()
    assert "CIP-DEMO-2026-0078" not in {
        i["grievance_id"] for i in near_5["nearby_incidents"]["items"]
    }

    near_25 = client.get(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location",
        params={"radius_meters": 25000},
    ).json()
    assert "CIP-DEMO-2026-0078" in {
        i["grievance_id"] for i in near_25["nearby_incidents"]["items"]
    }

    # Online-only incident CIP-DEMO-2026-0065 and missing CIP-DEMO-2026-0115.
    _login(client, "DEV_CYBER_ADMIN")
    online_body = client.get("/api/v1/grievances/CIP-DEMO-2026-0065/location").json()
    assert online_body["availability_status"] == "UNAVAILABLE"
    assert online_body["location_summary"]["is_online_only"] is True
    assert online_body["coordinates"]["map_eligible"] is False
    assert online_body["recurrence"]["status"] == "INSUFFICIENT_DATA"

    _login(client, "DEV_GENERAL_ADMIN")
    missing_body = client.get(
        "/api/v1/grievances/CIP-DEMO-2026-0115/location",
        params={"time_basis": "INCIDENT_OCCURRED_AT"},
    ).json()
    assert missing_body["availability_status"] == "UNAVAILABLE"
    assert missing_body["location_summary"]["incident_occurred_at"] is None
    assert missing_body["location_summary"]["registered_at"] is not None
    assert missing_body["recurrence"]["status"] == "INSUFFICIENT_DATA"


def test_cleared_actor_exact_projection_location_mutation_authz_and_stale_review(
    client: TestClient,
) -> None:
    # Generic can_update_status=True WITHOUT can_edit_location MUST get 403 on PATCH.
    csrf_fin = _login(client, "DEV_FIN_FRAUD_OFFICER")
    forbidden_edit = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location",
        headers={"X-CSRF-Token": csrf_fin},
        json={
            "reported_location_label": "Attempted Bypass",
            "is_online_only": False,
            "latitude": 19.076,
            "longitude": 72.877,
            "coordinate_precision": "EXACT_POINT",
            "verification_status": "OFFICER_VERIFIED",
            "location_source": "OFFICER_VERIFIED",
            "coordinate_source": "OFFICER_VERIFIED",
            "reason": "Generic investigator should not edit coordinates.",
            "expected_version": 1,
        },
    )
    assert forbidden_edit.status_code == 403
    assert forbidden_edit.json()["error"]["code"] == "FORBIDDEN_LOCATION_MUTATION"

    # 2. Read-only auditor blocked from both location edit and recurrence review (403).
    csrf_ro = _login(client, "DEV_READONLY_AUDITOR")
    ro_review = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location/recurrence-review",
        headers={"X-CSRF-Token": csrf_ro},
        json={
            "decision": "CONFIRMED_HOTSPOT",
            "assessment_id": "loc_asm_placeholder",
            "assessment_fingerprint": "0" * 32,
            "source_location_version": 1,
            "radius_meters": 5000,
            "time_window_days": 30,
            "time_basis": "INCIDENT_OCCURRED_AT",
            "reason": "Auditor cannot mutate recurrence review.",
        },
    )
    assert ro_review.status_code == 403

    # Cleared Women Safety officer DOES receive exact coords in WOMEN_SAFETY.
    _login(client, "DEV_WOMEN_SAFETY_OFFICER")
    ws_body = client.get("/api/v1/grievances/CIP-DEMO-2026-0084/location").json()
    assert ws_body["coordinates"]["coordinates_visibility"] == "VISIBLE"
    assert ws_body["coordinates"]["latitude"] == pytest.approx(19.07720)
    assert ws_body["location_summary"]["precise_location_label"] is not None
    # Even cleared WS officer keeps restricted cross-case lookup isolated.
    assert ws_body["nearby_incidents"]["access_status"] == "RESTRICTED_REDACTION"

    # Authorized officer (DEV_CYBER_ADMIN) records review & verifies non-escalation,
    # rejects stale version, updates location, and preserves original narrative.
    csrf_cyber = _login(client, "DEV_CYBER_ADMIN")
    intake_before = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/intake").json()
    detail_before = client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()
    loc_before = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/location").json()

    # Validation: geocoder coordinate source cannot self-verify as OFFICER_VERIFIED.
    bad_geocode = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location",
        headers={"X-CSRF-Token": csrf_cyber},
        json={
            "reported_location_label": "District-01 · Sector 7",
            "is_online_only": False,
            "latitude": 19.07602,
            "longitude": 72.87771,
            "coordinate_precision": "APPROXIMATE_LOCALITY",
            "location_source": "GEOCODER_VERIFIED",
            "coordinate_source": "GEOCODER_VERIFIED",
            "verification_status": "OFFICER_VERIFIED",
            "reason": "Geocoder should not auto-verify incident.",
            "expected_version": loc_before["record_version"],
        },
    )
    assert bad_geocode.status_code == 400

    # Single coordinate without pair -> 422 Pydantic validation error.
    half_coord = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location",
        headers={"X-CSRF-Token": csrf_cyber},
        json={
            "reported_location_label": "District-01 · Sector 7",
            "latitude": 19.076,
            "coordinate_precision": "APPROXIMATE_LOCALITY",
            "reason": "Missing longitude should reject cleanly.",
            "expected_version": loc_before["record_version"],
        },
    )
    assert half_coord.status_code == 422

    # Valid recurrence confirmation does NOT change priority or status (never auto-escalates).
    rev_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location/recurrence-review",
        headers={"X-CSRF-Token": csrf_cyber},
        json={
            "decision": "CONFIRMED_HOTSPOT",
            "assessment_id": loc_before["recurrence"]["assessment_id"],
            "assessment_fingerprint": loc_before["recurrence"]["assessment_fingerprint"],
            "source_location_version": loc_before["record_version"],
            "radius_meters": loc_before["recurrence"]["radius_meters"],
            "time_window_days": loc_before["recurrence"]["time_window_days"],
            "time_basis": loc_before["recurrence"]["time_basis"],
            "category_filter": loc_before["recurrence"]["category_filter"],
            "reason": "Verified three distinct physical ATM complaints in Sector 7 corridor.",
        },
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["location"]["recurrence"]["status"] == "CONFIRMED_HOTSPOT"
    detail_after_rev = client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()
    assert detail_after_rev["status"] == detail_before["status"]
    assert detail_after_rev["priority"] == detail_before["priority"]

    # Stale assessment review rejected with 409.
    stale_rev = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location/recurrence-review",
        headers={"X-CSRF-Token": csrf_cyber},
        json={
            "decision": "DISMISSED_COINCIDENCE",
            "assessment_id": "loc_asm_stale_id",
            "assessment_fingerprint": "f" * 64,
            "source_location_version": loc_before["record_version"],
            "radius_meters": 5000,
            "time_window_days": 30,
            "time_basis": "INCIDENT_OCCURRED_AT",
            "reason": "Testing stale rejection.",
        },
    )
    assert stale_rev.status_code == 409
    assert stale_rev.json()["error"]["code"] == "STALE_RECURRENCE_ASSESSMENT"

    # Authorized PATCH /location bumps record_version and marks old review stale.
    upd = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location",
        headers={"X-CSRF-Token": csrf_cyber},
        json={
            "reported_location_label": "District-01 · Sector 7 Arcade (Verified)",
            "is_online_only": False,
            "latitude": 19.07610,
            "longitude": 72.87780,
            "coordinate_precision": "APPROXIMATE_LOCALITY",
            "accuracy_radius_meters": 120.0,
            "location_source": "OFFICER_VERIFIED",
            "coordinate_source": "OFFICER_VERIFIED",
            "verification_status": "OFFICER_VERIFIED",
            "reason": "Officer field verification refined Sector 7 coordinates.",
            "expected_version": loc_before["record_version"],
        },
    )
    assert upd.status_code == 200
    upd_loc = upd.json()["location"]
    assert upd_loc["record_version"] == loc_before["record_version"] + 1
    assert upd_loc["recurrence"]["stale_review"] is True
    assert upd_loc["recurrence"]["officer_review_status"] == "NOT_REVIEWED"

    # Stale PATCH version -> 409 conflict.
    conflict = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/location",
        headers={"X-CSRF-Token": csrf_cyber},
        json={
            "reported_location_label": "Stale Write",
            "is_online_only": False,
            "coordinate_precision": "UNAVAILABLE",
            "reason": "Stale version must conflict.",
            "expected_version": loc_before["record_version"],
        },
    )
    assert conflict.status_code == 409

    # Original citizen complaint remains 100% immutable!
    intake_after = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/intake").json()
    assert intake_after["original_complaint_text"] == intake_before["original_complaint_text"]

    # Existing administrator queue endpoint preserves GrievanceListItem cleanly.
    queue = client.get("/api/v1/grievances").json()
    assert queue["items"]
    assert "case_reference" in queue["items"][0]


def test_openapi_schema_sync_includes_b04_location_contracts() -> None:
    spec_path = REPO_ROOT / "shared" / "openapi" / "openapi.json"
    saved_spec = json.loads(spec_path.read_text(encoding="utf-8"))
    app = create_app(
        Settings(
            env="test",
            auth_mode="development",
            persistence_mode="memory",
        )
    )
    live_spec = app.openapi()

    expected_b04_paths = {
        "/api/v1/grievances/{grievance_id}/location",
        "/api/v1/grievances/{grievance_id}/location/recurrence-review",
    }
    assert expected_b04_paths.issubset(saved_spec["paths"].keys())
    assert len(saved_spec["paths"]) >= 31
    assert set(live_spec["paths"].keys()) == set(saved_spec["paths"].keys())


def test_postgres_b04_location_persistence_and_migration() -> None:
    integration_url = os.environ.get("CIPHER_INTEGRATION_DATABASE_URL")
    if not integration_url:
        pytest.skip(
            "Set CIPHER_INTEGRATION_DATABASE_URL to verify PostgreSQL B04 persistence."
        )

    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="postgres",
        database_url=integration_url,
    )
    db_manager = create_database_manager(settings)
    try:
        tables = set(inspect(db_manager.engine).get_table_names())
        assert "case_location_records" in tables
        assert "location_recurrence_reviews" in tables
        app_tables = {t for t in tables if t != "alembic_version"}
        assert len(app_tables) == 20

        registry = BackendConfigRegistry(settings.shared_configs_dir)
        seed_development_data(settings=settings, db_manager=db_manager, registry=registry)

        app = create_app(settings)
        with TestClient(app) as pg_client:
            csrf = _login(pg_client, "DEV_CYBER_ADMIN")
            loc = pg_client.get("/api/v1/grievances/CIP-DEMO-2026-0042/location").json()
            assert loc["availability_status"] == "AVAILABLE"
            assert loc["data_provenance"] == "DEMONSTRATION"
            assert "suppressed_restricted_count" not in _collect_all_keys(loc)
            # Confirm DB roundtrip works cleanly via API without side-channel leaks.
            assert loc["recurrence"]["matched_incident_count"] >= 3
            _ = csrf
    finally:
        db_manager.dispose()
