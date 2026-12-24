"""Explicit UTC datetime normalization utilities and SQLAlchemy TypeDecorator for SQLite/PostgreSQL parity."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime
from sqlalchemy.types import TypeDecorator


def ensure_utc(dt: datetime, *, allow_naive_utc: bool = False) -> datetime:
    """
    Normalize a datetime to timezone-aware UTC.

    Naive datetimes are rejected by default with ValueError so timezone-less
    timestamps cannot be silently assumed to be UTC.
    """
    if dt.tzinfo is None or dt.utcoffset() is None:
        if not allow_naive_utc:
            raise ValueError(f"Naive datetime rejected; explicit timezone required: {dt!r}")
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class UTCDateTime(TypeDecorator):
    """
    Timezone-aware UTC DateTime TypeDecorator across PostgreSQL (TIMESTAMPTZ) and SQLite.

    - On write: rejects naive datetimes via ensure_utc(allow_naive_utc=False), normalizes
      aware datetimes to UTC, and strips tzinfo only when binding to SQLite.
    - On read: re-attaches timezone.utc on SQLite naive results (guaranteed UTC by write
      boundary) and normalizes PostgreSQL results to UTC.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: Optional[datetime], dialect) -> Optional[datetime]:
        if value is None:
            return None
        utc_dt = ensure_utc(value, allow_naive_utc=False)
        if dialect.name == "sqlite":
            return utc_dt.replace(tzinfo=None)
        return utc_dt

    def process_result_value(self, value: Optional[datetime], dialect) -> Optional[datetime]:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
