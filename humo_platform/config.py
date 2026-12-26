"""Centralized configuration via environment variables (pydantic-settings).

Relative paths (database, data_dir) are resolved against `project_root()`, never against the current folder: running a
command from another folder must not open a second, empty database that looks like "no events".
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import date
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Period of the published catalogue (raw files: 2023-11-03 to 2026-03-03) with a margin for what could overlap its events.
# 64 of its events are reserved for the independent audit.
RESERVED_PERIOD = (date(2023, 7, 1), date(2026, 3, 31))


def project_root() -> Path:
    """HUMO_HOME, or the source checkout that contains this package, or the current folder for an installed package."""
    if home := os.getenv("HUMO_HOME"):
        return Path(home).expanduser().resolve()
    checkout = Path(__file__).resolve().parents[1]
    return checkout if (checkout / "pyproject.toml").is_file() else Path.cwd()


def parse_bbox(value: str) -> tuple[float, float, float, float]:
    """west,south,east,north in WGS84 degrees. FIRMS answers a swapped box with zero rows, which looks like "no fires"."""
    try:
        w, s, e, n = (float(x) for x in value.split(","))
    except ValueError:
        raise ValueError("bbox must be four numbers: west,south,east,north") from None
    if not all(map(math.isfinite, (w, s, e, n))) or not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        raise ValueError("bbox must be west,south,east,north with west < east and south < north, in degrees")
    return w, s, e, n


def check_sources(sources: list[str]) -> list[str]:
    from humo_platform.ingestion.firms_client import SUPPORTED_FIRMS_SOURCES
    unknown = sorted(set(sources) - SUPPORTED_FIRMS_SOURCES)
    if unknown or not sources:
        raise ValueError(f"unknown FIRMS source: {', '.join(unknown) or '(empty)'}. Valid: {', '.join(sorted(SUPPORTED_FIRMS_SOURCES))}")
    return sources


def _anchor(path: Path) -> Path:
    """Left as written when the command runs from the root: the stored provenance then has no personal folders."""
    root = project_root()
    return path if path.is_absolute() or Path.cwd().resolve() == root.resolve() else root / path


class Settings(BaseSettings):
    """Runtime settings for HUMO Fire Detection Engine."""

    model_config = SettingsConfigDict(
        env_prefix="HUMO_",
        extra="ignore",
    )

    # Credentials (read from FIRMS_KEY or HUMO_FIRMS_KEY)
    firms_key: Optional[str] = Field(default=None, repr=False)

    # Database: PostgreSQL+PostGIS or local SQLite fallback
    database_url: str = Field(
        default="sqlite:///data/platform/humo_platform.db",
        validate_default=True,
        repr=False,
    )

    # Patagonia AOI (west, south, east, north)
    bbox: str = Field(default="-72.3,-43.4,-70.5,-39.4")
    firms_sources: str = Field(
        default="VIIRS_SNPP_SP,VIIRS_NOAA20_SP,VIIRS_NOAA21_SP,MODIS_SP"
    )
    firms_max_days_per_call: int = Field(default=5, ge=1, le=5)
    firms_request_pause_sec: float = Field(default=0.8, ge=0.0)

    # Storage & versioning
    data_dir: Path = Field(default=Path("data/platform"), validate_default=True)
    engine_version: str = Field(default="1.3.2")

    # Spatiotemporal association parameters
    base_assoc_km: float = Field(default=3.5, gt=0.0)
    max_gap_hours: float = Field(default=120.0, gt=0.0)
    overpass_gap_minutes: float = Field(default=30.0, gt=0.0)
    cooling_hours: float = Field(default=24.0, gt=0.0)
    close_hours: float = Field(default=168.0, gt=0.0)
    local_tz_offset_hours: int = Field(default=-3)

    # NRT -> SP reconciliation tolerances
    nrt_sp_time_tol_sec: float = Field(default=120.0, ge=0.0)
    nrt_sp_dist_tol_km: float = Field(default=0.45, ge=0.0)
    nrt_sp_modis_dist_tol_km: float = Field(default=1.2, ge=0.0)

    @field_validator("bbox")
    @classmethod
    def _check_bbox(cls, v: str) -> str:
        parse_bbox(v)
        return v  # the text itself is part of config_hash: it is not reformatted

    @field_validator("firms_sources")
    @classmethod
    def _check_sources(cls, v: str) -> str:
        check_sources([s.strip() for s in v.split(",") if s.strip()])
        return v

    @field_validator("data_dir")
    @classmethod
    def _anchor_data_dir(cls, v: Path) -> Path:
        return _anchor(v)

    @field_validator("database_url")
    @classmethod
    def _anchor_sqlite(cls, v: str) -> str:
        prefix, sep, name = v.partition("sqlite:///")
        if prefix or not sep or not name or name.startswith((":memory:", "file:")):
            return v
        path = _anchor(Path(name))
        return f"sqlite:///{path.as_posix()}" if path != Path(name) else v

    @property
    def sources_list(self) -> list[str]:
        return [s.strip() for s in self.firms_sources.split(",") if s.strip()]

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def derived_dir(self) -> Path:
        return self.data_dir / "derived"

    def config_hash(self) -> str:
        payload = {
            "bbox": self.bbox,
            "firms_sources": self.sources_list,
            "engine_version": self.engine_version,
            "base_assoc_km": self.base_assoc_km,
            "max_gap_hours": self.max_gap_hours,
            "overpass_gap_minutes": self.overpass_gap_minutes,
            "cooling_hours": self.cooling_hours,
            "close_hours": self.close_hours,
            "local_tz_offset_hours": self.local_tz_offset_hours,
            "nrt_sp_time_tol_sec": self.nrt_sp_time_tol_sec,
            "nrt_sp_dist_tol_km": self.nrt_sp_dist_tol_km,
            "nrt_sp_modis_dist_tol_km": self.nrt_sp_modis_dist_tol_km,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def get_settings(env_file: Optional[str | Path] = None) -> Settings:
    """Load <project_root>/.env.platform and then .env, without overriding variables that are already set."""
    if env_file and not Path(env_file).is_file():
        raise FileNotFoundError(f"environment file not found: {env_file}")
    for candidate in [env_file, project_root() / ".env.platform", project_root() / ".env"]:
        if candidate and Path(candidate).is_file():
            load_dotenv(candidate, override=False)
    firms_key = os.getenv("HUMO_FIRMS_KEY") or os.getenv("FIRMS_KEY")
    return Settings(firms_key=firms_key)
