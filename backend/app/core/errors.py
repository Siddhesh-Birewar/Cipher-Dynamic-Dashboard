import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id_ctx

logger = logging.getLogger("cipher.errors")


class ErrorDetail(BaseModel):
    """Canonical CIPHER error payload aligned with docs/api-contracts.md."""

    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str
    timestamp: datetime


class ApiProblemResponse(BaseModel):
    """RFC 7807-aligned problem response wrapping CIPHER's canonical error object."""

    type: str
    title: str
    status: int
    detail: str
    instance: str
    error: ErrorDetail


class AppError(Exception):
    """Controlled domain/infrastructure exception sanitized for HTTP responses."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        title: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.title = title
        self.message = message
        self.details = details or {}


def build_problem_response(
    *,
    request: Request,
    status_code: int,
    code: str,
    title: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    req_id = getattr(request.state, "request_id", None) or request_id_ctx.get()
    payload = ApiProblemResponse(
        type=f"https://cipher.internal/errors/{code.lower()}",
        title=title,
        status=status_code,
        detail=message,
        instance=request.url.path,
        error=ErrorDetail(
            code=code,
            message=message,
            details=details or {},
            request_id=req_id,
            timestamp=datetime.now(UTC),
        ),
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(mode="json"),
        media_type="application/problem+json",
        headers={"X-Request-ID": req_id},
    )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    logger.warning(
        "Handled application error: %s",
        exc.code,
        extra={
            "path": request.url.path,
            "status_code": exc.status_code,
            "error_code": exc.code,
        },
    )
    return build_problem_response(
        request=request,
        status_code=exc.status_code,
        code=exc.code,
        title=exc.title,
        message=exc.message,
        details=exc.details,
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, str) else "Request could not be completed."
    code = f"HTTP_{exc.status_code}"
    return build_problem_response(
        request=request,
        status_code=exc.status_code,
        code=code,
        title="HTTP Error",
        message=detail,
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    sanitized_fields = [
        {
            "loc": [str(part) for part in err.get("loc", ())],
            "msg": str(err.get("msg", "Invalid value")),
            "type": str(err.get("type", "validation_error")),
        }
        for err in exc.errors()
    ]
    return build_problem_response(
        request=request,
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        code="VALIDATION_ERROR",
        title="Request Validation Failed",
        message="One or more request parameters failed schema validation.",
        details={"issues": sanitized_fields},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Never leak stack traces, SQL queries, file paths, or credentials in HTTP responses.
    logger.exception(
        "Unhandled server exception (%s)",
        type(exc).__name__,
        extra={"path": request.url.path, "status_code": 500, "error_code": "INTERNAL_ERROR"},
    )
    return build_problem_response(
        request=request,
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        code="INTERNAL_SERVER_ERROR",
        title="Internal Server Error",
        message="An unexpected internal error occurred.",
    )
