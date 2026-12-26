"""Definición de las capas de base: origen, licencia, vigencia, atributos y puntos de control."""
from __future__ import annotations

from dataclasses import dataclass, field

AOI = (-72.3, -43.4, -70.5, -39.4)  # oeste, sur, este, norte; el mismo de humo_platform/config.py
# AOI ampliado unos 20 km: permite medir distancias de hasta 10 km a eventos cercanos al borde.
AOI_BUFFERED = (-72.55, -43.58, -70.25, -39.22)

AMBIENTE = "https://geo.ambiente.gob.ar/geoserver/ows"
IGN = "https://wms.ign.gob.ar/geoserver/ign/ows"
INDEC = "https://geonode.indec.gob.ar/geoserver/ows"
ENERGIA = "https://datos.energia.gob.ar/dataset/481c3bf9-82f0-413c-b823-82bcfa9c444c/resource"
OVERPASS = "https://overpass-api.de/api/interpreter"

LIC_AMBIENTE = ("ambiguous", "Creative Commons, sin variante indicada", None, None)
LIC_IGN = ("ambiguous", "Libre uso de la información, cumpliendo con la cita adecuada (texto propio del IGN)", True, None)
LIC_INDEC = ("ambiguous", "CC BY 4.0 en datos.gob.ar para radios censales; el WFS declara NONE", None, None)
LIC_ENERGIA = ("clear", "Creative Commons Attribution, versión no indicada", True, True)
LIC_OSM = ("clear", "Open Database License (ODbL) 1.0: atribución y compartir igual", True, True)

OSM_HIGHWAY = (
    "^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|track)(_link)?$"
)


@dataclass(frozen=True)
class Control:
    """Punto de respuesta conocida. `expect` None significa que ningún elemento debe estar cerca."""

    label: str
    lon: float
    lat: float
    expect: str | None
    attr: str = "name"
    max_m: float = 0.0


@dataclass(frozen=True)
class Layer:
    key: str
    catalog_id: str
    theme: str
    role: str  # principal | contraste
    kind: str  # wfs | csv_geojson | overpass
    agency: str
    url: str
    source_layer: str
    geom_type: str  # polygon | line | point
    license: tuple
    uid_attrs: tuple[str, ...]  # vacío: el identificador sale de la geometría
    attrs: dict[str, str]
    constants: dict[str, str] = field(default_factory=dict)
    schema: str = "territorial"
    reference_date: str | None = None
    reference_note: str = "La fuente no declara la fecha que representa."
    coverage_status: str = "unknown"
    notes: str = ""
    controls: tuple[Control, ...] = ()


BARILOCHE = (-71.3103, -41.1335)
ESQUEL = (-71.3190, -42.9110)
SMANDES = (-71.3530, -40.1570)
LAGO_PUELO = (-71.6000, -42.0700)
TREVELIN = (-71.4640, -43.0890)
ISLA_VICTORIA = (-71.5300, -40.9500)
FUTALAUFQUEN = (-71.6050, -42.8950)
VILLARRICA = (-71.9300, -39.4200)  # volcán en territorio chileno

_CHILE = Control("Volcán Villarrica (Chile)", *VILLARRICA, None)
_DEPTOS = (
    Control("Centro de Bariloche", *BARILOCHE, "62021", "indec_code"),
    Control("Esquel", *ESQUEL, "26035", "indec_code"),
    Control("San Martín de los Andes", *SMANDES, "58056", "indec_code"),
    Control("Lago Puelo", *LAGO_PUELO, "26014", "indec_code"),
    _CHILE,
)
_MUNIS = (
    Control("Centro de Bariloche", *BARILOCHE, "620077", "indec_code"),
    Control("Esquel", *ESQUEL, "260077", "indec_code"),
    Control("San Martín de los Andes", *SMANDES, "580119", "indec_code"),
    _CHILE,
)
_ROAD_NOTE = "Metadato del IGN: 24/10/2021. Es la fecha del metadato, no necesariamente la de cada tramo."
_ROAD_ATTRS = {"route_code": "rtn", "surface_code": "rst", "road_type_code": "typ", "status_code": "hct", "source_cited": "fdc"}

LAYERS: tuple[Layer, ...] = (
    Layer("ambiente_areas_protegidas", "AP-01", "areas_protegidas", "principal", "wfs",
          "APN; publica Subsecretaría de Ambiente", AMBIENTE, "areas_protegidas:APN_limite_areas_wgs84", "polygon",
          LIC_AMBIENTE, ("cat_gral", "nombre"),
          {"name": "nombre", "category": "cat_gral", "year_created": "ano"},
          coverage_status="complete",
          notes="Solo unidades nacionales. Parque y reserva nacional vienen en un único polígono.",
          controls=(Control("Isla Victoria", *ISLA_VICTORIA, "Nahuel Huapi"),
                    Control("Villa Futalaufquen", *FUTALAUFQUEN, "Los Alerces"),
                    Control("Esquel", *ESQUEL, None), _CHILE)),
    Layer("ign_area_protegida", "AP-02", "areas_protegidas", "principal", "wfs", "IGN", IGN, "ign:area_protegida",
          "polygon", LIC_IGN, ("fna",),
          {"name": "fna", "category": "gna", "jurisdiction_code": "jap", "type_code": "tap", "source_cited": "fdc"},
          reference_note="Metadato del IGN: 26/04/2019. Cada polígono cita su norma o fuente.",
          notes="Principal para unidades provinciales; contraste para las nacionales. Hay categorías superpuestas "
                "(parque, reserva, biosfera): no sumar superficies.",
          controls=(Control("Isla Victoria", *ISLA_VICTORIA, "Nacional Nahuel Huapi"),
                    Control("Villa Futalaufquen", *FUTALAUFQUEN, "Los Alerces"), _CHILE)),
    Layer("indec_departamentos", "ADM-02", "administrativo", "principal", "wfs", "INDEC", INDEC,
          "geonode:departamentos", "polygon", LIC_INDEC, ("cde",),
          {"name": "nam", "indec_code": "cde", "province": "jur", "province_code": "cpr", "source_cited": "fdc"},
          {"unit_type": "departamento"}, coverage_status="complete", controls=_DEPTOS),
    Layer("indec_gobiernos_locales", "ADM-02", "administrativo", "principal", "wfs", "INDEC", INDEC,
          "geonode:gobiernos_locales4", "polygon", LIC_INDEC, ("cmu",),
          {"name": "fna", "indec_code": "cmu", "province": "jur", "province_code": "cpr", "category": "gna"},
          {"unit_type": "gobierno_local"}, coverage_status="complete",
          notes="Hay territorio sin gobierno local: la ausencia no es un hueco de la capa.", controls=_MUNIS),
    Layer("ign_provincia", "ADM-01", "administrativo", "contraste", "wfs", "IGN", IGN, "ign:provincia", "polygon",
          LIC_IGN, ("in1",), {"name": "nam", "indec_code": "in1"}, {"unit_type": "provincia"},
          coverage_status="complete",
          controls=(Control("Centro de Bariloche", *BARILOCHE, "62", "indec_code"),
                    Control("Esquel", *ESQUEL, "26", "indec_code"),
                    Control("San Martín de los Andes", *SMANDES, "58", "indec_code"), _CHILE)),
    Layer("ign_departamento", "ADM-01", "administrativo", "contraste", "wfs", "IGN", IGN, "ign:departamento",
          "polygon", LIC_IGN, ("in1",), {"name": "nam", "indec_code": "in1", "source_cited": "fdc"},
          {"unit_type": "departamento"}, coverage_status="complete", controls=_DEPTOS),
    Layer("ign_municipio", "ADM-01", "administrativo", "contraste", "wfs", "IGN", IGN, "ign:municipio", "polygon",
          LIC_IGN, ("in1",), {"name": "nam", "indec_code": "in1", "category": "gna"}, {"unit_type": "municipio"},
          controls=_MUNIS),
    Layer("indec_localidades", "POB-03", "localidades", "principal", "wfs", "INDEC", INDEC,
          "geonode:localidades_censales", "polygon", LIC_INDEC, ("clc",),
          {"name": "nam", "indec_code": "clc", "locality_type_code": "tlc", "department": "dpto", "province": "jur"},
          reference_note="Localidades del Censo 2022 según el catálogo; el servicio no trae la fecha por registro.",
          coverage_status="complete",
          notes="No trae población. 'Localidad censal' no equivale a municipio ni a área edificada actual.",
          controls=(Control("Centro de Bariloche", *BARILOCHE, "62021060", "indec_code"),
                    Control("Esquel", *ESQUEL, "26035030", "indec_code"),
                    Control("San Martín de los Andes", *SMANDES, "58056010", "indec_code"), _CHILE)),
    Layer("ign_localidad_bahra", "POB-04", "localidades", "contraste", "wfs", "IGN, INDEC y otros (BAHRA)", IGN,
          "ign:localidad_bahra", "point", LIC_IGN, ("cod_ase",),
          {"name": "fna", "indec_code": "cod_ase", "locality_type": "tipo_asent", "department": "nom_depto",
           "province": "nom_pcia"},
          notes="Puntos: la distancia a un punto no es la distancia a las casas.",
          controls=(Control("Esquel", *ESQUEL, "26035030", "indec_code", 3000),
                    Control("San Martín de los Andes", *SMANDES, "58056010", "indec_code", 3000))),
    Layer("ign_vial_nacional", "INF-04", "rutas", "principal", "wfs", "IGN, con datos de Vialidad Nacional", IGN,
          "ign:vial_nacional", "line", LIC_IGN, (), _ROAD_ATTRS, {"network_level": "nacional"},
          reference_note=_ROAD_NOTE,
          controls=(Control("Ruta 40 en El Bolsón", -71.5330, -41.9650, "40", "route_code", 1000),
                    Control("Ruta 259 en Trevelin", *TREVELIN, "259", "route_code", 1500))),
    Layer("ign_vial_provincial", "INF-04", "rutas", "principal", "wfs", "IGN, con datos de vialidades provinciales",
          IGN, "ign:vial_provincial", "line", LIC_IGN, (), _ROAD_ATTRS, {"network_level": "provincial"},
          reference_note=_ROAD_NOTE,
          controls=(Control("Ruta 71 en Villa Futalaufquen", *FUTALAUFQUEN, "71", "route_code", 3000),)),
    Layer("ign_vial_terciaria", "INF-04", "rutas", "principal", "wfs", "IGN", IGN, "ign:vial_terciaria", "line",
          LIC_IGN, (), {"name": "nam1", "surface_code": "rst", "road_type_code": "typ", "status_code": "hct",
                        "source_cited": "fdc"}, {"network_level": "terciaria"}, reference_note=_ROAD_NOTE,
          coverage_status="partial",
          notes="Digitalizada en gran parte sobre imágenes de 2010. Huellas y sendas están en otras capas."),
    Layer("osm_rutas", "INF-05", "rutas", "contraste", "overpass", "OpenStreetMap", OVERPASS, "way[highway]", "line",
          LIC_OSM, ("osm_id",), {"name": "name", "network_level": "highway", "route_code": "ref", "surface": "surface",
                                 "osm_version": "osm_version", "osm_edited_at": "osm_timestamp"},
          schema="territorial_odbl", coverage_status="partial",
          reference_note="Foto del estado de OSM en la fecha indicada en `osm_base`.",
          notes="Se excluyen sendas, accesos (`service`) y vías peatonales. Incluye territorio chileno.",
          controls=(Control("Ruta 40 en El Bolsón", -71.5330, -41.9650, "40", "route_code", 1000),)),
    Layer("energia_at_lineas", "INF-07", "alta_tension", "principal", "csv_geojson", "Secretaría de Energía",
          f"{ENERGIA}/991876ad-a9a1-44f6-bfec-2422cd962cc3/download/transporte_electrico_at_lineas.csv",
          "Transporte Eléctrico AT Líneas (CSV de 1.299 líneas)", "line", LIC_ENERGIA, (),
          {"name": "nombre", "voltage_kv": "tension", "in_service_date": "fecha_puesta_servicio",
           "operator": "propiedad"}, {"infra_type": "linea_at"},
          reference_note="Recurso modificado el 18/11/2026; no declara la fecha que representa.",
          coverage_status="partial", notes="Solo alta tensión. No cubre distribución.",
          controls=(Control("Central Futaleufú", -71.6500, -43.1150, "FUTALE", "name", 3000),)),
    Layer("energia_at_lineas_b", "INF-07", "alta_tension", "contraste", "csv_geojson", "Secretaría de Energía",
          f"{ENERGIA}/45fcd660-11dd-4a04-944b-b9b0e0fa56cb/download/transporte_electrico_at_lineas.csv",
          "Transporte Eléctrico AT Líneas (CSV de 733 líneas)", "line", LIC_ENERGIA, (),
          {"name": "nombre", "voltage_kv": "tension", "in_service_date": "fecha_puesta_servicio",
           "operator": "propiedad", "source_code": "id"}, {"infra_type": "linea_at"},
          reference_note="Recurso modificado el 18/11/2026; no declara la fecha que representa.",
          coverage_status="partial", notes="Mismo nombre que el recurso principal, con otro contenido."),
    Layer("ign_lineas_energia", "INF-08", "alta_tension", "contraste", "wfs", "IGN", IGN,
          "ign:lineas_de_energia_AT030", "line", LIC_IGN, (),
          {"name": "fna", "voltage_class_code": "ten", "source_cited": "fdc"}, {"infra_type": "linea_energia"},
          notes="No distingue bien la tensión y puede tener tramos obsoletos."),
)

BY_KEY = {layer.key: layer for layer in LAYERS}
