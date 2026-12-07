from collections.abc import Iterator
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.responses import JSONResponse, StreamingResponse

from app.core.authz import get_current_admin, get_request_id, require_csrf
from app.core.errors import AppError, build_problem_response
from app.schemas.auth import AdministratorIdentity
from app.schemas.evidence import (
    EvidenceAccessHistoryResponse,
    EvidenceInventoryResponse,
    EvidenceOcrResponse,
    EvidenceRescanResponse,
    EvidenceSensitivityLiteral,
    EvidenceUploadResponse,
)
from app.services.auth import SessionRecord
from app.services.evidence_service import EvidenceService

evidence_router = APIRouter(prefix="/grievances", tags=["Shared Evidence"])


def _get_evidence_service(request: Request) -> EvidenceService:
    return request.app.state.evidence_service


def _apply_private_cache_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Vary"] = "Cookie"


def _iter_uploadfile_chunks(upload: UploadFile, chunk_size: int = 65536) -> Iterator[bytes]:
    try:
        while chunk := upload.file.read(chunk_size):
            yield chunk
    finally:
        upload.file.close()


@evidence_router.get(
    "/{grievance_id}/evidence",
    response_model=EvidenceInventoryResponse,
    summary="List authorized evidence metadata and scan/playback availability for a grievance",
)
def get_evidence_inventory(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> EvidenceInventoryResponse:
    _apply_private_cache_headers(response)
    service = _get_evidence_service(request)
    return service.get_evidence_inventory(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@evidence_router.post(
    "/{grievance_id}/evidence",
    status_code=201,
    response_model=EvidenceUploadResponse,
    summary="Upload bounded multipart evidence into quarantine with signature check and scan",
)
def upload_evidence(
    grievance_id: str,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
    file: Annotated[UploadFile, File(description="Bounded evidence file upload")],
    sensitivity_level: Annotated[
        EvidenceSensitivityLiteral | None,
        Form(description="Optional sensitivity tier; restricted cases force safeguarding"),
    ] = None,
) -> EvidenceUploadResponse:
    _apply_private_cache_headers(response)
    service = _get_evidence_service(request)
    return service.upload_evidence(
        actor=session.identity,
        grievance_id=grievance_id,
        raw_filename=file.filename or "",
        declared_mime_type=file.content_type or "",
        chunks=_iter_uploadfile_chunks(file),
        sensitivity_level=sensitivity_level,
        request_id=get_request_id(request),
    )


@evidence_router.post(
    "/{grievance_id}/evidence/{evidence_id}/rescan",
    response_model=EvidenceRescanResponse,
    summary="Explicitly re-run malware scanner against a quarantined evidence attachment",
)
def rescan_evidence(
    grievance_id: str,
    evidence_id: str,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> EvidenceRescanResponse:
    _apply_private_cache_headers(response)
    service = _get_evidence_service(request)
    return service.rescan_evidence(
        actor=session.identity,
        grievance_id=grievance_id,
        evidence_id=evidence_id,
        request_id=get_request_id(request),
    )


def _range_not_satisfiable_response(request: Request, exc: AppError) -> JSONResponse:
    content_range = str(exc.details.get("content_range", "bytes */0"))
    resp = build_problem_response(
        request=request,
        status_code=416,
        code=exc.code,
        title=exc.title,
        message=exc.message,
        details=exc.details,
    )
    resp.headers["Content-Range"] = content_range
    resp.headers["Cache-Control"] = "no-store, private"
    return resp


@evidence_router.get(
    "/{grievance_id}/evidence/{evidence_id}/content",
    summary="Download or inspect sandboxed preview of CLEAN released evidence",
)
def get_evidence_content(
    grievance_id: str,
    evidence_id: str,
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    disposition: Literal["attachment", "inline"] = Query(default="attachment"),
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    req_id = get_request_id(request)
    service = _get_evidence_service(request)
    try:
        descriptor = service.open_content_stream(
            actor=actor,
            grievance_id=grievance_id,
            evidence_id=evidence_id,
            disposition=disposition,
            range_header=range_header,
            is_media_stream=False,
            request_id=req_id,
        )
    except AppError as exc:
        if exc.status_code == 416:
            return _range_not_satisfiable_response(request, exc)
        raise
    return StreamingResponse(
        descriptor.chunks,
        status_code=descriptor.status_code,
        headers=descriptor.headers,
        media_type=descriptor.headers.get("Content-Type"),
    )


@evidence_router.get(
    "/{grievance_id}/evidence/{evidence_id}/stream",
    summary="Stream CLEAN released audio/video evidence with HTTP Range (206) support",
)
def stream_evidence_media(
    grievance_id: str,
    evidence_id: str,
    request: Request,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    req_id = get_request_id(request)
    service = _get_evidence_service(request)
    try:
        descriptor = service.open_content_stream(
            actor=actor,
            grievance_id=grievance_id,
            evidence_id=evidence_id,
            disposition="inline",
            range_header=range_header,
            is_media_stream=True,
            request_id=req_id,
        )
    except AppError as exc:
        if exc.status_code == 416:
            return _range_not_satisfiable_response(request, exc)
        raise
    return StreamingResponse(
        descriptor.chunks,
        status_code=descriptor.status_code,
        headers=descriptor.headers,
        media_type=descriptor.headers.get("Content-Type"),
    )


@evidence_router.get(
    "/{grievance_id}/evidence/{evidence_id}/ocr",
    response_model=EvidenceOcrResponse,
    summary="Retrieve existing untrusted OCR state/output without initiating inference",
)
def get_evidence_ocr(
    grievance_id: str,
    evidence_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> EvidenceOcrResponse:
    _apply_private_cache_headers(response)
    service = _get_evidence_service(request)
    return service.get_evidence_ocr(
        actor=actor,
        grievance_id=grievance_id,
        evidence_id=evidence_id,
        request_id=get_request_id(request),
    )


@evidence_router.post(
    "/{grievance_id}/evidence/{evidence_id}/ocr",
    response_model=EvidenceOcrResponse,
    summary="Run bounded native PDF extraction and local GLM-OCR on a clean attachment",
)
def run_evidence_ocr(
    grievance_id: str,
    evidence_id: str,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> EvidenceOcrResponse:
    _apply_private_cache_headers(response)
    service = _get_evidence_service(request)
    return service.execute_evidence_ocr(
        actor=session.identity,
        grievance_id=grievance_id,
        evidence_id=evidence_id,
        request_id=get_request_id(request),
    )


@evidence_router.get(
    "/{grievance_id}/evidence/{evidence_id}/access-history",
    response_model=EvidenceAccessHistoryResponse,
    summary="Retrieve authorized access and security audit trail for an evidence item",
)
def get_evidence_access_history(
    grievance_id: str,
    evidence_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> EvidenceAccessHistoryResponse:
    _apply_private_cache_headers(response)
    service = _get_evidence_service(request)
    return service.get_evidence_access_history(
        actor=actor,
        grievance_id=grievance_id,
        evidence_id=evidence_id,
        request_id=get_request_id(request),
    )
