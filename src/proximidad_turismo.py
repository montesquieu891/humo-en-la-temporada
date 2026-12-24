"""Cruza la exposición FIRMS de dos incendios con indicadores turísticos mensuales."""

from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import linear_regression, mean, median

import matplotlib.pyplot as plt

from estudio_turismo import FIRMS, INPUTS, ROOT, guardar, leer
from exposicion_alerces import LOCALIDADES, cargar, haversine


SALIDA = ROOT / "data/processed/estudio_turismo"
CIUDADES = ("Esquel", "Bariloche", "Villa La Angostura", "San Martín de los Andes")
PATRIADA = "Puerto Patriada"
COORDENADAS = {ciudad: LOCALIDADES[ciudad][:2] for ciudad in CIUDADES}
COORDENADAS[PATRIADA] = (-42.148, -71.535)
MESES = ("2026-01", "2026-02", "2026-03", "2026-04")
INICIO = "2026-01-01"
CORTE = "2026-02-10"
# Correspondencia operativa por ubicación y fecha. Los grupos no son perímetros oficiales.
INCENDIOS = {"Los Alerces": {"31", "40"}, "Puerto Patriada": {"33"}}


def exposicion():
    datos = defaultdict(list)
    for fila in leer(ROOT / FIRMS):
        fecha = (datetime.fromisoformat(fila["fecha_hora_utc"]) - timedelta(hours=3)).date().isoformat()
        if INICIO <= fecha <= CORTE:
            datos[fecha[:7]].append((fecha, fila["evento"], float(fila["latitude"]), float(fila["longitude"])))

    for destino, (lat, lon) in COORDENADAS.items():
        for mes in MESES[:2]:
            fechas, grupos, latitudes, longitudes = zip(*datos[mes], strict=True)
            distancias = haversine(lat, lon, latitudes, longitudes)
            observaciones = list(zip(fechas, grupos, distancias, strict=True))
            for incendio, ids in INCENDIOS.items():
                focos = [(fecha, distancia) for fecha, grupo, distancia in observaciones if grupo in ids]
                otros_40 = {fecha for fecha, grupo, distancia in observaciones
                            if distancia <= 40 and grupo not in ids}
                yield {
                    "destino": destino, "mes": mes, "incendio": incendio,
                    "grupos_firms": "|".join(sorted(ids)),
                    "ventana_desde": mes + "-01",
                    "ventana_hasta": "2026-01-31" if mes == MESES[0] else CORTE,
                    "distancia_min_km": round(min(d for _, d in focos), 2) if focos else "",
                    "dias_con_foco_a_15km": len({fecha for fecha, d in focos if d <= 15}),
                    "dias_con_foco_a_40km": len({fecha for fecha, d in focos if d <= 40}),
                    "dias_con_otro_grupo_a_40km": len(otros_40),
                    "detecciones_del_grupo_en_ventana": len(focos), "fuente_firms": FIRMS,
                }


def actividad():
    panel = {(r["destino"], r["mes"]): r for r in leer(SALIDA / "panel_mensual.csv")
             if r["destino"] in COORDENADAS}
    for destino in COORDENADAS:
        es_acceso = destino == PATRIADA
        columna = "afluencia" if es_acceso else "ocupacion_uf_pct"
        for mes in MESES if es_acceso else MESES[:2]:
            fila = panel[destino, mes]
            anteriores = [(anio, panel.get((destino, f"{anio}-{mes[-2:]}"), {})) for anio in (2024, 2025)]
            referencias = [(anio, r) for anio, r in anteriores if r.get(columna)]
            actual = float(fila[columna])
            previo = float(panel[destino, "2025-" + mes[-2:]][columna])
            ref = median(float(r[columna]) for _, r in referencias)
            cambio = (100 * (actual / previo - 1)) if es_acceso else (actual - previo)
            cambio_ref = (100 * (actual / ref - 1)) if es_acceso else (actual - ref)
            yield {
                "destino": destino, "mes": mes,
                "indicador": "ingresos vehiculares" if es_acceso else "ocupación de unidades",
                "unidad_variacion": "%" if es_acceso else "puntos porcentuales",
                "observado_2026": actual, "observado_2025": previo, "variacion_vs_2025": round(cambio, 3),
                "referencia_mediana": ref, "variacion_vs_mediana": round(cambio_ref, 3),
                "anios_mediana": "|".join(str(anio) for anio, _ in referencias),
                "serie": fila["serie"], "cobertura": fila["cobertura"], "fuente_2026": fila["fuente"],
                "fuentes_referencia": "|".join(r["fuente"] for _, r in referencias),
            }


def pendientes(actividad_mensual, exposicion_mensual):
    distancias = {(r["destino"], r["mes"], r["incendio"]): r["distancia_min_km"]
                  for r in exposicion_mensual}
    for mes in MESES[:2]:
        filas = [r for r in actividad_mensual if r["mes"] == mes and r["destino"] in CIUDADES]
        for incendio in (*INCENDIOS, "Más cercano de los dos"):
            for excluido in ("", *CIUDADES):
                muestra = []
                for fila in filas:
                    destino = fila["destino"]
                    if destino == excluido:
                        continue
                    ids = INCENDIOS if incendio == "Más cercano de los dos" else (incendio,)
                    disponibles = [distancias[destino, mes, i] for i in ids if distancias[destino, mes, i] != ""]
                    if disponibles:
                        muestra.append((min(disponibles) / 100, fila["variacion_vs_2025"]))
                pendiente = ""
                if len(muestra) >= 3:
                    x, y = zip(*muestra, strict=True)
                    if len(set(x)) > 1:
                        pendiente = round(linear_regression(x, y).slope, 2)
                yield {
                    "mes": mes, "incendio": incendio, "ciudad_excluida": excluido,
                    "ciudades_con_datos": len(muestra), "pendiente_pp_por_100km": pendiente,
                    "interpretacion": "asociación descriptiva" if pendiente != "" else "datos insuficientes",
                }


def auditoria_febrero():
    """Cuenta también focos pequeños y detecciones sin grupo después del corte del piloto."""
    focos = cargar()
    focos["dia"] = (focos["fecha_hora_utc"] - timedelta(hours=3)).dt.strftime("%Y-%m-%d")
    focos = focos[focos["dia"].between("2026-02-11", "2026-02-28")]
    for destino, (lat, lon) in COORDENADAS.items():
        distancias = haversine(lat, lon, focos["latitude"], focos["longitude"])
        for (dia, grupo, evento50), registros in (
            focos.assign(km=distancias).loc[distancias <= 40].groupby(["dia", "evento", "evento50"])
        ):
            yield {
                "destino": destino, "fecha_local": dia, "grupo_firms": grupo,
                "grupo_con_al_menos_50_detecciones": evento50,
                "detecciones_a_40km": len(registros), "distancia_min_km": round(registros["km"].min(), 2),
                "fuente": "data/raw/firms_crudo_sp*.csv",
            }


def referencias_el_hoyo():
    historico = leer(INPUTS / "el_hoyo_alojamiento_historico.csv")
    for mes in ("01", "02"):
        for inicio, fin in ((2025, 2025), (2022, 2025), (2015, 2019)):
            filas = [r for r in historico if r["mes"].endswith(f"-{mes}")
                     and inicio <= int(r["mes"][:4]) <= fin]
            yield {
                "mes": mes, "referencia_desde": inicio, "referencia_hasta": fin,
                "temporadas": len(filas),
                "mediana_ocupacion_plazas_pct": median(int(r["ocupacion_plazas_pct"]) for r in filas),
                "mediana_pernoctes": median(int(r["pernoctes"]) for r in filas),
                "ocupacion_observada_2026_pct": "", "pernoctes_observados_2026": "",
                "fuente": filas[0]["fuente"],
            }


def escenarios_cierre_el_hoyo(actividad_mensual):
    conteos = leer(INPUTS / "puerto_patriada_enero_2025.csv")
    enero = next(r for r in actividad_mensual if r["destino"] == PATRIADA and r["mes"] == MESES[0])
    total_2025 = sum(int(r["vehiculos"]) for r in conteos)
    if len({r["fecha"] for r in conteos}) != 31 or total_2025 != enero["observado_2025"]:
        raise ValueError("El anexo diario de Puerto Patriada no concilia con enero de 2025")
    brecha = int(total_2025 - enero["observado_2026"])
    for inicio in (5, 6, 7):
        # Ventana ilustrativa de cierre completo hasta la víspera de la reapertura anunciada.
        excluidos = sum(int(r["vehiculos"]) for r in conteos if inicio <= int(r["fecha"][-2:]) <= 15)
        yield {
            "inicio_supuesto_2026": f"2026-01-{inicio:02d}", "ultimo_dia_supuesto_2026": "2026-01-15",
            "vehiculos_2025_en_fechas_de_cierre_supuesto": excluidos,
            "vehiculos_2025_fuera_de_fechas_de_cierre_supuesto": total_2025 - excluidos,
            "vehiculos_2026_enero_completo": int(enero["observado_2026"]),
            "brecha_interanual_enero": brecha,
            "brecha_restante_bajo_el_supuesto": brecha - excluidos,
            "fuente_2025": conteos[0]["fuente"], "fuente_2026": enero["fuente_2026"],
        }


def sensibilidad_calendario(actividad_mensual):
    conteos = leer(INPUTS / "puerto_patriada_enero_2025.csv")
    enero = next(r for r in actividad_mensual if r["destino"] == PATRIADA and r["mes"] == MESES[0])
    for excluir_fiesta in (False, True):
        por_dia_semana = defaultdict(list)
        for fila in conteos:
            fecha = date.fromisoformat(fila["fecha"])
            if excluir_fiesta and 10 <= fecha.day <= 12:
                continue
            por_dia_semana[fecha.weekday()].append(int(fila["vehiculos"]))
        por_fecha = {dia: mean(por_dia_semana[date(2026, 1, dia).weekday()]) for dia in range(1, 32)}
        for inicio in (5, 6, 7):
            cierre = sum(por_fecha[dia] for dia in range(inicio, 16))
            fuera = sum(por_fecha.values()) - cierre
            yield {
                "referencia": "sin días de fiesta de 2025" if excluir_fiesta else "todos los días de 2025",
                "inicio_supuesto": f"2026-01-{inicio:02d}", "ultimo_dia_supuesto": "2026-01-15",
                "vehiculos_referencia_mes": round(sum(por_fecha.values()), 2),
                "vehiculos_referencia_en_cierre": round(cierre, 2),
                "vehiculos_referencia_fuera_de_cierre": round(fuera, 2),
                "vehiculos_observados_mes": enero["observado_2026"],
                "brecha_fuera_de_cierre_supuesto": round(fuera - enero["observado_2026"], 2),
                "fuente_2025": conteos[0]["fuente"], "fuente_2026": enero["fuente_2026"],
            }


def recaudacion_a_valor_2025(actividad_mensual):
    recaudacion = {r["mes"]: r for r in leer(INPUTS / "puerto_patriada_recaudacion_2025.csv")}
    for fila in actividad_mensual:
        if fila["destino"] != PATRIADA:
            continue
        referencia = recaudacion["2025-" + fila["mes"][-2:]]
        monto_2025 = int(referencia["recaudacion_ars"])
        valor_por_vehiculo = monto_2025 / fila["observado_2025"]
        brecha = fila["observado_2025"] - fila["observado_2026"]
        yield {
            "mes": fila["mes"], "vehiculos_2025": fila["observado_2025"],
            "vehiculos_2026": fila["observado_2026"], "brecha_vehiculos": brecha,
            "recaudacion_observada_2025_ars": monto_2025, "recaudacion_observada_2026_ars": "",
            "recaudacion_efectiva_por_vehiculo_2025_ars": round(valor_por_vehiculo, 2),
            "brecha_volumen_valorada_ars_del_mismo_mes_de_2025": round(brecha * valor_por_vehiculo, 2),
            "fuente_recaudacion_2025": referencia["fuente"], "fuente_vehiculos": fila["fuente_2026"],
        }


def graficar(actividad_mensual, exposicion_mensual):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.5), layout="constrained")
    distancias = {(r["destino"], r["mes"], r["incendio"]): r["distancia_min_km"]
                  for r in exposicion_mensual}
    nombres = ("Esquel", "Bariloche", "V. La Angostura", "S. Martín")
    colores = ("#ad4429", "#276276", "#536631", "#634580")
    titulos = ("Enero", "Febrero (grupos iniciales hasta el 10)")
    for ax, mes, titulo in zip(axes[:2], MESES[:2], titulos, strict=True):
        ax.axhline(0, color="#b5b5b5", lw=1)
        for ciudad, nombre, color in zip(CIUDADES, nombres, colores, strict=True):
            fila = next(r for r in actividad_mensual if r["destino"] == ciudad and r["mes"] == mes)
            x = distancias[ciudad, mes, "Los Alerces"]
            y = fila["variacion_vs_2025"]
            ax.scatter(x, y, color=color, s=45)
            desplazamiento = (-5, 7) if ciudad == CIUDADES[-1] else (5, 7)
            ax.annotate(nombre, (x, y), xytext=desplazamiento, textcoords="offset points",
                        fontsize=8, ha="right" if ciudad == CIUDADES[-1] else "left")
        ax.set(xlim=(0, 285), ylim=(-18, 12), title=titulo, xlabel="Distancia mínima a focos de Los Alerces (km)")
    axes[0].set_ylabel("Cambio interanual de ocupación (puntos porcentuales)")
    filas = [r for r in actividad_mensual if r["destino"] == PATRIADA]
    barras = axes[2].bar(("Ene", "Feb", "Mar", "Abr"), [r["variacion_vs_2025"] for r in filas], color="#ad4429")
    etiquetas = [f"{r['variacion_vs_2025']:.1f}%".replace(".", ",") for r in filas]
    axes[2].bar_label(barras, labels=etiquetas, padding=4, fontsize=9)
    axes[2].set(title="El Hoyo · Puerto Patriada",
                ylabel="Cambio interanual de ingresos vehiculares (%)",
                ylim=(-83, 4))
    axes[2].set_xlabel("Cierre informado 7/1 · Reapertura anunciada para 16/1", fontsize=9)
    fig.suptitle("Incendios y actividad turística en la Patagonia · 2026 frente a 2025", fontsize=15)
    fig.savefig(ROOT / "docs/figs/proximidad_turismo_2026.png", dpi=160)
    plt.close(fig)


def main():
    actividad_mensual = list(actividad())
    exposicion_mensual = list(exposicion())
    guardar(SALIDA / "proximidad_actividad.csv", actividad_mensual)
    guardar(SALIDA / "proximidad_exposicion.csv", exposicion_mensual)
    guardar(SALIDA / "proximidad_pendientes.csv", list(pendientes(actividad_mensual, exposicion_mensual)))
    guardar(SALIDA / "proximidad_auditoria_febrero.csv", list(auditoria_febrero()))
    guardar(SALIDA / "el_hoyo_referencias_alojamiento.csv", list(referencias_el_hoyo()))
    guardar(SALIDA / "el_hoyo_escenarios_cierre.csv", list(escenarios_cierre_el_hoyo(actividad_mensual)))
    guardar(SALIDA / "el_hoyo_sensibilidad_calendario.csv", list(sensibilidad_calendario(actividad_mensual)))
    guardar(SALIDA / "el_hoyo_recaudacion_a_valor_2025.csv", list(recaudacion_a_valor_2025(actividad_mensual)))
    graficar(actividad_mensual, exposicion_mensual)


if __name__ == "__main__":
    main()
