"""Download public inputs, clip to the lab window and write a manifest with hashes. 4 parallel requests at most."""
import concurrent.futures as cf, hashlib, io, json, sys, time
from pathlib import Path
import pandas as pd, requests

DATA = Path(__file__).resolve().parents[1] / "data"
BBOX = (-74.0, -44.6, -70.3, -37.5)  # W, S, E, N: HUMO AOI + southern Chile
FIRMS = "https://firms.modaps.eosdis.nasa.gov/data/country/{p}/{y}/{p}_{y}_{c}.csv"
BARB_SHA = "9cde0334d532797707e4b0cca6af58c349612d33"
BARB = f"https://raw.githubusercontent.com/barberaivan/patagonian_fires/{BARB_SHA}/"
CONAF = "https://download.pangaea.de/dataset/941127/files/FireScar_CL_Summary_1985-2018.xlsx"
YEARS = {"viirs-snpp": range(2012, 2023), "modis": range(2012, 2023), "viirs-jpss1": range(2018, 2023)}
UA = {"User-Agent": "humo-research/0.1"}


def get(url):
    for k in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=180)
            if r.status_code == 200:
                return r.content
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"failed: {url}")


def firms(job):
    p, y, c = job
    out = DATA / "firms" / f"{p}_{y}_{c}.parquet"
    url = FIRMS.format(p=p, y=y, c=c)
    if out.exists():
        return None
    raw = get(url)
    if raw is None:
        return {"url": url, "status": "404"}
    d = pd.read_csv(io.BytesIO(raw), dtype={"acq_time": str, "confidence": str, "version": str, "satellite": str})
    n = len(d)
    w, s, e, no = BBOX
    d = d[d.longitude.between(w, e) & d.latitude.between(s, no)].copy()
    d["product"], d["country"] = p, c
    d.to_parquet(out, index=False)
    return {"url": url, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "rows_country": n, "rows_kept": len(d)}


def plain(job):
    url, name = job
    out = DATA / name
    if out.exists():
        return None
    raw = get(url)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(raw)
    return {"url": url, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


if __name__ == "__main__":
    (DATA / "firms").mkdir(parents=True, exist_ok=True)
    m = DATA / "MANIFEST.json"
    man = json.loads(m.read_text()) if m.exists() else {}
    jobs = [(firms, (p, y, c)) for p, ys in YEARS.items() for y in ys for c in ("Argentina", "Chile")]
    # patagonian_fires_2025.* is deliberately NOT fetched: it overlaps the reserved events.
    jobs += [(plain, (BARB + f"{d}/{d}.{e}", f"barbera/{d}.{e}")) for d in ("patagonian_fires", "study_area") for e in ("shp", "shx", "dbf", "prj")]
    jobs += [(plain, (CONAF, "conaf_summary.xlsx"))]
    with cf.ThreadPoolExecutor(4) as ex:
        for f in cf.as_completed([ex.submit(fn, a) for fn, a in jobs]):
            r = f.result()
            if r:
                man[r["url"]] = r
                m.write_text(json.dumps(man, indent=1, sort_keys=True))
                print(r["url"].split("/")[-1], r.get("rows_kept", r.get("bytes", r.get("status"))), flush=True)
