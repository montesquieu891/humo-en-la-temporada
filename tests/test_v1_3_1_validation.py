"""Phase 1.3.1: radiometry, burn-scar decision, MCD64A1 statuses, sampling, metrics and published artefacts."""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import rasterio
import requests

from humo_platform.validation.mcd64a1 import AssetError, classify_failure, read_item, summarise
from humo_platform.validation.metrics import NOT_CALCULABLE, compute_validation_report, documentary_precision
from humo_platform.validation.s2_dnbr import decide
from humo_platform.validation.s2_radiometry import infer_offset_state, nbr, pixel_quality, to_reflectance
from humo_platform.validation.sampling import assign_sites, draw_prospective_sample

V = Path("data/platform/validation/v1_3_1")


# ---------------------------------------------------------------- radiometry
def test_offset_state_is_read_from_pixels():
    rng = np.random.default_rng(0)
    applied = rng.integers(1, 3000, 50_000)
    assert infer_offset_state(applied)[0] == "already_applied"
    assert infer_offset_state(applied + 1000)[0] == "not_applied"
    assert infer_offset_state(np.zeros(5000, int))[0] == "unresolved"
    with pytest.raises(ValueError):
        to_reflectance(np.array([500]), "unresolved")


def test_both_storage_conventions_give_the_same_reflectance_and_nbr():
    nir, swir = np.array([[3000, 1500]]), np.array([[800, 2500]])
    a, _ = nbr(nir, swir, "already_applied")
    b, _ = nbr(nir + 1000, swir + 1000, "not_applied")
    np.testing.assert_allclose(a, b, atol=1e-6)


def test_double_offset_reproduces_the_impossible_values_of_phase_1_3():
    """IA-001: subtracting 0.1 twice leaves near-zero denominators, hence |dNBR| > 2."""
    nir, swir = 0.13 - 0.1, 0.071 - 0.1
    assert abs((nir - swir) / (nir + swir)) > 2
    good, _ = nbr(np.array([1300]), np.array([710]), "already_applied")
    assert abs(good[0]) < 1


def test_nbr_is_bounded_and_invalid_pixels_are_nan_and_counted_not_clipped():
    rng = np.random.default_rng(1)
    nir, swir = rng.integers(0, 16_000, (200, 200)), rng.integers(0, 16_000, (200, 200))
    nir[0, 0], swir[0, 1], nir[0, 2] = 0, 1, 12_000
    out, q = nbr(nir, swir, "already_applied")
    assert np.isnan(out[~q["ok"]]).all() and (np.abs(out[q["ok"]]) < 1).all()
    assert sum(m.astype(int) for m in q.values()).min() == 1 == sum(m.astype(int) for m in q.values()).max()
    assert q["no_data"][0, 0] and q["non_positive"][0, 1] | q["no_data"][0, 1] and not q["ok"][0, 2]
    assert pixel_quality(np.array([900]), np.array([2000]), "not_applied")["non_positive"][0]


# ---------------------------------------------------------------- decision rule
def _decide(**kw):
    base = dict(mod_ha=5.0, low_ha=8.0, p90=0.4, bg_median=0.0, frac_env={"mod": 0.3, "low": 0.4}, frac_ring={"mod": 0.01, "low": 0.02}, placebo_p=0.01, share_other_event=0.0)
    return decide(**{**base, **kw})[0]


@pytest.mark.parametrize("change,expected", [
    ({}, "burn_scar_detected"),
    ({"mod_ha": 0.2, "low_ha": 1.0}, "no_scar_detected"),
    ({"frac_ring": {"mod": 0.2, "low": 0.3}}, "scar_signal_not_robust"),
    ({"placebo_p": 0.2}, "scar_signal_not_robust"),
    ({"placebo_p": None, "frac_env": {"mod": 0.05, "low": 0.08}, "frac_ring": {"mod": 0, "low": 0}}, "scar_signal_not_robust"),
    ({"share_other_event": 0.6}, "burn_scar_ambiguous_attribution"),
])
def test_decision_rule(change, expected):
    assert _decide(**change) == expected


# ---------------------------------------------------------------- MCD64A1
def _http(code):
    r = requests.Response()
    r.status_code = code
    return requests.HTTPError(response=r)


@pytest.mark.parametrize("exc,status", [
    (_http(403), "asset_access_denied"), (_http(401), "asset_access_denied"), (_http(404), "invalid_asset"), (_http(500), "network_error"),
    (requests.ConnectionError(), "network_error"), (requests.Timeout(), "network_error"),
    (rasterio.errors.RasterioIOError("HTTP response code: 403"), "asset_access_denied"),
    (rasterio.errors.RasterioIOError("not recognized as a supported file format"), "invalid_asset"), (AssetError("invalid_asset", "x"), "invalid_asset"),
])
def test_access_errors_have_explicit_status(exc, status):
    assert classify_failure(exc) == status


def _read(values, rows=None):
    n = len(values)
    return {"rows": np.array(rows or range(n)), "cols": np.zeros(n, int), "values": np.array(values, int), "px_ha": 21.466}


def test_mcd_summary_statuses():
    f, l = date(2025, 2, 10), date(2025, 2, 20)
    s = lambda reads, fails=(), n=1: summarise(reads, list(fails), n, f, l)
    assert s([], n=0)["status"] == "no_items_found"
    assert s([], ["asset_access_denied"])["status"] == "asset_access_denied"
    denied = s([("h12v13", 2025, _read([0, 0]))], ["network_error"], 2)
    assert denied["status"] == "network_error"  # a partial failure is never "no burned area"
    assert s([("h12v13", 2025, _read([0, 0]))])["status"] == "no_burned_area_detected"
    assert s([("h12v13", 2025, _read([-1, -1, 0]))])["status"] == "inconclusive"
    hit = s([("h12v13", 2025, _read([45, 45, 0]))])
    assert hit["status"] == "burn_area_detected" and hit["mcd64a1_burned_ha"] == pytest.approx(42.93)
    late = s([("h12v13", 2025, _read([200]))])
    assert late["status"] == "no_burned_area_detected" and late["burned_pixels_outside_time_window"] == 1


def test_mcd_pixels_of_two_tiles_with_equal_indices_are_not_merged():
    r = summarise([("h12v13", 2025, _read([45])), ("h13v13", 2025, _read([45]))], [], 2, date(2025, 2, 10), date(2025, 2, 20))
    assert r["burned_pixels"] == 2


def test_mcd_reads_a_native_sinusoidal_raster_and_rejects_another_grid(tmp_path):
    from pyproj import Transformer
    from rasterio.transform import from_origin
    from shapely.geometry import Point

    sinu = "+proj=sinu +lon_0=0 +x_0=0 +y_0=0 +R=6371007.181 +units=m +no_defs"
    x, y = Transformer.from_crs(4326, sinu, always_xy=True).transform(-71.5, -42.0)
    px = 463.312716527778
    arr = np.zeros((20, 20), np.int16)
    arr[10, 10] = 45
    ok, bad = tmp_path / "ok.tif", tmp_path / "bad.tif"
    for path, crs, tr in ((ok, sinu, from_origin(x - 10.5 * px, y + 10.5 * px, px, px)), (bad, "EPSG:32719", from_origin(0, 0, 500, 500))):
        with rasterio.open(path, "w", driver="GTiff", width=20, height=20, count=1, dtype="int16", crs=crs, transform=tr) as d:
            d.write(arr, 1)
    item = lambda p: {"id": "MCD64A1.A2025032.h12v13.061.x", "assets": {"Burn_Date": {"href": str(p)}}}
    r = read_item(item(ok), Point(-71.5, -42.0).buffer(0.0005), signer=lambda h: h)
    assert 45 in r["values"] and r["px_ha"] == pytest.approx(21.466, abs=0.001)
    with pytest.raises(AssetError):
        read_item(item(bad), Point(-71.5, -42.0).buffer(0.0005), signer=lambda h: h)


# ---------------------------------------------------------------- sampling and metrics
def test_sites_are_connected_components():
    assert assign_sites([-42.0, -42.03, -42.06, -43.0], [-71.0] * 4, 5.0) == [0, 0, 0, 1]


def test_prospective_sample_is_reproducible_and_disjoint_from_the_original():
    cat = pd.read_csv(V / "catalog_142_with_sites.csv")
    orig = {e["event_id"] for e in json.loads((V / "original_sample.json").read_text(encoding="utf-8"))["events"]}
    pros = json.loads((V / "prospective_validation_sample.json").read_text(encoding="utf-8"))
    again = draw_prospective_sample(cat[~cat.event_id.isin(orig)])
    got = {e["event_id"]: e["inclusion_probability"] for e in pros["events"]}
    assert dict(zip(again.event_id, again.inclusion_probability)) == pytest.approx(got)
    assert not orig & set(got) and not set(got) & set(pros["reserved_for_second_audit"])
    assert len(orig) + len(got) + len(pros["reserved_for_second_audit"]) == len(cat) == 142


def _row(i, site, label="unverified", s2="no_scar_detected", mcd="no_burned_area_detected", tier="probable_wildfire", pi=1.0):
    return dict(event_id=f"E{i}", evidence_tier=tier, detection_count=5, first_seen_utc="2025-01-10", nearest_locality_km=9.0, site_2km=site, site_5km=site, site_10km=site,
                inclusion_probability=pi, documentary_label=label, s2_status=s2, mcd_status=mcd)


def test_unverified_and_conflicting_are_neither_hits_nor_misses():
    rows = [_row(0, 0, "fire"), _row(1, 1, "non_fire"), _row(2, 2), _row(3, 3, "conflicting"), _row(4, 4, "fire", tier="thermal_detection")]
    p = documentary_precision(rows)
    assert (p["k"], p["n"], p["predicted_events"], p["without_label"]) == (1, 2, 4, 2)
    assert p["bounds_all_predicted"] == [0.25, 0.75]
    assert documentary_precision([_row(0, 0)])["estimate"] is None


def test_repeated_events_of_one_site_do_not_buy_precision():
    rows = [_row(i, 0, "fire") for i in range(30)]
    p = documentary_precision(rows)
    assert p["sites"] == 1 and p["ci_95_site"][0] < 0.25 < 0.85 < p["wilson_95_events"][0]


def test_unusable_observations_leave_the_denominator_and_weights_are_applied():
    rows = [_row(0, 0, s2="burn_scar_detected", pi=1.0), _row(1, 1, pi=0.25), _row(2, 2, s2="insufficient_clear_observations", mcd="no_items_found", pi=0.5)]
    r = compute_validation_report(rows, "x", weighted=True)["satellite_corroboration_overall"]["satellite_corroboration"]
    assert (r["k"], r["n"], r["estimate"]) == (1, 2, 0.2)
    with pytest.raises(ValueError):
        compute_validation_report([{**rows[0], "inclusion_probability": None}], "x", weighted=True)


def test_report_has_no_pass_flags_and_declares_what_cannot_be_calculated():
    rep = json.loads((V / "validation_metrics_v1_3_1.json").read_text(encoding="utf-8"))
    for r in rep.values():
        assert r["not_calculable"] == NOT_CALCULABLE
        assert "passed" not in json.dumps(r) and '"recall"' not in json.dumps(r)


# ---------------------------------------------------------------- published artefacts
def test_satellite_results_are_complete_and_physical():
    files = list((V / "satellite").glob("*.json"))
    assert len(files) == 78
    for f in files:
        s = json.loads(f.read_text(encoding="utf-8"))["s2"]
        assert not s.get("share_abs_dnbr_gt_2")
        if s.get("dnbr_max") is not None:
            assert -2 < s["dnbr_min"] <= s["dnbr_max"] < 2


def test_evidence_register_is_traceable_and_holds_no_secrets():
    reg = json.loads((V / "institutional_evidence_register.json").read_text(encoding="utf-8"))
    for r in reg["records"]:
        assert re.match(r"https://[^/]+/.+", r["source_url"]), r["source_url"]
        assert r["archive_sha256"] and r["claim"] and r["published_date"]
        if r["stance"] == "supports":
            assert r["content_verified"] and r["temporal_match"] and r["spatial_match"]
        if r["archive_path"]:
            assert hashlib.sha256(Path(r["archive_path"]).read_bytes()).hexdigest() == r["archive_sha256"]
    for f in V.rglob("*.json"):
        if f.name == "prospective_validation_sample.json" and os.getenv("HUMO_RESERVED_AUDIT") != "1":
            continue
        assert not re.search(r"[?&](sig|se|st|sv)=", f.read_text(encoding="utf-8")), f
