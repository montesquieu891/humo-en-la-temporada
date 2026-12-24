"""Calcula brechas descriptivas de alojamiento para enero y febrero de 2026."""

import argparse
import calendar
import csv
from decimal import Decimal
from pathlib import Path
from statistics import median


DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
MESES = ("2026-01", "2026-02")
REFERENCIAS = ((2024, 2025), (2022, 2025))
FUENTE_OCUPACION = "https://www.esquel.tur.ar/extras/estadisticas-e-indicadores/blog/"


def leer_por_mes(ruta):
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        filas = {}
        for fila in csv.DictReader(archivo):
            mes = fila["mes"]
            if mes in filas:
                raise ValueError(f"Mes duplicado en {ruta.name}: {mes}")
            filas[mes] = fila
    return filas


def positivo(fila, campo):
    dato = fila.get(campo, "").strip()
    if not dato:
        return None
    valor = Decimal(dato)
    if not valor.is_finite() or valor <= 0:
        raise ValueError(f"{campo} debe ser un número positivo")
    return valor


def calcular(serie, insumos, referencias=REFERENCIAS):
    for mes in MESES:
        dias = calendar.monthrange(2026, int(mes[-2:]))[1]
        actual = Decimal(serie[mes]["ocupacion_uf_pct"])
        fila = insumos.get(mes, {})
        capacidad = positivo(fila, "unidades_noche_disponibles")
        tarifa = positivo(fila, "tarifa_ref_ars_mes")
        tarifa_cobrada = positivo(fila, "tarifa_observada_ars_mes")
        tarifa_esperada = positivo(fila, "tarifa_esperada_ars_mes")
        ipc_mes = positivo(fila, "ipc_patagonia_mes")
        ipc_base = positivo(fila, "ipc_patagonia_base")
        fuente_capacidad = fila.get("fuente_capacidad", "").strip()
        fuente_tarifa = fila.get("fuente_tarifa", "").strip()
        mes_base = fila.get("mes_base", "").strip()
        if capacidad is not None and not fuente_capacidad:
            raise ValueError(f"{mes}: falta fuente_capacidad")
        if any((tarifa, tarifa_cobrada, tarifa_esperada)) and not fuente_tarifa:
            raise ValueError(f"{mes}: falta fuente_tarifa")
        if bool(tarifa_cobrada) != bool(tarifa_esperada):
            raise ValueError(f"{mes}: informar las dos tarifas o usar una tarifa de referencia")
        if tarifa and tarifa_cobrada:
            raise ValueError(f"{mes}: elegir tarifas observada y esperada o tarifa constante")
        if any((ipc_mes, ipc_base, mes_base)) and not all((ipc_mes, ipc_base, mes_base)):
            raise ValueError(f"{mes}: informar ambos índices IPC y el mes base")
        factor = ipc_base / ipc_mes if ipc_mes is not None else None

        for inicio, fin in referencias:
            esperada = median(
                Decimal(serie[f"{anio}{mes[4:]}"]["ocupacion_uf_pct"])
                for anio in range(inicio, fin + 1)
            )
            # Con 100 unidades diarias, multiplicar días por puntos porcentuales.
            noches_observadas = dias * actual
            noches_esperadas = dias * esperada
            brecha = noches_esperadas - noches_observadas
            escala = capacidad / (100 * dias) if capacidad is not None else None
            valor_por_100 = None
            if tarifa_cobrada is not None:
                valor_por_100 = noches_esperadas * tarifa_esperada - noches_observadas * tarifa_cobrada
            elif tarifa is not None:
                valor_por_100 = brecha * tarifa
            valor_total = valor_por_100 * escala if valor_por_100 is not None and escala else None
            yield {
                "mes": mes,
                "referencia": str(inicio) if inicio == fin else f"{inicio}-{fin}",
                "ocupacion_observada_pct": actual,
                "ocupacion_referencia_pct": esperada,
                "noches_ocupadas_estimadas_por_100_uf": noches_observadas,
                "noches_esperadas_por_100_uf": noches_esperadas,
                "brecha_noches_por_100_uf": brecha,
                "unidades_noche_disponibles": capacidad,
                "noches_ocupadas_estimadas_ciudad": noches_observadas * escala if escala else None,
                "noches_esperadas_ciudad": noches_esperadas * escala if escala else None,
                "brecha_noches_ciudad": brecha * escala if escala else None,
                "tarifa_ref_ars_mes": tarifa,
                "tarifa_observada_ars_mes": tarifa_cobrada,
                "tarifa_esperada_ars_mes": tarifa_esperada,
                "brecha_ars_mes_por_100_uf": valor_por_100,
                "brecha_ars_mes_ciudad": valor_total,
                "mes_base": mes_base,
                "brecha_ars_base_por_100_uf": round(valor_por_100 * factor, 2) if valor_por_100 is not None and factor else None,
                "brecha_ars_base_ciudad": round(valor_total * factor, 2) if valor_total is not None and factor else None,
                "fuente_ocupacion": FUENTE_OCUPACION,
                "fuente_capacidad": fuente_capacidad,
                "fuente_tarifa": fuente_tarifa,
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--insumos", type=Path, help="CSV opcional con capacidad, tarifa histórica e IPC por mes")
    parser.add_argument("--salida", type=Path, default=DATA / "brecha_ingresos_esquel_2026.csv")
    parser.add_argument("--referencia", choices=("2025", "historicas"), default="historicas",
                        help="2025 usa el mismo mes del año anterior")
    args = parser.parse_args()
    serie = leer_por_mes(DATA / "esquel_ocupacion_historica.csv")
    insumos = leer_por_mes(args.insumos) if args.insumos else {}
    referencias = ((2025, 2025),) if args.referencia == "2025" else REFERENCIAS
    filas = list(calcular(serie, insumos, referencias))
    with args.salida.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=filas[0])
        escritor.writeheader()
        escritor.writerows(filas)


if __name__ == "__main__":
    main()
