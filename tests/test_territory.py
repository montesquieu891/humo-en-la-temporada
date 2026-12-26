"""Pruebas de las capas territoriales de base (Phase 4, etapa 4.1)."""
from __future__ import annotations

import ast
import hashlib
import json
import os
from dataclasses import replace
from pathlib import Path

import geopandas as gpd
import pytest
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, mapping

from humo_platform.territory import fetch as F
from humo_platform.territory import normalize as N
from humo_platform.territory.checks import length_near, run_controls
from humo_platform.territory.sources import AOI_BUFFERED, BY_KEY, LAYERS, VILLARRICA

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("HUMO_TERRITORY_DATA") or (ROOT / "data" / "platform"))
DEPTOS = BY_KEY["indec_departamentos"]
SQUARE = box(-71.5, -42.0, -71.4, -41.9)


def _doc(geoms, epsg=4326, attr="cde"):
    return json.dumps({
        "crs": {"properties": {"name": f"urn:ogc:def:crs:EPSG::{epsg}"}},
        "features": [{"id": f"x.{i}", "geometry": mapping(g), "properties": {attr: str(i), "nam": f"n{i}"}}
                     for i, g in enumerate(geoms)]}).encode()


def _fake_service(monkeypatch, geoms, declared=None, page=None):
    declared = len(geoms) if declared is None else declared
    monkeypatch.setattr(F, "PAGE_SIZE", page or 2000)

    def request(url, params=None, data=None, timeout=0):
        if params.get("resultType") == "hits":
            return f'<x numberMatched="{declared}"/>'.encode()
        a = params["startIndex"]
        doc = json.loads(_doc(geoms))
        doc["features"] = doc["features"][a:a + params["count"]]
        return json.dumps(doc).encode()

    monkeypatch.setattr(F, "_request", request)


def test_truncated_download_fails_and_leaves_nothing(monkeypatch, tmp_path):
    _fake_service(monkeypatch, [SQUARE] * 3, declared=5)
    with pytest.raises(F.IncompleteDownload):
        F.fetch_layer(DEPTOS, tmp_path)
    assert not list(tmp_path.rglob("*.json"))


def test_pagination_retrieves_everything(monkeypatch, tmp_path):
    _fake_service(monkeypatch, [SQUARE] * 5, page=2)
    meta = json.loads((F.fetch_layer(DEPTOS, tmp_path) / "fetch.json").read_text(encoding="utf-8"))
    assert meta["expected_count"] == meta["retrieved_count"] == 5 and len(meta["files"]) == 3


def test_modified_raw_file_is_rejected(monkeypatch, tmp_path):
    _fake_service(monkeypatch, [SQUARE])
    raw = F.fetch_layer(DEPTOS, tmp_path)
    (raw / "page_000.json").write_bytes(_doc([SQUARE, SQUARE]))
    with pytest.raises(ValueError, match="modificado"):
        N.build_layer(DEPTOS, tmp_path)


def test_same_content_keeps_version_and_change_creates_another(monkeypatch, tmp_path):
    _fake_service(monkeypatch, [SQUARE])
    F.fetch_layer(DEPTOS, tmp_path)
    first, new = N.build_layer(DEPTOS, tmp_path)
    before = (first / "layer.parquet").read_bytes()
    assert new and N.build_layer(DEPTOS, tmp_path) == (first, False)
    raw = F.latest_raw(DEPTOS, tmp_path)
    raw.rename(raw.with_name("20000101T000000Z"))
    _fake_service(monkeypatch, [SQUARE, box(-71.3, -42.0, -71.2, -41.9)])
    F.fetch_layer(DEPTOS, tmp_path)
    second, new = N.build_layer(DEPTOS, tmp_path)
    assert new and second != first and (first / "layer.parquet").read_bytes() == before
    manifest = json.loads((second / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["supersedes"].endswith("#" + first.name[-8:])


def test_sharp_drop_in_records_is_rejected(tmp_path):
    def layer(n):
        return N.normalize(DEPTOS, [{"_source_id": str(i), "cde": str(i)} for i in range(n)], [SQUARE] * n, 4326)

    for n, ok in ((10, True), (9, True), (5, False)):
        gdf, stats = layer(n)
        args = ("k", "territorial", gdf, {"retrieved_at_utc": f"2026-01-{11 - n % 10:02d}T00:00:00Z", "counts": stats}, tmp_path)
        if ok:
            N.write_version(*args)
        else:
            with pytest.raises(ValueError, match="versión anterior"):
                N.write_version(*args)


def test_reprojects_repairs_and_counts_what_it_drops():
    bowtie = Polygon([(-71.5, -42), (-71.4, -41.9), (-71.4, -42), (-71.5, -41.9)])
    far = box(-60, -35, -59, -34)
    gdf, st = N.normalize(DEPTOS, [{"_source_id": str(i), "cde": str(i)} for i in range(4)], [bowtie, far, None, SQUARE], 4326)
    assert gdf.is_valid.all() and st["repaired"] == 1 and st["outside_area_dropped"] == 1 and st["null_geometry"] == 1
    assert st["rows"] == 2 and set(gdf.geom_type) == {"MultiPolygon"}
    to_merc = Transformer.from_crs(4326, 3857, always_xy=True).transform
    merc = shapely.transform(SQUARE, to_merc, interleaved=False)
    out, _ = N.normalize(DEPTOS, [{"_source_id": "a", "cde": "a"}], [merc], 3857)
    assert out.geometry[0].bounds == pytest.approx(SQUARE.bounds, abs=1e-7)


def test_single_point_lines_are_dropped_and_counted():
    ok, dot = LineString([(-71.5, -42), (-71.4, -42)]), LineString([(-71.5, -42), (-71.5, -42)])
    gdf, st = N.normalize(BY_KEY["energia_at_lineas"], [{"_source_id": "1"}, {"_source_id": "2"}], [ok, dot], 4326)
    assert len(gdf) == 1 and st["degenerate_dropped"] == 1 and gdf.source_feature_id[0] == "1"


def test_repeated_identifiers_are_kept_unique_and_hash_ignores_row_order():
    props = [{"_source_id": s, "cde": "1"} for s in "ab"] + [{"_source_id": "c", "cde": "2"}]
    a, st = N.normalize(DEPTOS, props, [SQUARE] * 3, 4326)
    b, _ = N.normalize(DEPTOS, props[::-1], [SQUARE] * 3, 4326)
    assert st["repeated_uid"] == 1 and a.feature_uid.is_unique and N.content_sha256(a) == N.content_sha256(b)


def test_length_near_measures_known_overlap():
    a = gpd.GeoDataFrame(geometry=[LineString([(-71.5, -42), (-71.4, -42)])], crs=4326)
    b = gpd.GeoDataFrame(geometry=[LineString([(-71.5, -42), (-71.45, -42)])], crs=4326)
    r = length_near(a, b, (25,), box(-72, -43, -71, -41))
    assert r["km"] == pytest.approx(8.3, abs=0.1) and r["pct_within_25m"] == pytest.approx(50, abs=1)


def test_swapped_axes_are_caught_by_controls():
    good = gpd.GeoDataFrame({"indec_code": ["62021"]}, geometry=[box(-71.4, -41.2, -71.2, -41.1)], crs=4326)
    swapped = gpd.GeoDataFrame({"indec_code": ["62021"]}, geometry=[box(-41.2, -71.4, -41.1, -71.2)], crs=4326)
    layer = replace(DEPTOS, controls=DEPTOS.controls[:1])
    assert run_controls(layer, good)[0]["ok"] and not run_controls(layer, swapped)[0]["ok"]


def test_engine_and_territory_are_independent():
    """D1: ninguna de las dos partes importa a la otra, salvo dentro del propio paquete."""
    def imports(p):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.ImportFrom):
                yield n.module or ""
            elif isinstance(n, ast.Import):
                yield from (a.name for a in n.names)

    for p in (ROOT / "humo_platform").rglob("*.py"):
        inside = p.parent.name == "territory"
        for m in imports(p):
            if inside and m.startswith("humo_platform"):
                assert m.startswith("humo_platform.territory"), f"{p}: {m}"
            if not inside:
                assert not m.startswith("humo_platform.territory"), f"{p}: {m}"


def test_osm_is_kept_apart_and_every_layer_declares_its_license():
    assert {x.schema for x in LAYERS if x.agency == "OpenStreetMap"} == {"territorial_odbl"}
    assert all(x.schema == "territorial" for x in LAYERS if x.agency != "OpenStreetMap")
    assert all(x.license[0] in {"clear", "ambiguous", "undeclared", "restricted"} and x.license[1] for x in LAYERS)
    assert len({x.key for x in LAYERS}) == len(LAYERS)


# --- Integridad de las capas descargadas. Los GeoParquet no se versionan: en un clon limpio se omiten. ---

def _built(key):
    try:
        d = N.latest_version(key, DATA)
    except FileNotFoundError:
        pytest.skip(f"{key} no está descargada")
    if not (d / "layer.parquet").exists():
        pytest.skip(f"{key}: falta el GeoParquet")
    return gpd.read_parquet(d / "layer.parquet"), json.loads((d / "manifest.json").read_text(encoding="utf-8")), d


@pytest.mark.parametrize("key", [x.key for x in LAYERS])
def test_built_layer_integrity(key):
    layer = BY_KEY[key]
    gdf, m, d = _built(key)
    if m["expected_count"] is not None:
        assert m["expected_count"] == m["retrieved_count"]
    c = m["counts"]
    assert c["read"] == m["retrieved_count"]
    assert c["read"] - c["null_geometry"] - c["degenerate_dropped"] - c["outside_area_dropped"] == c["rows"] == len(gdf) > 0
    assert hashlib.sha256((d / "layer.parquet").read_bytes()).hexdigest() == m["file"]["sha256"]
    assert N.content_sha256(gdf) == m["content_sha256"] and m["layer_version_id"].endswith(m["content_sha256"][:8])
    assert gdf.crs.to_epsg() == 4326 and gdf.is_valid.all() and not gdf.is_empty.any()
    assert gdf.feature_uid.is_unique and gdf.intersects(box(*AOI_BUFFERED)).all()
    assert (gdf.repair_area_change <= N.REPAIR_REVIEW_FRACTION).all()
    assert not gdf.name.dropna().str.contains("\ufffd|Ã|Â").any()
    assert m["license_text"] and m["license_status"] and m["reference_note"]
    assert not {"user", "uid"} & set().union(*(json.loads(s) for s in gdf.source_attributes.head(50)))
    assert all(r["ok"] for r in run_controls(layer, gdf))


def test_coverage_excludes_chile():
    gdf, m, _ = _built("cobertura_argentina")
    land = gdf.geometry[0]
    assert isinstance(land, MultiPolygon) and land.is_valid
    assert not land.contains(Point(*VILLARRICA)) and land.contains(Point(-71.3103, -41.1335))
    assert m["derived_from"][0].startswith("indec_departamentos@")
