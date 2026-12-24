"""Structured JSON logging with automatic secret redaction."""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Iterable, Optional


_SECRET_PATTERNS = [
    re.compile(r"(postgresql(?:\+\w+)?://[^:]+:)([^@]+)(@)", re.IGNORECASE),
    re.compile(r"(/api/area/csv/)([^/]+)(/)", re.IGNORECASE),
]


def redact_text(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Redact API keys and database passwords from strings."""
    out = text
    for sec in extra_secrets:
        if sec and len(sec) >= 6:
            out = out.replace(sec, "***REDACTED***")
    for pat in _SECRET_PATTERNS:
        out = pat.sub(r"\1***REDACTED***\3", out)
    return out


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON with secret redaction."""

    def __init__(self, secrets: Optional[list[str]] = None) -> None:
        super().__init__()
        self._secrets = [s for s in (secrets or []) if s]

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "msg": redact_text(record.getMessage(), self._secrets),
        }
        if hasattr(record, "extra_fields") and isinstance(record.extra_fields, dict):
            for k, v in record.extra_fields.items():
                if isinstance(v, str):
                    payload[k] = redact_text(v, self._secrets)
                else:
                    payload[k] = v
        if record.exc_info:
            payload["exc"] = redact_text(self.formatException(record.exc_info), self._secrets)
        return json.dumps(payload, ensure_ascii=False, default=str)


def get_logger(name: str = "humo_platform", level: int = logging.INFO, secrets: Optional[list[str]] = None) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter(secrets=secrets))
        logger.addHandler(handler)
        logger.propagate = False
    return logger
