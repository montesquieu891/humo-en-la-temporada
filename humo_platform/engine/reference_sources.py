"""Versioned reference catalog of known active volcanic/geothermal thermal sources in Patagonia."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from humo_platform.engine.geo import haversine_km


@dataclass(frozen=True)
class ReferenceThermalSource:
    source_id: str
    name: str
    source_type: str  # "volcano"
    latitude: float
    longitude: float
    edifice_radius_km: float
    caution_radius_km: float
    authority: str


# Smithsonian Global Volcanism Program (GVP) / SERNAGEOMIN coordinates for Andean volcanoes in/near Patagonia AOI
REFERENCE_VOLCANO_CATALOG: tuple[ReferenceThermalSource, ...] = (
    ReferenceThermalSource("GVP-357120", "Volcán Villarrica", "volcano", -39.420, -71.939, 3.0, 5.0, "SERNAGEOMIN/GVP"),
    ReferenceThermalSource("GVP-357122", "Volcán Lanín", "volcano", -39.637, -71.500, 3.0, 5.0, "SERNAGEOMIN/GVP"),
    ReferenceThermalSource("GVP-357130", "Volcán Mocho-Choshuenco", "volcano", -39.927, -72.027, 3.0, 5.0, "SERNAGEOMIN/GVP"),
    ReferenceThermalSource("GVP-357150", "Volcán Puyehue-Cordón Caulle", "volcano", -40.590, -72.117, 4.0, 6.0, "SERNAGEOMIN/GVP"),
    ReferenceThermalSource("GVP-358010", "Volcán Osorno", "volcano", -41.100, -72.493, 3.0, 5.0, "SERNAGEOMIN/GVP"),
    ReferenceThermalSource("GVP-358020", "Volcán Calbuco", "volcano", -41.326, -72.614, 3.0, 5.0, "SERNAGEOMIN/GVP"),
    ReferenceThermalSource("GVP-358040", "Volcán Michinmahuida", "volcano", -42.799, -72.445, 3.0, 5.0, "SERNAGEOMIN/GVP"),
    ReferenceThermalSource("GVP-358041", "Volcán Chaitén", "volcano", -42.833, -72.646, 3.0, 5.0, "SERNAGEOMIN/GVP"),
)


def match_reference_volcano(lat: float, lon: float) -> Optional[tuple[ReferenceThermalSource, float]]:
    """Return the closest cataloged volcano if within its caution_radius_km, else None."""
    best_src: Optional[ReferenceThermalSource] = None
    best_dist = float("inf")
    for src in REFERENCE_VOLCANO_CATALOG:
        d = haversine_km(lat, lon, src.latitude, src.longitude)
        if d <= src.caution_radius_km and d < best_dist:
            best_dist = d
            best_src = src
    if best_src is None:
        return None
    return best_src, round(best_dist, 4)
