"""Structured JSON logging with per-request correlation IDs."""

from __future__ import annotations

import contextvars
import logging
import sys
from typing import Any, Dict

from pythonjsonlogger import jsonlogger

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
tenant_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("tenant_id", default="-")


class ContextJsonFormatter(jsonlogger.JsonFormatter):
    """Inject correlation and tenant metadata into structured log records."""

    def add_fields(
        self,
        log_record: Dict[str, Any],
        record: logging.LogRecord,
        message_dict: Dict[str, Any],
    ) -> None:
        super().add_fields(log_record, record, message_dict)
        log_record["level"] = record.levelname
        log_record["logger"] = record.name
        log_record["request_id"] = request_id_ctx.get()
        log_record["tenant_id"] = tenant_id_ctx.get()


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger for structured JSON output."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler(sys.stdout)
    formatter = ContextJsonFormatter("%(asctime)s %(level)s %(logger)s %(message)s")
    handler.setFormatter(formatter)
    root.handlers = [handler]
