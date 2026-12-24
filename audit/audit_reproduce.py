"""
Auditoría integral independiente — Script de inventario, reproducción no destructiva
y diagnósticos técnicos/estadísticos para "Humo en la temporada".

Reglas:
  - NO modifica ningún archivo original ni sobrescribe data/processed/ ni docs/.
  - Todas las salidas se escriben en audit/outputs/.
  - Verifica hashes SHA-256 de data/processed/ antes y después de ejecutar.
"""
import hashlib
import io
import json
import math
import os
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
AUDIT_DIR = ROOT / "audit"
OUT_DIR = AUDIT_DIR / "outputs"
REPRO_DIR = OUT_DIR / "repro"
OUT_DIR.mkdir(parents=True, exist_ok=True)
REPRO_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))


def hash_tree(base: Path) -> dict[str, str]:
    hashes = {}
    for p in sorted(base.rglob("*")):
        if p.is_file():
            h = hashlib.sha256()
            with p.open("rb") as f:
                while chunk := f.read(65536):
                    h.update(chunk)
            hashes[p.relative_to(ROOT).as_posix()] = h.hexdigest()
    return hashes


def haversine_vec(lat1, lon1, lat2, lon2):
    la1, lo1, la2, lo2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(lat2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


def build_inventory() -> dict:
    tracked = set(
        subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
    )
    ignored_raw = subprocess.check_output(
        ["git", "ls-files", "--others", "--ignored", "--exclude-standard"],
        cwd=ROOT,
        text=True,
    ).splitlines()
    ignored_set = set(ignored_raw)

    untracked_raw = subprocess.check_output(
        ["git", "ls-files", "--others", "--exclude-standard"],
        cwd=ROOT,
        text=True,
    ).splitlines()
    untracked_set = set(untracked_raw)

    def classify(rel: str) -> str:
        if rel in tracked:
            return "tracked_public"
        if rel in ignored_set:
            return "gitignored"
        if rel in untracked_set:
            return "untracked_local"
        return "other"

    tabular_inventory = []
    for folder in ["data/processed", "data/insumos", "data/raw"]:
        base = ROOT / folder
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or p.name == ".gitkeep":
                continue
            rel = p.relative_to(ROOT).as_posix()
            # Skip individual 114 Google Maps review JSONs in per-file table (summarize instead)
            if rel.startswith("data/raw/maps/resenas_"):
                continue
            entry = {
                "path": rel,
                "status": classify(rel),
                "bytes": p.stat().st_size,
                "ext": p.suffix.lower(),
            }
            try:
                if p.suffix.lower() == ".csv":
                    try:
                        df = pd.read_csv(p, low_memory=False)
                    except UnicodeDecodeError:
                        df = pd.read_csv(p, low_memory=False, encoding="latin-1")
                    entry["rows"] = int(len(df))
                    entry["cols"] = int(len(df.columns))
                    entry["columns"] = list(df.columns)
                    entry["null_pct_global"] = round(float(df.isna().mean().mean() * 100), 2)
                    entry["null_pct_by_col"] = {
                        c: round(float(df[c].isna().mean() * 100), 2)
                        for c in df.columns
                        if df[c].isna().any()
                    }
                    # Temporal coverage
                    for tc in ["acq_date", "fecha", "mes", "mes_estadia", "indice_tiempo", "fecha_checkin", "fecha_utc"]:
                        if tc in df.columns and df[tc].notna().any():
                            vals = df[tc].dropna().astype(str)
                            entry[f"time_{tc}"] = [vals.min()[:19], vals.max()[:19]]
                    # Geo coverage
                    lat_c = next((c for c in ["latitude", "lat", "celda_lat"] if c in df.columns), None)
                    lon_c = next((c for c in ["longitude", "lng", "lon", "celda_lon"] if c in df.columns), None)
                    if lat_c and lon_c:
                        la = pd.to_numeric(df[lat_c], errors="coerce").dropna()
                        lo = pd.to_numeric(df[lon_c], errors="coerce").dropna()
                        if len(la) and len(lo):
                            entry["geo_bbox"] = {
                                "lat_min": round(float(la.min()), 4),
                                "lat_max": round(float(la.max()), 4),
                                "lon_min": round(float(lo.min()), 4),
                                "lon_max": round(float(lo.max()), 4),
                            }
                elif p.suffix.lower() == ".json":
                    data = json.load(p.open(encoding="utf-8"))
                    if isinstance(data, list):
                        entry["rows"] = len(data)
                        if data and isinstance(data[0], dict):
                            entry["columns"] = list(data[0].keys())[:25]
                    elif isinstance(data, dict):
                        entry["keys"] = list(data.keys())
                elif p.suffix.lower() == ".xlsx":
                    xl = pd.ExcelFile(p)
                    entry["sheets"] = {s: list(xl.parse(s).shape) for s in xl.sheet_names}
            except Exception as e:
                entry["parse_error"] = str(e)
            tabular_inventory.append(entry)

    # Summarize Maps review JSON folders
    maps_summary = {}
    for sub in ["resenas_piloto", "resenas_full"]:
        d = ROOT / "data/raw/maps" / sub
        if d.exists():
            files = sorted(d.glob("*.json"))
            total_reviews = 0
            google_reviews = 0
            dates = []
            for fp in files:
                arr = json.load(fp.open(encoding="utf-8"))
                total_reviews += len(arr)
                for x in arr:
                    if x.get("reviewOrigin") == "Google":
                        google_reviews += 1
                    if x.get("publishedAtDate"):
                        dates.append(str(x["publishedAtDate"])[:10])
            maps_summary[sub] = {
                "files": len(files),
                "total_bytes": sum(f.stat().st_size for f in files),
                "total_reviews": total_reviews,
                "google_reviews": google_reviews,
                "date_min": min(dates) if dates else None,
                "date_max": max(dates) if dates else None,
            }

    # Summarize non-tabular local folders (Bariloche, El Hoyo)
    other_local = []
    for folder in ["data/estadisiticas sobre bariloche", "data/estadisticas sobre el hoyo"]:
        base = ROOT / folder
        if base.exists():
            for p in sorted(base.rglob("*")):
                if p.is_file():
                    rel = p.relative_to(ROOT).as_posix()
                    other_local.append({"path": rel, "status": classify(rel), "bytes": p.stat().st_size})

    # Audit Apify costs
    gastos = pd.read_csv(ROOT / "data/processed/apify_gastos.csv")
    apify_audit = {
        "total_runs": int(len(gastos)),
        "total_usd_recorded": round(float(gastos["usd"].sum()), 4),
        "total_usage_total_usd": round(float(gastos["usage_total_usd"].sum()), 4),
        "by_account_actor": gastos.groupby(["cuenta", "actor"]).agg(
            runs=("run_id", "count"),
            items=("items", "sum"),
            usd=("usd", "sum"),
            usage_total_usd=("usage_total_usd", "sum"),
        ).round(4).reset_index().to_dict("records"),
    }

    # Orphan files details
    orphan_details = {}
    fichas = pd.read_csv(ROOT / "data/raw/Fichas-Sectoriales-FINAL.csv", low_memory=False, encoding="latin-1")
    orphan_details["Fichas-Sectoriales-FINAL.csv"] = {
        "rows": int(len(fichas)),
        "cols": list(fichas.columns),
        "anio_min": int(fichas["anio"].min()) if "anio" in fichas.columns else None,
        "anio_max": int(fichas["anio"].max()) if "anio" in fichas.columns else None,
        "sectores_sample": fichas["nombre_sector_productivo"].dropna().unique().tolist()[:10],
    }
    xl_cat = pd.ExcelFile(ROOT / "data/raw/catalog.xlsx")
    orphan_details["catalog.xlsx"] = {
        "sheets": xl_cat.sheet_names,
        "catalog_title": xl_cat.parse("catalog")["catalog_title"].tolist() if "catalog" in xl_cat.sheet_names else [],
        "n_datasets": int(len(xl_cat.parse("dataset"))) if "dataset" in xl_cat.sheet_names else 0,
    }
    vr = pd.read_csv(ROOT / "data/raw/visitas-residentes-y-no-residentes.csv")
    orphan_details["visitas-residentes-y-no-residentes.csv"] = {
        "rows": int(len(vr)),
        "cols": list(vr.columns),
        "origenes": vr["origen_visitantes"].value_counts().to_dict(),
        "date_min": str(vr["indice_tiempo"].min()),
        "date_max": str(vr["indice_tiempo"].max()),
    }

    return {
        "counts_by_git_status": {
            "tracked_public": len(tracked),
            "gitignored_raw_excl_env": len([x for x in ignored_raw if ".env" not in x]),
            "untracked_local": len(untracked_raw),
        },
        "tabular_inventory": tabular_inventory,
        "maps_reviews_summary": maps_summary,
        "other_local_files": other_local,
        "apify_audit": apify_audit,
        "orphan_files": orphan_details,
    }


def audit_firms_and_make() -> dict:
    import firms_backfill as fb
    import exposicion_alerces as ea

    crudo = pd.read_csv(ROOT / "data/raw/firms_crudo_sp.csv")
    limpio = fb.agrupar_eventos(fb.limpiar(crudo))
    ev = fb.resumen_eventos(limpio)
    tam = limpio.loc[limpio["evento"] >= 0].groupby("evento").size()
    grandes = limpio[limpio["evento"].isin(tam[tam >= 50].index)]
    celdas = fb.agregar_celda_dia(grandes, 0.025)

    ref_det = pd.read_csv(ROOT / "data/processed/firms_detecciones.csv")
    ref_ev = pd.read_csv(ROOT / "data/processed/firms_eventos.csv")
    ref_50 = pd.read_csv(ROOT / "data/processed/firms_detecciones_eventos50.csv")
    ref_cd = pd.read_csv(ROOT / "data/processed/firms_celda_dia.csv")

    firms_repro = {
        "crudo_rows": int(len(crudo)),
        "limpio_rows": int(len(limpio)),
        "ref_det_rows": int(len(ref_det)),
        "events_total": int((tam.index >= 0).sum()),
        "ref_events_total": int(len(ref_ev)),
        "noise_points": int((limpio["evento"] < 0).sum()),
        "events_ge50": int((tam >= 50).sum()),
        "det_ge50": int(len(grandes)),
        "ref_det_ge50": int(len(ref_50)),
        "celda_dia_rows": int(len(celdas)),
        "ref_celda_dia_rows": int(len(ref_cd)),
        "exact_match_counts": (
            len(limpio) == len(ref_det)
            and len(ev) == len(ref_ev)
            and len(grandes) == len(ref_50)
            and len(celdas) == len(ref_cd)
        ),
        "confidence_raw": crudo["confidence"].value_counts(dropna=False).to_dict(),
        "daynight_clean": limpio["daynight"].value_counts(dropna=False).to_dict(),
        "type_raw": crudo["type"].value_counts(dropna=False).to_dict() if "type" in crudo else {},
    }

    # Reproduce exposicion_alerces without writing to data/processed/
    d_al = ea.cargar()
    f50_al = d_al[d_al["evento50"]].copy()
    epi_al = ea.tabla_episodios(f50_al)
    e25 = epi_al[
        (epi_al["rol"] == "expuesta")
        & (epi_al["radio_km"] == 25)
        & (pd.to_datetime(epi_al["inicio"]) >= "2025-01-01")
        & (pd.to_datetime(epi_al["inicio"]) <= "2025-03-31")
    ]
    ini25, fin25 = pd.to_datetime(e25["inicio"]).min(), pd.to_datetime(e25["fin"]).max()
    comp_al = ea.verificar_comparacion(f50_al, ini25, fin25)
    ap_al = ea.apilado(epi_al, f50_al)

    ref_ap = pd.read_csv(ROOT / "data/processed/firms_alerces/episodios_apilados.csv")
    ref_comp = pd.read_csv(ROOT / "data/processed/firms_alerces/verificacion_comparacion.csv")

    alerces_firms_repro = {
        "clean_detections_all_sp": int(len(d_al)),
        "events_ge50_all_sp": int(f50_al["evento"].nunique()),
        "det_ge50_all_sp": int(len(f50_al)),
        "episodios_apilados_rows": int(len(ap_al)),
        "exact_match_apilado": int(len(ap_al)) == int(len(ref_ap)),
        "exact_match_comp": int(len(comp_al)) == int(len(ref_comp)),
        "ep2025_dates": [str(ini25.date()), str(fin25.date())],
    }

    # Audit Make equirectangular approximation vs Haversine
    make_bp = json.load((ROOT / "make/mvp_firms_nrt.json").open(encoding="utf-8"))
    # Localities from make/mvp_firms_nrt.json formula
    loc_pts = [
        (-41.133, -71.310),  # Bariloche
        (-40.762, -71.646),  # VLA
        (-41.070, -71.160),  # Dina Huapi
        (-41.964, -71.534),  # El Bolsón
        (-42.066, -71.600),  # Lago Puelo
        (-42.067, -71.517),  # El Hoyo
        (-42.231, -71.367),  # Epuyén
        (-42.513, -71.447),  # Cholila
        (-42.911, -71.319),  # Esquel
        (-43.087, -71.464),  # Trevelin
    ]
    lats = ref_det["latitude"].to_numpy()
    lons = ref_det["longitude"].to_numpy()
    d_hav_min = np.full(len(ref_det), np.inf)
    d_eq_min = np.full(len(ref_det), np.inf)
    for la0, lo0 in loc_pts:
        d_hav = haversine_vec(la0, lo0, lats, lons)
        d_eq = np.sqrt((lats - la0) ** 2 * 12365.0 + (lons - lo0) ** 2 * 6839.0)
        d_hav_min = np.minimum(d_hav_min, d_hav)
        d_eq_min = np.minimum(d_eq_min, d_eq)
    diff = np.abs(d_hav_min - d_eq_min)
    fp = int(((d_eq_min <= 40.0) & (d_hav_min > 40.0)).sum())
    fn = int(((d_eq_min > 40.0) & (d_hav_min <= 40.0)).sum())

    make_audit = {
        "max_error_km_on_real_firms": round(float(diff.max()), 4),
        "p95_error_km_on_real_firms": round(float(np.percentile(diff, 95)), 4),
        "false_positives_at_40km": fp,
        "false_negatives_at_40km": fn,
        "blueprint_booking_modules": len(json.load((ROOT / "make/mvp_booking.json").open(encoding="utf-8"))["flow"]),
        "blueprint_firms_modules": len(make_bp["flow"]),
    }

    return {
        "firms_fase1": firms_repro,
        "firms_alerces": alerces_firms_repro,
        "make_equirectangular_audit": make_audit,
    }


def audit_booking() -> dict:
    import build_panel as bp
    import booking_pilot_check as bpc
    import pyfixest as pf

    listing_paths = sorted(str(p) for p in (ROOT / "data/raw").glob("listings_*.json"))
    review_paths = sorted(str(p) for p in (ROOT / "data/raw").glob("reviews*.json"))
    firms_path = str(ROOT / "data/processed/firms_detecciones_eventos50.csv")
    cob_path = str(ROOT / "data/processed/reviews_cobertura.csv")

    focos = bpc.focos_por_temporada(firms_path)
    aloj = bp.preparar_alojamientos(listing_paths, focos)
    rev_raw = pd.concat([bpc.leer(p) for p in review_paths], ignore_index=True)

    # Check sentinel 1999-12-26 and publication lag
    sentinel_count = int(rev_raw["checkInDate"].astype(str).str.startswith("1999").sum())
    co_dt = pd.to_datetime(rev_raw["checkOutDate"], errors="coerce")
    rv_dt = pd.to_datetime(rev_raw["reviewDate"], errors="coerce", utc=True).dt.tz_localize(None)
    valid_lag = (rv_dt - co_dt).dt.total_seconds() / 86400.0
    valid_lag = valid_lag[co_dt.dt.year >= 2010].dropna()

    rev_clean_all = bp.preparar_reviews(review_paths)
    rev_ds = bp.dataset_reviews(rev_clean_all, aloj)
    rev_no_trunc = bp.excluir_truncados(rev_clean_all, cob_path)
    panel = bp.armar_panel(aloj, rev_no_trunc)
    stacked = bp.apilar(panel)

    # Why 29 alojamientos in panel vs 30 completos in reviews_cobertura.csv
    cob = pd.read_csv(cob_path)
    completos_urls = set(cob.loc[cob["estado"] == "completo", "url"].map(bp.norm_url))
    panel_urls = set(panel["aloj_id"].unique())
    missing_from_panel = list(completos_urls - panel_urls)

    ref_aloj = pd.read_csv(ROOT / "data/processed/alojamientos.csv")
    ref_panel = pd.read_csv(ROOT / "data/processed/panel.csv")
    ref_stacked = pd.read_csv(ROOT / "data/processed/panel_stacked.csv")
    ref_rev_ds = pd.read_csv(ROOT / "data/processed/reviews_dataset.csv")
    ref_rev_cl = pd.read_csv(ROOT / "data/processed/reviews_clean.csv")

    # Panel diagnostics: zeros & overdispersion
    zero_pct = round(float((panel["n_reviews"] == 0).mean() * 100), 2)
    mean_n = float(panel["n_reviews"].mean())
    var_n = float(panel["n_reviews"].var(ddof=1))

    # Reproduce did_baseline.py to temp dir
    out_did = REPRO_DIR / "did_baseline.csv"
    subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            str(ROOT / "src/did_baseline.py"),
            "--panel",
            str(ROOT / "data/processed/panel_stacked.csv"),
            "--salida",
            str(out_did),
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    did_repro = pd.read_csv(out_did)
    did_ref = pd.read_csv(ROOT / "data/processed/did_baseline.csv")
    did_diff = float(np.nanmax(np.abs(did_repro["beta"] - did_ref["beta"])))

    did_rob_repro = pd.read_csv(REPRO_DIR / "did_baseline_robustez.csv")
    did_rob_ref = pd.read_csv(ROOT / "data/processed/did_baseline_robustez.csv")
    did_rob_diff = float(np.nanmax(np.abs(did_rob_repro["beta"] - did_rob_ref["beta"])))

    # Reproduce fe_preliminar in memory
    p_fe = ref_panel.copy()
    FUEGO = {"2025": ["2025-02"], "2026": ["2026-01", "2026-02"]}
    p_fe["fuego_cerca"] = (
        (p_fe["mes_estadia"].isin(FUEGO["2025"]) & (p_fe["cerca_2025"] == 1))
        | (p_fe["mes_estadia"].isin(FUEGO["2026"]) & (p_fe["cerca_2026"] == 1))
    ).astype(int)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m_vol = pf.fepois("n_reviews ~ fuego_cerca | aloj_id^mes_cal + mes_estadia", data=p_fe, vcov={"CRV1": "aloj_id"})
        m_nota = pf.feols("nota_media ~ fuego_cerca | aloj_id^mes_cal + mes_estadia", data=p_fe[p_fe["n_reviews"] > 0], weights="n_reviews", vcov={"CRV1": "aloj_id"})
    fe_ref = pd.read_csv(ROOT / "data/processed/fe_preliminar.csv")
    fe_vol_diff = abs(float(m_vol.tidy().loc["fuego_cerca", "Estimate"]) - float(fe_ref.loc[0, "coef"]))
    fe_nota_diff = abs(float(m_nota.tidy().loc["fuego_cerca", "Estimate"]) - float(fe_ref.loc[1, "coef"]))

    return {
        "alojamientos_repro_match": len(aloj) == len(ref_aloj),
        "alojamientos_rows": int(len(aloj)),
        "precio_ref_null_pct": round(float(aloj["precio_ref"].isna().mean() * 100), 2),
        "reviews_raw_rows": int(len(rev_raw)),
        "reviews_sentinel_1999": sentinel_count,
        "lag_checkout_to_review_days": {
            "median": round(float(valid_lag.median()), 2),
            "p90": round(float(np.percentile(valid_lag, 90)), 2),
            "p95": round(float(np.percentile(valid_lag, 95)), 2),
        },
        "reviews_dataset_rows": int(len(rev_ds)),
        "reviews_dataset_match": len(rev_ds) == len(ref_rev_ds),
        "reviews_clean_rows": int(len(rev_no_trunc)),
        "reviews_clean_match": len(rev_no_trunc) == len(ref_rev_cl),
        "menciona_humo_count": int(rev_no_trunc["menciona_humo"].sum()),
        "panel_rows": int(len(panel)),
        "panel_match": len(panel) == len(ref_panel),
        "panel_alojamientos": int(panel["aloj_id"].nunique()),
        "cobertura_estados": cob["estado"].value_counts().to_dict(),
        "missing_from_panel_despite_completo": missing_from_panel,
        "panel_stacked_rows": int(len(stacked)),
        "panel_stacked_match": len(stacked) == len(ref_stacked),
        "panel_zero_pct": zero_pct,
        "panel_mean_reviews": round(mean_n, 3),
        "panel_var_reviews": round(var_n, 3),
        "panel_overdispersion_ratio": round(var_n / mean_n, 3),
        "did_baseline_max_beta_diff": did_diff,
        "did_robustez_max_beta_diff": did_rob_diff,
        "fe_preliminar_vol_diff": fe_vol_diff,
        "fe_preliminar_nota_diff": fe_nota_diff,
        "fe_vol_n_obs": int(m_vol._N),
        "fe_nota_n_obs": int(m_nota._N),
    }


def audit_alerces_maps() -> dict:
    import test_alerces as ta

    repro_alerces = REPRO_DIR / "test_alerces"
    repro_figs = REPRO_DIR / "figs"
    repro_alerces.mkdir(parents=True, exist_ok=True)
    repro_figs.mkdir(parents=True, exist_ok=True)

    ta.OUT = str(repro_alerces)
    ta.FIGS = str(repro_figs)
    ta.main()

    rep_res = pd.read_csv(repro_alerces / "resultados.csv")
    ref_res = pd.read_csv(ROOT / "data/processed/test_alerces/resultados.csv")
    max_beta_diff = float(np.nanmax(np.abs(rep_res["beta"] - ref_res["beta"])))

    rep_p = json.load((repro_alerces / "principal.json").open(encoding="utf-8"))
    ref_p = json.load((ROOT / "data/processed/test_alerces/principal.json").open(encoding="utf-8"))

    # Detailed sample audit
    comp = pd.read_csv(ROOT / "data/processed/maps_completitud.csv")
    muestra = pd.read_csv(ROOT / "data/processed/maps_muestra.csv")
    cat = pd.read_csv(ROOT / "data/processed/maps_catalogo.csv")
    fichas, r = ta.cargar()
    previas = r[(r["fecha"] >= "2024-08-19") & (r["fecha"] < "2025-02-10")].groupby("place_id").size()
    fichas["previas25"] = fichas["place_id"].map(previas).fillna(0).astype(int)
    elig = fichas[(fichas["estado"] == "completa") & (fichas["previas25"] >= 3) & fichas["exposicion"].isin(["alta", "media", "comparacion"])].copy()

    # Check truncation/size bias: 151 in muestra vs 100 downloaded vs 75 eligible
    excluded_large = muestra[~muestra["place_id"].isin(comp["place_id"])]
    total_cat_reviews_muestra = float(muestra["n_resenas"].sum())
    excluded_reviews_share = round(float(excluded_large["n_resenas"].sum() / total_cat_reviews_muestra * 100), 2)

    # Panel zeros & overdispersion on weekly panel
    p_weekly = ta.panel(elig, r, *ta.VENTANA)
    w_mean = float(p_weekly["resenas"].mean())
    w_var = float(p_weekly["resenas"].var(ddof=1))

    # Monthly seasonality check: Esquel+Trevelin vs VLA in 2024-08..2025-12
    r_elig = r[r["place_id"].isin(elig["place_id"])].merge(elig[["place_id", "zona_busqueda", "exposicion"]], on="place_id")
    r_elig["ym"] = r_elig["fecha"].dt.strftime("%Y-%m")
    seas = r_elig.groupby(["exposicion", "ym"]).size().unstack(0, fill_value=0)

    return {
        "repro_max_beta_diff": max_beta_diff,
        "principal_repro": rep_p,
        "principal_ref": ref_p,
        "principal_exact_match": rep_p == ref_p,
        "catalogo_rows": int(len(cat)),
        "muestra_rows": int(len(muestra)),
        "completitud_estados": comp["estado"].value_counts().to_dict(),
        "elig_total": int(len(elig)),
        "elig_by_exposicion": elig["exposicion"].value_counts().to_dict(),
        "elig_by_zona": elig["zona_busqueda"].value_counts().to_dict(),
        "elig_by_rubro_x_expo": pd.crosstab(elig["rubro"], elig["exposicion"]).to_dict(),
        "excluded_large_fichas": int(len(excluded_large)),
        "excluded_large_min_reviews": int(excluded_large["n_resenas"].min()) if len(excluded_large) else None,
        "excluded_large_share_of_muestra_total_reviews_pct": excluded_reviews_share,
        "weekly_panel_rows": int(len(p_weekly)),
        "weekly_panel_zero_pct": round(float((p_weekly["resenas"] == 0).mean() * 100), 2),
        "weekly_panel_mean": round(w_mean, 3),
        "weekly_panel_var": round(w_var, 3),
        "weekly_panel_overdispersion": round(w_var / w_mean, 3),
        "seasonality_monthly_counts": seas.to_dict(),
    }


def audit_fuentes_abiertas() -> dict:
    import fuentes_abiertas as fa

    res_local = fa.parques() + fa.cep()
    oede_live = False
    oede_error = None
    try:
        res_local += fa.oede()
        oede_live = True
    except Exception as e:
        oede_error = f"{type(e).__name__}: {e}"

    ref = pd.read_csv(ROOT / "data/processed/fuentes_abiertas/resultados.csv")
    rep = pd.DataFrame(res_local)
    merged = rep.merge(ref, on="analisis", suffixes=("_rep", "_ref"))
    max_diff = float(np.nanmax(np.abs(merged["beta_rep"] - merged["beta_ref"])))

    return {
        "parques_cep_reproduced": True,
        "oede_reproduced_live": oede_live,
        "oede_error": oede_error,
        "rows_compared": int(len(merged)),
        "max_beta_diff": max_diff,
    }


def audit_fase4_untracked() -> dict:
    # 1) brecha_ingresos_esquel.py
    out_brecha = REPRO_DIR / "brecha_ingresos_esquel_2026.csv"
    subprocess.run(
        [sys.executable, "-X", "utf8", str(ROOT / "src/brecha_ingresos_esquel.py"), "--salida", str(out_brecha)],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    b_rep = pd.read_csv(out_brecha)
    b_ref = pd.read_csv(ROOT / "data/processed/brecha_ingresos_esquel_2026.csv")
    brecha_match = b_rep.equals(b_ref)

    # 2) estudio_turismo.py
    out_et = REPRO_DIR / "estudio_turismo"
    subprocess.run(
        [sys.executable, "-X", "utf8", str(ROOT / "src/estudio_turismo.py"), "--salida", str(out_et)],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    et_matches = {}
    for fp in sorted((ROOT / "data/processed/estudio_turismo").glob("*.csv")):
        if fp.name.startswith(("proximidad_", "el_hoyo_")):
            continue
        rep_fp = out_et / fp.name
        if rep_fp.exists():
            et_matches[fp.name] = pd.read_csv(rep_fp).equals(pd.read_csv(fp))

    diag_rep = json.load((out_et / "diagnostico.json").open(encoding="utf-8"))
    diag_ref = json.load((ROOT / "data/processed/estudio_turismo/diagnostico.json").open(encoding="utf-8"))
    et_matches["diagnostico.json"] = diag_rep == diag_ref

    # 3) proximidad_turismo.py — run in-memory via module redirection so it doesn't touch data/processed or docs/figs
    import proximidad_turismo as pt

    pt.SALIDA = out_et
    # Patch graficar to save into REPRO_DIR
    orig_graf = pt.graficar

    def safe_graf(act, exp):
        orig_root = pt.ROOT
        pt.ROOT = REPRO_DIR
        (REPRO_DIR / "docs/figs").mkdir(parents=True, exist_ok=True)
        try:
            orig_graf(act, exp)
        finally:
            pt.ROOT = orig_root

    pt.graficar = safe_graf
    pt.main()
    prox_matches = {}
    for fp in sorted((ROOT / "data/processed/estudio_turismo").glob("*.csv")):
        if fp.name.startswith(("proximidad_", "el_hoyo_")):
            rep_fp = out_et / fp.name
            prox_matches[fp.name] = pd.read_csv(rep_fp).equals(pd.read_csv(fp))

    return {
        "brecha_ingresos_match": brecha_match,
        "estudio_turismo_matches": et_matches,
        "proximidad_turismo_matches": prox_matches,
    }


def main():
    before_hashes = hash_tree(ROOT / "data/processed")
    doc_hashes_before = hash_tree(ROOT / "docs")

    print("1/5 Construyendo inventario de datos...")
    inv = build_inventory()
    (OUT_DIR / "data_inventory.json").write_text(json.dumps(inv, ensure_ascii=False, indent=2), encoding="utf-8")

    print("2/5 Reproduciendo FIRMS y auditando Make...")
    firms_res = audit_firms_and_make()

    print("3/5 Reproduciendo Booking (panel, DiD 2x2, FE preliminar)...")
    booking_res = audit_booking()

    print("4/5 Reproduciendo Test Alerces (Google Maps)...")
    alerces_res = audit_alerces_maps()

    print("5/5 Reproduciendo Fuentes Abiertas y Fase 4...")
    fa_res = audit_fuentes_abiertas()
    f4_res = audit_fase4_untracked()

    after_hashes = hash_tree(ROOT / "data/processed")
    doc_hashes_after = hash_tree(ROOT / "docs")

    integrity_ok = (before_hashes == after_hashes) and (doc_hashes_before == doc_hashes_after)
    report = {
        "integrity_zero_overwrites": integrity_ok,
        "firms_and_make": firms_res,
        "booking": booking_res,
        "alerces_maps": alerces_res,
        "fuentes_abiertas": fa_res,
        "fase4_untracked": f4_res,
    }
    (OUT_DIR / "reproduction_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Listo. Integridad cero sobrescritura: {integrity_ok}")
    if not integrity_ok:
        sys.exit("ALERTA: se detectaron cambios de hash en data/processed/ o docs/!")


if __name__ == "__main__":
    main()
