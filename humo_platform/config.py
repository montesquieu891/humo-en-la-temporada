"""Centralized configuration via environment variables (pydantic-settings)."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for HUMO Fire Detection Engine."""

    model_config = SettingsConfigDict(
        env_prefix="HUMO_",
        extra="ignore",
    )

    # Credentials (read from FIRMS_KEY or HUMO_FIRMS_KEY)
    firms_key: Optional[str] = Field(default=None)

    # Database: PostgreSQL+PostGIS or local SQLite fallback
    database_url: str = Field(
        default="sqlite:///data/platform/humo_platform.db",
    )

    # Patagonia AOI (west, south, east, north)
    bbox: str = Field(default="-72.3,-43.4,-70.5,-39.4")
    firms_sources: str = Field(
        default="VIIRS_SNPP_SP,VIIRS_NOAA20_SP,VIIRS_NOAA21_SP,MODIS_SP"
    )
    firms_max_days_per_call: int = Field(default=5, ge=1, le=5)
    firms_request_pause_sec: float = Field(default=0.8, ge=0.0)

    # Storage & versioning
    data_dir: Path = Field(default=Path("data/platform"))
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
    """Load environment from .env / .env.platform without overriding explicit env vars."""
    for candidate in [env_file, ".env.platform", ".env"]:
        if candidate and Path(candidate).exists():
            load_dotenv(candidate, override=False)
    firms_key = os.getenv("HUMO_FIRMS_KEY") or os.getenv("FIRMS_KEY")
    return Settings(firms_key=firms_key)
