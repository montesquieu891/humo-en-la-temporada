"""Spanish wording for every machine code the event card may show. A code that is not here raises `UnknownCode`.

New engine code -> add one line here. Texts state what was measured, never the cause, and are checked by
`language.forbidden_phrases` (tests/test_product_card.py runs it over every string in this file).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple, Optional

SECTIONS = {  # class -> (title, symbol, what it is, text when empty)
    "observation": ("Observación", "○", "Lo que midió el sensor, sin interpretar.", "Sin observaciones cargadas."),
    "detection": ("Detección", "●", "El satélite marcó píxeles con calor. Un foco de calor no es un incendio: no dice qué lo produce.", "Sin focos de calor cargados."),
    "inference": ("Inferencia", "∴", "Lo que HUMO deduce de los datos. Puede estar equivocado.", "HUMO no dedujo nada para este evento."),
    "estimate": ("Estimación", "≈", "Un número calculado, con su margen de error.", "Sin estimaciones. La superficie quemada no tiene dato."),
    "simulation": ("Simulación", "◇", "Lo que daría un modelo con ciertos supuestos. No es un hecho.", "HUMO no simula humo ni avance del fuego."),
    "forecast": ("Pronóstico", "▷", "Lo que un modelo espera para después. No es un hecho.", "HUMO no pronostica."),
    "external_confirmation": ("Confirmación externa", "■", "Lo que dice un documento de otra institución.", "Sin documentos verificados."),
}


@dataclass(frozen=True)
class ConclusionText:
    headline: str
    meaning: str
    # (question, stance) that at least one finding must have; otherwise the card is refused.
    requires: Optional[tuple[str, str]] = None


CONCLUSIONS = {
    "documented_fire": ConclusionText(
        "Incendio documentado por una fuente externa",
        "Un documento identificable dice que hubo un incendio en ese lugar y esa fecha. HUMO no investiga la causa.",
        ("documentary_evidence", "supports")),
    "documented_other_origin": ConclusionText(
        "Calor con otro origen, según un documento",
        "Un documento identificable atribuye el calor a algo distinto de un incendio de vegetación.",
        ("documentary_evidence", "contradicts")),
    "burned_surface_observed": ConclusionText(
        "Superficie quemada vista por satélite, sin documento",
        "La imagen muestra una cicatriz en la zona con calor detectado. No distingue un incendio de una quema controlada ni dice la causa.",
        ("burned_surface", "supports")),
    "recurrent_source_to_verify": ConclusionText(
        "Lugar con calor recurrente: hay que verificar",
        "En este lugar ya hubo calor muchas veces. Puede ser una fuente fija, y también puede haber un incendio en el mismo lugar."),
    "signal_consistent_with_fire": ConclusionText(
        "Señal de calor parecida a la de incendios ya mapeados, sin verificar",
        "La cantidad de focos de calor es la que suelen dejar los incendios mapeados de 10 ha o más. No mide el tamaño de este evento. Falta una imagen o un documento."),
    "insufficient_information": ConclusionText(
        "Se detectó calor, pero no alcanza para saber qué fue",
        "Es el resultado más común. No descarta un incendio: muchos dejan pocos focos de calor o ninguno."),
    "contradictory_evidence": ConclusionText(
        "Sin conclusión: las fuentes se contradicen",
        "Hay evidencia a favor y en contra. HUMO muestra las dos y no elige."),
}

CONTRADICTIONS = {
    "documents_disagree": "Los documentos dicen cosas distintas sobre este evento.",
    "document_contested_internally": "Los documentos sobre este evento no se ponen de acuerdo.",
    "burned_surface_against_document": "La imagen muestra superficie quemada y un documento atribuye el calor a otro origen.",
    "thermal_signal_against_document": "La señal se parece a la de un incendio y un documento atribuye el calor a otro origen.",
    "document_reports_fire_at_recurrent_site": "Un documento informa fuego en un lugar donde el calor es habitual. Las dos cosas pueden ser ciertas.",
    "burned_surface_at_recurrent_site": "Hay superficie quemada en un lugar donde el calor es habitual. Las dos cosas pueden ser ciertas.",
    "thermal_signal_at_recurrent_site": "La señal se parece a la de un incendio, pero en este lugar el calor es habitual.",
}

QUESTIONS = {
    "event_grouping": "¿Qué focos de calor forman este evento?",
    "site_context": "¿Es habitual el calor en este lugar?",
    "thermal_signal": "¿Se parece la señal a la de un incendio?",
    "burned_surface": "¿Se ve superficie quemada?",
    "documentary_evidence": "¿Hay un documento que lo diga?",
}
CAVEATS = {
    "event_grouping_versions_differ": "Hay más de una versión del agrupamiento de focos de calor. La ficha puede mezclar datos de las dos.",
    "site_context_computed_on_previous_detections": "El contexto del lugar se calculó antes de los últimos focos de calor.",
    "burned_surface_computed_on_previous_detections": "La imagen se analizó antes de los últimos focos de calor: puede faltar superficie.",
    "documentary_evidence_computed_on_previous_detections": "El documento se asoció antes de los últimos focos de calor: puede cubrir solo una parte del evento.",
    "thermal_signal_findings_differ": "Hay más de un cálculo de la señal y no dan lo mismo.",
    "burned_surface_findings_differ": "Una imagen muestra superficie quemada y otra no.",
    "site_history_unknown": "No se sabe si en este lugar el calor es habitual.",
    "no_scar_is_not_absence_of_fire": "Que no se vea una cicatriz no descarta un incendio.",
}
SET_ASIDE = {
    "computed_on_previous_detections": "HUMO no usó este resultado: se calculó antes de los últimos focos de calor.",
}
# A document can describe a fire lit on purpose and under control: the headline must say so.
CONTROLLED_BURN = ConclusionText(
    "Quema controlada o agrícola, según un documento",
    "Un documento identificable dice que el fuego fue una quema controlada o agrícola en ese lugar y esa fecha.")

PREDICATES = {
    "thermal_detections": "Focos de calor",
    "optical_scenes": "Imágenes ópticas",
    "radiative_power": "Potencia de calor radiada",
    "smoke_transport": "Transporte de humo según un modelo",
}

VALUES = {  # (question or key group) -> code -> text
    "site_context": {
        "candidate": "Sí. Puede ser una fuente fija o recurrente. No descarta un incendio.",
        "recurrent": "Sí. Puede ser una fuente fija o recurrente. No descarta un incendio.",
        "no_indication": "No hay indicios de una fuente fija o recurrente en el archivo revisado.",
        "not_recurrent": "No hay indicios de una fuente recurrente en el archivo revisado.",
    },
    "thermal_signal": {
        "above_site_usual": "La señal es más fuerte de lo habitual para este lugar. No alcanza para decir por qué.",
        "within_site_usual": "La señal está dentro de lo habitual para este lugar. No descarta un incendio.",
    },
    "burned_surface": {
        "supports": "Sí. Hay una cicatriz en la zona con calor detectado.",
        "burn_scar_detected": "Sí. Hay una cicatriz en la zona con calor detectado.",
        "burn_area_detected": "Sí. El producto satelital de área quemada marca la zona.",
        "scar_signal_not_robust": "Hay un cambio en la imagen, pero no supera las pruebas de control.",
        "burn_scar_ambiguous_attribution": "Hay una cicatriz, pero puede ser de otro evento cercano.",
        "no_scar_detected": "No se vio una cicatriz por encima del umbral. No descarta un incendio chico o de baja severidad.",
    },
    "documentary_evidence": {
        "supports": "Sí. Un documento verificado describe un incendio en ese lugar y fecha.",
        "externally_confirmed": "Sí. Un documento verificado describe un incendio en ese lugar y fecha.",
        "refutes": "Un documento verificado atribuye el calor a otro origen.",
        "externally_refuted": "Un documento verificado atribuye el calor a otro origen.",
        "contested": "Hay documentos verificados que se contradicen.",
        "conflicting": "Hay documentos verificados que se contradicen.",
    },
    "document_level": {
        "primary": "del organismo que actuó",
        "secondary": "de alguien que lo cuenta",
        "derived": "armado con otros documentos",
    },
    "phenomenon": {
        "wildfire": "El documento lo llama incendio de vegetación.",
        "agricultural_or_controlled_burn": "El documento lo llama quema controlada o agrícola.",
        "volcanic": "El documento lo atribuye a un volcán.",
        "landfill_urban": "El documento lo atribuye a un basural o a un fuego urbano.",
        "false_positive": "El documento dice que no había una fuente de calor real.",
        "inconclusive": "El documento no aclara el origen.",
    },
}


class Key(NamedTuple):
    label: str
    kind: str  # count | number | share | code | text | date | documents
    arg: str = ""  # unit for number, group in VALUES for code


KEYS = {
    "detections": Key("Cantidad de focos de calor", "count"),
    "overpasses": Key("Pasadas del satélite con calor", "count"),
    "satellites": Key("Satélites que lo vieron", "count"),
    "low_confidence_detections": Key("De ellos, con baja confianza", "count"),
    "fronts_2km": Key("Grupos separados por más de 2 km", "count"),
    "recurrence": Key("Resultado", "code", "site_context"),
    "distinct_months": Key("Meses distintos con calor antes del evento", "count"),
    "window_months": Key("Meses revisados", "count"),
    "archive_days_before_event": Key("Días de archivo revisados", "count"),
    "signal": Key("Resultado", "code", "thermal_signal"),
    "scar": Key("Resultado", "code", "burned_surface"),
    "document_status": Key("Resultado", "code", "documentary_evidence"),
    "phenomenon": Key("Origen", "code", "phenomenon"),
    "status": Key("Resultado", "code", "documentary_evidence"),
    "supporting_count": Key("Documentos que hablan de un incendio", "count"),
    "contradicting_count": Key("Documentos que dan otro origen", "count"),
    "excluded_count": Key("Documentos que no se tuvieron en cuenta", "count"),
    "independent_lines": Key("Fuentes que no se copian entre sí", "count"),
    "levels": Key("Tipo de documento", "codes", "document_level"),
    "origins": Key("Instituciones o medios de origen", "list"),
    "documents": Key("Documentos", "documents"),
    "pre_date": Key("Imagen anterior", "date"),
    "post_date": Key("Imagen posterior", "date"),
    "clear_share": Key("Zona visible sin nubes", "share"),
    "frp_max_overpass_sum_mw": Key("En la pasada más fuerte", "number", "mw"),
    "wind_speed_ms": Key("Viento supuesto", "number", "ms"),
}
# Quantities a reader would take for something they are not. Refused with the reason.
REFUSED_KEYS = {
    "frp_total_mw": "a sum of power over passes is neither power nor energy; use frp_max_overpass_sum_mw",
    "thermal_envelope_km2": "the footprint of the pixels reads as burned area; use a scar estimate",
    "thermal_envelope_ha": "the footprint of the pixels reads as burned area; use a scar estimate",
}
UNITS = {"ha": "ha", "km": "km", "km2": "km²", "mw": "MW", "MW": "MW", "ms": "m/s", "": ""}

STATUS = {
    "verified_absence": "Se buscó y no se encontró, con {share} de la zona observada. No descarta un incendio.",
    "insufficient_data": "Los datos no alcanzan para responder.",
    "failed": "El intento falló. No es un resultado negativo: hay que repetirlo.",
    "not_evaluated": "No se evaluó.",
}
STANCES = {
    "supports": "Apoya que hubo un incendio de vegetación o una quema.",
    "contradicts": "Va en contra de que haya sido un incendio de vegetación.",
    "contested": "Hay evidencia en los dos sentidos.",
    "neutral": "",
}
MATURITY = {
    "verified": "Método comprobado en pruebas internas",
    "partially_verified": "Método comprobado en parte",
    "experimental": "Método experimental",
    "not_verified": "Método sin comprobar",
}

# Uncertainty reasons, basis and limitations share one list: engines reuse the same codes in the three places.
NOTES = {
    "grouping_error_not_event_specific": "El agrupamiento tiene errores conocidos, pero no se calculan para cada evento.",
    "no_labelled_non_fire_reference": "No hay una lista verificada de fuentes fijas para medir cuánto se equivoca.",
    "does_not_exclude_fire": "No descarta un incendio.",
    "outside_calibration_domain": "El evento está fuera de la región o del sensor con que se calibró el método.",
    "calibration_not_valid_at_recurrent_sites": "La calibración no vale en lugares con calor recurrente.",
    "complement_is_not_absence_of_fire": "Un valor bajo no descarta un incendio.",
    "final_detection_count": "Usa el total de focos de calor: al comienzo del evento el valor sería menor.",
    "no_event_specific_error": "El margen de error no se calculó para este evento.",
    "not_supported_is_not_absence": "Que algo no se vea no significa que no se haya quemado.",
    "documentary": "Es lo que dice el documento. HUMO no lo mide.",
    "provenance_graph": "Se revisó qué documentos dependen de la misma fuente.",
    "source_registry": "Usa la lista de fuentes conocidas de HUMO, que no tiene validación independiente.",
    "no_items": "No hay documentos cargados para este evento.",
    "no_documentary_items": "No hay documentos cargados para este evento.",
    "no_countable_documentary_items": "Ningún documento cargado cumple las condiciones para tenerlo en cuenta.",
    "unverified_items_excluded": "Hay documentos sin verificar. No se tuvieron en cuenta.",
    "missing_valid_sha256": "Hay documentos sin una copia archivada comprobable. No se tuvieron en cuenta.",
    "missing_source_url": "Hay documentos sin dirección de origen. No se tuvieron en cuenta.",
    "invalid_source_url": "Hay documentos con una dirección de origen no válida. No se tuvieron en cuenta.",
    "satellite_only_excluded": "Hay documentos que solo repiten datos de satélite. No se tuvieron en cuenta: no son una fuente aparte.",
    "inconsistent_provenance_excluded": "Hay copias del mismo documento con datos de origen distintos. No se tuvieron en cuenta.",
    "non_decisive_hypothesis_or_stance": "Hay documentos que no dicen si fue un incendio.",
    "other_event_excluded": "Hay documentos de otro evento. No se tuvieron en cuenta.",
    "replaced_item_excluded": "Hay documentos corregidos por otro posterior. No se tuvieron en cuenta.",
    "too_far_excluded": "Hay documentos de un lugar demasiado lejos del evento. No se tuvieron en cuenta.",
    "distance_to_event_unknown": "No se midió a qué distancia del evento está el lugar que nombra el documento.",
    "undetermined_origin": "No se sabe de dónde sacó los datos alguno de los documentos.",
    "firms_detections": "Se basa en los focos de calor de FIRMS.",
    "detection_count": "Se basa en la cantidad de focos de calor.",
    "36_month_history": "Se basa en los focos de calor de los 36 meses anteriores.",
    "ingested_detections_only": "Solo cuenta los focos de calor cargados en HUMO.",
    "firms_type_non_vegetation": "FIRMS marca la mayoría de los focos de calor como fuente fija, volcán o agua.",
    "not_evaluated": "No se evaluó.",
    "no_document": "No hay un documento cargado.",
    "single_satellite_only": "Lo vio un solo satélite.",
    "single_overpass_only": "Se vio en una sola pasada del satélite.",
    "near_real_time_data": "Son datos casi inmediatos: pueden corregirse después.",
    "clouds": "Las nubes taparon la zona.",
    "insufficient_clear_observations": "No hay imágenes con suficiente zona despejada.",
    "access_error": "No se pudo descargar la imagen.",
    "radiometry_unresolved": "No se pudo comprobar la calibración de la imagen.",
    "sentinel2_dnbr": "Compara imágenes Sentinel-2 de antes y después.",
    "measured_only_inside_detection_area": "Se midió solo en la zona con calor detectado: el total puede ser mayor.",
    "does_not_separate_controlled_burn": "No distingue un incendio de una quema controlada.",
    "frp_depends_on_view_and_clouds": "Depende del ángulo, las nubes y la hora. No mide el tamaño del fuego.",
    "sensor_pixel_375m": "Cada foco de calor es un píxel de unos 375 m: el fuego puede estar en cualquier parte del píxel.",
    "model_assumptions": "Vale solo con los supuestos indicados.",
    "too_few_detections": "Hay muy pocos focos de calor.",
    "external_evidence_inherited_from_merged_event": "El documento habla de solo una parte de este evento: HUMO lo recibió de otro evento que después se unió a este. Lo que dice puede no valer para el resto.",
}

CALIBRATIONS = {
    "recovery-lab-0.1/e4_signal_meaning": "Andes patagónicos argentinos, VIIRS S-NPP, 2012 a 2016 (experimento interno E4)",
}
PROBABILITY_MEANING = {"thermal_signal": "coincidir con un incendio mapeado de 10 ha o más"}

VERIFY = {  # question that is open -> what to do, with whom
    "documentary_evidence": "Pedir el parte de ese día al servicio de manejo del fuego de la provincia o al parque nacional.",
    "burned_surface": "Repetir la búsqueda con la próxima imagen Sentinel-2 sin nubes.",
    "site_context": "Preguntar en el municipio qué hay en ese lugar: basural, industria, quemas de rutina o volcán.",
    "event_grouping": "Revisar en el mapa si los focos de calor son del mismo lugar.",
    "contradiction": "Comparar la fecha y el lugar que da cada fuente. Si una habla de otro evento, dejar constancia y descartarla.",
    "recurrent": "Preguntar en el municipio qué hay en ese lugar: basural, industria, quemas de rutina o volcán.",
    "document": "Abrir el documento y comprobar que el lugar y la fecha coincidan.",
    "scar_without_document": "Preguntar si hubo una quema autorizada en esa fecha.",
}


@dataclass(frozen=True)
class Source:
    name: str
    licence: str
    url: Optional[str] = None


_FIRMS = "Datos abiertos de la NASA, con cita a FIRMS"
SOURCES = {
    **{f"VIIRS_{sat}_{tier}": Source(f"NASA FIRMS, VIIRS {name} ({t})", _FIRMS, "https://firms.modaps.eosdis.nasa.gov/")
       for sat, name in (("SNPP", "S-NPP"), ("NOAA20", "NOAA-20"), ("NOAA21", "NOAA-21"))
       for tier, t in (("SP", "archivo estándar"), ("NRT", "casi inmediato"))},
    "MODIS_SP": Source("NASA FIRMS, MODIS (archivo estándar)", _FIRMS, "https://firms.modaps.eosdis.nasa.gov/"),
    "MODIS_NRT": Source("NASA FIRMS, MODIS (casi inmediato)", _FIRMS, "https://firms.modaps.eosdis.nasa.gov/"),
    "sentinel2_l2a": Source("Copernicus Sentinel-2 L2A", "Uso libre con la mención «contiene datos modificados de Copernicus Sentinel»", "https://dataspace.copernicus.eu/"),
    "landsat_c2_l2": Source("Landsat Collection 2, USGS", "Dominio público, con cita al USGS", "https://www.usgs.gov/landsat-missions"),
    "mcd64a1_061": Source("NASA MCD64A1 v6.1, área quemada mensual", "Datos abiertos de la NASA, con cita", "https://lpdaac.usgs.gov/products/mcd64a1v061/"),
}
