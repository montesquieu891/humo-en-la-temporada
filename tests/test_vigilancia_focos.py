"""Vigilancia diaria de GitHub Actions: script (sin red) y chequeos del workflow."""
from __future__ import annotations

import csv
import importlib.util
import math
import re
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
WORKFLOW = (RAIZ / ".github" / "workflows" / "vigilancia_focos.yml").read_text(encoding="utf-8")
spec = importlib.util.spec_from_file_location("vigilancia_focos", RAIZ / "src" / "vigilancia_focos.py")
vf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vf)

CLAVE = "0123456789abcdef" * 2
HEADER = "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_ti5,frp,daynight"
CERCA = "-41.16328,-71.31767,336.62,0.53,0.5,2026-11-25,1813,N20,VIIRS,n,2.0NRT,296.94,5.04,D"
LEJOS = "-41.50000,-70.60000,336.62,0.53,0.5,2026-11-25,13,N20,VIIRS,h,2.0NRT,296.94,5.04,N"
BAJA = "-41.16000,-71.31000,336.62,0.53,0.5,2026-11-25,1813,N20,VIIRS,l,2.0NRT,296.94,5.04,D"
VIVAS = "data_id,min_date,max_date\nVIIRS_NOAA20_NRT,2026-10-01,2026-11-26\nVIIRS_NOAA21_NRT,2024-01-17,2026-11-26\n"


@pytest.fixture
def correr(tmp_path, monkeypatch):
    def _correr(focos, disponibilidad=VIVAS, fuentes="VIIRS_NOAA20_NRT"):
        def descargar(url, clave, **_):
            r = disponibilidad if "data_availability" in url else focos
            if isinstance(r, Exception):
                raise r
            return r

        monkeypatch.setattr(vf, "descargar", descargar)
        monkeypatch.setenv("FIRMS_KEY", CLAVE)
        for f in ("alerta.md", "fallas.txt"):
            (tmp_path / f).unlink(missing_ok=True)
        assert vf.main(["--salida", str(tmp_path / "d"), "--alerta", str(tmp_path / "alerta.md"),
                        "--fallas", str(tmp_path / "fallas.txt"), "--fuentes", fuentes, "--hasta", "2026-11-26"]) == 0
        def leer(n):
            with (tmp_path / "d" / n).open(encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))
        return leer("focos.csv"), leer("estado_fuente.csv"), tmp_path / "alerta.md", tmp_path / "fallas.txt"
    return _correr


def test_guarda_alerta_y_no_repite_lo_ya_visto(correr):
    focos, estado, alerta, fallas = correr("\n".join([HEADER, CERCA, LEJOS, BAJA]))
    assert [(f["localidad_cercana"], f["alerta_40km"], f["satellite"]) for f in focos] == [
        ("Bariloche", "SI", "N20"), ("Dina Huapi", "NO", "N20")]
    assert estado[-1]["estado"] == "CON_DETECCIONES" and estado[-1]["filas_firms"] == "3"
    texto = alerta.read_text(encoding="utf-8")
    assert "1 detecciones" in texto and "18:13" in texto and "No es la confirmación" in texto
    assert not fallas.exists()

    focos, estado, alerta, _ = correr("\n".join([HEADER, CERCA, LEJOS, BAJA]))
    assert len(focos) == 2 and len(estado) == 2 and estado[-1]["focos_nuevos"] == "0"
    assert not alerta.exists()


@pytest.mark.parametrize("focos, disponibilidad, esperado, falla", [
    (HEADER, VIVAS, "SIN_FOCOS", False),
    (HEADER, VIVAS.replace("2026-11-26", "2026-11-02"), "FUENTE_SIN_DATOS", True),
    (f"{HEADER}\n{CERCA}", VIVAS.replace("2026-11-26", "2026-11-24"), "FUENTE_SIN_DATOS", True),
    (HEADER, vf.ErrorFirms("HTTP 500"), "SIN_VERIFICAR", True),
    ("Invalid MAP_KEY.", VIVAS, "ERROR_DESCARGA", True),
    (vf.ErrorFirms("HTTP 500"), VIVAS, "ERROR_DESCARGA", True),
])
def test_estado_separa_sin_focos_de_fuente_sin_datos(correr, focos, disponibilidad, esperado, falla):
    _, estado, _, fallas = correr(focos, disponibilidad)
    assert estado[-1]["estado"] == esperado
    assert fallas.exists() is falla


def test_un_error_no_muestra_la_clave(correr, capsys):
    correr(f"Invalid MAP_KEY {CLAVE}")
    salida = capsys.readouterr()
    assert CLAVE not in salida.out + salida.err and "***" in salida.err


def test_sin_clave_falla(monkeypatch, tmp_path):
    monkeypatch.delenv("FIRMS_KEY", raising=False)
    assert vf.main(["--salida", str(tmp_path)]) == 2


def test_el_bbox_cubre_40_km_alrededor_de_cada_localidad():
    oeste, sur, este, norte = map(float, vf.BBOX.split(","))
    for nombre, (lat, lon) in vf.LOCALIDADES.items():
        dlat = vf.RADIO_ALERTA_KM / 111.19
        dlon = dlat / math.cos(math.radians(lat - dlat))
        assert sur <= lat - dlat and lat + dlat <= norte and oeste <= lon - dlon and lon + dlon <= este, nombre


def test_coordenadas_y_distancia_iguales_a_la_plataforma():
    geo = pytest.importorskip("humo_platform.engine.geo")
    for nombre, coord in vf.LOCALIDADES.items():
        assert geo.PATAGONIA_REFERENCE_LOCALITIES[nombre] == coord
    assert vf.haversine_km(-41, -71, -42, -71.5) == pytest.approx(geo.haversine_km(-41, -71, -42, -71.5))


def test_workflow_clave_solo_como_secreto_y_alerta_antes_de_guardar():
    assert "${{ secrets.FIRMS_KEY }}" in WORKFLOW
    assert not re.search(r"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])", WORKFLOW)
    assert WORKFLOW.index("gh issue create") < WORKFLOW.index("git push origin") < WORKFLOW.index("exit 1\n          fi")
    assert "shell: bash" in WORKFLOW
    # Los `inputs` y secretos van por variables de entorno, nunca dentro de un comando.
    assert all(l.strip().startswith(("FIRMS_KEY:", "HASTA:", "GH_TOKEN:", "if:")) for l in WORKFLOW.splitlines() if "${{" in l)
