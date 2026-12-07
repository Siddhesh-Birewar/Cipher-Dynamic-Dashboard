import base64
import io
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import pypdf
import pypdfium2 as pdfium
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError

from app.core.config import Settings
from app.schemas.evidence import (
    EvidenceMediaKindLiteral,
    EvidenceOcrResponse,
    OcrModeLiteral,
)


class ExternalOcrTransmissionBlockedError(PermissionError):
    """Raised when sensitive evidence attempts to invoke an external OCR service."""


class OcrProviderValidationError(ValueError):
    """Raised when OCR output fails schema, safety, or attribution validation."""


@dataclass(frozen=True, slots=True)
class OcrInput:
    """Bounded OCR extraction envelope referencing validated private evidence."""

    evidence_id: str
    grievance_id: str
    validated_mime_type: str
    media_kind: EvidenceMediaKindLiteral
    file_path: Path | None
    is_restricted: bool
    contains_sensitive_pii: bool
    is_external_provider: bool = False
    external_ocr_authorized: bool = False
    is_demo_case: bool = True


class OcrProvider(Protocol):
    """Replaceable OCR contract supporting PyMuPDF (native PDF) & local glm-ocr."""

    provider_id: str
    supports_restricted_cases: bool

    def extract_text(self, payload: OcrInput) -> EvidenceOcrResponse: ...


def resolve_ocr_mode(
    validated_mime_type: str, media_kind: EvidenceMediaKindLiteral
) -> OcrModeLiteral:
    if media_kind in {"audio", "video"}:
        return "UNSUPPORTED_MEDIA"
    if validated_mime_type == "application/pdf":
        # Future D08 pipeline uses PyMuPDF first for native PDFs and falls back to glm-ocr
        # on scanned pages without installing duplicate Ollama models.
        return "NATIVE_PDF_TEXT"
    if media_kind == "image":
        return "IMAGE_OCR"
    return "SCANNED_DOCUMENT_OCR"


def ensure_ocr_transmission_allowed(payload: OcrInput) -> None:
    """Disable external OCR by default and permanently block sensitive/restricted media."""
    if not payload.is_external_provider:
        return
    if not payload.external_ocr_authorized:
        raise ExternalOcrTransmissionBlockedError(
            "External OCR services are disabled by default without explicit policy approval."
        )
    if payload.is_restricted or payload.contains_sensitive_pii:
        raise ExternalOcrTransmissionBlockedError(
            "Restricted or sensitive-PII evidence must never be sent to external OCR services."
        )


def validate_provider_ocr_output(
    raw: Any,
    *,
    expected_evidence_id: str,
    expected_grievance_id: str,
    is_demo_case: bool,
) -> EvidenceOcrResponse:
    """Strictly validate untrusted OCR output and prevent forged officer verification."""
    try:
        parsed = EvidenceOcrResponse.model_validate(raw)
    except ValidationError as exc:
        raise OcrProviderValidationError(
            f"Untrusted OCR output failed schema validation: {exc.error_count()} issue(s)."
        ) from exc

    if (
        parsed.evidence_id != expected_evidence_id
        or parsed.grievance_id != expected_grievance_id
    ):
        raise OcrProviderValidationError("OCR response target evidence/grievance mismatch.")
    if parsed.officer_verified_status == "OFFICER_VERIFIED":
        raise OcrProviderValidationError(
            "OCR provider cannot assert OFFICER_VERIFIED status automatically."
        )
    if is_demo_case and parsed.data_provenance == "VERIFIED_REAL":
        raise OcrProviderValidationError(
            "Demo fixture OCR output cannot assert VERIFIED_REAL provenance."
        )
    return parsed


class UnavailableOcrProvider:
    """Honest default OCR provider reporting unavailability without inventing text/scores."""

    provider_id = "NONE"
    supports_restricted_cases = False

    def extract_text(self, payload: OcrInput) -> EvidenceOcrResponse:
        mode = resolve_ocr_mode(payload.validated_mime_type, payload.media_kind)
        if mode == "UNSUPPORTED_MEDIA":
            return EvidenceOcrResponse(
                ocr_record_id=None,
                evidence_id=payload.evidence_id,
                grievance_id=payload.grievance_id,
                extraction_mode="UNSUPPORTED_MEDIA",
                ocr_status="UNSUPPORTED",
                unavailable_reason=(
                    f"OCR does not apply to {payload.media_kind} media; use audio/video "
                    "transcription workflows instead."
                ),
                provider_id=None,
                provider_version=None,
                extracted_text=None,
                confidence_score=None,
                confidence_calibration="UNAVAILABLE",
                data_provenance="NONE",
                is_demo=payload.is_demo_case,
                is_untrusted_text=True,
                officer_verified_status="UNVERIFIED",
                processed_at=None,
            )

        return EvidenceOcrResponse(
            ocr_record_id=None,
            evidence_id=payload.evidence_id,
            grievance_id=payload.grievance_id,
            extraction_mode=mode,
            ocr_status="UNAVAILABLE",
            unavailable_reason=(
                "No OCR extractor is enabled yet in B03 baseline (evaluated PyMuPDF for "
                "native PDFs and local Ollama glm-ocr:latest for scanned pages/images)."
            ),
            provider_id=None,
            provider_version=None,
            extracted_text=None,
            confidence_score=None,
            confidence_calibration="UNAVAILABLE",
            data_provenance="NONE",
            is_demo=payload.is_demo_case,
            is_untrusted_text=True,
            officer_verified_status="UNVERIFIED",
            processed_at=None,
        )


def safe_extract_ocr(provider: OcrProvider, payload: OcrInput) -> EvidenceOcrResponse:
    """Execute OCR provider safely, failing closed on policy block or malformed output."""
    mode = resolve_ocr_mode(payload.validated_mime_type, payload.media_kind)
    try:
        ensure_ocr_transmission_allowed(payload)
        raw = provider.extract_text(payload)
        return validate_provider_ocr_output(
            raw,
            expected_evidence_id=payload.evidence_id,
            expected_grievance_id=payload.grievance_id,
            is_demo_case=payload.is_demo_case,
        )
    except ExternalOcrTransmissionBlockedError as exc:
        return EvidenceOcrResponse(
            ocr_record_id=None,
            evidence_id=payload.evidence_id,
            grievance_id=payload.grievance_id,
            extraction_mode=mode,
            ocr_status="FAILED",
            failure_reason=str(exc),
            provider_id=getattr(provider, "provider_id", None),
            extracted_text=None,
            confidence_score=None,
            confidence_calibration="UNAVAILABLE",
            data_provenance="NONE",
            is_demo=payload.is_demo_case,
            is_untrusted_text=True,
            officer_verified_status="UNVERIFIED",
            processed_at=datetime.now(UTC),
        )
    except Exception:
        return EvidenceOcrResponse(
            ocr_record_id=None,
            evidence_id=payload.evidence_id,
            grievance_id=payload.grievance_id,
            extraction_mode=mode,
            ocr_status="FAILED",
            failure_reason="OCR extraction failed validation or runtime execution.",
            provider_id=getattr(provider, "provider_id", None),
            extracted_text=None,
            confidence_score=None,
            confidence_calibration="UNAVAILABLE",
            data_provenance="NONE",
            is_demo=payload.is_demo_case,
            is_untrusted_text=True,
            officer_verified_status="UNVERIFIED",
            processed_at=datetime.now(UTC),
        )


def _is_loopback_url(base_url: str) -> bool:
    parsed = urllib.parse.urlparse(base_url)
    host = (parsed.hostname or "").strip().lower()
    return host in {"127.0.0.1", "localhost", "::1"}


def _clip_ocr_text(text_value: str, max_chars: int) -> tuple[str, bool]:
    normalized = text_value.strip()
    if len(normalized) <= max_chars:
        return normalized, False
    return normalized[:max_chars].rstrip(), True


class LocalPdfAndOllamaOcrProvider:
    """Permissive pypdf + pypdfium2 + Pillow + local Ollama GLM-OCR extractor."""

    provider_id = "CIPHER_LOCAL_PDF_GLM_OCR"
    supports_restricted_cases = True

    def __init__(
        self,
        *,
        ollama_base_url: str = "http://127.0.0.1:11434",
        primary_model: str = "glm-ocr:latest",
        fallback_model: str | None = "mosaic-glm-ocr:native-bf16-10-9-3",
        timeout_seconds: float = 45.0,
        max_pages: int = 5,
        max_image_pixels: int = 16_000_000,
        max_render_dim: int = 1600,
        max_output_chars: int = 24_000,
        max_concurrent_jobs: int = 2,
    ) -> None:
        self._base_url = ollama_base_url.rstrip("/")
        self._primary_model = primary_model
        self._fallback_model = fallback_model
        self._timeout = timeout_seconds
        self._max_pages = max_pages
        self._max_image_pixels = max_image_pixels
        self._max_render_dim = max_render_dim
        self._max_output_chars = max_output_chars
        self._semaphore = threading.BoundedSemaphore(max_concurrent_jobs)

    def _list_installed_models(self) -> set[str]:
        req = urllib.request.Request(f"{self._base_url}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=min(5.0, self._timeout)) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {
            str(m["name"])
            for m in data.get("models", [])
            if isinstance(m, dict) and m.get("name")
        }

    def _call_ollama_vision(self, model: str, png_bytes: bytes) -> str:
        b64_img = base64.b64encode(png_bytes).decode("ascii")
        body = {
            "model": model,
            "stream": False,
            "messages": [
                {
                    "role": "user",
                    "content": "Text Recognition:",
                    "images": [b64_img],
                }
            ],
            "options": {"temperature": 0, "num_predict": 2048},
        }
        req = urllib.request.Request(
            f"{self._base_url}/api/chat",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self._timeout) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
        message = parsed.get("message")
        if isinstance(message, dict) and isinstance(message.get("content"), str):
            return message["content"].strip()
        return ""

    def _run_glm_ocr_with_installed_models(self, png_bytes: bytes) -> tuple[str, str]:
        installed = self._list_installed_models()
        candidates = [m for m in (self._primary_model, self._fallback_model) if m]
        available_candidates = [m for m in candidates if m in installed]
        if not available_candidates:
            raise RuntimeError(
                f"Configured local Ollama OCR model '{self._primary_model}' is not installed."
            )

        last_err: str = "Local OCR model failed."
        for candidate in available_candidates:
            try:
                return self._call_ollama_vision(candidate, png_bytes), candidate
            except urllib.error.HTTPError as exc:
                err_body = exc.read().decode("utf-8", errors="replace")
                last_err = f"Ollama '{candidate}' HTTP {exc.code}: {err_body[:240]}"
                compat_err = "check_tensor_dims" in err_body or "requires" in err_body.lower()
                if compat_err and candidate != available_candidates[-1]:
                    continue
                raise RuntimeError(last_err) from exc
        raise RuntimeError(last_err)

    def _prepare_bounded_png(self, image_path: Path) -> bytes:
        prev_limit = Image.MAX_IMAGE_PIXELS
        Image.MAX_IMAGE_PIXELS = self._max_image_pixels
        try:
            with Image.open(image_path) as img:
                w, h = img.size
                if w <= 0 or h <= 0 or (w * h) > self._max_image_pixels:
                    raise OcrProviderValidationError("Image exceeds pixel bounds.")
                working = img.convert("RGB")
                if max(w, h) > self._max_render_dim:
                    working.thumbnail(
                        (self._max_render_dim, self._max_render_dim),
                        Image.Resampling.LANCZOS,
                    )
                buf = io.BytesIO()
                working.save(buf, format="PNG")
                return buf.getvalue()
        except (Image.DecompressionBombError, UnidentifiedImageError, OSError) as exc:
            raise OcrProviderValidationError(
                "Unable to decode image safely within OCR bounds."
            ) from exc
        finally:
            Image.MAX_IMAGE_PIXELS = prev_limit

    def _render_pdf_pages_png(self, pdf_path: Path) -> tuple[list[bytes], bool]:
        doc = pdfium.PdfDocument(str(pdf_path))
        try:
            total_pages = len(doc)
            count = min(total_pages, self._max_pages)
            page_limit_applied = total_pages > self._max_pages
            rendered: list[bytes] = []
            for idx in range(count):
                page = doc[idx]
                w, h = page.get_size()
                scale = min(2.0, self._max_render_dim / max(w, h, 1.0))
                scale = max(scale, 0.5)
                pil_img = page.render(scale=scale).to_pil()
                if (pil_img.width * pil_img.height) > self._max_image_pixels:
                    pil_img.thumbnail(
                        (self._max_render_dim, self._max_render_dim),
                        Image.Resampling.LANCZOS,
                    )
                buf = io.BytesIO()
                pil_img.convert("RGB").save(buf, format="PNG")
                rendered.append(buf.getvalue())
            return rendered, page_limit_applied
        finally:
            doc.close()

    def _fail_response(
        self,
        payload: OcrInput,
        *,
        mode: OcrModeLiteral,
        ocr_status: str,
        reason: str,
        provider_id: str | None = None,
        provider_version: str | None = None,
        model_name: str | None = None,
        pages_processed: int | None = None,
        page_limit_applied: bool = False,
    ) -> EvidenceOcrResponse:
        return EvidenceOcrResponse(
            ocr_record_id=None,
            evidence_id=payload.evidence_id,
            grievance_id=payload.grievance_id,
            extraction_mode=mode,
            ocr_status=ocr_status,  # type: ignore[arg-type]
            unavailable_reason=reason if ocr_status == "UNAVAILABLE" else None,
            failure_reason=reason if ocr_status == "FAILED" else None,
            provider_id=provider_id,
            provider_version=provider_version,
            model_name=model_name,
            pages_processed=pages_processed,
            page_limit_applied=page_limit_applied,
            extracted_text=None,
            confidence_score=None,
            confidence_calibration="UNAVAILABLE",
            data_provenance="NONE",
            is_demo=payload.is_demo_case,
            is_untrusted_text=True,
            officer_verified_status="UNVERIFIED",
            processed_at=datetime.now(UTC) if ocr_status == "FAILED" else None,
        )

    def extract_text(self, payload: OcrInput) -> EvidenceOcrResponse:
        mode = resolve_ocr_mode(payload.validated_mime_type, payload.media_kind)
        if mode == "UNSUPPORTED_MEDIA":
            return UnavailableOcrProvider().extract_text(payload)

        if not _is_loopback_url(self._base_url):
            ensure_ocr_transmission_allowed(
                OcrInput(
                    evidence_id=payload.evidence_id,
                    grievance_id=payload.grievance_id,
                    validated_mime_type=payload.validated_mime_type,
                    media_kind=payload.media_kind,
                    file_path=payload.file_path,
                    is_restricted=payload.is_restricted,
                    contains_sensitive_pii=payload.contains_sensitive_pii,
                    is_external_provider=True,
                    external_ocr_authorized=payload.external_ocr_authorized,
                    is_demo_case=payload.is_demo_case,
                )
            )

        if payload.file_path is None or not payload.file_path.is_file():
            return self._fail_response(
                payload,
                mode=mode,
                ocr_status="FAILED",
                reason="Backing immutable storage object is missing.",
                provider_id=self.provider_id,
            )

        acquired = self._semaphore.acquire(timeout=1.5)
        if not acquired:
            return self._fail_response(
                payload,
                mode=mode,
                ocr_status="FAILED",
                reason="OCR worker capacity busy; retry shortly.",
                provider_id=self.provider_id,
            )

        provenance = "DEMONSTRATION" if payload.is_demo_case else "VERIFIED_REAL"
        try:
            if payload.validated_mime_type == "text/plain":
                raw_text = payload.file_path.read_bytes()[: self._max_output_chars * 4].decode(
                    "utf-8", errors="replace"
                )
                clipped, truncated = _clip_ocr_text(raw_text, self._max_output_chars)
                if not clipped:
                    return self._fail_response(
                        payload,
                        mode="NATIVE_PDF_TEXT",
                        ocr_status="FAILED",
                        reason="Text evidence contained no extractable printable characters.",
                        provider_id="CIPHER_UTF8_TEXT",
                    )
                return EvidenceOcrResponse(
                    ocr_record_id=None,
                    evidence_id=payload.evidence_id,
                    grievance_id=payload.grievance_id,
                    extraction_mode="NATIVE_PDF_TEXT",
                    ocr_status="COMPLETED",
                    provider_id="CIPHER_UTF8_TEXT",
                    provider_version="1.0",
                    model_name=None,
                    pages_processed=1,
                    page_limit_applied=False,
                    truncated_output=truncated,
                    extracted_text=clipped,
                    confidence_score=None,
                    confidence_calibration="UNAVAILABLE",
                    data_provenance=provenance,
                    is_demo=payload.is_demo_case,
                    is_untrusted_text=True,
                    officer_verified_status="UNVERIFIED",
                    processed_at=datetime.now(UTC),
                )

            if payload.validated_mime_type == "application/pdf":
                reader = pypdf.PdfReader(str(payload.file_path), strict=False)
                total_pages = len(reader.pages)
                page_count = min(total_pages, self._max_pages)
                page_limit_applied = total_pages > self._max_pages
                native_chunks: list[str] = []
                for idx in range(page_count):
                    txt = reader.pages[idx].extract_text() or ""
                    if txt.strip():
                        native_chunks.append(txt.strip())
                native_text = "\n\n".join(native_chunks).strip()
                non_ws_len = len("".join(native_text.split()))
                if non_ws_len >= 12:
                    clipped, truncated = _clip_ocr_text(native_text, self._max_output_chars)
                    return EvidenceOcrResponse(
                        ocr_record_id=None,
                        evidence_id=payload.evidence_id,
                        grievance_id=payload.grievance_id,
                        extraction_mode="NATIVE_PDF_TEXT",
                        ocr_status="COMPLETED",
                        provider_id="PYPDF_NATIVE",
                        provider_version=pypdf.__version__,
                        model_name=None,
                        pages_processed=page_count,
                        page_limit_applied=page_limit_applied,
                        truncated_output=truncated,
                        extracted_text=clipped,
                        confidence_score=None,
                        confidence_calibration="UNAVAILABLE",
                        data_provenance=provenance,
                        is_demo=payload.is_demo_case,
                        is_untrusted_text=True,
                        officer_verified_status="UNVERIFIED",
                        processed_at=datetime.now(UTC),
                    )

                # Scanned PDF fallback -> bounded page rendering via pypdfium2 + local GLM-OCR.
                mode = "SCANNED_DOCUMENT_OCR"
                png_pages, page_limit_applied = self._render_pdf_pages_png(payload.file_path)
                page_texts: list[str] = []
                used_model: str | None = None
                for idx, png_bytes in enumerate(png_pages, start=1):
                    txt, model_used = self._run_glm_ocr_with_installed_models(png_bytes)
                    used_model = model_used
                    if txt:
                        page_texts.append(
                            f"[Page {idx}]\n{txt}" if len(png_pages) > 1 else txt
                        )
                combined = "\n\n".join(page_texts).strip()
                if not combined:
                    return self._fail_response(
                        payload,
                        mode="SCANNED_DOCUMENT_OCR",
                        ocr_status="FAILED",
                        reason="Scanned PDF yielded empty OCR text across bounded pages.",
                        provider_id="OLLAMA_LOCAL_OCR",
                        model_name=used_model,
                        pages_processed=len(png_pages),
                        page_limit_applied=page_limit_applied,
                    )
                clipped, truncated = _clip_ocr_text(combined, self._max_output_chars)
                return EvidenceOcrResponse(
                    ocr_record_id=None,
                    evidence_id=payload.evidence_id,
                    grievance_id=payload.grievance_id,
                    extraction_mode="SCANNED_DOCUMENT_OCR",
                    ocr_status="COMPLETED",
                    provider_id="OLLAMA_LOCAL_OCR",
                    provider_version="local-http",
                    model_name=used_model,
                    pages_processed=len(png_pages),
                    page_limit_applied=page_limit_applied,
                    truncated_output=truncated,
                    extracted_text=clipped,
                    confidence_score=None,
                    confidence_calibration="UNAVAILABLE",
                    data_provenance=provenance,
                    is_demo=payload.is_demo_case,
                    is_untrusted_text=True,
                    officer_verified_status="UNVERIFIED",
                    processed_at=datetime.now(UTC),
                )

            # Image OCR path via bounded Pillow normalization + local Ollama GLM-OCR.
            png_bytes = self._prepare_bounded_png(payload.file_path)
            extracted, used_model = self._run_glm_ocr_with_installed_models(png_bytes)
            if not extracted:
                return self._fail_response(
                    payload,
                    mode="IMAGE_OCR",
                    ocr_status="FAILED",
                    reason="Image OCR completed with empty text output.",
                    provider_id="OLLAMA_LOCAL_OCR",
                    model_name=used_model,
                    pages_processed=1,
                )
            clipped, truncated = _clip_ocr_text(extracted, self._max_output_chars)
            return EvidenceOcrResponse(
                ocr_record_id=None,
                evidence_id=payload.evidence_id,
                grievance_id=payload.grievance_id,
                extraction_mode="IMAGE_OCR",
                ocr_status="COMPLETED",
                provider_id="OLLAMA_LOCAL_OCR",
                provider_version="local-http",
                model_name=used_model,
                pages_processed=1,
                page_limit_applied=False,
                truncated_output=truncated,
                extracted_text=clipped,
                confidence_score=None,
                confidence_calibration="UNAVAILABLE",
                data_provenance=provenance,
                is_demo=payload.is_demo_case,
                is_untrusted_text=True,
                officer_verified_status="UNVERIFIED",
                processed_at=datetime.now(UTC),
            )
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return self._fail_response(
                payload,
                mode=mode,
                ocr_status="UNAVAILABLE",
                reason=f"Local Ollama OCR service unavailable or timed out: {exc}",
                provider_id="OLLAMA_LOCAL_OCR",
            )
        except Exception as exc:
            return self._fail_response(
                payload,
                mode=mode,
                ocr_status="FAILED",
                reason=f"Local OCR extraction failed: {exc}",
                provider_id="OLLAMA_LOCAL_OCR",
            )
        finally:
            self._semaphore.release()


def resolve_ocr_provider(settings: Settings) -> OcrProvider:
    """Resolve local PDF + Ollama OCR provider or honest UnavailableOcrProvider."""
    if settings.ocr_mode == "unavailable":
        return UnavailableOcrProvider()
    return LocalPdfAndOllamaOcrProvider(
        ollama_base_url=settings.ollama_base_url,
        primary_model=settings.ollama_ocr_model,
        fallback_model=settings.ollama_ocr_fallback_model,
        timeout_seconds=settings.ocr_timeout_seconds,
        max_pages=settings.ocr_max_pages,
        max_image_pixels=settings.ocr_max_image_pixels,
        max_render_dim=settings.ocr_max_render_dim,
        max_output_chars=settings.ocr_max_output_chars,
        max_concurrent_jobs=settings.ocr_max_concurrent_jobs,
    )
