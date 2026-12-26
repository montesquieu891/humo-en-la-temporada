"""Respaldo verificable de los datos que Git no guarda (data/raw, parquet, bases locales).

  python src/respaldo_datos.py crear --origen . --destino E:/respaldos/AAAA-MM-DD
  python src/respaldo_datos.py verificar --destino E:/respaldos/AAAA-MM-DD
  python src/respaldo_datos.py restaurar --destino E:/respaldos/AAAA-MM-DD --origen . [--solo "data/raw/firms_*"]

Nunca borra ni sobrescribe: crear exige un destino nuevo y restaurar no toca los archivos que ya existen. Si alguno difiere del
respaldo, restaura el resto y termina con error, con la lista.
Un archivo versionado con cambios sin commitear también se copia: Git no tiene esa versión. Lo omitido queda en el manifiesto.
No usa la red. El manifiesto lista archivos locales: queda en el respaldo y no se sube a Git, por eso el destino no puede
estar dentro del repositorio. No incluye .env (secretos) ni la base PostGIS de Docker.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
import uuid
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


def _git(origen: Path, *args: str) -> set[str]:
    out = subprocess.run(["git", "-c", "core.quotepath=off", *args, "--", "data"], cwd=origen, capture_output=True, check=True).stdout
    return set(out.decode("utf-8").split("\0")) - {""}


def versionados(origen: Path = REPO) -> set[str]:
    """Archivos cuya versión actual está en un commit. Los modificados no cuentan: se perderían sin respaldo.
    Sin repositorio o sin commits no hay ninguno. Tampoco cuentan los que Git tiene orden de no mirar (assume-unchanged)."""
    if subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=origen, capture_output=True).returncode:
        return set()
    return {x[2:] for x in _git(origen, "ls-files", "-v", "-z") if x[0] == "H"} - _git(origen, "diff", "--name-only", "--relative", "-z", "HEAD")


def es_secreto(p: Path) -> bool:
    n = p.name.lower()
    return n.startswith(".env") or n.endswith(".env") or ".env." in n


def archivos_de(base: Path, enlaces: list[Path] | None = None) -> list[Path]:
    """Archivos dentro de `base`, sin seguir enlaces ni uniones de carpetas (junctions). Los salteados se agregan a `enlaces`."""
    out: list[Path] = []
    for raiz, carpetas, nombres in os.walk(base):
        r = Path(raiz)
        saltear = {n for n in [*carpetas, *nombres] if (r / n).is_symlink() or (r / n).is_junction()}
        carpetas[:] = sorted(set(carpetas) - saltear)
        out += [r / n for n in nombres if n not in saltear]
        if enlaces is not None:
            enlaces += [r / n for n in sorted(saltear)]
    return out


def copiar(src: Path, dst: Path, sha: str) -> None:
    """Copia a un archivo temporal y lo renombra: una interrupción no deja un archivo a medias con el nombre final."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f"{dst.name}.{uuid.uuid4().hex[:8]}.parcial")
    try:
        shutil.copy2(src, tmp)
        if sha256(tmp) != sha:
            raise OSError(f"La copia no coincide con el original: {src.name}")
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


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
    en_git = versionados(origen) if en_git is None else en_git
    enlaces: list[Path] = []
    todos = {p.relative_to(origen).as_posix(): p for p in archivos_de(origen / "data", enlaces)}
    rutas = sorted(r for r, p in todos.items() if r not in en_git and not es_secreto(p))
    if not rutas:
        raise FileNotFoundError(f"No hay datos sin versionar en {origen / 'data'}")
    archivos = {}
    for r in rutas:
        src, dst = origen / r, destino / r
        antes = sha256(src)
        copiar(src, dst, antes)
        archivos[r] = {"bytes": dst.stat().st_size, "sha256": antes}
    m = {"creado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "archivos": archivos, "total_archivos": len(archivos), "total_bytes": sum(a["bytes"] for a in archivos.values()),
         "omitidos_en_git": sorted(set(todos) & en_git), "omitidos_enlaces": [p.relative_to(origen).as_posix() for p in enlaces], "omitidos_secretos": sorted(r for r, p in todos.items() if es_secreto(p))}
    (destino / MANIFIESTO).write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    return m


def verificar(destino: Path) -> list[str]:
    m = json.loads((destino / MANIFIESTO).read_text(encoding="utf-8"))
    mal = []
    if not m["archivos"] or m.get("total_archivos") != len(m["archivos"]):
        mal.append(f"manifiesto incompleto: lista {len(m['archivos'])} archivos y declara {m.get('total_archivos')}")
    if (destino / "data").is_dir():
        mal += [f"sin registrar: {r}" for r in sorted({p.relative_to(destino).as_posix() for p in archivos_de(destino / "data")} - set(m["archivos"]))]
    return mal + [f"{'falta' if not (destino / r).exists() else 'alterado'}: {r}" for r, a in m["archivos"].items() if not (destino / r).exists() or sha256(destino / r) != a["sha256"]]


def restaurar(destino: Path, origen: Path, solo: str = "*") -> tuple[int, int]:
    m = json.loads((destino / MANIFIESTO).read_text(encoding="utf-8"))
    elegidos = {r: (ruta_segura(destino, r), ruta_segura(origen, r), a) for r, a in m["archivos"].items() if fnmatch.fnmatch(r, solo)}
    puestos = existentes = 0
    distintos = []
    for r, (src, dst, a) in elegidos.items():
        if dst.exists():
            existentes += 1
            if sha256(dst) != a["sha256"]:
                distintos.append(r)
            continue
        if sha256(src) != a["sha256"]:
            raise OSError(f"El respaldo está alterado: {r}")
        copiar(src, dst, a["sha256"])
        puestos += 1
    if distintos:
        raise OSError(f"{puestos} restaurados. {len(distintos)} ya existen con otro contenido y no se tocaron: {', '.join(distintos[:20])}")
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
        if m["omitidos_enlaces"] or m["omitidos_secretos"]:
            print("NO se copiaron (enlaces a otra ubicación o secretos):", ", ".join([*m["omitidos_enlaces"], *m["omitidos_secretos"]]))
    elif a.accion == "verificar":
        mal = verificar(a.destino)
        print("\n".join(mal) or "Respaldo íntegro")
        return int(bool(mal))
    else:
        print("restaurados %d, ya existían %d" % restaurar(a.destino, a.origen, a.solo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
