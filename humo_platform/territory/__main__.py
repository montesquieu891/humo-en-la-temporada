"""Uso: python -m humo_platform.territory {fetch,build,check} [--layers clave ...]"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from humo_platform.territory.checks import run_checks
from humo_platform.territory.fetch import fetch_layer
from humo_platform.territory.normalize import build_coverage, build_layer
from humo_platform.territory.sources import BY_KEY, LAYERS


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="humo_platform.territory", description="Capas territoriales de base (etapa 4.1)")
    ap.add_argument("command", choices=["fetch", "build", "check"])
    ap.add_argument("--layers", nargs="+", choices=sorted(BY_KEY), metavar="CLAVE")
    ap.add_argument("--data-dir", type=Path, default=Path("data/platform"))
    a = ap.parse_args(argv)
    layers = [BY_KEY[k] for k in a.layers] if a.layers else list(LAYERS)
    failed = 0
    if a.command == "fetch":
        def run(layer):
            try:
                return layer.key, fetch_layer(layer, a.data_dir), None
            except Exception as e:  # una fuente caída no impide las demás; el código de salida lo informa
                return layer.key, None, f"{type(e).__name__}: {e}"
        with ThreadPoolExecutor(4) as pool:
            for key, out, err in pool.map(run, layers):
                failed += err is not None
                print(f"{key}: {err or out.as_posix()}")
    elif a.command == "check":
        rep = run_checks(a.data_dir)
        out = a.data_dir / "territorial" / "checks.json"
        out.write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        bad = [(k, c) for k, cs in rep["controls"].items() for c in cs if not c["ok"]]
        failed = len(bad)
        print(f"{out.as_posix()}: {sum(map(len, rep['controls'].values()))} puntos de control, {failed} con falla")
        for k, c in bad:
            print(f"  {k}: {c}")
    else:
        for layer in layers:
            out, new = build_layer(layer, a.data_dir)
            c = json.loads((out / "manifest.json").read_text(encoding="utf-8"))["counts"]
            print(f"{layer.key}: {'nueva' if new else 'sin cambios'} {out.name} {c}")
        if any(x.key == "indec_departamentos" for x in layers):
            out, new = build_coverage(a.data_dir)
            print(f"cobertura_argentina: {'nueva' if new else 'sin cambios'} {out.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
