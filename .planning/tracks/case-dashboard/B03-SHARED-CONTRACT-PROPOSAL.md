# B03 Shared Contract Coordination Proposal (`M07` & `M03-03`)

**Track / Branch:** `feature/case-dashboard` (Checkpoint commit `a75b9fb5c5ca7462856d864cd0664c805d2c80e3`, CI Run `#15` `success`)
**Approval Checkpoint Status:** **AUTHORIZED & IMPLEMENTED** *(Implemented Alembic `0005_evidence_media_and_ocr`, `13` PostgreSQL tables with `ON DELETE RESTRICT` + composite FK, `28` OpenAPI paths / `+8` evidence operations including explicit `POST .../rescan` & `POST .../ocr`, permissive `pypdf` + `pypdfium2` + `pillow` + `python-multipart` deps, isolated ClamAV TCP `3310` profile, and local Ollama GLM-OCR integration.)*

---

## 1. Collaboration Boundary & Migration Availability Verification
- Verified `origin/main` and `origin/feature/admin-dashboard` remain at `02f4cf7bd2097b56ff6ad4197e7895c1ceb72877` (`v0.1.0-foundation`) with zero competing migrations or shared schema changes.
- Verified current Alembic chain ends at `0004_case_ai_and_priority` (`11` persistent PostgreSQL tables).
- Next available Alembic revision (kept within Alembic's `VARCHAR(32)` `version_num` limit): **`0005_evidence_media_and_ocr`** (`down_revision = "0004_case_ai_and_priority"`, `26` chars).

---

## 2. Database Schema Proposal (`0005_evidence_media_and_ocr`)

Following inspection of [docs/database-design.md](../../../docs/database-design.md), only **`2`** new persistent tables are proposed while **reusing existing `audit_logs` and `case_timeline_events`** (zero duplicate audit tables):

1. **`evidence_attachments`**
   - `evidence_id` (`String(64)` PK, server-generated opaque ID e.g. `evd_<14hex>`).
   - `grievance_id` (`String(64)` FK -> `grievances.grievance_id` `ON DELETE CASCADE`).
   - `original_display_filename` (`String(255)`, sanitized printable name; never trusted for disk paths).
   - `declared_mime_type` (`String(120)`), `validated_mime_type` (`String(120)`), `media_kind` (`'document'|'image'|'audio'|'video'`).
   - `size_bytes` (`BigInteger`), `sha256_checksum` (`String(64)` fixed hex digest).
   - `storage_provider_id` (`String(64)`), `opaque_storage_key` (`String(255)` opaque relative key; raw filesystem paths never returned to clients).
   - `quarantine_state` (`'QUARANTINED'|'RELEASED'|'REJECTED'`), `scan_status` (`'PENDING_SCAN'|'SCAN_UNAVAILABLE'|'CLEAN'|'INFECTED'|'SCAN_FAILED'`), `scanner_id` (`String(80)` nullable), `scanner_version` (`String(80)` nullable), `scanned_at` (UTC nullable).
   - `sensitivity_level` (`'STANDARD'|'SENSITIVE_PII'|'RESTRICTED_SAFEGUARDING'`).
   - `is_original_citizen_media` (`Boolean` linking cleanly to B01 `M03-03` citizen voice recordings vs officer-uploaded exhibits).
   - `availability_status` (`'AVAILABLE'|'PENDING_SCAN'|'SCAN_BLOCKED'|'UNAVAILABLE'|'MISSING_STORAGE_OBJECT'|'RESTRICTED_REDACTION'`).
   - `data_provenance` (`'NONE'|'DEMONSTRATION'|'SYNTHETIC'|'VERIFIED_REAL'`), `is_demo` (`Boolean`).
   - `uploaded_by_actor_id` (`String(80)`), `uploaded_by_name` (`String(160)`), `uploaded_at` (UTC), `created_at` (UTC).
   - Retention metadata aligned with pending `PROP-07`: `retention_policy_code` (`String(64)` nullable), `retention_hold_until` (UTC nullable), `archived_at` (UTC nullable). Original citizen/uploaded bytes remain immutable through normal application operations; legal chain-of-custody certification is **not** claimed.

2. **`evidence_ocr_records`**
   - `ocr_record_id` (`String(64)` PK), `evidence_id` (`String(64)` FK -> `evidence_attachments.evidence_id` `ON DELETE CASCADE`, unique latest or versioned per extraction), `grievance_id` (`String(64)` FK -> `grievances.grievance_id` `ON DELETE CASCADE`).
   - `extraction_mode` (`'NATIVE_PDF_TEXT'|'SCANNED_DOCUMENT_OCR'|'IMAGE_OCR'|'UNSUPPORTED_MEDIA'`).
   - `ocr_status` (`'UNAVAILABLE'|'PENDING'|'COMPLETED'|'FAILED'|'UNSUPPORTED'`).
   - `provider_id` (`String(80)` nullable), `provider_version` (`String(80)` nullable).
   - `extracted_text` (`Text` nullable — always marked `is_untrusted_text=True` and stored independently of immutable original evidence bytes).
   - `confidence_score` (`Float` nullable `[0.0, 1.0]`, never fabricated), `confidence_calibration` (`'CALIBRATED'|'UNCALIBRATED'|'UNAVAILABLE'`).
   - `officer_verified_status` (`'UNVERIFIED'|'OFFICER_VERIFIED'` — providers can never set `OFFICER_VERIFIED`).
   - `data_provenance`, `is_demo`, `processed_at` (UTC nullable), `failure_reason` (`Text` nullable), `created_at` (UTC).

---

## 3. Proposed Additive Case-Scoped API Endpoints (`+6` Paths)

Prefer additive case-scoped routes so `GET /api/v1/grievances` (`GrievanceListItem`) and Admin Dashboard views remain 100% backward-compatible:

| Method & Path | Purpose | Security & Headers |
|---|---|---|
| `GET /api/v1/grievances/{grievance_id}/evidence` | List evidence metadata & availability (`EvidenceInventoryResponse`) | Session + `authorize_case_read` (`404`/`403`) + `no-store, private` |
| `POST /api/v1/grievances/{grievance_id}/evidence` | Streaming multipart evidence upload with signature check & quarantine | Session + `X-CSRF-Token` + `authorize_evidence_upload` (`403` on read-only) + `no-store, private` |
| `GET /api/v1/grievances/{grievance_id}/evidence/{evidence_id}/content` | Authenticated preview/download (blocks unscanned/quarantined/infected/restricted) | Session + `authorize_evidence_access` + `X-Content-Type-Options: nosniff` + `Content-Security-Policy: default-src 'none'; sandbox` + sanitized `Content-Disposition` + `no-store, private` |
| `GET /api/v1/grievances/{grievance_id}/evidence/{evidence_id}/stream` | HTTP `Range` (`206 Partial Content` / `Accept-Ranges: bytes`) playback for `CLEAN` audio/video & `M03-03` original recordings | Session + `authorize_evidence_access` + `no-store, private` |
| `GET /api/v1/grievances/{grievance_id}/evidence/{evidence_id}/ocr` | Retrieve isolated OCR text, provenance, calibration & untrusted marker | Session + `authorize_evidence_access` + `no-store, private` |
| `GET /api/v1/grievances/{grievance_id}/evidence/{evidence_id}/access-history` | Filtered `audit_logs` projection for the evidence object (no raw bytes/OCR text copied) | Session + `authorize_case_read` + `no-store, private` |

---

## 4. Storage, Scanner, Audio/Video & OCR Evaluation Summary

1. **Private Storage (`EvidenceStorageProvider`):** Implemented in [evidence_storage.py](../../../backend/app/services/evidence_storage.py) using bounded chunk streaming to `<private_root>/quarantine/<opaque_id>.part` with incremental SHA-256 verification and automatic partial-upload cleanup on size limit or failure, atomic promotion into immutable `<private_root>/objects/<opaque_id>`, and S3-compatible method signatures (`put_quarantine_stream`, `promote_to_immutable`, `open_range_stream`, `verify_sha256`, `object_exists`).
2. **Malware Scanning (`ClamAV` Evaluation):** Inspected local system (`clamscan` / `clamdscan` absent). `clamd` loads ~1.2–1.6 GB of signature databases in RAM; installing ClamAV directly inside the Python virtualenv is inappropriate for baseline dev. `MalwareScannerProvider` defaults to `UnavailableMalwareScannerProvider` (`SCAN_UNAVAILABLE`, blocking ordinary preview/download until a verified `clamd` sidecar or approved scanner connects).
3. **Upload Security Controls ([evidence_security.py](../../../backend/app/services/evidence_security.py)):** Enforces magic-byte inspection (`%PDF-`, PNG, JPEG, WEBP, WAV, OGG, MP3/ID3, MP4/M4A `ftyp`, WebM EBML, sanitized UTF-8 TXT), blocks PE/ELF/Mach-O/shebang/HTML/SVG/JS, strips path traversal filenames, enforces configurable byte limits (`10 MiB` default aligned with `PROP-08`), and enforces RBAC+ABAC upload/access gates (`PermissionSummary` upload/evidence clearance checks).
4. **Audio/Video Playback & `M03-03` Preservation:** Implements exact HTTP `Range` parsing (`206` single-range calculation + `416` rejection) ready for authenticated `<audio>`/`<video>` seeking once `M03-03` recordings or uploaded clips have real `CLEAN` storage objects. Never synthesizes audio files.
5. **OCR Provider Evaluation (`PyMuPDF` + Local `glm-ocr`):**
   - Verified `ollama list` already holds `glm-ocr:latest` (`2.7 GB`) and `mosaic-glm-ocr:native-bf16-10-9-3` (`2.2 GB`); do not reinstall models.
   - `PyMuPDF` (`fitz`) is not currently installed (`pymupdf: False`) and provides deterministic native PDF text extraction (`NATIVE_PDF_TEXT`) before invoking multimodal OCR (`glm-ocr:latest`) on scanned PDFs/images (`SCANNED_DOCUMENT_OCR` / `IMAGE_OCR`).
   - Default B03 provider stays `UnavailableOcrProvider` (`ocr_status="UNAVAILABLE"`), and external OCR services stay strictly disabled for sensitive/restricted records.

---

## 5. Retention, Deletion & Administrator Compatibility
- **Retention & Deletion (`PROP-07`):** Original evidence stays immutable for operational users; delete endpoints are omitted until formal retention rules (`PROP-07`) are approved.
- **Administrator Dashboard Impact:** Zero changes to `frontend/src/features/admin-dashboard/`, `GrievanceListItem`, or queue filters. Approved upload endpoints increment `grievances.evidence_count` atomically so Admin Queue counts remain accurate.
