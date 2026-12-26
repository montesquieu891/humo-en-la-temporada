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


# Annotation only. NOT part of REFERENCE_VOLCANO_CATALOG on purpose: that catalogue changes labels and grouping, and
# proximity alone must not discard a fire. Position = VIIRS S-NPP detections 2012-2023 (36 distinct months), not an official
# coordinate; it lies 8.1 km from the catalogue point GVP-357150, outside its 6 km caution radius.
KNOWN_EMISSION_POINTS: tuple[ReferenceThermalSource, ...] = (
    ReferenceThermalSource("HUMO-EP-001", "Cordón Caulle (punto emisor observado)", "volcanic_emission_point", -40.5213, -72.1475, 0.0, 4.0, "HUMO E3 (VIIRS 2012-2023)"),
)


def match_emission_point(lat: float, lon: float) -> Optional[tuple[ReferenceThermalSource, float]]:
    """Closest known emission point within its caution radius. Callers may only annotate with it."""
    hits = [(src, haversine_km(lat, lon, src.latitude, src.longitude)) for src in KNOWN_EMISSION_POINTS]
    hits = [h for h in hits if h[1] <= h[0].caution_radius_km]
    if not hits:
        return None
    src, d = min(hits, key=lambda h: h[1])
    return src, round(d, 4)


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
