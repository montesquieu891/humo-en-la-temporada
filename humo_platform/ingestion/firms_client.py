"""NASA FIRMS Area API client supporting VIIRS (S-NPP, NOAA-20, NOAA-21) and MODIS.

An answer without rows means "FIRMS lists no detections for that request", not "no fire": clouds, gaps between passes,
small fires and dates that the product has not published yet give the same empty table (see `published_range`).
"""
from __future__ import annotations

import logging
import os
import re
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Iterator, Optional

import pandas as pd
import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from humo_platform.ingestion.bronze import BronzeStore, RawFetch, write_atomic
from humo_platform.ingestion.firms_csv import FirmsApiError, FirmsRateLimitError, FirmsSchemaError, FirmsTruncatedError, parse_firms_csv
from humo_platform.logging_utils import redact_text

__all__ = ["FirmsApiError", "FirmsClient", "FirmsRateLimitError", "FirmsSchemaError", "FirmsTruncatedError", "FetchedWindow", "SUPPORTED_FIRMS_SOURCES"]

FIRMS_AREA_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{source}/{bbox}/{days}/{start}"
FIRMS_AVAILABILITY_URL = "https://firms.modaps.eosdis.nasa.gov/api/data_availability/csv/{key}/{source}"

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


class _KeyFilter(logging.Filter):
    """urllib3 logs the full path (which holds the key) at DEBUG level."""

    def __init__(self) -> None:
        super().__init__()
        self.keys: set[str] = set()

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for k in self.keys:
            msg = msg.replace(k, "***REDACTED***")
        record.msg, record.args = msg, ()
        return True


_KEY_FILTER = _KeyFilter()


@dataclass
class FetchedWindow:
    source: str
    start_date: str
    days: int
    df: pd.DataFrame
    raw: bytes
    fetch: RawFetch


class FirmsClient:
    """Fetches FIRMS detections in <=5-day chunks with retries and optional immutable raw archival."""

    def __init__(
        self,
        api_key: str,
        max_days_per_call: int = 5,
        pause_sec: float = 0.8,
        timeout_sec: int = 60,
        session: Optional[requests.Session] = None,
        store: Optional[BronzeStore] = None,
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
        self.store = store
        _KEY_FILTER.keys.add(api_key)
        logging.getLogger("urllib3.connectionpool").addFilter(_KEY_FILTER)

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

    def _get(self, url: str) -> requests.Response:
        try:
            return self.session.get(url, timeout=self.timeout_sec)
        except requests.RequestException as exc:
            raise requests.RequestException(redact_text(str(exc), [self.api_key])) from None

    @retry(
        retry=retry_if_exception_type((requests.RequestException, FirmsApiError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def _fetch_window(self, source: str, bbox: str, start_date: str, days: int) -> FetchedWindow:
        what = f"{source} {start_date}+{days}"
        resp = self._get(FIRMS_AREA_URL.format(key=self.api_key, source=source, bbox=bbox, days=days, start=start_date))
        at = datetime.now(timezone.utc)
        raw_content = getattr(resp, "content", None)
        raw = raw_content if isinstance(raw_content, bytes) else resp.text.encode("utf-8")
        head = raw[:400].decode("utf-8", errors="replace").strip()
        if resp.status_code == 429 or (resp.status_code != 200 and "transaction limit" in head.lower()):
            raise FirmsRateLimitError(f"Transient HTTP {resp.status_code} for {what}: transaction limit")
        if resp.status_code >= 500:
            raise FirmsApiError(f"Transient HTTP {resp.status_code} for {what}")
        if resp.status_code != 200 or head.lower().startswith("invalid"):
            safe_msg = redact_text(head[:200], [self.api_key])
            raise ValueError(f"FIRMS rejected request ({what}): HTTP {resp.status_code} - {safe_msg}")
        try:
            df = parse_firms_csv(raw, source, what)
        except (FirmsApiError, FirmsSchemaError) as exc:
            raise type(exc)(redact_text(str(exc), [self.api_key])) from None
        request = {"endpoint": "api/area/csv", "source": source, "bbox": bbox, "start_date": start_date, "days": days}
        return FetchedWindow(source, start_date, days, df, raw, RawFetch.build("firms_area_api", raw, len(df), source, request, resp.status_code, at))

    def fetch_windows(self, sources: list[str], bbox: str, start_date: str, end_date: str) -> Iterator[FetchedWindow]:
        """One item per request. With a store, each answer is archived before the next request: a later failure loses nothing."""
        if bad := [s for s in sources if s not in SUPPORTED_FIRMS_SOURCES]:
            raise ValueError(f"Unsupported FIRMS source: {bad[0]}")
        for source in sources:
            for win_start, span in self.iter_windows(start_date, end_date, self.max_days_per_call):
                w = self._fetch_window(source, bbox, win_start, span)
                if self.store is not None:
                    self.store.put(w.raw, w.fetch)
                yield w
                if self.pause_sec > 0:
                    time.sleep(self.pause_sec)

    def published_range(self, source: str) -> Optional[tuple[date, date]]:
        """First and last date FIRMS has published for a product, or None if it cannot be known (never guessed)."""
        try:
            resp = self._get(FIRMS_AVAILABILITY_URL.format(key=self.api_key, source=source))
            m = re.search(rf"^\s*{re.escape(source)}\s*,\s*(\d{{4}}-\d\d-\d\d)\s*,\s*(\d{{4}}-\d\d-\d\d)", resp.text, re.MULTILINE) if resp.status_code == 200 else None
            return (date.fromisoformat(m[1]), date.fromisoformat(m[2])) if m else None
        except Exception:  # an auxiliary query must not stop an ingestion that already has its data
            return None

    def fetch_range(
        self,
        sources: list[str],
        bbox: str,
        start_date: str,
        end_date: str,
        raw_save_dir: Optional[Path] = None,
    ) -> list[tuple[str, pd.DataFrame, str]]:
        """Fetch multiple sources over [start_date, end_date]. Returns list of (source, df, origin_ref).

        `raw_save_dir` writes a joined, re-serialised CSV for inspection; the exact bytes live in the bronze store.
        """
        parts: dict[str, list[pd.DataFrame]] = {s: [] for s in sources}
        for w in self.fetch_windows(sources, bbox, start_date, end_date):
            if not w.df.empty:
                parts[w.source].append(w.df)
        results: list[tuple[str, pd.DataFrame, str]] = []
        for source, dfs in parts.items():
            combined = pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame()
            origin_ref = f"firms_api:{source}:{bbox}:{start_date}:{end_date}"
            if raw_save_dir is not None and not combined.empty:
                body = combined.to_csv(index=False, lineterminator="\n").encode("utf-8")
                out_file = Path(raw_save_dir) / f"{source}_{start_date}_{end_date}.csv"
                if out_file.exists() and out_file.read_bytes() != body:  # never point to a file that lacks these rows
                    out_file = out_file.with_name(f"{out_file.stem}__{RawFetch.build('local_file', body, len(combined)).sha256[:12]}.csv")
                if out_file.exists():
                    os.utime(out_file)  # received again now: `reconstruct-history` reads the files in this order
                else:
                    write_atomic(out_file, body)
                origin_ref = str(out_file)
            results.append((source, combined, origin_ref))
        return results
