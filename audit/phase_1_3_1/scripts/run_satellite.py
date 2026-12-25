"""Run corrected Sentinel-2 and MCD64A1 for both samples. One JSON per event; reruns only fill what is missing."""
import json, sys, time, warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
from _catalog import OUT, detections, events
warnings.filterwarnings("ignore")
DIR = OUT / "satellite"
_S = {}


def init():
    warnings.filterwarnings("ignore")
    _S["ev"], _S["d"] = events().set_index("event_id"), detections()


def work(eid):
    from humo_platform.validation.mcd64a1 import verify_event_mcd64a1
    from humo_platform.validation.s2_dnbr import verify_event_s2_dnbr
    r = _S["ev"].loc[eid]
    a, b = r.first_seen_utc.to_pydatetime(), r.last_seen_utc.to_pydatetime()
    t = time.time()
    res = {"event_id": eid, "s2": verify_event_s2_dnbr(eid, r.geometry, r.centroid_lat, r.centroid_lon, a, b, _S["d"]),
           "mcd64a1": verify_event_mcd64a1(eid, r.geometry, r.centroid_lat, a, b)}
    (DIR / f"{eid}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return eid, res["s2"]["status"], res["s2"].get("s2_burned_area_ha"), res["mcd64a1"]["status"], res["mcd64a1"]["mcd64a1_burned_ha"], round(time.time() - t)


if __name__ == "__main__":
    DIR.mkdir(parents=True, exist_ok=True)
    ids = [(e["thermal_envelope_km2"], e["event_id"]) for s in ("original_sample", "prospective_validation_sample") for e in json.load(open(OUT / f"{s}.json", encoding="utf-8"))["events"]]
    todo = [e for _, e in sorted(ids, reverse=True) if not (DIR / f"{e}.json").exists()]
    with ProcessPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 9, initializer=init) as ex:
        for f in as_completed([ex.submit(work, e) for e in todo]):
            print(*f.result(), flush=True)
