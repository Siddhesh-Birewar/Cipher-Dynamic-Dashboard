import hashlib
import io
import json
import os
import struct
import urllib.request
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.core.config import REPO_ROOT, Settings
from app.core.database import create_database_manager
from app.main import create_app
from app.models.grievance import EvidenceOcrRecordModel
from app.services.evidence_security import ClamdMalwareScannerProvider, MalwareScanResult
from app.services.evidence_service import EvidenceService
from app.services.evidence_storage import LocalPrivateEvidenceStorageProvider
from app.services.grievance_repo import StoredEvidenceRecord, build_evidence_id
from app.services.ocr_provider import LocalPdfAndOllamaOcrProvider, OcrInput, safe_extract_ocr

# Standard harmless EICAR test string (constructed without literal signature at rest).
EICAR_TEST_BYTES = (
    b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$" + b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
)


def _login(client: TestClient, persona_id: str) -> str:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200
    return str(res.json()["csrf_token"])


def _build_native_text_pdf(text_line: str) -> bytes:
    """Build a valid minimal single-page PDF containing extractable native text."""
    escaped = text_line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream_body = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET\n".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_body)} >>\nstream\n".encode("latin-1")
            + stream_body
            + b"endstream\nendobj\n"
        ),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    trailer = (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    )
    out.extend(trailer.encode("latin-1"))
    return bytes(out)


def _build_scanned_pdf(text_line: str) -> bytes:
    """Render text as rasterized image PDF (zero native text layer)."""
    img = Image.new("RGB", (620, 180), "white")
    draw = ImageDraw.Draw(img)
    draw.text((24, 64), text_line, fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PDF")
    return buf.getvalue()


def _build_png(text_line: str = "CIPHER DEMO PNG 9081") -> bytes:
    img = Image.new("RGB", (540, 160), "white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 56), text_line, fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _build_demo_wav(payload_len: int = 256) -> bytes:
    sample_rate = 8000
    data = bytes(i % 251 for i in range(payload_len))
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(data),
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        sample_rate,
        sample_rate,
        1,
        8,
        b"data",
        len(data),
    )
    return header + data


class _CleanTestScanner:
    """Deterministic test-only scanner used inside isolated tests."""

    scanner_id = "TEST_MOCK_SCANNER"

    def status_summary(self) -> tuple[bool, str | None, str]:
        return True, "test-1.0", "Isolated test scanner active."

    def scan_file(self, file_path: Path, *, sha256_checksum: str) -> MalwareScanResult:
        _ = sha256_checksum
        content = file_path.read_bytes()
        if EICAR_TEST_BYTES in content:
            return MalwareScanResult(
                scan_status="INFECTED",
                scanner_id=self.scanner_id,
                scanner_version="test-1.0",
                scanned_at=datetime.now(UTC),
                detail="Test scanner flagged EICAR test signature.",
            )
        return MalwareScanResult(
            scan_status="CLEAN",
            scanner_id=self.scanner_id,
            scanner_version="test-1.0",
            scanned_at=datetime.now(UTC),
            detail="Test scanner CLEAN verdict.",
        )


def _swap_scanner(client: TestClient, scanner: Any) -> None:
    app = client.app  # type: ignore[attr-defined]
    app.state.evidence_scanner = scanner
    app.state.evidence_service = EvidenceService(
        repo=app.state.grievance_repo,
        audit_log=app.state.audit_log,
        storage=app.state.evidence_storage,
        scanner=scanner,
        ocr_provider=app.state.evidence_ocr,
        settings=app.state.settings,
    )


def _clamd_reachable() -> bool:
    ok, _, _ = ClamdMalwareScannerProvider().status_summary()
    return ok


def _ollama_reachable() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def test_evidence_upload_quarantine_rescan_download_range_ocr_and_security(
    tmp_path: Path,
) -> None:
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="memory",
        evidence_storage_dir=tmp_path / "vault",
        max_evidence_upload_bytes=16384,
        malware_scanner_mode="unavailable",
        ocr_mode="local",
    )
    with TestClient(create_app(settings)) as client:
        csrf_fin = _login(client, "DEV_FIN_FRAUD_OFFICER")

        # 1. Initial empty evidence inventory is honest and reports unavailable scanner.
        inv_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/evidence")
        assert inv_res.status_code == 200
        assert inv_res.headers["cache-control"] == "no-store, private"
        inv_body = inv_res.json()
        assert inv_body["items"] == []
        assert inv_body["can_upload_evidence"] is True
        assert inv_body["scanner_id"] == "NONE"

        # 2. Invalid PDF structure (/JavaScript), oversized & empty fail without bump.
        js_pdf = b"%PDF-1.4\n1 0 obj\n<< /JavaScript (app.alert(1)) >>\nendobj\n%%EOF"
        bad_pdf_res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf_fin},
            files={"file": ("evil.pdf", js_pdf, "application/pdf")},
        )
        assert bad_pdf_res.status_code == 422

        oversized_res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf_fin},
            files={"file": ("big.png", b"\x89PNG\r\n\x1a\n" + b"0" * 20000, "image/png")},
        )
        assert oversized_res.status_code == 413

        empty_res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf_fin},
            files={"file": ("empty.txt", b"", "text/plain")},
        )
        assert empty_res.status_code == 400
        assert (
            client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()["evidence_count"] == 0
        )

        # 3. Scanner outage -> valid native PDF stays QUARANTINED and counts 1 vault item.
        native_pdf = _build_native_text_pdf("PSP HOLD REF DEMO-9081 AMOUNT INR 42500")
        up_res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf_fin},
            files={"file": ("psp_freeze_receipt.pdf", native_pdf, "application/pdf")},
        )
        assert up_res.status_code == 201
        up_body = up_res.json()
        evd_id = up_body["evidence"]["evidence_id"]
        assert up_body["evidence"]["scan_status"] == "SCAN_UNAVAILABLE"
        assert up_body["evidence"]["quarantine_state"] == "QUARANTINED"
        assert up_body["evidence"]["preview_url"] is None
        assert up_body["evidence"]["download_url"] is None
        assert up_body["evidence_count"] == 1

        # 4. Quarantined file cannot be downloaded, streamed, or OCR-processed (423).
        assert (
            client.get(
                f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{evd_id}/content"
            ).status_code
            == 423
        )
        assert (
            client.get(
                f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{evd_id}/ocr"
            ).status_code
            == 423
        )
        assert (
            client.post(
                f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{evd_id}/ocr",
                headers={"X-CSRF-Token": csrf_fin},
            ).status_code
            == 423
        )

        # 5. Duplicate upload retry reuses existing row without double counting.
        dup_res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf_fin},
            files={"file": ("psp_freeze_receipt.pdf", native_pdf, "application/pdf")},
        )
        assert dup_res.status_code == 201
        assert dup_res.json()["deduplicated"] is True
        assert dup_res.json()["evidence"]["evidence_id"] == evd_id
        assert (
            client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()["evidence_count"] == 1
        )

        # 6. Enable test scanner -> rescan releases PDF; GET /ocr stays UNAVAILABLE.
        _swap_scanner(client, _CleanTestScanner())
        rescan_res = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{evd_id}/rescan",
            headers={"X-CSRF-Token": csrf_fin},
        )
        assert rescan_res.status_code == 200
        rescan_evd = rescan_res.json()["evidence"]
        assert rescan_evd["scan_status"] == "CLEAN"
        assert rescan_evd["quarantine_state"] == "RELEASED"
        assert rescan_evd["availability_status"] == "AVAILABLE"
        assert rescan_evd["download_url"].endswith(f"/{evd_id}/content")

        get_ocr_before = client.get(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{evd_id}/ocr"
        )
        assert get_ocr_before.status_code == 200
        assert get_ocr_before.json()["ocr_status"] == "UNAVAILABLE"

        # 7. Explicit POST /ocr extracts native PDF text cleanly with untrusted marker.
        post_ocr = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{evd_id}/ocr",
            headers={"X-CSRF-Token": csrf_fin},
        )
        assert post_ocr.status_code == 200
        ocr_body = post_ocr.json()
        assert ocr_body["ocr_status"] == "COMPLETED"
        assert ocr_body["extraction_mode"] == "NATIVE_PDF_TEXT"
        assert "PSP HOLD REF DEMO-9081" in ocr_body["extracted_text"]
        assert ocr_body["is_untrusted_text"] is True
        assert ocr_body["officer_verified_status"] == "UNVERIFIED"
        assert ocr_body["confidence_score"] is None
        assert ocr_body["confidence_calibration"] == "UNAVAILABLE"

        # 8. Authorized download enforces hardened headers and preserves exact immutable bytes.
        dl = client.get(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{evd_id}/content",
        )
        assert dl.status_code == 200
        assert dl.content == native_pdf
        assert dl.headers["x-content-type-options"] == "nosniff"
        assert dl.headers["content-security-policy"] == "default-src 'none'; sandbox"
        assert dl.headers["cache-control"] == "no-store, private"

        # 9. Cross-grievance isolation returns 404.
        assert (
            client.get(
                f"/api/v1/grievances/CIP-DEMO-2026-0058/evidence/{evd_id}/content"
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/v1/grievances/CIP-DEMO-2026-0084/evidence/{evd_id}/content"
            ).status_code
            == 404
        )

        # 10. Officer audio never flips citizen flag; WAV Range streaming works.
        wav_bytes = _build_demo_wav(320)
        wav_up = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf_fin},
            files={"file": ("officer_call_clip.wav", wav_bytes, "audio/wav")},
        )
        assert wav_up.status_code == 201
        wav_evd = wav_up.json()["evidence"]
        assert wav_evd["is_original_citizen_media"] is False
        assert wav_evd["stream_url"].endswith(f"/{wav_evd['evidence_id']}/stream")

        inv_after = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/evidence").json()
        assert inv_after["original_voice_evidence_id"] is None

        # HTTP Range 206 + 416 checks.
        range_res = client.get(
            wav_evd["stream_url"],
            headers={"Range": "bytes=0-43"},
        )
        assert range_res.status_code == 206
        assert range_res.headers["content-range"] == f"bytes 0-43/{len(wav_bytes)}"
        assert range_res.content == wav_bytes[:44]

        bad_range = client.get(
            wav_evd["stream_url"],
            headers={"Range": "bytes=99999-100010"},
        )
        assert bad_range.status_code == 416
        assert bad_range.headers["content-range"] == f"bytes */{len(wav_bytes)}"

        # 11. Read-only auditor cannot upload, rescan, or run OCR.
        csrf_ro = _login(client, "DEV_READONLY_AUDITOR")
        ro_up = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf_ro},
            files={"file": ("note.txt", b"readonly test note", "text/plain")},
        )
        assert ro_up.status_code == 403
        assert (
            client.post(
                f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{evd_id}/ocr",
                headers={"X-CSRF-Token": csrf_ro},
            ).status_code
            == 403
        )

        # Sensitive item blocked (403) for DEV_CYBER_ADMIN without clearance.
        csrf_fin = _login(client, "DEV_FIN_FRAUD_OFFICER")
        sens_up = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf_fin},
            files={"file": ("evidence_shot.png", _build_png(), "image/png")},
        )
        assert sens_up.status_code == 201
        # Mark sensitivity SENSITIVE_PII on stored record directly to test ABAC gate.
        sens_id = sens_up.json()["evidence"]["evidence_id"]
        stored_sens = client.app.state.grievance_repo.get_evidence_attachment(  # type: ignore[attr-defined]
            "CIP-DEMO-2026-0042", sens_id
        )
        assert stored_sens is not None
        stored_sens.sensitivity_level = "SENSITIVE_PII"

        _login(client, "DEV_CYBER_ADMIN")
        assert (
            client.get(
                f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{sens_id}/content"
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{sens_id}/access-history"
            ).status_code
            == 403
        )

        # Access history includes DOWNLOADED / STREAMED / OCR_EXECUTED for authorized officer.
        _login(client, "DEV_FIN_FRAUD_OFFICER")
        hist = client.get(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{evd_id}/access-history"
        )
        assert hist.status_code == 200
        actions = {evt["action"] for evt in hist.json()["items"]}
        assert {"UPLOADED", "SCAN_UPDATED", "DOWNLOADED", "OCR_EXECUTED"}.issubset(actions)


def test_real_citizen_original_voice_playback_and_checksum_tamper_detection(
    tmp_path: Path,
) -> None:
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="memory",
        evidence_storage_dir=tmp_path / "vault",
        malware_scanner_mode="unavailable",
    )
    with TestClient(create_app(settings)) as client:
        store: LocalPrivateEvidenceStorageProvider = client.app.state.evidence_storage  # type: ignore[attr-defined]
        wav = _build_demo_wav(400)
        sha = hashlib.sha256(wav).hexdigest()
        q = store.put_quarantine_stream([wav], max_bytes=4096)
        eid = build_evidence_id()
        key = store.promote_to_immutable(
            opaque_quarantine_id=q.opaque_quarantine_id,
            target_storage_key=f"obj_{eid}",
            expected_sha256=sha,
        )
        now = datetime.now(UTC)
        rec = StoredEvidenceRecord(
            evidence_id=eid,
            grievance_id="CIP-DEMO-2026-0042",
            original_display_filename="citizen_intake_voice_demo.wav",
            declared_mime_type="audio/wav",
            validated_mime_type="audio/wav",
            media_kind="audio",
            size_bytes=len(wav),
            sha256_checksum=sha,
            storage_provider_id=store.provider_id,
            opaque_quarantine_id=None,
            opaque_storage_key=key,
            quarantine_state="RELEASED",
            scan_status="CLEAN",
            scanner_id="TEST_FIXTURE",
            scanner_version="1.0",
            scanner_definitions_info=None,
            scan_detail="Fixture verified CLEAN",
            scanned_at=now,
            availability_status="AVAILABLE",
            unavailable_reason=None,
            sensitivity_level="STANDARD",
            is_original_citizen_media=True,
            is_derived_artifact=False,
            supports_inline_preview=False,
            supports_media_streaming=True,
            data_provenance="DEMONSTRATION",
            is_demo=True,
            uploaded_by_actor_id="system_intake",
            uploaded_by_name="Citizen Voice Intake (Demo)",
            uploaded_at=now,
            retention_policy_code=None,
            retention_hold_until=None,
            legal_hold_active=False,
            created_at=now,
            updated_at=now,
        )
        client.app.state.grievance_repo._evidence_attachments.setdefault(  # type: ignore[attr-defined]
            "CIP-DEMO-2026-0042", []
        ).append(rec)

        _login(client, "DEV_FIN_FRAUD_OFFICER")
        inv = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/evidence").json()
        assert inv["original_voice_evidence_id"] == eid

        stream = client.get(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{eid}/stream",
            headers={"Range": "bytes=10-59"},
        )
        assert stream.status_code == 206
        assert stream.content == wav[10:60]

        # Simulate disk corruption -> checksum mismatch fails closed & blocks access!
        obj_path = store.get_object_file_path(key)
        os.chmod(obj_path, 0o600)
        obj_path.write_bytes(b"corrupted" + wav[9:])
        tampered = client.get(f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{eid}/content")
        assert tampered.status_code == 500
        assert tampered.json()["error"]["code"] == "EVIDENCE_CHECKSUM_MISMATCH"


def test_db_failure_compensates_and_removes_promoted_object(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="memory",
        evidence_storage_dir=tmp_path / "vault",
        malware_scanner_mode="unavailable",
    )
    with TestClient(create_app(settings)) as client:
        _swap_scanner(client, _CleanTestScanner())
        csrf = _login(client, "DEV_FIN_FRAUD_OFFICER")

        def _boom(**kwargs: Any) -> Any:
            _ = kwargs
            raise RuntimeError("Simulated PostgreSQL outage during commit")

        monkeypatch.setattr(
            client.app.state.grievance_repo,  # type: ignore[attr-defined]
            "create_evidence_attachment",
            _boom,
        )
        res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf},
            files={"file": ("clean.png", _build_png(), "image/png")},
        )
        assert res.status_code == 500
        assert res.json()["error"]["code"] == "EVIDENCE_PERSISTENCE_FAILED"
        # Compensating rollback deleted the promoted file and quarantine temp cleanly!
        assert list((tmp_path / "vault" / "objects").iterdir()) == []
        assert list((tmp_path / "vault" / "quarantine").iterdir()) == []
        assert (
            client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()["evidence_count"] == 0
        )


def test_ocr_limits_page_cap_concurrency_and_xss_blocking(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = LocalPdfAndOllamaOcrProvider(
        max_pages=2,
        max_output_chars=120,
        max_concurrent_jobs=1,
    )
    # 1. Native PDF over max_pages applies page cap and output clip cleanly.
    import pypdf

    writer = pypdf.PdfWriter()
    for _ in range(4):
        reader = pypdf.PdfReader(io.BytesIO(_build_native_text_pdf("PAGE LINE WORD " * 8)))
        writer.add_page(reader.pages[0])
    pdf_path = tmp_path / "multi_page.pdf"
    with pdf_path.open("wb") as f:
        writer.write(f)

    res = safe_extract_ocr(
        provider,
        OcrInput(
            evidence_id="evd_cap",
            grievance_id="CIP-DEMO-2026-0042",
            validated_mime_type="application/pdf",
            media_kind="document",
            file_path=pdf_path,
            is_restricted=False,
            contains_sensitive_pii=False,
        ),
    )
    assert res.ocr_status == "COMPLETED"
    assert res.pages_processed == 2
    assert res.page_limit_applied is True
    assert res.truncated_output is True
    assert len(res.extracted_text or "") <= 120

    # 2. Malicious XSS text emitted by compromised vision model is blocked fail-closed.
    png_path = tmp_path / "hostile.png"
    png_path.write_bytes(_build_png("X"))
    monkeypatch.setattr(
        provider,
        "_run_glm_ocr_with_installed_models",
        lambda _: ("<script>alert('pwn')</script>", "mock-ocr"),
    )
    xss_res = safe_extract_ocr(
        provider,
        OcrInput(
            evidence_id="evd_xss",
            grievance_id="CIP-DEMO-2026-0042",
            validated_mime_type="image/png",
            media_kind="image",
            file_path=png_path,
            is_restricted=False,
            contains_sensitive_pii=False,
        ),
    )
    assert xss_res.ocr_status == "FAILED"
    assert xss_res.extracted_text is None

    # 3. Busy OCR worker semaphore fails fast without blocking unrelated threads indefinitely.
    assert provider._semaphore.acquire(blocking=False) is True
    try:
        busy_res = safe_extract_ocr(
            provider,
            OcrInput(
                evidence_id="evd_busy",
                grievance_id="CIP-DEMO-2026-0042",
                validated_mime_type="image/png",
                media_kind="image",
                file_path=png_path,
                is_restricted=False,
                contains_sensitive_pii=False,
            ),
        )
        assert busy_res.ocr_status == "FAILED"
        assert "busy" in (busy_res.failure_reason or "").lower()
    finally:
        provider._semaphore.release()


@pytest.mark.skipif(not _clamd_reachable(), reason="Local ClamAV daemon not running")
def test_live_clamd_eicar_and_clean_scan_integration(tmp_path: Path) -> None:
    """Verify real TCP ClamAV scanning against isolated cipher_clamav_dev container."""
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="memory",
        evidence_storage_dir=tmp_path / "vault",
        malware_scanner_mode="clamav",
        ocr_mode="unavailable",
    )
    with TestClient(create_app(settings)) as client:
        csrf = _login(client, "DEV_FIN_FRAUD_OFFICER")
        inv = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/evidence").json()
        assert inv["scanner_id"] == "CLAMAV_CLAMD"
        assert "ClamAV" in (inv["scanner_version"] or "")

        # EICAR test string inside UTF-8 .txt MUST reject as INFECTED without bump.
        eicar_res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf},
            files={"file": ("eicar_test.txt", EICAR_TEST_BYTES, "text/plain")},
        )
        assert eicar_res.status_code == 201
        eb = eicar_res.json()
        assert eb["evidence"]["scan_status"] == "INFECTED"
        assert eb["evidence"]["quarantine_state"] == "REJECTED"
        assert eb["evidence_count"] == 0
        assert (
            client.get(
                f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{eb['evidence']['evidence_id']}/content"
            ).status_code
            == 423
        )

        # Benign PDF MUST scan CLEAN and promote to RELEASED!
        clean_res = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
            headers={"X-CSRF-Token": csrf},
            files={
                "file": (
                    "clean_bank.pdf",
                    _build_native_text_pdf("CLEAN REF 42"),
                    "application/pdf",
                )
            },
        )
        assert clean_res.status_code == 201
        cb = clean_res.json()
        assert cb["evidence"]["scan_status"] == "CLEAN"
        assert cb["evidence"]["quarantine_state"] == "RELEASED"
        assert cb["evidence_count"] == 1


@pytest.mark.skipif(not _ollama_reachable(), reason="Local Ollama daemon not running")
def test_live_local_ollama_glm_ocr_image_and_scanned_pdf(tmp_path: Path) -> None:
    """Verify bounded local Ollama GLM-OCR extraction on synthetic PNG and scanned PDF."""
    provider = LocalPdfAndOllamaOcrProvider(
        ollama_base_url="http://127.0.0.1:11434",
        primary_model="glm-ocr:latest",
        fallback_model="mosaic-glm-ocr:native-bf16-10-9-3",
        timeout_seconds=45.0,
    )
    png_path = tmp_path / "receipt.png"
    png_path.write_bytes(_build_png("CIPHER DEMO RECEIPT 9081"))
    img_res = safe_extract_ocr(
        provider,
        OcrInput(
            evidence_id="evd_live_img",
            grievance_id="CIP-DEMO-2026-0042",
            validated_mime_type="image/png",
            media_kind="image",
            file_path=png_path,
            is_restricted=False,
            contains_sensitive_pii=False,
        ),
    )
    assert img_res.ocr_status == "COMPLETED"
    assert img_res.extraction_mode == "IMAGE_OCR"
    assert "9081" in (img_res.extracted_text or "")
    assert img_res.officer_verified_status == "UNVERIFIED"
    assert img_res.confidence_score is None

    scanned_pdf = tmp_path / "scanned.pdf"
    scanned_pdf.write_bytes(_build_scanned_pdf("SCANNED PDF DEMO 7742"))
    pdf_res = safe_extract_ocr(
        provider,
        OcrInput(
            evidence_id="evd_live_pdf",
            grievance_id="CIP-DEMO-2026-0042",
            validated_mime_type="application/pdf",
            media_kind="document",
            file_path=scanned_pdf,
            is_restricted=False,
            contains_sensitive_pii=False,
        ),
    )
    assert pdf_res.ocr_status == "COMPLETED"
    assert pdf_res.extraction_mode == "SCANNED_DOCUMENT_OCR"
    assert "7742" in (pdf_res.extracted_text or "")


def test_openapi_schema_sync_includes_b03_evidence_contracts() -> None:
    spec_path = REPO_ROOT / "shared" / "openapi" / "openapi.json"
    saved_spec: dict[str, Any] = json.loads(spec_path.read_text(encoding="utf-8"))
    app = create_app(Settings(env="test", persistence_mode="memory"))
    live_spec = app.openapi()

    expected_b03_paths = {
        "/api/v1/grievances/{grievance_id}/evidence",
        "/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/rescan",
        "/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/content",
        "/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/stream",
        "/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/ocr",
        "/api/v1/grievances/{grievance_id}/evidence/{evidence_id}/access-history",
    }
    assert expected_b03_paths.issubset(saved_spec["paths"].keys())
    assert len(saved_spec["paths"]) >= 28
    assert set(live_spec["paths"].keys()) == set(saved_spec["paths"].keys())


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set for live PostgreSQL persistence tests",
)
def test_postgres_b03_evidence_persistence_constraints_and_migration(
    tmp_path: Path,
) -> None:
    live_url = os.environ["CIPHER_INTEGRATION_DATABASE_URL"]
    schema_name = f"cipher_b03_mig_{uuid.uuid4().hex[:10]}"
    base_engine = create_engine(live_url)
    try:
        with base_engine.begin() as conn:
            conn.execute(text(f"CREATE SCHEMA {schema_name}"))

        isolated_url = (
            f"{live_url}?options=-csearch_path%3D{schema_name}"
            if "?" not in live_url
            else f"{live_url}&options=-csearch_path%3D{schema_name}"
        )
        alembic_cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
        alembic_cfg.set_main_option("sqlalchemy.url", isolated_url.replace("%", "%%"))

        prev_url = os.environ.get("CIPHER_DATABASE_URL")
        os.environ["CIPHER_DATABASE_URL"] = isolated_url
        try:
            command.upgrade(alembic_cfg, "head")
            iso_engine = create_engine(isolated_url)
            try:
                tables = set(inspect(iso_engine).get_table_names(schema=schema_name))
                assert {"evidence_attachments", "evidence_ocr_records"}.issubset(tables)
                assert len(tables) >= 13
            finally:
                iso_engine.dispose()

            # Test downgrade 0005 -> 0004 and back up to head cleanly.
            command.downgrade(alembic_cfg, "0004_case_ai_and_priority")
            iso_engine = create_engine(isolated_url)
            try:
                down_tables = set(inspect(iso_engine).get_table_names(schema=schema_name))
                assert "evidence_attachments" not in down_tables
                assert "evidence_ocr_records" not in down_tables
            finally:
                iso_engine.dispose()

            command.upgrade(alembic_cfg, "head")

            # Live Postgres FastAPI integration persistence check.
            pg_settings = Settings(
                env="test",
                auth_mode="development",
                persistence_mode="postgres",
                database_url=isolated_url,
                evidence_storage_dir=tmp_path / "pg_vault",
                malware_scanner_mode="unavailable",
                ocr_mode="local",
            )
            with TestClient(create_app(pg_settings)) as client:
                _swap_scanner(client, _CleanTestScanner())
                csrf = _login(client, "DEV_FIN_FRAUD_OFFICER")
                up = client.post(
                    "/api/v1/grievances/CIP-DEMO-2026-0042/evidence",
                    headers={"X-CSRF-Token": csrf},
                    files={
                        "file": (
                            "pg_receipt.pdf",
                            _build_native_text_pdf("POSTGRES DEMO EVIDENCE 42"),
                            "application/pdf",
                        )
                    },
                )
                assert up.status_code == 201
                evd_id = up.json()["evidence"]["evidence_id"]
                assert up.json()["evidence_count"] == 1

                # Admin list compatibility preserves exact GrievanceListItem DTO contract,
                # while GrievanceDetail reflects persisted evidence_count == 1.
                q_items = client.get("/api/v1/grievances?domain=CYBERCRIME").json()["items"]
                row_42 = next(x for x in q_items if x["grievance_id"] == "CIP-DEMO-2026-0042")
                assert "summary" not in row_42
                assert (
                    client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()[
                        "evidence_count"
                    ]
                    == 1
                )

                # Execute OCR and verify versioned OCR row persists.
                ocr_res = client.post(
                    f"/api/v1/grievances/CIP-DEMO-2026-0042/evidence/{evd_id}/ocr",
                    headers={"X-CSRF-Token": csrf},
                )
                assert ocr_res.status_code == 200
                assert "POSTGRES DEMO EVIDENCE 42" in ocr_res.json()["extracted_text"]

                # DB-level RESTRICT & composite cross-grievance FK check!
                db_mgr = create_database_manager(pg_settings)
                try:
                    with db_mgr.session_factory() as session:
                        with pytest.raises(IntegrityError):
                            session.execute(
                                text(
                                    "DELETE FROM grievances "
                                    "WHERE grievance_id = 'CIP-DEMO-2026-0042'"
                                )
                            )
                            session.commit()
                        session.rollback()

                        with pytest.raises(IntegrityError):
                            session.add(
                                EvidenceOcrRecordModel(
                                    ocr_record_id="ocr_cross_bad",
                                    evidence_id=evd_id,
                                    grievance_id="CIP-DEMO-2026-0058",
                                    extraction_version=1,
                                    is_active=True,
                                    source_sha256_checksum="a" * 64,
                                    extraction_mode="NATIVE_PDF_TEXT",
                                    ocr_status="COMPLETED",
                                    is_untrusted_text=True,
                                    officer_verified_status="UNVERIFIED",
                                    data_provenance="DEMONSTRATION",
                                    is_demo=True,
                                    created_at=datetime.now(UTC),
                                )
                            )
                            session.commit()
                        session.rollback()
                finally:
                    db_mgr.dispose()
        finally:
            if prev_url is not None:
                os.environ["CIPHER_DATABASE_URL"] = prev_url
            else:
                os.environ.pop("CIPHER_DATABASE_URL", None)
    finally:
        with base_engine.begin() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
        base_engine.dispose()
