"""Regenera el panel, la cronología y los escenarios del estudio turístico."""

import argparse
import calendar
import csv
import json
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median

from brecha_ingresos_esquel import DATA, FUENTE_OCUPACION, REFERENCIAS, calcular, leer_por_mes
from exposicion_alerces import LOCALIDADES, RADIO_COMPARACION_KM, haversine


ROOT = DATA.parents[1]
INPUTS = ROOT / "data" / "insumos"
FIRMS = "data/processed/firms_alerces/detecciones_eventos50.csv"
FUENTES = {
    "bariloche": "https://www.bariloche.gov.ar/estadisticas_grafico.php?grafico=6",
    "el_hoyo_2025": "data/estadisticas sobre el hoyo/INFORME ESTADISTICOS 2025.pdf#page=9",
    "el_hoyo_2026": "data/estadisticas sobre el hoyo/INFORME ESTADISTICO El Hoyo_2026.pdf#page=10",
    **{
        f"eoh_{mes}": "https://www.estadisticaneuquen.gob.ar/static/archivos/Publicaciones/"
        f"informes_tecnicos/informe_tecnico_eoh_{mes}2026.pdf"
        for mes in ("enero", "febrero", "marzo")
    },
}
OFERTA_HISTORICA = {
    2023: ((759, 764, 762, 730, 726, 746, 820, 811, 793, 848, 842, 895),
           "https://www.esquel.tur.ar/extras/estadisticas/secturesquel_anuario_2023.pdf"),
    2024: ((847, 860, 863, 873, 814, 870, 878, 879, 883, 881, 878, 886),
           "https://drive.google.com/file/d/1CZvogQQH_KsKjrMYLlL2pn-ToVc-3Moi/view"),
    2025: ((902, 914, 920, 917, 917, 904, 913, 915, 916, 901, 900, 893),
           "https://drive.google.com/file/d/1TpzOYTT4L2ijlXuZpDo4TQBA7sywZqyE/view"),
}
TARIFARIO = "https://complejobahiarosales.com/alojamiento/"
IPC_FUENTE = "https://www.indec.gob.ar/ftp/cuadros/publicaciones/indecinforma/indec_informa_05_26.pdf"
IPC = {"2026-01": "10554.0", "2026-02": "10868.6"}
CANDIDATOS = ("Villa La Angostura", "San Martín de los Andes", "Bariloche", "Corcovado", "Junín de los Andes")
PORTADAS = ("Norte", "Centro", "Sur", "Intendencia")


def leer(ruta):
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        return list(csv.DictReader(archivo))


def guardar(ruta, filas):
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(filas[0]))
        escritor.writeheader()
        escritor.writerows(filas)


def panel_mensual(serie):
    panel = leer(INPUTS / "turismo_fuentes_mensuales.csv")
    for fila in panel:
        fila["fuente"] = FUENTES.get(fila["fuente"], fila["fuente"])
        fila.update(unidades_disponibles_diarias="", turistas_estimados="", fuente_oferta="",
                    ocupacion_plazas_pct="")
    for mes, registro in serie.items():
        anio, numero = map(int, mes.split("-"))
        oferta, fuente = OFERTA_HISTORICA.get(anio, ((), ""))
        fuente_ocupacion = registro.get("fuente") or fuente or FUENTE_OCUPACION
        if anio == 2026:
            fuente_ocupacion = "https://drive.google.com/file/d/1v6YMdT6eOEXYbzoT1TzEndEIPQmOzIHZ/view"
        panel.append(dict(
            destino="Esquel", serie="Observatorio municipal", mes=mes,
            ocupacion_uf_pct=registro["ocupacion_uf_pct"], unidades_noche_disponibles="",
            unidades_noche_ocupadas="", afluencia="", unidad_afluencia="",
            cobertura="tasa municipal por categoría; noches ocupadas sin tabulado directo",
            fuente=fuente_ocupacion, unidades_disponibles_diarias=oferta[numero - 1] if oferta else "",
            turistas_estimados=registro.get("turistas_estimados", ""), fuente_oferta=fuente,
            ocupacion_plazas_pct=registro["ocupacion_plazas_pct"],
        ))
    for destino, fuente, meses in [
        ("Los Alerces", "https://tableros.yvera.tur.ar/tablero_areas_protegidas/",
         ("2025-01", "2025-02", "2025-03", "2026-01", "2026-02", "2026-03")),
        ("Villa La Angostura", "https://www.indec.gob.ar/uploads/informesdeprensa/eoh_03_24B5B87440EF.pdf",
         ("2024-01", "2024-02")),
    ]:
        for mes in meses:
            if destino == "Villa La Angostura" and mes == "2024-02":
                fuente = "https://www.indec.gob.ar/uploads/informesdeprensa/eoh_04_248D627D9751.pdf"
            panel.append(dict.fromkeys(panel[0], "") | {
                "destino": destino, "serie": "Yvera" if destino == "Los Alerces" else "EOH",
                "mes": mes, "cobertura": "mes sin valor verificado", "fuente": fuente,
            })
    for fila in leer(INPUTS / "puerto_madryn_ocupacion.csv"):
        panel.append(dict.fromkeys(panel[0], "") | {
            **fila, "destino": "Puerto Madryn", "serie": "Observatorio municipal",
            "cobertura": "ocupación general del informe municipal; relevamiento de plazas",
        })
    claves = {(r["destino"], r["serie"], r["mes"]) for r in panel}
    if len(claves) != len(panel):
        raise ValueError("Panel con registros duplicados")
    for fila in panel:
        if fila["unidades_noche_ocupadas"]:
            tasa = 100 * Decimal(fila["unidades_noche_ocupadas"]) / Decimal(fila["unidades_noche_disponibles"])
            if abs(tasa - Decimal(fila["ocupacion_uf_pct"])) > Decimal("0.12"):
                raise ValueError(f"Tasa y noches incompatibles: {fila}")
    return sorted(panel, key=lambda r: (r["destino"], r["mes"], r["serie"]))


def focos_diarios():
    detecciones = leer(ROOT / FIRMS)
    dias = [(datetime.fromisoformat(r["fecha_hora_utc"]) - timedelta(hours=3)).date().isoformat()
            for r in detecciones]
    latitudes = [float(r["latitude"]) for r in detecciones]
    longitudes = [float(r["longitude"]) for r in detecciones]
    lugares = {nombre: coordenadas[:2] for nombre, coordenadas in LOCALIDADES.items()}
    lugares["Puerto Patriada"] = (-42.148, -71.535)
    for destino, (lat, lon) in lugares.items():
        distancias = haversine(lat, lon, latitudes, longitudes)
        resumen = {}
        for fecha, distancia, deteccion in zip(dias, distancias, detecciones, strict=True):
            if distancia <= RADIO_COMPARACION_KM:
                dia = resumen.setdefault(fecha, {"distancias": [], "eventos": set()})
                dia["distancias"].append(distancia)
                dia["eventos"].add(deteccion["evento"])
        for fecha, dia in sorted(resumen.items()):
            yield dict(fecha=fecha, destino=destino, tipo="detecciones_firms",
                       alcance=f"Centro de referencia; radio {RADIO_COMPARACION_KM} km",
                       estado="detecciones_registradas", fuente=FIRMS,
                       detecciones=len(dia["distancias"]), distancia_min_km=round(min(dia["distancias"]), 2),
                       eventos="|".join(sorted(dia["eventos"], key=int)))


def cobertura_portadas():
    fuente = "https://tableros.yvera.tur.ar/tablero_areas_protegidas/"
    for anio in (2024, 2025, 2026):
        for numero in range(1, 5):
            for portada in PORTADAS:
                yield dict(mes=f"{anio}-{numero:02d}", portada=portada,
                           cobertura="sin verificar", fuente=fuente)
    for portada in PORTADAS:
        yield dict(mes="2024-05", portada=portada,
                   cobertura="reportó" if portada in ("Centro", "Intendencia") else "sin registro",
                   fuente="https://www.yvera.gob.ar/sinta/informe/documentos/descarga/668fd9f95945b631468563.pdf")


def escenarios(serie):
    for anio in (2024, 2025):
        oferta, fuente_oferta = OFERTA_HISTORICA[anio]
        for tarifa in ("90000", "100000"):
            insumos = {}
            for mes, indice in IPC.items():
                numero = int(mes[-2:])
                dias = calendar.monthrange(2026, numero)[1]
                insumos[mes] = {
                    "unidades_noche_disponibles": str(oferta[numero - 1] * dias),
                    "fuente_capacidad": fuente_oferta, "tarifa_ref_ars_mes": tarifa,
                    "fuente_tarifa": TARIFARIO, "ipc_patagonia_mes": indice,
                    "ipc_patagonia_base": IPC["2026-02"], "mes_base": "2026-02",
                }
            for fila in calcular(serie, insumos, ((2025, 2025), *REFERENCIAS)):
                yield {"anio_oferta_supuesta": anio, "tipo_tarifa": "publicada por un prestador del parque",
                       "fuente_ipc": IPC_FUENTE, **fila}


def sensibilidad_oferta(filas):
    """Descompone la comparación con 2025 al variar la oferta supuesta de 2026."""
    for fila in filas:
        if fila["referencia"] != "2025":
            continue
        mes = fila["mes"]
        oferta_ref = fila["unidades_noche_disponibles"]
        ocupacion = fila["ocupacion_observada_pct"] / 100
        tarifa_real = fila["tarifa_ref_ars_mes"] * Decimal(IPC["2026-02"]) / Decimal(IPC[mes])
        noches_ref = fila["noches_esperadas_ciudad"]
        brecha_ocupacion = fila["brecha_noches_ciudad"]
        for proporcion in map(Decimal, ("0.9", "1", "1.1")):
            oferta_2026 = oferta_ref * proporcion
            noches_2026 = oferta_2026 * ocupacion
            brecha_oferta = (oferta_ref - oferta_2026) * ocupacion
            brecha = brecha_ocupacion + brecha_oferta
            yield {
                "mes": mes,
                "anio_oferta_historica": fila["anio_oferta_supuesta"],
                "tarifa_nominal_ars": fila["tarifa_ref_ars_mes"],
                "variacion_oferta_supuesta_2026_pct": (proporcion - 1) * 100,
                "oferta_referencia_unidades_noche": oferta_ref,
                "oferta_2026_supuesta_unidades_noche": oferta_2026,
                "noches_referencia": noches_ref,
                "noches_2026_estimadas": noches_2026,
                "brecha_por_ocupacion_noches": brecha_ocupacion,
                "brecha_por_oferta_noches": brecha_oferta,
                "brecha_total_noches": brecha,
                "brecha_ars_febrero_2026": round(brecha * tarifa_real, 2),
                "fuente_oferta_historica": fila["fuente_capacidad"],
                "fuente_tarifa": fila["fuente_tarifa"],
                "fuente_ipc": IPC_FUENTE,
            }


def descomposicion_bariloche(panel):
    meses = {fila["mes"]: fila for fila in panel if fila["destino"] == "Bariloche"}
    for numero in range(1, 5):
        referencia, actual = (meses[f"{anio}-{numero:02d}"] for anio in (2025, 2026))
        oferta_ref, oferta_actual = (Decimal(f["unidades_noche_disponibles"]) for f in (referencia, actual))
        noches_ref, noches_actual = (Decimal(f["unidades_noche_ocupadas"]) for f in (referencia, actual))
        brecha_total = noches_ref - noches_actual
        efecto_oferta = round((oferta_ref - oferta_actual) * noches_actual / oferta_actual, 2)
        yield {
            "mes": actual["mes"], "noches_ocupadas_2025": noches_ref, "noches_ocupadas_2026": noches_actual,
            "brecha_total_noches": brecha_total, "componente_oferta_noches": efecto_oferta,
            "componente_ocupacion_noches": brecha_total - efecto_oferta, "fuente": actual["fuente"],
        }


def prueba_referencias_esquel(serie):
    """Compara referencias sobre los mismos meses reservados, sin anticipar datos."""
    for anio in (2018, 2019, 2024, 2025, 2026):
        inicio_historia = 2016 if anio < 2020 else 2022
        for numero in range(1, 5):
            mes = f"{anio}-{numero:02d}"
            real = Decimal(serie[mes]["ocupacion_uf_pct"])
            historia = [Decimal(serie[f"{y}-{numero:02d}"]["ocupacion_uf_pct"])
                        for y in range(inicio_historia, anio)]
            referencias = {
                "mismo_mes_anterior": historia[-1],
                "mediana_dos_anios": median(historia[-2:]),
                "mediana_bloque_historico": median(historia),
            }
            for metodo, esperado in referencias.items():
                brecha = esperado - real
                yield {
                    "mes": mes, "periodo": "evaluacion_historica" if anio < 2026 else "ventana_estudio",
                    "metodo": metodo, "primer_anio_bloque": inicio_historia,
                    "ocupacion_observada_pct": real, "ocupacion_referencia_pct": esperado,
                    "brecha_pp": brecha,
                    "brecha_noches_por_100_uf": brecha * calendar.monthrange(anio, numero)[1],
                    "error_absoluto_pp": abs(brecha) if anio < 2026 else None,
                    "fuente": serie[mes].get("fuente", FUENTE_OCUPACION),
                }


def diagnostico(panel, cronologia, serie):
    filas = []
    for destino in CANDIDATOS:
        meses = {r["mes"] for r in panel if r["destino"] == destino and r["ocupacion_uf_pct"]}
        previos = sum("2024-01" <= mes <= "2025-12" for mes in meses)
        posteriores = sum("2026-01" <= mes <= "2026-04" for mes in meses)
        focos = sum(r["destino"] == destino and r["tipo"] == "detecciones_firms"
                    and "2025-12-01" <= r["fecha"] <= "2026-04-30" for r in cronologia)
        filas.append(dict(destino=destino, meses_previos_2024_2025=previos,
                          meses_enero_abril_2026=posteriores, dias_con_detecciones_en_extracto=focos,
                          cobertura_suficiente=previos == 24 and posteriores == 4,
                          elegibilidad="contexto regional" if destino == "Bariloche"
                          else "pendiente de cobertura y comparabilidad"))
    errores = []
    # Reserva 2024 y 2025 por separado. Cada pronóstico usa solo años anteriores.
    for anio in (2024, 2025):
        for mes in range(1, 5):
            referencia = median(Decimal(serie[f"{y}-{mes:02d}"]["ocupacion_uf_pct"])
                                for y in range(2022, anio))
            real = Decimal(serie[f"{anio}-{mes:02d}"]["ocupacion_uf_pct"])
            ultimo = Decimal(serie[f"{anio - 1}-{mes:02d}"]["ocupacion_uf_pct"])
            errores.append(dict(mes=f"{anio}-{mes:02d}", referencia_pct=str(referencia),
                                observado_pct=str(real), error_absoluto_pp=str(abs(real - referencia)),
                                ultimo_anio_pct=str(ultimo), error_ultimo_anio_pp=str(abs(real - ultimo))))
    completos = [r["destino"] for r in filas if r["cobertura_suficiente"]]
    bariloche = {r["mes"]: Decimal(r["ocupacion_uf_pct"])
                 for r in panel if r["destino"] == "Bariloche" and r["ocupacion_uf_pct"]}
    placebo_regional = []
    for numero in range(1, 5):
        anterior, actual = f"2024-{numero:02d}", f"2025-{numero:02d}"
        cambio_esquel = (Decimal(serie[actual]["ocupacion_uf_pct"])
                         - Decimal(serie[anterior]["ocupacion_uf_pct"]))
        cambio_bariloche = bariloche[actual] - bariloche[anterior]
        placebo_regional.append(dict(mes=actual, cambio_esquel_pp=str(cambio_esquel),
                                     cambio_bariloche_pp=str(cambio_bariloche),
                                     diferencia_cambios_pp=str(cambio_esquel - cambio_bariloche)))
    madryn = {r["mes"]: Decimal(r["ocupacion_plazas_pct"])
              for r in panel if r["destino"] == "Puerto Madryn"}
    contraste_plazas = []
    for anio in (2025, 2026):
        for numero in range(1, 5):
            anterior, actual = f"{anio - 1}-{numero:02d}", f"{anio}-{numero:02d}"
            esquel = (Decimal(serie[actual]["ocupacion_plazas_pct"])
                      - Decimal(serie[anterior]["ocupacion_plazas_pct"]))
            cambio_madryn = madryn[actual] - madryn[anterior]
            contraste_plazas.append(dict(mes=actual, cambio_esquel_pp=str(esquel),
                                         cambio_madryn_pp=str(cambio_madryn),
                                         diferencia_cambios_pp=str(esquel - cambio_madryn)))
    return {
        "regla_minima": "24 meses previos y enero a abril de 2026; comparabilidad y exposición verificadas",
        "candidatos": filas,
        "candidatos_con_cobertura_minima": completos,
        "control_sintetico": "no estimado: falta un grupo con cobertura, medición y exposición comparables",
        "diagnostico_regional_previo": placebo_regional,
        "contraste_exploratorio_plazas_puerto_madryn": contraste_plazas,
        "validacion_temporal_mediana": errores,
        "mae_mediana_pp": str(sum(Decimal(r["error_absoluto_pp"]) for r in errores) / len(errores)),
        "mae_ultimo_anio_pp": str(sum(Decimal(r["error_ultimo_anio_pp"]) for r in errores) / len(errores)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=DATA / "estudio_turismo")
    args = parser.parse_args()
    serie = leer_por_mes(DATA / "esquel_ocupacion_historica.csv")
    serie.update(leer_por_mes(INPUTS / "esquel_ocupacion_2016_2018.csv"))
    panel = panel_mensual(serie)
    cronologia = [dict(r, detecciones="", distancia_min_km="", eventos="")
                  for r in leer(INPUTS / "cronologia_turistica.csv")]
    cronologia.extend(focos_diarios())
    cronologia.sort(key=lambda r: (r["fecha"], r["destino"], r["tipo"]))
    informe = diagnostico(panel, cronologia, serie)
    informe["filas_panel"] = len(panel)
    informe["cronologia_por_tipo"] = dict(Counter(r["tipo"] for r in cronologia))
    args.salida.mkdir(parents=True, exist_ok=True)
    guardar(args.salida / "panel_mensual.csv", panel)
    guardar(args.salida / "cronologia_diaria.csv", cronologia)
    guardar(args.salida / "cobertura_portadas.csv", list(cobertura_portadas()))
    filas_escenarios = list(escenarios(serie))
    guardar(args.salida / "escenarios_ingresos.csv", filas_escenarios)
    guardar(args.salida / "sensibilidad_oferta.csv", list(sensibilidad_oferta(filas_escenarios)))
    guardar(args.salida / "descomposicion_bariloche.csv", list(descomposicion_bariloche(panel)))
    guardar(args.salida / "prueba_referencias_esquel.csv", list(prueba_referencias_esquel(serie)))
    (args.salida / "diagnostico.json").write_text(
        json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
