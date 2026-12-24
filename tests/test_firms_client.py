"""Tests for FirmsClient 5-day chunking, retries, and secret redaction."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from humo_platform.ingestion.firms_client import FirmsClient


def test_iter_windows_max_5_days():
    wins = list(FirmsClient.iter_windows("2025-02-16", "2025-02-28", step_days=5))
    assert wins == [("2025-02-16", 5), ("2025-02-21", 5), ("2025-02-26", 3)]


def test_client_retries_and_redacts_secret_on_error():
    mock_session = MagicMock()
    resp_429 = MagicMock(status_code=429, text="rate limit")
    resp_ok = MagicMock(
        status_code=200,
        text="latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_ti5,frp,daynight,type\n"
             "-42.9,-71.6,330.0,0.4,0.4,2025-02-20,0430,N,VIIRS,h,2,290.0,35.0,N,0\n",
    )
    mock_session.get.side_effect = [resp_429, resp_ok]

    client = FirmsClient(api_key="SECRET_FIRMS_KEY_XYZ", pause_sec=0.0, session=mock_session)
    res = client.fetch_range(["VIIRS_SNPP_SP"], "-72,-43,-71,-42", "2025-02-20", "2025-02-20")
    assert len(res) == 1
    assert len(res[0][1]) == 1

    # Now test invalid key error redaction
    resp_bad = MagicMock(status_code=400, text="Invalid MAP_KEY SECRET_FIRMS_KEY_XYZ")
    mock_session.get.side_effect = [resp_bad]
    with pytest.raises(ValueError) as exc_info:
        client.fetch_range(["VIIRS_SNPP_SP"], "-72,-43,-71,-42", "2025-02-20", "2025-02-20")
    assert "SECRET_FIRMS_KEY_XYZ" not in str(exc_info.value)
