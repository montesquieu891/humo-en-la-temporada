"""Strict reading of FIRMS CSV bytes. A body that is not a FIRMS table is an error, never "zero detections"."""
from __future__ import annotations

import io
import re

import pandas as pd

CORE_COLUMNS = frozenset({"latitude", "longitude", "scan", "track", "acq_date", "acq_time", "satellite", "instrument", "confidence", "version", "frp", "daynight"})
_TEXT = ("acq_date", "acq_time", "satellite", "instrument", "confidence", "version", "daynight")


class FirmsApiError(RuntimeError):
    """FIRMS did not answer with data (limit, outage, truncated or empty body). Worth retrying."""


class FirmsRateLimitError(FirmsApiError):
    """The transaction limit (5000 per 10 minutes) was reached."""


class FirmsTruncatedError(FirmsApiError):
    """The table was cut or has uneven rows."""


class FirmsSchemaError(ValueError):
    """The table no longer has the columns or codes this engine understands. Retrying does not help."""


def _number_text(s: object) -> object:
    """Same text whatever the rest of the column holds: '2' and '2.0' stay, '6.10' -> '6.1' (what pandas inferred)."""
    if isinstance(s, str):
        s = s.strip()
        if re.fullmatch(r"\d+", s):
            return str(int(s))
        if re.fullmatch(r"\d+\.\d+", s):
            return str(float(s))
    return s


def required_columns(source_product: str | None) -> frozenset[str]:
    if not source_product:
        return CORE_COLUMNS
    p = source_product.upper()
    bands = {"brightness", "bright_t31"} if "MODIS" in p else {"bright_ti4", "bright_ti5"}
    return CORE_COLUMNS | bands | ({"type"} if p.endswith("_SP") else set())


def parse_firms_csv(raw: bytes, source_product: str | None = None, what: str = "FIRMS CSV") -> pd.DataFrame:
    """Parse a FIRMS table. Zero rows is a valid answer only when the header is there."""
    text = raw.decode("utf-8-sig", errors="replace")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise FirmsApiError(f"{what}: empty body (a valid answer without detections still has the CSV header)")
    cols = [c.strip().strip('"').lower() for c in lines[0].split(",")]
    if not {"latitude", "longitude"} <= set(cols):
        low = text[:2000].lower()
        kind = FirmsRateLimitError if "limit" in low and ("transaction" in low or "rate" in low or "exceed" in low) else FirmsApiError
        raise kind(f"{what}: the body is not a FIRMS table: {lines[0][:120]!r}")
    if missing := sorted(required_columns(source_product) - set(cols)):
        raise FirmsSchemaError(f"{what}: missing columns {missing}; got {cols}")
    if len(set(cols)) != len(cols):
        raise FirmsSchemaError(f"{what}: repeated columns {cols}")
    if '"' not in text:
        uneven = [i for i, ln in enumerate(lines) if ln.count(",") != len(cols) - 1]
        if uneven:
            raise FirmsTruncatedError(f"{what}: {len(uneven)} of {len(lines) - 1} rows do not have {len(cols)} fields (first: line {uneven[0] + 1})")
        if len(lines) > 1 and not text.endswith("\n") and lines[-1].endswith(","):
            raise FirmsTruncatedError(f"{what}: the last row was cut")
    df = pd.read_csv(io.StringIO("\n".join(lines) + "\n"), dtype={c: str for c in _TEXT}, header=0, names=cols, index_col=False)
    for c in ("satellite", "confidence", "version"):
        df[c] = df[c].map(_number_text)
    return df
