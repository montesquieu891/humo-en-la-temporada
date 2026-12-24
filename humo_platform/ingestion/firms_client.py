"""NASA FIRMS Area API client supporting VIIRS (S-NPP, NOAA-20, NOAA-21) and MODIS."""
from __future__ import annotations

import io
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd
import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from humo_platform.logging_utils import redact_text

FIRMS_AREA_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{source}/{bbox}/{days}/{start}"

SUPPORTED_FIRMS_SOURCES = {
    "VIIRS_SNPP_SP",
    "VIIRS_SNPP_NRT",
    "VIIRS_NOAA20_SP",
    "VIIRS_NOAA20_NRT",
    "VIIRS_NOAA21_SP",
    "VIIRS_NOAA21_NRT",
    "MODIS_SP",
    "MODIS_NRT",
}


class FirmsApiError(RuntimeError):
    """Raised when FIRMS returns an HTTP or API-level error."""


class FirmsClient:
    """Fetches FIRMS detections in <=5-day chunks with retries and optional immutable raw archival."""

    def __init__(
        self,
        api_key: str,
        max_days_per_call: int = 5,
        pause_sec: float = 0.8,
        timeout_sec: int = 60,
        session: Optional[requests.Session] = None,
    ) -> None:
        if not api_key:
            raise ValueError("FIRMS API key is required.")
        if not 1 <= max_days_per_call <= 5:
            raise ValueError("FIRMS API allows between 1 and 5 days per area request.")
        self.api_key = api_key
        self.max_days_per_call = max_days_per_call
        self.pause_sec = pause_sec
        self.timeout_sec = timeout_sec
        self.session = session or requests.Session()

    @staticmethod
    def iter_windows(start_date: str, end_date: str, step_days: int = 5) -> Iterable[tuple[str, int]]:
        d = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        if d > end:
            raise ValueError(f"start_date {start_date} > end_date {end_date}")
        while d <= end:
            span = min(step_days, (end - d).days + 1)
            yield d.isoformat(), span
            d += timedelta(days=span)

    @retry(
        retry=retry_if_exception_type((requests.RequestException, FirmsApiError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def _fetch_window(self, source: str, bbox: str, start_date: str, days: int) -> pd.DataFrame:
        url = FIRMS_AREA_URL.format(
            key=self.api_key,
            source=source,
            bbox=bbox,
            days=days,
            start=start_date,
        )
        try:
            resp = self.session.get(url, timeout=self.timeout_sec)
        except requests.RequestException as exc:
            raise requests.RequestException(redact_text(str(exc), [self.api_key])) from None

        body = resp.text.strip()
        if resp.status_code == 429 or resp.status_code >= 500:
            raise FirmsApiError(f"Transient HTTP {resp.status_code} for {source} {start_date}+{days}")
        if resp.status_code != 200 or body.lower().startswith("invalid"):
            safe_msg = redact_text(body[:200], [self.api_key])
            raise ValueError(f"FIRMS rejected request ({source} {start_date}+{days}): HTTP {resp.status_code} - {safe_msg}")

        if not body:
            return pd.DataFrame()
        return pd.read_csv(io.StringIO(body))

    def fetch_range(
        self,
        sources: list[str],
        bbox: str,
        start_date: str,
        end_date: str,
        raw_save_dir: Optional[Path] = None,
    ) -> list[tuple[str, pd.DataFrame, str]]:
        """Fetch multiple sources over [start_date, end_date]. Returns list of (source, df, origin_ref)."""
        results: list[tuple[str, pd.DataFrame, str]] = []
        for source in sources:
            if source not in SUPPORTED_FIRMS_SOURCES:
                raise ValueError(f"Unsupported FIRMS source: {source}")
            parts: list[pd.DataFrame] = []
            for win_start, span in self.iter_windows(start_date, end_date, self.max_days_per_call):
                df = self._fetch_window(source, bbox, win_start, span)
                if not df.empty:
                    parts.append(df)
                if self.pause_sec > 0:
                    time.sleep(self.pause_sec)

            combined = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
            origin_ref = f"firms_api:{source}:{bbox}:{start_date}:{end_date}"
            if raw_save_dir is not None and not combined.empty:
                raw_save_dir.mkdir(parents=True, exist_ok=True)
                out_file = raw_save_dir / f"{source}_{start_date}_{end_date}.csv"
                if not out_file.exists():
                    combined.to_csv(out_file, index=False)
                origin_ref = str(out_file)
            results.append((source, combined, origin_ref))
        return results
