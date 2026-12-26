"""Structured JSON logging with automatic secret redaction."""
from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Iterable, Optional


_SECRET_PATTERNS = [
    # Up to the LAST @ before the host: a password may contain one.
    re.compile(r"(\b[a-z][a-z0-9+.\-]*://[^:/@\s]+:)([^\s/]+)(@)", re.IGNORECASE),
    re.compile(r"(/api/(?:area|country|data_availability)/csv/)([^/]+)(/)", re.IGNORECASE),
    re.compile(r"(\b(?:[a-z_]*api_?key|map_key|firms_key|[a-z_]*token|password|passwd|pwd|secret)[\"']?\s*[=:]\s*[\"']?)([^\s&\"',;}]+)()", re.IGNORECASE),
    re.compile(r"(\bBearer\s+)([^\s\"',;}]+)()", re.IGNORECASE),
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


def _redact(value: object, secrets: Iterable[str]) -> object:
    """Redact inside containers too. Keys are names, not secrets, except when the name says that the value is one."""
    if isinstance(value, str):
        return redact_text(value, secrets)
    if isinstance(value, dict):
        return {k: "***REDACTED***" if isinstance(k, str) and v and _SECRET_NAME.fullmatch(k) else _redact(v, secrets) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_redact(v, secrets) for v in value]
    return value if value is None or isinstance(value, (bool, int, float)) else redact_text(str(value), secrets)


_SECRET_NAME = re.compile(r"(?:[a-z_]*api_?key|map_key|firms_key|[a-z_]*token|password|passwd|pwd|secret)", re.IGNORECASE)


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON with secret redaction."""

    def __init__(self, secrets: Optional[list[str]] = None) -> None:
        super().__init__()
        self._secrets: list[str] = []
        self.add_secrets(secrets)

    def add_secrets(self, secrets: Optional[Iterable[str]]) -> None:
        self._secrets += [s for s in (secrets or []) if s and s not in self._secrets]

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "msg": redact_text(record.getMessage(), self._secrets),
        }
        if hasattr(record, "extra_fields") and isinstance(record.extra_fields, dict):
            payload.update(_redact(record.extra_fields, self._secrets))
        if record.exc_info:
            payload["exc"] = redact_text(self.formatException(record.exc_info), self._secrets)
        return json.dumps(payload, ensure_ascii=False, default=str)


class _StderrHandler(logging.StreamHandler):
    """Writes to the current stderr. If that fails it says so and nothing else: the default prints the record unredacted."""

    def __init__(self) -> None:
        logging.Handler.__init__(self)
        self._chosen = None

    @property
    def stream(self):
        return self._chosen or sys.stderr

    @stream.setter
    def stream(self, value) -> None:
        self._chosen = value

    def handleError(self, record: logging.LogRecord) -> None:
        try:
            sys.stderr.write(f"humo: a log record of {record.name} could not be written ({sys.exc_info()[0].__name__})\n")
        except Exception:
            pass


def get_logger(name: str = "humo_platform", level: int = logging.INFO, secrets: Optional[list[str]] = None) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level)
    if not logger.handlers:
        handler = _StderrHandler()
        handler.setFormatter(JsonFormatter(secrets=secrets))
        logger.addHandler(handler)
        logger.propagate = False
    else:  # the logger lives as long as the process: a key given later must be redacted as well
        for handler in logger.handlers:
            if isinstance(handler.formatter, JsonFormatter):
                handler.formatter.add_secrets(secrets)
    return logger
