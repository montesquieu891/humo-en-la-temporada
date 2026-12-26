"""Read-only audit of the Phase 4.1 layers: hashes, counts, validity, overlaps, gaps, licence flags.

HUMO_TERRITORY_DATA points to a `data/platform` directory that holds the GeoParquet files. Nothing is written there.
Run: PYTHONPATH=. python research/swarm/geo/audit_layers.py
"""
import hashlib
import json
import os
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely
from pyproj import Geod

from humo_platform.territory import normalize as N
from humo_platform.territory.sources import AOI_BUFFERED, LAYERS

DATA = Path(os.environ["HUMO_TERRITORY_DATA"])
HERE = Path(__file__).parent
GEOD = Geod(ellps="WGS84")


def km2(g):
    return abs(GEOD.geometry_area_perimeter(shapely.segmentize(g, 0.01))[0]) / 1e6 if not g.is_empty else 0.0


def main():
    out = {"layers": {}, "tessellation": {}}
    versioned = HERE.parents[2] / "data" / "platform"
    for key, schema in [(x.key, x.schema) for x in LAYERS] + [("cobertura_argentina", "territorial")]:
        d = N.latest_version(key, DATA)
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        gdf = gpd.read_parquet(d / "layer.parquet")
        repo = versioned / schema / "normalized" / key / d.name / "manifest.json"
        xy = shapely.get_coordinates(gdf.geometry.values)
        out["layers"][key] = {
            "version": m["layer_version_id"], "rows": len(gdf), "rows_match": len(gdf) == m["counts"]["rows"],
            "file_hash_ok": hashlib.sha256((d / "layer.parquet").read_bytes()).hexdigest() == m["file"]["sha256"],
            "content_hash_ok": N.content_sha256(gdf) == m["content_sha256"],
            "manifest_same_as_repo": repo.exists() and json.loads(repo.read_text(encoding="utf-8")) == m,
            "all_valid": bool(gdf.is_valid.all()), "crs": gdf.crs.to_epsg(), "source_crs": m.get("source_crs"),
            "bounds": [round(float(v), 3) for v in (*xy.min(0), *xy.max(0))],
            "beyond_requested_area": bool((xy.min(0) < AOI_BUFFERED[:2]).any() or (xy.max(0) > AOI_BUFFERED[2:]).any()),
            "repaired": m["counts"].get("repaired"), "license": m["license_status"],
            "redistribution_allowed": m.get("redistribution_allowed"), "reference_date": m.get("reference_date"),
        }
    cov = gpd.read_parquet(N.latest_version("cobertura_argentina", DATA) / "layer.parquet").geometry[0]
    frame = shapely.box(*AOI_BUFFERED)
    for key in ("indec_departamentos", "ign_departamento", "ign_provincia", "indec_gobiernos_locales", "ign_municipio",
                "indec_localidades"):
        gdf = gpd.read_parquet(N.latest_version(key, DATA) / "layer.parquet")
        g = shapely.intersection(gdf.geometry.values, frame)
        i, j = shapely.STRtree(g).query(g, predicate="intersects")
        ov = [(km2(shapely.intersection(g[a], g[b])), gdf.name[a], gdf.name[b]) for a, b in zip(i, j) if a < b]
        u = shapely.union_all(g)
        holes = [km2(shapely.Polygon(r)) for p in shapely.get_parts(u) for r in p.interiors]
        ov = sorted((o for o in ov if o[0] > 1e-6), reverse=True)
        out["tessellation"][key] = {
            "overlap_pairs": len(ov), "overlap_km2": round(sum(o[0] for o in ov), 4),
            "worst": [[round(o[0], 4), o[1], o[2]] for o in ov[:3]],
            "internal_gaps": len(holes), "internal_gap_km2": round(sum(holes), 4),
            "outside_coverage_km2": round(km2(u.difference(cov)), 2), "coverage_not_filled_km2": round(km2(cov.difference(u)), 2)}
    a, b = (gpd.read_parquet(N.latest_version(k, DATA) / "layer.parquet") for k in ("indec_departamentos", "ign_provincia"))
    out["argentina_indec_minus_ign_km2"] = round(km2(cov.difference(b.union_all())), 2)
    out["argentina_ign_minus_indec_km2"] = round(km2(b.union_all().intersection(frame).difference(cov)), 2)
    (HERE / "audit_layers.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
