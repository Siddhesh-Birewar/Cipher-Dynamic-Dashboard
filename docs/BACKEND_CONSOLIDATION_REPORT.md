# Backend Consolidation Report — CIPHER B10-A

- **Branch:** `feature/b10a-backend-consolidation`
- **Base Baseline:** `feature/b09-case-analytics-reports` (`2c099441bc31f85e591b5a79d96d22e79beda087`, `CIPHER CI` `48048061182` `success`)
- **Database Engine:** PostgreSQL `16.16` | **Alembic Head:** `0010_case_comm_timeline_audit` (`30` application tables + `alembic_version`)
- **OpenAPI Surface:** `69` paths / `72` operations

## 1. Cross-Module Defects Diagnosed & Resolved
| # | Module(s) | Confirmed Defect | Exact Resolution Implemented | Verification |
|---|---|---|---|---|
| 1 | `analytics_service.py` | `RISK_EMERGENCY_PRIORITY` compared `item.priority` against `"EMERGENCY"`, `"CRITICAL"`, `"HIGH"`, missing canonical `PriorityLiteral` `"P1"`/`"P2"` when `is_emergency=False`; stage duration labels mapped non-canonical `"UNDER_REVIEW"`/`"PENDING_INFO"`. | Aligned `RISK_EMERGENCY_PRIORITY` to `"P1"` (`CRITICAL`), `"P2"` (`HIGH`), `"P3"`/`"P4"` (`LOW`), and aligned `_compute_investigation_time` `stage_labels` to `KnownStatusLiteral` (`SUBMITTED`, `TRIAGE`, `IN_REVIEW`, `CLARIFICATION_REQUESTED`, `ASSIGNED`, `ESCALATED`, `RESOLVED`, `REOPENED`, `CLOSED`). | `test_b10a_consolidation_fixes_unit_and_single_pass_orchestration` |
| 2 | `analytics_service.py` + `report_service.py` | `CaseReportService._build_redacted_report` called `analytics_service.get_case_analytics(...)` and then re-fetched `sla`, `workflow`, `communications`, `evidence`, and `location` redundantly. | Extracted `CaseAnalyticsService.compute_case_analytics_with_context(...)` returning `(analytics, sla_resp, workflow_resp, comm_resp, evidence_resp, location_resp)` cleanly so reports reuse single-pass payloads. | Spy assertions (`call_count == 1`) in `test_b10a_consolidation_lifecycle_and_postgres.py` |
| 3 | `workflow.py`, `workflow_service.py`, `CaseWorkflowWorkspacePanel.tsx` | Stale B07 boundary notice claimed `NOT_DELIVERED_PENDING_B08` unconditionally even though B08 communication dispatch (`B08_COMMUNICATION_LINKED`) is live. | Dynamically emit `B08_COMMUNICATION_LINKED` boundary description when `self._communication_service is not None`, preserving fallback notice otherwise, and updated UI section label. | Synced `openapi.json` / `types.generated.ts` + UI + pytest |
| 4 | `grievance_repo.py` + `postgres_grievance_repo.py` | `update_status` updated `first_resolved_at` / `verified_closed_at` / `reopened_at` without synchronizing `GrievanceModel.sla_state`, leaving terminal cases non-`COMPLETED` until SLA recomputation. | Set `sla_state = "COMPLETED"` on `RESOLVED`/`CLOSED` and reset `"COMPLETED" -> "ON_TRACK"` on `REOPENED` atomically in both in-memory and PostgreSQL `update_status`. | Memory + PostgreSQL 16 lifecycle assertions in `test_b10a_consolidation_lifecycle_and_postgres.py` |
| 5 | `case_historical_duplicate_service.py` | `get_duplicate_candidates` scanned `self._repo.list_all()` twice per invocation. | Cached `all_cases = self._repo.list_all()` once for both semantic subject lookup and authorized candidate filtering. | `spy_list.call_count == 1` verified in pytest |
| 6 | `frontend/src/shared/api/queryKeys.ts` | `invalidateCrossDashboardCaseQueries` omitted `grievanceEvidence`, `grievanceLocationRoot`, `grievanceHistoricalCasesRoot`, and `grievanceDuplicates`. | Added all 4 prefix/detail keys so cross-dashboard mutations refresh Evidence, Location, Historical Memory, and Duplicates views consistently. | Frontend `typecheck` + `lint` + `73` Vitest tests + `build` |

## 2. Live Infrastructure & Migration Verification
- **ClamAV Scanner (`cipher_clamav_dev`):** Started Docker container `cipher_clamav_dev` (`clamav/clamav-debian:latest`, `127.0.0.1:3310`, status `running healthy`). `tests/test_evidence_persistence_and_api.py` executed all `8/8` tests without skips, including live EICAR malware quarantine/rejection, clean file release, and live Ollama `glm-ocr`.
- **PostgreSQL 16 Fresh Migration & Seed Idempotency:** Tested against clean disposable DB `cipher_b10a_verify`:
  - `alembic upgrade head` -> `0010_case_comm_timeline_audit` (`30` app tables + `alembic_version`)
  - `alembic downgrade base` -> clean empty schema
  - `alembic upgrade head` -> clean restore to `0010`
  - `python -m app.db.seed` (Run 1): `inserted_grievances=12`, `inserted_intake_records=11`; (Run 2): `inserted_grievances=0`, `inserted_intake_records=0` (100% idempotent); `grievance_lifecycle_events` = `24` rows, `0` with `is_training_eligible = true`.

## 3. Bounded PostgreSQL 16 Performance & Query Benchmark
Measured via SQLAlchemy `before_cursor_execute` event listener and `time.perf_counter()` across `5` warm iterations (after `1` warmup) on isolated PostgreSQL 16.16 database `cipher_b10a_bench`:

| Endpoint Measured | HTTP Status | SQL Queries / Req | Median Latency | p95 / Max Latency |
|---|---:|---:|---:|---:|
| `GET /api/v1/grievances/CIP-DEMO-2026-0042/analytics` | `200` | `97` (`97`–`97`) | `65.14 ms` | `73.70 ms` |
| `POST /api/v1/grievances/CIP-DEMO-2026-0042/reports/pdf` | `200` | `118` (`118`–`118`) | `192.16 ms` | `224.22 ms` |
| `GET /api/v1/grievances/CIP-DEMO-2026-0042/timeline/consolidated` | `200` | `10` (`10`–`10`) | `8.33 ms` | `8.79 ms` |
| `GET /api/v1/admin/grievances` | `200` | `2` (`2`–`2`) | `3.63 ms` | `3.99 ms` |
| `GET /api/v1/grievances/{id}/evidence/{eid}/stream` (`Range: bytes=0-255`) | `206` | `5` (`5`–`5`) | `5.46 ms` | `5.55 ms` |
| `GET /api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction/research-preview` | `200` | `8` (`8`–`8`) | `7.72 ms` | `8.05 ms` |

*Note:* Analytics (`97` queries) aggregates across 6 domain stores per request; future read-through optimization is straightforward post-B11 if concurrency scales beyond pilot tiers, while PDF generation (`192.16 ms`) is dominated by `fpdf2`/`uharfbuzz` Devanagari font subsetting rather than DB locks.

## 4. Test & Quality Verification Summary
- **Backend:** `uv lock --check`, `uv run ruff check .` (0 issues), `uv run ruff format --check .` (`118` files formatted), `pytest -v` (`141 passed, 0 failed, 0 skipped` in `18.21s`).
- **ML Runtime (`2.1.2-t14-r1`):** `uv lock --check`, `uv run ruff check .` (0 issues), `uv run ruff format --check .` (`36` files formatted), `pytest -v` (`61 passed, 2 skipped` in `77.52s`; skips strictly for excluded offline local training artifacts `calibrator_v2_1_t10.json` and `applicability_policy_v2_1_t11.json`). `bundle_file_sha256`, `bundle_sha256`, and `release_metadata_sha256` match `scripts/resolution_prediction_release_pin.json`.
- **Frontend:** Chained `format`, `typecheck`, `lint`, `lint:design`, `format:check`, `npm test` (`20` files, `73` tests passed), and `vite build` (`0` errors).
