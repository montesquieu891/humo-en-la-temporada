"""Shared loading for the source experiments. Real data go through the lab guard (nothing after 2023-06-30)."""
import json, os, subprocess, sys, types
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
LAB = ROOT / "research" / "autonomous_engine_recovery"
sys.path[:0] = [str(ROOT), str(LAB)]
if not os.environ.get("HUMO_LAB_DATA"):
    sys.exit("set HUMO_LAB_DATA to the lab data directory")
import numpy as np, pandas as pd
from lab.data import AOI, DATA, UTM, firms, wilson, boot, SEED
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
OUT = Path(__file__).resolve().parent / "results"
DEV_CUT = pd.Timestamp("2016-07-01", tz="UTC")
PRODUCTS = {"viirs-snpp": "VIIRS_SNPP_SP", "viirs-jpss1": "VIIRS_NOAA20_SP", "modis": "MODIS_SP"}


def records(product="viirs-snpp", d=None):
    d = firms(product, AOI) if d is None else d
    return normalize_firms_dataframe(d.drop(columns=["t", "x", "y", "day"], errors="ignore"), "lab", "firms-archive", source_product=PRODUCTS[product])


def stored_groups():
    """Event id of each S-NPP detection in the stored v1.3.1 run (row order of firms())."""
    return pd.read_parquet(DATA / "cache" / "a0_links.parquet").sort_values("i").event_id.to_numpy()


def module_at(ref, path, name):
    """Load a module's source as it was at a git ref."""
    src = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")
    m = types.ModuleType(name); sys.modules[name] = m
    exec(compile(src, f"{ref}:{path}", "exec"), m.__dict__)
    return m


def save(name, res):
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False, default=float))
