"""Normalización a GeoParquet versionado: EPSG:4326, geometría válida, identificadores y manifiesto."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import box, shape

from humo_platform.territory.fetch import latest_raw
from humo_platform.territory.sources import AOI, AOI_BUFFERED, BY_KEY, Layer

NORMALIZER_VERSION = "1.0.0"
COORD_DECIMALS = 9  # unos 0,1 mm: solo evita ruido de punto flotante entre corridas
REPAIR_REVIEW_FRACTION = 0.001
MIN_COUNT_RATIO = 0.9
EQUAL_AREA = 6933
DIMENSION = {"polygon": 2, "line": 1, "point": 0}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_raw(layer: Layer, raw: Path) -> tuple[list[dict], list, int]:
    """Devuelve atributos, geometrías y EPSG de origen, verificando los hashes de la descarga."""
    meta = json.loads((raw / "fetch.json").read_text(encoding="utf-8"))
    bodies = {}
    for name, info in sorted(meta["files"].items()):
        bodies[name] = (raw / name).read_bytes()
        if _sha(bodies[name]) != info["sha256"]:
            raise ValueError(f"{raw / name}: el archivo crudo fue modificado")
    props, geoms, epsg = [], [], 4326
    if layer.kind == "wfs":
        for body in bodies.values():
            doc = json.loads(body)
            epsg = int(doc["crs"]["properties"]["name"].rsplit(":", 1)[-1])
            for f in doc["features"]:
                props.append({"_source_id": f["id"], **f["properties"]})
                geoms.append(shape(f["geometry"]) if f["geometry"] else None)
    elif layer.kind == "csv_geojson":
        csv.field_size_limit(10**9)
        for i, row in enumerate(csv.DictReader(io.StringIO(bodies["data.csv"].decode("utf-8-sig")))):
            geoms.append(shape(json.loads(row.pop("geojson"))) if row.get("geojson") else None)
            row.pop("geom", None)
            props.append({"_source_id": f"fila_{i + 1}", **row})
    else:
        for el in json.loads(bodies["data.json"])["elements"]:
            if el["type"] != "way":
                continue
            # No se conservan el usuario ni su identificador.
            props.append({"_source_id": f"way/{el['id']}", "osm_id": f"way/{el['id']}", "osm_version": el["version"],
                          "osm_timestamp": el["timestamp"], **el.get("tags", {})})
            geoms.append(shapely.linestrings([(p["lon"], p["lat"]) for p in el["geometry"]]))
    return props, geoms, epsg


def _only_dimension(geom, dim: int):
    """Tras reparar pueden quedar líneas o puntos sueltos: se conserva solo la dimensión de la capa."""
    parts = [p for p in shapely.get_parts(geom, return_index=False) if shapely.get_dimensions(p) == dim]
    parts = [q for p in parts for q in shapely.get_parts(p)]
    maker = {2: shapely.multipolygons, 1: shapely.multilinestrings, 0: shapely.multipoints}[dim]
    return maker(parts) if parts else None


def _clean(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    v = str(v).replace("\u00ad", "").strip()
    return v or None


def normalize(layer: Layer, props: list[dict], geoms: list, epsg: int) -> tuple[gpd.GeoDataFrame, dict]:
    """Aplica reglas comunes. Devuelve la capa y los conteos de control."""
    stats = {"read": len(props), "null_geometry": sum(g is None or g.is_empty for g in geoms)}
    keep = [i for i, g in enumerate(geoms) if g is not None and not g.is_empty]
    s = gpd.GeoSeries(shapely.force_2d([geoms[i] for i in keep]), crs=epsg).to_crs(4326)
    s = gpd.GeoSeries(shapely.transform(s.values, lambda c: np.round(c, COORD_DECIMALS)), crs=4326)
    invalid = ~s.is_valid
    fixed = s.where(~invalid, s.make_valid())
    dim = DIMENSION[layer.geom_type]
    fixed = gpd.GeoSeries([_only_dimension(g, dim) for g in fixed], crs=4326)
    change = np.zeros(len(s))
    if dim == 2 and invalid.any():
        a0, a1 = s[invalid].to_crs(EQUAL_AREA).area, fixed[invalid].to_crs(EQUAL_AREA).area
        change[invalid.values] = ((a1 - a0).abs() / a1).values
    # Líneas de un solo punto repetido y similares: no tienen la dimensión de la capa. Se descartan y se cuentan.
    stats["degenerate_dropped"] = int(fixed.isna().sum())
    rows = []
    for j, i in enumerate(keep):
        if fixed[j] is None:
            continue
        p = props[i]
        row = {"feature_uid": None, "uid_basis": "code" if layer.uid_attrs else "geometry",
               "source_feature_id": p["_source_id"], "name": None}
        row |= {k: _clean(p.get(v)) for k, v in layer.attrs.items()} | layer.constants
        basis = "|".join(str(_clean(p.get(a))) for a in layer.uid_attrs) if layer.uid_attrs else fixed[j].wkb_hex
        row["feature_uid"] = _sha(f"{layer.key}|{basis}".encode())[:32]
        row |= {"valid_from": None, "valid_to": None, "valid_time_basis": "unknown",
                "geom_was_repaired": bool(invalid.iloc[j]), "repair_area_change": round(float(change[j]), 9)}
        row["source_attributes"] = json.dumps({k: v for k, v in p.items() if k != "_source_id"},
                                              ensure_ascii=False, sort_keys=True)
        rows.append(row)
    df = pd.DataFrame(rows).astype({c: "string" for c in ["name", *layer.attrs, "valid_from", "valid_to"]})
    gdf = gpd.GeoDataFrame(df, geometry=fixed[fixed.notna()].values, crs=4326)
    # El filtro del servidor puede comparar envolventes: se repite aquí con la geometría.
    gdf = gdf[gdf.intersects(box(*AOI_BUFFERED))]
    gdf.insert(4, "in_aoi", gdf.intersects(box(*AOI)))
    stats["outside_area_dropped"] = len(rows) - len(gdf)
    gdf = gdf.sort_values(["feature_uid", "source_feature_id"]).reset_index(drop=True)
    # Registros repetidos: mismo identificador. Se conservan todos con un ordinal y se informa la cantidad.
    n = gdf.groupby("feature_uid").cumcount()
    stats["repeated_uid"] = int((n > 0).sum())
    gdf["feature_uid"] = [u if k == 0 else f"{u}-{k + 1}" for u, k in zip(gdf.feature_uid, n)]
    stats |= {"rows": len(gdf), "in_aoi": int(gdf.in_aoi.sum()), "repaired": int(gdf.geom_was_repaired.sum()),
              "repair_needs_review": int((gdf.repair_area_change > REPAIR_REVIEW_FRACTION).sum())}
    return gdf, stats


def content_sha256(gdf: gpd.GeoDataFrame) -> str:
    """Hash del contenido, independiente del orden de filas y de la fecha de corrida."""
    df = pd.DataFrame(gdf.drop(columns=gdf.geometry.name)).assign(_wkb=gdf.geometry.to_wkb(hex=True).values)
    return _sha(df.sort_values("feature_uid").to_json(orient="records", force_ascii=False).encode("utf-8"))


def _versions(layer_dir: Path) -> list[Path]:
    return sorted(layer_dir.glob("*/manifest.json"), key=lambda p: json.loads(p.read_text(encoding="utf-8"))["retrieved_at_utc"])


def latest_version(key: str, data_dir: Path) -> Path:
    schema = BY_KEY[key].schema if key in BY_KEY else "territorial"
    found = _versions(data_dir / schema / "normalized" / key)
    if not found:
        raise FileNotFoundError(f"Sin versión normalizada de {key}")
    return found[-1].parent


def write_version(key: str, schema: str, gdf: gpd.GeoDataFrame, manifest: dict, data_dir: Path) -> tuple[Path, bool]:
    """Escribe una versión solo si el contenido cambió. Nunca reemplaza una existente."""
    layer_dir = data_dir / schema / "normalized" / key
    digest = content_sha256(gdf)
    known = _versions(layer_dir)
    for m in known:
        if json.loads(m.read_text(encoding="utf-8"))["content_sha256"] == digest:
            return m.parent, False
    if known:
        before = json.loads(known[-1].read_text(encoding="utf-8"))
        if len(gdf) < MIN_COUNT_RATIO * before["counts"]["rows"]:
            raise ValueError(f"{key}: {len(gdf)} registros frente a {before['counts']['rows']} de la versión anterior")
        manifest = {**manifest, "supersedes": before["layer_version_id"]}
    day = manifest["retrieved_at_utc"][:10]
    out = layer_dir / f"{day}_{digest[:8]}"
    out.mkdir(parents=True)
    path = out / "layer.parquet"
    gdf.to_parquet(path, index=False, write_covering_bbox=True)
    manifest = {"layer_version_id": f"{key}@{day}#{digest[:8]}", **manifest, "content_sha256": digest,
                "file": {"name": path.name, "bytes": path.stat().st_size, "sha256": _sha(path.read_bytes())}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out, True


def build_layer(layer: Layer, data_dir: Path) -> tuple[Path, bool]:
    raw = latest_raw(layer, data_dir)
    meta = json.loads((raw / "fetch.json").read_text(encoding="utf-8"))
    props, geoms, epsg = read_raw(layer, raw)
    gdf, stats = normalize(layer, props, geoms, epsg)
    status, text, redistribution, commercial = layer.license
    manifest = {
        "layer_key": layer.key, "catalog_id": layer.catalog_id, "theme": layer.theme, "role": layer.role,
        "schema": layer.schema, "source_agency": layer.agency, "source_url": layer.url,
        "source_layer_name": layer.source_layer, "license_status": status, "license_text": text,
        "redistribution_allowed": redistribution, "commercial_allowed": commercial,
        "reference_date": layer.reference_date, "reference_note": layer.reference_note,
        "retrieved_at_utc": meta["retrieved_at_utc"], "osm_base": meta.get("osm_base"),
        "source_crs": epsg, "stored_crs": 4326, "nominal_scale": None, "positional_uncertainty_m": None,
        "expected_count": meta["expected_count"], "retrieved_count": meta["retrieved_count"], "counts": stats,
        "area_requested": list(AOI_BUFFERED), "coverage_status": layer.coverage_status, "thematic_accuracy": None,
        "raw_dir": raw.relative_to(data_dir).as_posix(), "raw_sha256": {k: v["sha256"] for k, v in meta["files"].items()},
        "normalizer_version": NORMALIZER_VERSION, "notes": layer.notes, "supersedes": None,
    }
    return write_version(layer.key, layer.schema, gdf, manifest, data_dir)


def build_coverage(data_dir: Path) -> tuple[Path, bool]:
    """Territorio argentino dentro del área: fuera de él, el contexto es `outside_coverage` (decisión D3)."""
    src = latest_version("indec_departamentos", data_dir)
    base = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    land = gpd.read_parquet(src / "layer.parquet").union_all().intersection(box(*AOI_BUFFERED))
    land = shapely.transform(_only_dimension(land, 2), lambda c: np.round(c, COORD_DECIMALS))
    land = _only_dimension(shapely.make_valid(land), 2)
    gdf = gpd.GeoDataFrame({"feature_uid": [_sha(b"cobertura_argentina")[:32]], "name": ["Argentina en el área"]},
                           geometry=[land], crs=4326)
    manifest = {
        "layer_key": "cobertura_argentina", "theme": "cobertura", "role": "derivada", "schema": "territorial",
        "derived_from": [base["layer_version_id"]], "license_status": base["license_status"],
        "license_text": base["license_text"], "retrieved_at_utc": base["retrieved_at_utc"], "stored_crs": 4326,
        "counts": {"rows": 1}, "area_requested": list(AOI_BUFFERED), "normalizer_version": NORMALIZER_VERSION,
        "notes": "Unión de departamentos del INDEC recortada al área ampliada.", "supersedes": None,
    }
    return write_version("cobertura_argentina", "territorial", gdf, manifest, data_dir)
