"""SYNTHETIC. Tests for Bronze raw archival store and strict FIRMS CSV parser."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from humo_platform.ingestion.bronze import RAW_REF_PREFIX, BronzeError, BronzeStore, RawFetch, sha256_bytes
from humo_platform.ingestion.firms_csv import (
    FirmsApiError,
    FirmsRateLimitError,
    FirmsSchemaError,
    FirmsTruncatedError,
    parse_firms_csv,
)

VIIRS_HEADER = (
    "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,"
    "satellite,instrument,confidence,version,bright_ti5,frp,daynight,type\n"
)
VIIRS_ROW = "-41.12345,-71.54321,330.5,0.4,0.4,2022-01-15,0430,N,VIIRS,n,2,290.1,12.3,N,0\n"
MODIS_HEADER = (
    "latitude,longitude,brightness,scan,track,acq_date,acq_time,"
    "satellite,instrument,confidence,version,bright_t31,frp,daynight,type\n"
)


def test_bronze_atomic_put_get_dedup_and_corruption(tmp_path: Path) -> None:
    store = BronzeStore(tmp_path / "bronze", secrets=["SUPER_SECRET_KEY"])
    raw = (VIIRS_HEADER + VIIRS_ROW).encode("utf-8")
    t0 = datetime(2022, 1, 15, 12, 0, tzinfo=timezone.utc)
    fetch = RawFetch.build(
        kind="firms_area_api",
        raw=raw,
        rows=1,
        source_product="VIIRS_SNPP_SP",
        request={"source": "VIIRS_SNPP_SP", "days": 5},
        http_status=200,
        fetched_at_utc=t0,
    )
    assert fetch.raw_ref == RAW_REF_PREFIX + sha256_bytes(raw)
    store.put(raw, fetch)
    assert store.get(fetch.sha256) == raw
    assert store.problems() == []
    assert [f.fetch_id for f in store.fetches()] == [fetch.fetch_id]

    # Corrupting the stored object is detected by get() and problems()
    obj_path = store.object_path(fetch.sha256)
    obj_path.write_bytes(raw + b"corrupted")
    with pytest.raises(BronzeError, match="altered"):
        store.get(fetch.sha256)
    probs = store.problems()
    assert len(probs) == 1 and fetch.fetch_id in probs[0]

    # put() heals a corrupted object if re-supplied with matching bytes
    store.put(raw, fetch)
    assert store.get(fetch.sha256) == raw
    assert store.problems() == []


def test_bronze_rejects_secrets_and_mismatched_hash(tmp_path: Path) -> None:
    store = BronzeStore(tmp_path / "bronze", secrets=["MY_API_KEY_123"])
    raw_with_secret = b"error: invalid key MY_API_KEY_123"
    fetch_secret = RawFetch.build("firms_area_api", raw_with_secret, 0)
    with pytest.raises(BronzeError, match="API key"):
        store.put(raw_with_secret, fetch_secret)

    raw_ok = VIIRS_HEADER.encode("utf-8")
    fetch_req_secret = RawFetch.build("firms_area_api", raw_ok, 0, request={"key": "MY_API_KEY_123"})
    with pytest.raises(BronzeError, match="API key"):
        store.put(raw_ok, fetch_req_secret)

    fetch_bad_sha = RawFetch.build("local_file", b"other", 0)
    with pytest.raises(BronzeError, match="does not describe"):
        store.put(raw_ok, fetch_bad_sha)


def test_firms_csv_strict_parsing_and_error_classes() -> None:
    # Empty body -> FirmsApiError
    with pytest.raises(FirmsApiError, match="empty body"):
        parse_firms_csv(b"   \n\n")

    # Rate limit message -> FirmsRateLimitError
    with pytest.raises(FirmsRateLimitError):
        parse_firms_csv(b"Exceeded allowed transaction limit per 10 minutes")

    # HTML / non-FIRMS body -> FirmsApiError
    with pytest.raises(FirmsApiError, match="not a FIRMS table"):
        parse_firms_csv(b"<html><body>502 Bad Gateway</body></html>")

    # Missing product-specific columns -> FirmsSchemaError
    with pytest.raises(FirmsSchemaError, match="missing columns"):
        parse_firms_csv(MODIS_HEADER.encode("utf-8"), source_product="VIIRS_SNPP_SP")

    # Duplicate columns -> FirmsSchemaError
    with pytest.raises(FirmsSchemaError, match="repeated columns"):
        parse_firms_csv((VIIRS_HEADER.strip() + ",frp\n").encode("utf-8"))

    # Truncated / uneven row -> FirmsTruncatedError
    with pytest.raises(FirmsTruncatedError, match="do not have"):
        parse_firms_csv((VIIRS_HEADER + "-41.1,-71.5,330.5\n").encode("utf-8"), source_product="VIIRS_SNPP_SP")

    # Cut last row ending with trailing comma and no newline -> FirmsTruncatedError
    with pytest.raises(FirmsTruncatedError, match="last row was cut"):
        parse_firms_csv((VIIRS_HEADER + VIIRS_ROW.rsplit(",", 1)[0] + ",").encode("utf-8"))

    # Header-only valid response -> 0-row DataFrame
    df_empty = parse_firms_csv(VIIRS_HEADER.encode("utf-8"), source_product="VIIRS_SNPP_SP")
    assert df_empty.empty

    # Valid row normalizes text columns
    df = parse_firms_csv((VIIRS_HEADER + VIIRS_ROW).encode("utf-8"), source_product="VIIRS_SNPP_SP")
    assert len(df) == 1
    assert df.loc[0, "confidence"] == "n"
    assert df.loc[0, "version"] == "2"
