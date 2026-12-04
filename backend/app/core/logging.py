import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


class PrivacyAwareJsonFormatter(logging.Formatter):
    """Structured JSON log formatter attaching request correlation IDs safely."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id_ctx.get(),
            "message": record.getMessage(),
        }
        for key in ("method", "path", "status_code", "duration_ms", "error_code"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(level: str = "INFO") -> None:
    """Configure root and application loggers without exposing request payloads."""
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    handler = logging.StreamHandler()
    handler.setFormatter(PrivacyAwareJsonFormatter())
    root_logger.handlers = [handler]

    for uvicorn_logger in ("uvicorn.access", "uvicorn.error"):
        lg = logging.getLogger(uvicorn_logger)
        lg.handlers = [handler]
        lg.propagate = False
