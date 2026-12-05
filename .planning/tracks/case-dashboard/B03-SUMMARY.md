# B03 Checkpoint Summary — Evidence Management, Authorized Media and OCR Foundation

**Branch:** `feature/case-dashboard`
**Baseline Commit:** `2fa856e10891695f61852514c1a63689b2d72f6b` (CI Run #14 `47492092384` `success`)
**B03 Status:** **Shared Contract Approval Checkpoint Reached (Isolated Backend Security/Storage/OCR Interfaces & Frontend Panel Built; Shared Contracts Preserved Untouched)**

---

## 1. Collaboration Boundary & Shared Contract Preservation

- **Remote Boundaries Verified:** `origin/main` and `origin/feature/admin-dashboard` remain cleanly at `02f4cf7bd2097b56ff6ad4197e7895c1ceb72877` (`v0.1.0-foundation`). `frontend/src/features/admin-dashboard/`, root `AGENTS.md`, `~/Downloads/CIPHER`, `uv.lock`, and `package-lock.json` remain untouched.
- **OpenAPI & Alembic Preserved:** `shared/openapi/openapi.json` stays unchanged at `22` paths (`22` verified routes), and `backend/alembic/` remains cleanly at revision `0004_case_ai_and_priority` (`11` persistent PostgreSQL tables).
- **Shared Contract Proposal Authored:** [.planning/tracks/case-dashboard/B03-SHARED-CONTRACT-PROPOSAL.md](./B03-SHARED-CONTRACT-PROPOSAL.md) proposes:
  - Next Alembic revision `0005_evidence_media_and_ocr` (`26` chars <= `32`-char `alembic_version` cap) adding `evidence_attachments` and `evidence_ocr_records` while reusing existing `audit_logs` and `case_timeline_events`.
  - `+6` additive case-scoped OpenAPI routes (`GET /evidence`, `POST /evidence`, `GET /evidence/{evidence_id}/preview`, `GET /evidence/{evidence_id}/download`, `GET /evidence/{evidence_id}/stream`, `GET /evidence/{evidence_id}/ocr`).
  - Fail-closed quarantine/malware gating, `206 Partial Content` media streaming (solving deferred `CASE-M03-03` original voice playback alongside `M07`), and `PyMuPDF` + local `glm-ocr:latest` boundary rules.

---

## 2. Environment Evaluation (Zero Unsolicited Installs)

- **Malware Scanning (`ClamAV`):** `clamscan` and `clamdscan` are **not** installed locally. Because ClamAV signature databases add significant resident RAM (`~1.2 GB+`), B03 defaults to fail-closed `UnavailableMalwareScannerProvider` (`SCAN_UNAVAILABLE`), keeping all uploads strictly in private quarantine and blocking preview/download/stream release until approved malware scanning is deployed.
- **OCR & Document Text Extraction:** `pymupdf` (`fitz`), `python-magic`, and `pdftotext` are **not** installed (`uv.lock` preserved untouched). Local `/opt/homebrew/bin/ollama` is present with `glm-ocr:latest` (`2.7 GB`) and `mosaic-glm-ocr:native-bf16-10-9-3` (`2.2 GB`). B03 defaults to `UnavailableOcrProvider` (`UNAVAILABLE` for documents/images, `UNSUPPORTED` for audio/video) pending approval to install `pymupdf` and wire `glm-ocr:latest`.

---

## 3. Isolated Backend Interfaces Built & Tested

- **`backend/app/schemas/evidence.py`:** Strict Pydantic v2 DTOs (`ConfigDict(extra="forbid")`), `EvidenceMetadataResponse`, `EvidenceInventoryResponse`, `EvidenceOcrResponse`, `EvidenceAccessEventItem`, `EvidenceAccessHistoryResponse`; enforces opaque `storage_reference_id`, `64`-hex SHA-256 checksums, unsafe markup guards, non-`CLEAN` / quarantined items cannot expose `AVAILABLE` URLs, and unavailable OCR cannot fabricate text or confidence scores.
- **`backend/app/services/evidence_storage.py`:** `EvidenceStorageProvider` `Protocol` and `LocalPrivateEvidenceStorageProvider`:
  - Rejects `frontend/`, `public/`, `dist/`, and `static/` storage roots and enforces traversal checks on opaque IDs.
  - Streams upload chunks into `quarantine/*.part` with bounded max-size enforcement, incremental SHA-256 digest calculation, and automatic `.part` cleanup on empty/oversized/failed transfers.
  - Performs no-overwrite `promote_to_immutable` re-hashing + `0o440` file permissions and `resolve_http_byte_range` (`206 Partial Content` / `416 Range Not Satisfiable`) byte slicing.
- **`backend/app/services/evidence_security.py`:**
  - Magic-byte signature verification (`PDF`, `PNG`, `JPEG`, `WEBP`, `WAV`, `OGG`, `MP3`, `MP4`, `M4A`, `WEBM`, valid UTF-8 text) rejecting PE/ELF/Mach-O binaries, `#!` shebangs, HTML/SVG/JS scripts, MIME-vs-magic mismatches, and unsafe/traversal filenames.
  - `MalwareScannerProvider` (`UnavailableMalwareScannerProvider` fail-closed default), `authorize_evidence_upload`, `authorize_evidence_access` (case scope, cross-grievance `404`, sensitive/restricted clearance `403`, blocks quarantined/non-`CLEAN` access `423`), and hardened `build_evidence_response_headers` (`X-Content-Type-Options: nosniff`, `Content-Security-Policy: default-src 'none'; sandbox`, `Cache-Control: no-store, private`).
- **`backend/app/services/ocr_provider.py`:** `OcrProvider` `Protocol`, `UnavailableOcrProvider` default, external OCR transmission gate (`CIPHER_EXTERNAL_OCR_ENABLED=false` default + hard block on `is_restricted` / `contains_sensitive_pii`), and `safe_extract_ocr` blocking XSS payloads, forged `OFFICER_VERIFIED`, and `VERIFIED_REAL` on demonstration grievances.

---

## 4. Isolated Frontend Components & Live Verification

- **`frontend/src/features/case-dashboard/components/evidenceContracts.ts`:** Pure TypeScript evidence contracts, runtime validators (`validateEvidenceInventoryPayload`, `validateEvidenceOcrPayload`), upload preflight (`validateUploadPreflight`, `10 MiB` max + extension allowlist), and fallback builder (`buildUnavailableEvidenceInventory`) that strip preview/download/stream URLs and force `PENDING_SCAN` / `SCAN_BLOCKED` if non-`CLEAN` or quarantined items arrive.
- **`frontend/src/features/case-dashboard/components/EvidenceManagementPanel.tsx` & `CaseTabPanels.tsx`:** Reuses `InformationCard`, `KeyValueList`, `EvidenceFileCard`, `UnavailableState`, `EmptyState`, `ErrorState`, `LoadingSkeleton`, and `Button` inside `Evidence & Location`, preserving `M08` `Location & Jurisdiction Context` cleanly.
  - Surfaces honest `"Awaiting Contract"` pipeline state, `"3 recorded at intake (metadata awaiting vault sync)"`, `"Original Voice Recording (M03-03)"` deferred notice, fail-closed scan policy, blocked non-`CLEAN` previews, `<audio>`/`<video>` controls solely for `CLEAN` streams, `"Untrusted OCR Output"`, access history, and read-only upload guard (`"Read-only roles cannot upload evidence attachments."`).
- **Live Browser Verification:** Verified live against Vite (`5173`) + FastAPI (`8010`) + PostgreSQL (`5433`) on desktop (`1440x900`) & mobile (`390x844`) across `DEV_FIN_FRAUD_OFFICER`, `DEV_WOMEN_SAFETY_OFFICER` (`CIP-DEMO-2026-0084`), and `DEV_READONLY_AUDITOR` with zero horizontal page overflow, zero console/page errors, and zero unexpected HTTP `>= 400` responses.

---

## 5. Reconciled Requirement Inventory (`142` Total)

- **`CASE-M07` (`7`):** `0` Implemented, `6` Partially Implemented (`M07-01..04,06,07` isolated backend interfaces, security validation, Range resolver & UI panel built; awaiting `0005` routes & ClamAV), `1` Foundation Available (`M07-05` OCR provider interface & safety guards built; awaiting `PyMuPDF`/`glm-ocr:latest` & routes), `0` Placeholder.
- **`CASE-M03-03` (`1` Placeholder retained):** Media playback UI & HTTP `Range` byte resolver ready; awaits shared `/evidence/.../stream` route & citizen recording persistence.
- **Approved Totals (`142`):** **`37` Implemented**, **`35` Partially Implemented**, **`8` Foundation Available**, **`8` Placeholder**, **`54` Not Implemented**.
