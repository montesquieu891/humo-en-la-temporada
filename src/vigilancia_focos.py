"""Vigilancia diaria de focos de calor (NASA FIRMS, tiempo casi real) para GitHub Actions.

Solo usa la biblioteca estándar, así el workflow no instala nada. En cada corrida:
  1. pide los últimos 5 días (UTC) de cada satélite: si una corrida se pierde, la siguiente recupera esos focos;
  2. descarta confianza `l` y los focos ya guardados;
  3. agrega los nuevos a `focos.csv`, con la localidad más cercana y la alerta a 40 km;
  4. agrega una fila por fuente a `estado_fuente.csv`, que separa "sin focos" de "fuente sin datos".

FIRMS contesta igual (HTTP 200 y solo el encabezado) cuando no hubo focos y cuando la fuente se cortó. Por eso se
consulta también `data_availability`. Un foco es una detección satelital, no un incendio confirmado.

La clave se lee de FIRMS_KEY y nunca se escribe en la salida ni en los archivos.
"""
from __future__ import annotations

import argparse
import csv
import io
import math
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE = "https://firms.modaps.eosdis.nasa.gov/api"
# S-NPP no se usa: VIIRS_SNPP_NRT termina el 02/11/2026.
FUENTES = "VIIRS_NOAA20_NRT,VIIRS_NOAA21_NRT"
# Contiene el círculo de 40 km de todas las localidades (el bbox del estudio, -72.3,-43.4,-70.8,-40.8, no).
BBOX = "-72.3,-43.6,-70.5,-40.3"
DIAS = 5  # máximo de la API por llamada
RADIO_ALERTA_KM = 40.0
LOCALIDADES = {
    "Villa La Angostura": (-40.762, -71.646),
    "Dina Huapi": (-41.070, -71.160),
    "Bariloche": (-41.133, -71.310),
    "El Bolsón": (-41.964, -71.534),
    "Lago Puelo": (-42.066, -71.600),
    "El Hoyo": (-42.067, -71.517),
    "Epuyén": (-42.231, -71.367),
    "Cholila": (-42.513, -71.447),
    "Esquel": (-42.911, -71.319),
    "Trevelin": (-43.087, -71.464),
}
COLS_FOCOS = ["fecha_carga_utc", "fuente", "satellite", "acq_date", "acq_time", "latitude", "longitude", "bright_ti4",
              "frp", "confidence", "daynight", "localidad_cercana", "dist_km", "alerta_40km"]
COLS_ESTADO = ["fecha_carga_utc", "fuente", "desde", "hasta", "filas_firms", "focos_nuevos", "fuente_desde",
               "fuente_hasta", "estado"]
ESTADOS_FALLA = {"FUENTE_SIN_DATOS", "ERROR_DESCARGA", "SIN_VERIFICAR"}
CLAVE = ["fuente", "acq_date", "acq_time", "latitude", "longitude"]


class ErrorFirms(RuntimeError):
    """FIRMS no contestó o contestó algo que no es un CSV. El mensaje nunca incluye la clave."""


def descargar(url: str, clave: str, intentos: int = 3, espera: float = 5.0) -> str:
    detalle = ""
    for n in range(intentos):
        if n:
            time.sleep(espera * n)
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            detalle = f"HTTP {e.code}"
            if e.code < 500 and e.code != 429:
                break
        except (urllib.error.URLError, OSError) as e:
            detalle = str(getattr(e, "reason", e))
    raise ErrorFirms(detalle.replace(clave, "***"))


def leer_focos(texto: str, clave: str) -> list[dict]:
    texto = texto.strip()
    if not texto.startswith("latitude,"):
        raise ErrorFirms(f"respuesta inesperada: {texto[:120].replace(clave, '***')!r}")
    return list(csv.DictReader(io.StringIO(texto)))


def leer_disponibilidad(clave: str) -> dict[str, tuple[str, str]]:
    """{fuente: (desde, hasta)}, o {} si no se pudo leer: perder este control no debe perder focos."""
    try:
        texto = descargar(f"{BASE}/data_availability/csv/{clave}/ALL", clave)
        return {f["data_id"]: (f["min_date"], f["max_date"]) for f in csv.DictReader(io.StringIO(texto.strip()))}
    except (ErrorFirms, KeyError):
        return {}


def estado_fuente(filas: int, dia: str, disponible: tuple[str, str] | None) -> str:
    """`dia` es el último día completo. Una fuente que no lo cubre está cortada aunque haya filas de días previos."""
    if disponible is None:
        return "CON_DETECCIONES" if filas else "SIN_VERIFICAR"
    if not disponible[0] <= dia <= disponible[1]:
        return "FUENTE_SIN_DATOS"
    return "CON_DETECCIONES" if filas else "SIN_FOCOS"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (lat1, lon1, lat2, lon2))
    a = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(min(1.0, a)))


def enriquecer(fila: dict, fuente: str, ahora: str) -> dict:
    lat, lon = float(fila["latitude"]), float(fila["longitude"])
    dist, localidad = min((haversine_km(lat, lon, *c), n) for n, c in LOCALIDADES.items())
    return {c: fila.get(c, "") for c in COLS_FOCOS} | {
        "fecha_carga_utc": ahora, "fuente": fuente, "localidad_cercana": localidad, "dist_km": f"{dist:.1f}",
        "alerta_40km": "SI" if dist <= RADIO_ALERTA_KM else "NO",
    }


def agregar_csv(ruta: Path, columnas: list[str], filas: list[dict]) -> None:
    nuevo = not ruta.exists()
    with ruta.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, columnas, lineterminator="\n")
        if nuevo:
            w.writeheader()
        w.writerows(filas)


def leer_claves(ruta: Path) -> set[tuple]:
    if not ruta.exists():
        return set()
    with ruta.open(encoding="utf-8", newline="") as f:
        return {tuple(r[c] for c in CLAVE) for r in csv.DictReader(f)}


def texto_alerta(focos: list[dict]) -> str:
    lineas = [
        f"{len(focos)} detecciones satelitales nuevas a {RADIO_ALERTA_KM:.0f} km o menos de una localidad.",
        "",
        "**No es la confirmación de un incendio:** puede ser una quema controlada u otra fuente de calor. "
        "Ante una emergencia, seguir a Defensa Civil y a los bomberos.",
        "",
        "| Localidad más cercana | Distancia (km) | Fecha y hora (UTC) | Latitud | Longitud | FRP (MW) | Satélite |",
        "|---|---|---|---|---|---|---|",
    ]
    for f in sorted(focos, key=lambda f: float(f["dist_km"]))[:50]:
        hora = f["acq_time"].zfill(4)
        lineas.append(f"| {f['localidad_cercana']} | {f['dist_km']} | {f['acq_date']} {hora[:2]}:{hora[2:]} "
                      f"| {f['latitude']} | {f['longitude']} | {f['frp']} | {f['satellite']} |")
    if len(focos) > 50:
        lineas += ["", f"Se muestran las 50 más cercanas de {len(focos)}. El resto está en `focos.csv`."]
    return "\n".join(lineas + ["", "Fuente: NASA FIRMS, VIIRS en tiempo casi real."]) + "\n"


def vigilar(clave: str, salida: Path, fuentes: list[str], hasta: date, ahora: str) -> tuple[list[dict], list[dict]]:
    """Agrega focos y estado a los CSV de `salida`. Devuelve (focos nuevos, estados)."""
    desde = hasta - timedelta(days=DIAS - 1)
    ultimo_completo = (hasta - timedelta(days=1)).isoformat()
    vistos = leer_claves(salida / "focos.csv")
    disponible = leer_disponibilidad(clave)
    nuevos: list[dict] = []
    estados: list[dict] = []
    for fuente in fuentes:
        rango = disponible.get(fuente)
        propios: list[dict] = []
        try:
            filas = leer_focos(descargar(f"{BASE}/area/csv/{clave}/{fuente}/{BBOX}/{DIAS}/{desde}", clave), clave)
            estado = estado_fuente(len(filas), ultimo_completo, rango)
        except ErrorFirms as e:
            print(f"{fuente}: no se pudo descargar ({e})", file=sys.stderr)
            filas, estado = [], "ERROR_DESCARGA"
        for fila in filas:
            foco = enriquecer(fila, fuente, ahora)
            k = tuple(foco[c] for c in CLAVE)
            if foco["confidence"].lower() != "l" and k not in vistos:
                vistos.add(k)
                propios.append(foco)
        nuevos += propios
        estados.append({
            "fecha_carga_utc": ahora, "fuente": fuente, "desde": desde.isoformat(), "hasta": hasta.isoformat(),
            "filas_firms": "" if estado == "ERROR_DESCARGA" else len(filas), "focos_nuevos": len(propios),
            "fuente_desde": rango[0] if rango else "", "fuente_hasta": rango[1] if rango else "", "estado": estado,
        })
    salida.mkdir(parents=True, exist_ok=True)
    agregar_csv(salida / "focos.csv", COLS_FOCOS, nuevos)
    agregar_csv(salida / "estado_fuente.csv", COLS_ESTADO, estados)
    return nuevos, estados


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Vigilancia diaria de focos FIRMS")
    p.add_argument("--salida", type=Path, required=True, help="carpeta de focos.csv y estado_fuente.csv")
    p.add_argument("--alerta", type=Path, help="archivo a escribir solo si hay focos nuevos a 40 km o menos")
    p.add_argument("--fallas", type=Path, help="archivo a escribir solo si alguna fuente no entregó datos")
    p.add_argument("--fuentes", default=FUENTES)
    p.add_argument("--hasta", type=date.fromisoformat, help="último día UTC (AAAA-MM-DD); por defecto, hoy")
    a = p.parse_args(argv)
    clave = os.environ.get("FIRMS_KEY", "").strip()
    if not clave:
        print("Falta FIRMS_KEY. En GitHub: Settings > Secrets and variables > Actions.", file=sys.stderr)
        return 2
    utc = datetime.now(timezone.utc)
    fuentes = [f.strip() for f in a.fuentes.split(",") if f.strip()]
    nuevos, estados = vigilar(clave, a.salida, fuentes, a.hasta or utc.date(), utc.strftime("%Y-%m-%dT%H:%M:%SZ"))
    alertas = [f for f in nuevos if f["alerta_40km"] == "SI"]
    if a.alerta and alertas:
        a.alerta.write_text(texto_alerta(alertas), encoding="utf-8")
    fallas = [f"{e['fuente']}: {e['estado']}" for e in estados if e["estado"] in ESTADOS_FALLA]
    if a.fallas and fallas:
        a.fallas.write_text("\n".join(fallas) + "\n", encoding="utf-8")
    for e in estados:
        print(f"{e['fuente']}: {e['estado']} | filas {e['filas_firms']} | nuevos {e['focos_nuevos']} "
              f"| fuente hasta {e['fuente_hasta'] or '?'}")
    print(f"Focos nuevos: {len(nuevos)}. A {RADIO_ALERTA_KM:.0f} km o menos de una localidad: {len(alertas)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
