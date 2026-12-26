"""Puntos de control y contraste entre fuentes. Informa acuerdos; no elige ni corrige una capa."""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import Point, box

from humo_platform.territory.normalize import EQUAL_AREA, latest_version
from humo_platform.territory.sources import AOI, LAYERS, Layer

UTM = 32719  # el AOI pasa apenas al oeste de -72°: el error es despreciable para estas distancias
ROAD_TOL_M = (25, 50, 100)
LINE_TOL_M = (100, 250, 500)
SAMPLE_M = 10
UNIDADES = {"Lanín": "Lan", "Nahuel Huapi": "Nahuel Huapi", "Lago Puelo": "Lago Puelo", "Los Alerces": "Los Alerces",
            "Los Arrayanes": "Los Arrayanes"}


def load(key: str, data_dir: Path) -> gpd.GeoDataFrame:
    return gpd.read_parquet(latest_version(key, data_dir) / "layer.parquet")


def run_controls(layer: Layer, gdf: gpd.GeoDataFrame) -> list[dict]:
    """Consulta puntos de respuesta conocida. Detecta ejes invertidos, capas equivocadas y consultas vacías."""
    m, out = gdf.to_crs(UTM), []
    for c in layer.controls:
        p = gpd.GeoSeries([Point(c.lon, c.lat)], crs=4326).to_crs(UTM).iloc[0]
        found = m[m.distance(p) <= c.max_m][c.attr].dropna().tolist()
        ok = not found if c.expect is None else any(c.expect in f for f in found)
        out.append({"control": c.label, "expected": c.expect, "found": sorted(set(found))[:6], "ok": ok})
    return out


def _iou(a, b) -> dict:
    inter = a.intersection(b).area
    return {"km2_a": round(a.area / 1e6, 1), "km2_b": round(b.area / 1e6, 1),
            "sym_diff_km2": round(a.symmetric_difference(b).area / 1e6, 2), "iou": round(inter / a.union(b).area, 4)}


def compare_polygons(a: gpd.GeoDataFrame, b: gpd.GeoDataFrame, clip=None) -> dict:
    """Compara polígonos con el mismo código. Las unidades que exceden el área se recortan en ambas fuentes."""
    if clip is not None:
        a, b = gpd.clip(a, clip), gpd.clip(b, clip)
    a, b = (x.to_crs(EQUAL_AREA).dissolve("indec_code") for x in (a, b))
    both = sorted(set(a.index) & set(b.index))
    return {"only_a": {k: a.name[k] for k in sorted(set(a.index) - set(b.index))},
            "only_b": {k: b.name[k] for k in sorted(set(b.index) - set(a.index))},
            "both": {f"{k} {a.name[k]}": _iou(a.geometry[k], b.geometry[k]) for k in both}}


def _segments(lines) -> tuple[np.ndarray, np.ndarray]:
    """Extremos de cada tramo recto."""
    xy, idx = shapely.get_coordinates(lines, return_index=True)
    same = idx[1:] == idx[:-1]
    return xy[:-1][same], xy[1:][same]


def length_near(a: gpd.GeoDataFrame, b: gpd.GeoDataFrame, tolerances, area) -> dict:
    """Porcentaje de la longitud de `a` a cada distancia o menos de `b`, dentro de `area`.

    Se mide en el punto medio de tramos de hasta SAMPLE_M metros, ponderado por su longitud.
    """
    shapely.prepare(area)
    g = a.geometry.values
    inside = shapely.contains(area, g)  # solo se recortan las líneas que cruzan el límite: el resto queda igual
    cut = shapely.intersection(g[~inside & shapely.intersects(area, g)], area)
    a = gpd.GeoDataFrame(geometry=[*g[inside], *cut], crs=a.crs).to_crs(UTM).explode(ignore_index=True)
    seg = shapely.segmentize(a.geometry[a.geom_type == "LineString"].values, SAMPLE_M)
    p, q = _segments(seg)
    length = np.hypot(*(q - p).T)
    out = {"km": round(float(length.sum()) / 1000, 1)}
    if len(tolerances) and length.sum():
        lines = b.to_crs(UTM).explode(ignore_index=True).geometry.values
        tree = shapely.STRtree(shapely.linestrings(np.stack(_segments(lines), axis=1)))
        (i, _), d = tree.query_nearest(shapely.points((p + q) / 2), return_distance=True, all_matches=False)
        near = np.empty(len(length))
        near[i] = d
        out |= {f"pct_within_{t}m": round(float(100 * length[near <= t].sum() / length.sum()), 1) for t in tolerances}
    return out


def run_checks(data_dir: Path) -> dict:
    L = {x.key: load(x.key, data_dir) for x in LAYERS}
    arg = load("cobertura_argentina", data_dir).geometry.iloc[0]
    aoi = arg.intersection(box(*AOI))
    rep: dict = {"versions": {k: json.loads((latest_version(k, data_dir) / "manifest.json").read_text(encoding="utf-8"))
                              ["layer_version_id"] for k in [*L, "cobertura_argentina"]}}
    rep["controls"] = {x.key: run_controls(x, L[x.key]) for x in LAYERS if x.controls}
    rep["argentina_pct_of_aoi"] = round(100 * gpd.GeoSeries([aoi], crs=4326).to_crs(EQUAL_AREA).area[0]
                                        / gpd.GeoSeries([box(*AOI)], crs=4326).to_crs(EQUAL_AREA).area[0], 1)

    amb, ign = (L[k].to_crs(EQUAL_AREA) for k in ("ambiente_areas_protegidas", "ign_area_protegida"))
    ign = ign[ign.category.isin(["Parque Nacional", "Reserva Nacional"])]
    rep["protected_national_ambiente_vs_ign"] = {
        n: _iou(amb[amb.name.str.contains(p)].union_all(), ign[ign.name.str.contains(p)].union_all())
        for n, p in UNIDADES.items()}
    rep["departments_indec_vs_ign"] = compare_polygons(L["indec_departamentos"], L["ign_departamento"], aoi)
    rep["local_governments_indec_vs_ign"] = compare_polygons(L["indec_gobiernos_locales"], L["ign_municipio"], aoi)

    ind, bah = L["indec_localidades"].to_crs(UTM), L["ign_localidad_bahra"].to_crs(UTM)
    ind, bah = ind[ind.in_aoi].set_index("indec_code"), bah[bah.in_aoi].set_index("indec_code")
    both = sorted(set(ind.index) & set(bah.index))
    dist = pd.Series({k: ind.geometry[k].distance(bah.geometry[k]) for k in both})
    rep["localities_indec_vs_bahra"] = {
        "both": len(both), "point_inside_polygon": int((dist == 0).sum()),
        "farther_than_1km_m": {f"{k} {ind.name[k]}": round(v) for k, v in dist[dist > 1000].items()},
        "only_indec": {k: ind.name[k] for k in sorted(set(ind.index) - set(bah.index))},
        "only_bahra": {k: bah.name[k] for k in sorted(set(bah.index) - set(ind.index))}}

    osm = L["osm_rutas"]
    main = osm[osm.network_level.str.contains("motorway|trunk|primary|secondary|tertiary")]
    roads = pd.concat([L[k] for k in ("ign_vial_nacional", "ign_vial_provincial", "ign_vial_terciaria")])
    rep["roads"] = {f"{k}_vs_osm": length_near(L[k], osm, ROAD_TOL_M, aoi)
                    for k in ("ign_vial_nacional", "ign_vial_provincial", "ign_vial_terciaria")}
    rep["roads"]["osm_main_vs_ign"] = length_near(main, roads, ROAD_TOL_M, aoi)

    a, b, c = L["energia_at_lineas"], L["energia_at_lineas_b"], L["ign_lineas_energia"]
    rep["high_voltage"] = {"energia_vs_energia_b": length_near(a, b, LINE_TOL_M, aoi),
                           "energia_b_vs_energia": length_near(b, a, LINE_TOL_M, aoi),
                           "energia_vs_ign": length_near(a, c, LINE_TOL_M, aoi),
                           "ign_km_total": length_near(c, a, (), aoi)["km"]}
    return rep
