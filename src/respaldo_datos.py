"""Respaldo verificable de los datos que Git no guarda (data/raw, parquet, bases locales).

  python src/respaldo_datos.py crear --origen . --destino E:/respaldos/AAAA-MM-DD
  python src/respaldo_datos.py verificar --destino E:/respaldos/AAAA-MM-DD
  python src/respaldo_datos.py restaurar --destino E:/respaldos/AAAA-MM-DD --origen . [--solo "data/raw/firms_*"]

Nunca borra ni sobrescribe: crear exige un destino nuevo y restaurar deja como están los archivos que ya existen.
No usa la red. El manifiesto lista archivos locales: queda en el respaldo y no se sube a Git, por eso el destino no puede
estar dentro del repositorio. No incluye .env (secretos) ni la base PostGIS de Docker.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MANIFIESTO = "MANIFIESTO.json"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def versionados() -> set[str]:
    out = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "-z", "data"], cwd=REPO, capture_output=True, check=True).stdout
    return set(out.decode("utf-8").split("\0")) - {""}


def ruta_segura(base: Path, r: str) -> Path:
    """Un manifiesto alterado no puede hacer leer ni escribir fuera de <base>/data."""
    p = (base / r).resolve()
    if not p.is_relative_to((base / "data").resolve()):
        raise ValueError(f"Ruta fuera de data/ en el manifiesto: {r}")
    return p


def crear(origen: Path, destino: Path, en_git: set[str] | None = None) -> dict:
    if any(destino.resolve().is_relative_to(d.resolve()) for d in (origen, REPO)):
        raise ValueError("El destino no puede estar dentro del repositorio: podría terminar en Git.")
    if destino.exists():
        raise FileExistsError(f"{destino} ya existe: un respaldo no se pisa.")
    en_git = versionados() if en_git is None else en_git
    rutas = sorted(r for p in (origen / "data").rglob("*") if p.is_file() and not p.is_symlink() and (r := p.relative_to(origen).as_posix()) not in en_git and not p.name.startswith(".env"))
    if not rutas:
        raise FileNotFoundError(f"No hay datos sin versionar en {origen / 'data'}")
    archivos = {}
    for r in rutas:
        src, dst = origen / r, destino / r
        dst.parent.mkdir(parents=True, exist_ok=True)
        antes = sha256(src)
        shutil.copy2(src, dst)
        if sha256(dst) != antes:
            raise OSError(f"La copia no coincide con el original: {r}")
        archivos[r] = {"bytes": dst.stat().st_size, "sha256": antes}
    m = {"creado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "archivos": archivos, "total_archivos": len(archivos), "total_bytes": sum(a["bytes"] for a in archivos.values())}
    (destino / MANIFIESTO).write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    return m


def verificar(destino: Path) -> list[str]:
    m = json.loads((destino / MANIFIESTO).read_text(encoding="utf-8"))
    return [f"{'falta' if not (destino / r).exists() else 'alterado'}: {r}" for r, a in m["archivos"].items() if not (destino / r).exists() or sha256(destino / r) != a["sha256"]]


def restaurar(destino: Path, origen: Path, solo: str = "*") -> tuple[int, int]:
    m = json.loads((destino / MANIFIESTO).read_text(encoding="utf-8"))
    elegidos = {r: (ruta_segura(destino, r), ruta_segura(origen, r), a) for r, a in m["archivos"].items() if fnmatch.fnmatch(r, solo)}
    puestos = existentes = 0
    for r, (src, dst, a) in elegidos.items():
        if dst.exists():
            existentes += 1
            continue
        if sha256(src) != a["sha256"]:
            raise OSError(f"El respaldo está alterado: {r}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        puestos += 1
    return puestos, existentes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("accion", choices=["crear", "verificar", "restaurar"])
    ap.add_argument("--origen", type=Path, default=REPO)
    ap.add_argument("--destino", type=Path, required=True)
    ap.add_argument("--solo", default="*")
    a = ap.parse_args()
    if a.accion == "crear":
        m = crear(a.origen, a.destino)
        print(f"{m['total_archivos']} archivos, {m['total_bytes'] / 1e6:.1f} MB, verificados")
    elif a.accion == "verificar":
        mal = verificar(a.destino)
        print("\n".join(mal) or "Respaldo íntegro")
        return int(bool(mal))
    else:
        print("restaurados %d, ya existían %d" % restaurar(a.destino, a.origen, a.solo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
