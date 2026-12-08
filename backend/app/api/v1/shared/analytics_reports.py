"""API v1 router for B09 Case Analytics, Reports & Secure Data Export."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.core.authz import get_current_admin, get_request_id, require_csrf
from app.schemas.analytics_reports import (
    CaseAnalyticsResponse,
    CaseReportPreviewResponse,
    ExportGenerateRequest,
    ReportGenerateRequest,
)
from app.schemas.auth import AdministratorIdentity
from app.services.analytics_service import CaseAnalyticsService
from app.services.auth import SessionRecord
from app.services.report_service import CaseReportService

analytics_reports_router = APIRouter(
    prefix="/grievances/{grievance_id}",
    tags=["Shared Case Analytics & Reports (B09)"],
)


def _get_analytics_service(request: Request) -> CaseAnalyticsService:
    return request.app.state.analytics_service


def _get_report_service(request: Request) -> CaseReportService:
    return request.app.state.report_service


def _apply_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Vary"] = "Cookie"


@analytics_reports_router.get(
    "/analytics",
    response_model=CaseAnalyticsResponse,
    summary="Compute M20 completeness, investigation timing, progress, risks & links",
)
def get_case_analytics(
    grievance_id: str,
    request: Request,
    response: Response,
    actor: Annotated[AdministratorIdentity, Depends(get_current_admin)],
) -> CaseAnalyticsResponse:
    _apply_no_store(response)
    return _get_analytics_service(request).get_case_analytics(
        actor=actor,
        grievance_id=grievance_id,
        request_id=get_request_id(request),
    )


@analytics_reports_router.post(
    "/reports/preview",
    response_model=CaseReportPreviewResponse,
    summary="Generate server-redacted structured M21 report preview",
)
def preview_case_report(
    grievance_id: str,
    payload: ReportGenerateRequest,
    request: Request,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> CaseReportPreviewResponse:
    _apply_no_store(response)
    return _get_report_service(request).generate_report_preview(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )


@analytics_reports_router.post(
    "/reports/pdf",
    response_class=Response,
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "Download generated server-redacted A4 PDF report.",
        }
    },
    summary="Generate and download server-redacted A4 PDF report",
)
def download_case_report_pdf(
    grievance_id: str,
    payload: ReportGenerateRequest,
    request: Request,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> Response:
    pdf_bytes, filename, _ = _get_report_service(request).generate_report_pdf(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )
    resp = Response(content=pdf_bytes, media_type="application/pdf")
    _apply_no_store(resp)
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


@analytics_reports_router.post(
    "/exports",
    response_class=Response,
    responses={
        200: {
            "content": {"application/json": {}, "text/csv": {}},
            "description": "Download bounded server-redacted JSON or CSV export.",
        }
    },
    summary="Export bounded server-redacted case report data as JSON or formula-safe CSV",
)
def export_case_report_data(
    grievance_id: str,
    payload: ExportGenerateRequest,
    request: Request,
    session: Annotated[SessionRecord, Depends(require_csrf)],
) -> Response:
    data_bytes, media_type, filename = _get_report_service(request).generate_export(
        actor=session.identity,
        grievance_id=grievance_id,
        payload=payload,
        request_id=get_request_id(request),
    )
    resp = Response(content=data_bytes, media_type=media_type)
    _apply_no_store(resp)
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp
