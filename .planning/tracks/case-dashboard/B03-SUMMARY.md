# B03 Completion Summary — Persistent Evidence, Secure Media and Local OCR

**Branch:** `feature/case-dashboard`
**Checkpoint Baseline:** `a75b9fb5c5ca7462856d864cd0664c805d2c80e3` (CI Run #15 `47501320290` `success`)
**B03 Final Status:** **COMPLETE (`M07-01..07` Implemented End-to-End; `M03-03` Audio Streaming Infrastructure Implemented, Marked Partial Pending Stored Citizen Audio Submissions)**

---

## 1. Collaboration Boundary, OpenAPI & Migration Verification

- **Collaboration Check:** Confirmed `origin/main` and `origin/feature/admin-dashboard` remain cleanly at `02f4cf7bd2097b56ff6ad4197e7895c1ceb72877` (`v0.1.0-foundation`), with `frontend/src/features/admin-dashboard/` unmodified (`0` diff).
- **Alembic Revision (`0005_evidence_media_and_ocr`):** Follows `0004_case_ai_and_priority` (`26` chars within `alembic_version.version_num` `VARCHAR(32)`), promoting `evidence_attachments` and `evidence_ocr_records` (`13` persistent PostgreSQL tables total) while reusing existing `audit_logs` and `case_timeline_events`.
- **Relational & Retention Safeguards:**
  - `evidence_attachments.grievance_id` uses `ON DELETE RESTRICT` so normal grievance deletes cannot accidentally destroy evidence metadata or orphan binary objects.
  - `evidence_ocr_records` enforces composite FK `(grievance_id, evidence_id) -> evidence_attachments(grievance_id, evidence_id)` `ON DELETE RESTRICT`, partial unique index `ux_evidence_ocr_active`, `is_untrusted_text IS TRUE`, and immutable versioning (`extraction_version`).
  - `retention_policy_code`, `retention_hold_until`, and `legal_hold_active` remain isolated from destructive deletions pending `PROP-07`; legal chain-of-custody certification is **not** claimed.
- **OpenAPI & TypeScript Sync (`28` Paths):** Preserved all `22` existing OpenAPI paths and `GrievanceListItem` admin compatibility, adding `6` unique case-scoped paths (`8` HTTP operations including `POST .../rescan` & `POST .../ocr`) and regenerating `shared/openapi/openapi.json` + `frontend/src/shared/api/types.generated.ts`.

---

## 2. Licensing & Dependency Evaluation

- **Rejected `PyMuPDF` (`AGPL-3.0` / Commercial):** Excluded copyleft `AGPL-3.0` to avoid network source-disclosure obligations.
- **Added Permissive Packages (`uv.lock` locked cleanly):**
  - `pypdf==7.2.0` (`BSD-3-Clause`): Native PDF text extraction (`NATIVE_PDF_TEXT`) & page structure validation.
  - `pypdfium2==5.15.2` (`BSD-3-Clause` / `Apache-2.0`): Bounded rasterization of scanned PDF pages (`SCANNED_DOCUMENT_OCR`).
  - `pillow==13.0.0` (`MIT-CMU`): Safe image verification, decompression-bomb pixel caps (`Image.MAX_IMAGE_PIXELS`), and downscaled PNG normalization.
  - `python-multipart==0.0.34` (`Apache-2.0`): Bounded multipart upload parsing.

---

## 3. Storage, Upload Policy, Malware Scanning & Media Streaming

- **Supported Formats & Size Policy (`CIPHER_MAX_EVIDENCE_UPLOAD_BYTES = 10 MiB` default):**
  - Documents: `.pdf` (`application/pdf`, rejecting `/JavaScript`/`/JS`/`/OpenAction`/`/AA`/`/Launch`/`/RichMedia`), `.txt`/`.log`/`.csv` (strict incremental UTF-8, zero NUL/XSS markup).
  - Images: `.png`, `.jpg`/`.jpeg`, `.webp` (verified via magic bytes + Pillow decode & max `16,000,000` pixels).
  - Audio & Video: `.wav`, `.ogg`, `.mp3`, `.mp4`, `.m4a`, `.webm` (magic bytes + minimum header structure). Executables (PE/ELF/Mach-O/shebang), HTML/SVG, traversal filenames, and symlinks are blocked.
- **Quarantine, Atomic Promotion & Recovery:** Streaming writes go to `<private_root>/quarantine/<q_id>.part` outside web/static roots, promote with SHA-256 re-verification and `0o440` permissions into `<private_root>/objects/obj_<evidence_id>`, deduplicate exact SHA-256 upload retries per grievance, perform compensating rollback cleanup if PostgreSQL commit fails right after promotion, mark `MISSING_STORAGE_OBJECT` / `SCAN_BLOCKED` on missing files or checksum mismatches, clean orphan `.part` temp files via `reconcile_orphan_quarantine`, and keep `grievances.evidence_count` equal to non-rejected `evidence_attachments` count.
- **Storage Configuration & Backup Limitation:** Set `CIPHER_EVIDENCE_STORAGE_DIR` to an external/persistent directory outside web roots in production (`./evidence` default is gitignored). Backups must snapshot PostgreSQL **and** `CIPHER_EVIDENCE_STORAGE_DIR/objects` (plus `quarantine`) together.
- **Isolated ClamAV Docker Profile (`docker-compose.yml`):**
  - Start isolated scanner on demand: `POSTGRES_PORT=5433 docker compose --profile security up -d --no-deps clamav`
  - Stop when idle to reclaim RAM: `docker compose --profile security stop clamav`
  - `ClamdMalwareScannerProvider` streams via TCP `zINSTREAM\0` (zero shell commands), recording `ClamAV 1.5.5` + signature definitions (`28197`). When stopped, `UnavailableMalwareScannerProvider` fails closed (`SCAN_UNAVAILABLE`), holding uploads in quarantine (`423` on access). Verified live with harmless EICAR test string (`INFECTED` rejected, count un-incremented) and benign files (`CLEAN` promoted).
- **Authenticated Preview & HTTP Range Playback:** `/content` & `/stream` enforce `authorize_evidence_access` on every request, SHA-256 check, `X-Content-Type-Options: nosniff`, `Content-Security-Policy: default-src 'none'; sandbox`, `no-store, private`, sanitized `Content-Disposition`, and `200`/`206`/`416` byte ranges. Officer audio uploads always set `is_original_citizen_media=False`.

---

## 4. Local PDF & Ollama GLM-OCR Integration

- **Capabilities & Compatibility Verification:** Tested local `/opt/homebrew/bin/ollama` (`0.24.0`): already-installed `glm-ocr:latest` explicitly declares `requires 0.30.0` (failing with `blk.0.attn_output.weight` tensor shape mismatch on `0.24.0`), whereas already-installed `mosaic-glm-ocr:native-bf16-10-9-3` (`1.1B`, `requires 0.15.5`, vision+completion) runs cleanly without downloading any new model.
- **Provider Behavior:** `LocalPdfAndOllamaOcrProvider` prefers `pypdf` (`NATIVE_PDF_TEXT`) first, falls back to bounded `pypdfium2` + local GLM-OCR (`SCANNED_DOCUMENT_OCR` / `IMAGE_OCR`) using `glm-ocr:latest` with automatic local fallback to `mosaic-glm-ocr:native-bf16-10-9-3` if already present, enforces `ocr_max_pages=5`, `ocr_max_render_dim=1600`, `ocr_max_image_pixels=16_000_000`, `ocr_max_output_chars=24_000`, `ocr_timeout_seconds=45.0`, `BoundedSemaphore(2)` concurrency cap, and `external_ocr_authorized=False` default. `GET .../ocr` stays strictly read-only; `POST .../ocr` runs explicit bounded extraction, stores versioned `UNVERIFIED` untrusted text, never fabricates confidence (`None` / `UNAVAILABLE`), and rejects XSS.

---

## 5. Verification, Requirement Reconciliation & Troubleshooting

- **Backend (`backend/`):** `74 passed` (Pytest against PostgreSQL `0005` schema, live ClamAV EICAR/CLEAN scans, live local Ollama PNG + scanned PDF OCR, Range `206`/`416`, tamper detection, DB rollback compensation, RBAC/ABAC).
- **Frontend (`frontend/`):** `43 passed` across `11` Vitest files, `tsc`, `eslint`, `prettier`, and `vite build` clean.
- **Live Browser Verification:** Verified desktop (`1440x900`) and mobile (`390x844`, `0` overflow) real uploads (`demo_bank_receipt.pdf` native PDF extraction, `demo_evidence_photo.png` local GLM-OCR `DEMO EVIDENCE 7742`, `demo_officer_audio.wav` `HTTP 206` `<audio>` streaming), access history, and `DEV_READONLY_AUDITOR` read-only enforcement.
- **Requirement Totals (`142` Approved):** **`44` Implemented** (`CASE-M07-01..07` complete), **`30` Partially Implemented** (`CASE-M03-03` audio infrastructure active awaiting real stored citizen recording), **`7` Foundation Available**, **`7` Placeholder** (`M09`), **`54` Not Implemented**.
- **Troubleshooting Quick Notes:**
  - If `scan_status` shows `SCAN_UNAVAILABLE`: check `docker ps` for `cipher_clamav_dev` (`3310`) or use `Re-run Malware Scan` once running.
  - If `glm-ocr:latest` fails with tensor dim error on `ollama < 0.30.0`: ensure local `mosaic-glm-ocr:native-bf16-10-9-3` is available or upgrade Ollama to `>= 0.30.0`.
  - Cross-grievance `DELETE` on grievances with evidence raises `IntegrityError` (`ON DELETE RESTRICT`) intentionally pending `PROP-07`.
