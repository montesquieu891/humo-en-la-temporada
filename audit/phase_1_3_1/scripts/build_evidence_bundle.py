"""Bundle v1.3.1 for `attach-external-evidence`: 19 original references (kept, not verifiable) + verified documents + satellite."""
import glob, json
from pathlib import Path
from _catalog import OUT
from humo_platform.models.domain import ExternalEvidenceRecord

old = json.load(open("data/platform/validation/v1_3/official_agency_evidence.json", encoding="utf-8"))
register = json.load(open(OUT / "institutional_evidence_register.json", encoding="utf-8"))
STAC = "https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/"
records, review = [], []
for eid, r in old.items():
    volcanic_or_nasa = "senapred" in r["source_url"] or "earthobservatory" in r["source_url"]
    cls = "invalid_reference" if volcanic_or_nasa else "unverified_reference"
    why = ("La URL es la portada de otro organismo que el citado; el identificador no figura en ninguna fuente pública localizada."
           if volcanic_or_nasa else "La URL es la portada genérica del organismo; el identificador no figura en ninguna fuente pública localizada.")
    fire = r["phenomenon_label"] == "wildfire"
    rec = dict(event_id=eid, source_agency=r["source_agency"], record_id=r["record_id"], evidence_type=r["evidence_type"], verified_at_utc="2026-12-25T09:00:00Z",
        status=r["status"], stance="supports", hypothesis="vegetation_fire" if fire else "non_wildfire_origin", evidence_domain="documentary", verification_class=cls,
        phenomenon_label=r["phenomenon_label"], reported_burned_ha=r.get("reported_burned_ha"), source_url=r["source_url"], claim=r["notes"],
        consulted_at_utc="2026-12-25T09:00:00Z", temporal_match=None, spatial_match=None, verification_method="Revisión individual v1.3.1. " + why, notes="Referencia original de Phase 1.3, conservada.")
    records.append(rec)
    review.append(dict(event_id=eid, original_record_id=r["record_id"], original_agency=r["source_agency"], original_url=r["source_url"], original_status=r["status"],
        original_reported_ha=r.get("reported_burned_ha"), review_class=cls, reason=why,
        replacement=[dict(record_id=x["record_id"], cls=x["verification_class"], stance=x["stance"], hypothesis=x["hypothesis"], ha=x["reported_burned_ha"], url=x["source_url"]) for x in register["records"] if x["event_id"] == eid]))
records += register["records"]
for f in sorted(glob.glob(str(OUT / "satellite/*.json"))):
    d = json.load(open(f, encoding="utf-8")); s, m = d["s2"], d["mcd64a1"]; when = m["queried_at_utc"]
    pre, post = s.get("s2_pre_item_ids") or [], s.get("s2_post_item_ids") or []
    records.append(dict(event_id=d["event_id"], source_agency="Copernicus Sentinel-2 L2A (Earth Search v1)", record_id="S2-DNBR-V1.3.1", evidence_type="sentinel2_dnbr", evidence_domain="satellite",
        hypothesis="burned_surface", stance=s["stance"], observation_status=s["status"], verified_at_utc=when, consulted_at_utc=when, independence_group="copernicus_sentinel2",
        s2_scar_observed={"burn_scar_detected": True, "no_scar_detected": False}.get(s["status"]), s2_pre_item_id="|".join(pre) or None, s2_post_item_id="|".join(post) or None,
        s2_dnbr_p90=s.get("dnbr_p90"), s2_burned_area_ha=s.get("s2_burned_area_ha"), source_url=STAC + post[0] if post else None,
        notes="flags=" + ",".join(s.get("flags") or [])))
    items = m.get("items") or []
    records.append(dict(event_id=d["event_id"], source_agency="NASA MODIS MCD64A1 v6.1 (Planetary Computer)", record_id="MCD64A1-V1.3.1", evidence_type="modis_mcd64a1", evidence_domain="satellite",
        hypothesis="burned_surface", stance=m["stance"], observation_status=m["status"], verified_at_utc=when, consulted_at_utc=when, independence_group="nasa_modis",
        source_url=items[0].get("source_url") if items else None, document_id="|".join(i["item_id"] for i in items) or None, notes=f"mcd64a1_burned_ha={m.get('mcd64a1_burned_ha')}"))
for r in records:
    ExternalEvidenceRecord.model_validate(r)
json.dump(dict(version="1.3.1", records=records), open(OUT / "external_evidence_v1_3_1.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
json.dump(review, open(OUT / "original_19_records_review.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(len(records), {c: sum(x["review_class"] == c for x in review) for c in ("invalid_reference", "unverified_reference")}, "sin reemplazo verificado:", [x["event_id"][-8:] for x in review if not any(y["stance"] == "supports" for y in x["replacement"])])
