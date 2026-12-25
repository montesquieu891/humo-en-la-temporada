"""Fill <!--TABLE:x--> placeholders of the reports from the result files, so no figure is typed by hand."""
import json, re, sys
from pathlib import Path
import pandas as pd
from _catalog import OUT

A = Path("audit/phase_1_3_1")
J = lambda p: json.load(open(p, encoding="utf-8"))
sat = pd.read_csv(OUT / "satellite_results.csv"); ev = pd.read_csv(OUT / "event_results_v1_3_1.csv")
reg = J(OUT / "institutional_evidence_register.json")["records"]; rev = J(OUT / "original_19_records_review.json"); M = J(OUT / "validation_metrics_v1_3_1.json")
iso = J(A / "outputs/s2_legacy_radiometry_isolation.json")
short = lambda e: f"`{e[4:12]}…{e[-8:]}`"
num = lambda x: "—" if x is None or pd.isna(x) else f"{x:,.2f}".replace(",", " ").replace(".", ",")
pc = lambda x: "—" if x is None else f"{100 * x:.1f} %".replace(".", ",")
ci = lambda c: "no se informa" if not c else f"{100 * c[0]:.1f}–{100 * c[1]:.1f} %".replace(".", ",")


def md(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def s2(sample):
    return md(["Evento", "v1.3: estado", "v1.3 (ha)", "v1.3.1: estado", "v1.3.1 (ha)", "Rango sensibilidad (ha)", "p placebo", "MCD64A1 (ha)"],
        [[short(r.event_id), r.s2_v13 if isinstance(r.s2_v13, str) else "—", num(r.s2_ha_v13), f"`{r.s2_v131}`", num(r.s2_ha_v131), f"{num(r.sens_min)} – {num(r.sens_max)}" if pd.notna(r.sens_min) else "—", num(r.placebo_p), num(r.mcd_ha) if r.mcd != "no_items_found" else "sin producto"]
         for r in sat[sat["sample"] == sample].itertuples()])


def isolation():
    c = pd.Series([" → ".join(v[k]["status"] for k in ("published", "corrected")) for v in iso.values()]).value_counts()
    return md(["Estado con código v1.3 → mismo código, mismas escenas, solo radiometría corregida", "Eventos"], [[k, n] for k, n in c.items()])


def nineteen():
    rows = []
    for r in rev:
        ok = [x for x in r["replacement"] if x["stance"] == "supports"]
        rows.append([short(r["event_id"]), f"`{r['original_record_id']}`", f"`{r['review_class']}`", num(r["original_reported_ha"]), "<br>".join(f"`{x['record_id']}` ({'primaria' if 'primary' in x['cls'] else 'secundaria'}{', ' + num(x['ha']) + ' ha' if x['ha'] else ''})" for x in ok) or "**ninguno**"])
    return md(["Evento", "ID original", "Clasificación", "ha original", "Documento verificado que lo reemplaza"], rows)


def register():
    return md(["Evento", "Documento", "Clase", "Fecha doc.", "Afirmación", "Hipótesis", "Dist. (km)", "T / E", "Efecto"],
        [[short(r["event_id"]), f"[{r['document_title']}]({r['source_url']})", "primaria" if "primary" in r["verification_class"] else "secundaria", r["published_date"], r["claim"], f"`{r['hypothesis']}`",
          num(r["spatial_distance_km"]), f"{'sí' if r['temporal_match'] else 'no'} / {'sí' if r['spatial_match'] else 'no'}", f"`{r['stance']}`"] for r in reg])


def prop(p):
    return [f"{p['k']}/{p['n']}", p.get("sites", "—"), pc(p["estimate"]), ci(p.get("ci_95_site"))]


def main_metrics():
    rows = []
    for s, r in M.items():
        n = "original (38)" if s.startswith("orig") else "prospectiva (40)"
        o = r["satellite_corroboration_overall"]
        for lab, p in (("Cobertura: observación concluyente", r["coverage"]["conclusive_any"]), ("Cobertura: Sentinel-2 utilizable", r["coverage"]["sentinel2_usable"]), ("Cobertura: MCD64A1 legible", r["coverage"]["mcd64a1_readable"]),
                       ("Cobertura: documento verificado", r["coverage"]["verified_document"]), ("Corroboración satelital (S2 o MCD)", o["satellite_corroboration"]), ("Corroboración solo Sentinel-2", o["sentinel2_corroboration"]),
                       ("Precisión documental, probable + suspected", r["documentary_precision_probable_plus_suspected"])):
            rows.append([n, lab, *prop(p)])
    return md(["Muestra", "Métrica", "k/n", "Sitios", "Estimación", "IC 95 % por sitio"], rows)


def groups():
    rows = []
    for s, r in M.items():
        for g, t in (("by_thermal_class", "clase"), ("by_locality_distance", "distancia"), ("by_season", "temporada")):
            for k, v in r[g].items():
                rows.append(["original" if s.startswith("orig") else "prospectiva", t, f"`{k}`", v["events"], *prop(v["satellite_corroboration"]), ", ".join(f"{a} {b}" for a, b in v["documentary_labels"].items())])
    return md(["Muestra", "Corte", "Grupo", "Eventos", "k/n", "Sitios", "Corroboración", "IC 95 %", "Etiquetas documentales"], rows)


def mcd():
    c = ev.groupby(["sample", "mcd_status"]).size()
    return md(["Muestra", "Estado", "Eventos"], [[a, f"`{b}`", n] for (a, b), n in c.items()])


def areas():
    d = {}
    for r in reg:
        if r["stance"] == "supports" and r["reported_burned_ha"]:
            d.setdefault(r["event_id"], []).append(r["reported_burned_ha"])
    t = sat.set_index("event_id")
    return md(["Evento", "Documentos (ha)", "Sentinel-2 en la envolvente (ha)", "MCD64A1 (ha)"], [[short(e), " / ".join(num(x) for x in h), num(t.s2_ha_v131[e]), num(t.mcd_ha[e])] for e, h in d.items()])


def transitions():
    c = J(A / "outputs/reproduction_comparison.json")
    return md(["Estado v1.3.0 → v1.3.1", "Eventos"], [[k, v] for k, v in c["transitions"].items()])


T = {"s2_original": lambda: s2("original"), "s2_prospective": lambda: s2("prospective"), "isolation": isolation, "nineteen": nineteen, "register": register, "main": main_metrics, "groups": groups, "mcd": mcd, "areas": areas, "transitions": transitions}
for f in Path(sys.argv[1]).glob("*.md"):
    s = f.read_text(encoding="utf-8")
    (A / f.name).write_text(re.sub(r"<!--TABLE:(\w+)-->", lambda m: T[m[1]](), s), encoding="utf-8", newline="\n")
    print(f.name, len(s))
