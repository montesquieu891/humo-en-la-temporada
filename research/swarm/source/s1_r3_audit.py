"""S1. What rule R3 decides by proximity alone, and proof that the default policy is unchanged."""
import dataclasses, hashlib
from common import *
from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.site_history import SiteHistory
BASE = "3e46420"  # swarm/base
old = module_at(BASE, "humo_platform/engine/classifier.py", "classifier_at_base").classify_event_evidence
recs, ev = records(), stored_groups()
H = SiteHistory(recs)
groups = {}
for r, e in zip(recs, ev):
    groups.setdefault(e, []).append(r)
h_old, h_new, rows = hashlib.sha256(), hashlib.sha256(), []
ser = lambda c: json.dumps(dataclasses.asdict(c), sort_keys=True, default=str).encode()
for e, d in sorted(groups.items()):
    s = H.at(np.mean([x.latitude for x in d]), np.mean([x.longitude for x in d]), min(x.acq_datetime_utc for x in d))
    a, b, c = old(d, site_history=s), classify_event_evidence(d, site_history=s), classify_event_evidence(d, site_history=s, classification_policy="proximity_free_v1")
    h_old.update(ser(a)); h_new.update(ser(b)); q = b.classification_rationale
    rows.append((e, len(d), b.evidence_tier, c.evidence_tier, q["rule_id"], q["static_share"], q["within_volcano_edifice"], q["catalog_volcano_match"], s["status"], "proximity_to_cataloged_volcano_requires_verification" in c.uncertainty_flags))
t = pd.DataFrame(rows, columns="ev n legacy free rule static edifice volcano history flag".split())
only = t[(t.legacy == "volcanic_or_persistent_source") & (t.static <= .5)]
ch = t[t.legacy != t.free]
save("s1_r3_audit", {
    "events": len(t), "default_sha256_base": h_old.hexdigest(), "default_sha256_now": h_new.hexdigest(), "default_unchanged": h_old.hexdigest() == h_new.hexdigest(),
    "legacy_volcanic_label": int(t.legacy.eq("volcanic_or_persistent_source").sum()), "decided_by_proximity_only": len(only), "of_them_without_any_static_type": int(only.static.eq(0).sum()),
    "proximity_only_by_volcano": only.volcano.value_counts().to_dict(), "proximity_only_site_history": only.history.value_counts().to_dict(), "proximity_only_detections_per_event": only.n.describe()[["min", "50%", "max"]].to_dict(),
    "new_label_of_proximity_only": only.free.value_counts().to_dict(), "of_them_keep_a_proximity_flag": int(only.flag.sum()), "all_label_changes": {f"{a} -> {b}": int(k) for (a, b), k in ch.groupby(["legacy", "free"]).size().items()}})
