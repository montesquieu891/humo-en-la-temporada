"""S3. Does the associator group by distance to a volcano? Same detections with and without the volcano anchor."""
from common import *
from unittest.mock import patch
import humo_platform.engine.associator as A
recs = records()
def groups(anchor):
    with patch.object(A, "match_reference_volcano", A.match_reference_volcano if anchor else (lambda la, lo: None)):
        out = A.associate_detections(recs)
    ev = {l.detection_uid: l.current_event_id for l in out.links}
    return pd.Series([ev[r.detection_uid] for r in recs]), out
a, oa = groups(True); b, ob = groups(False)
s = lambda g: {k: frozenset(v) for k, v in g.groupby(g).groups.items()}
sa, sb = s(a), s(b); same = set(sa.values()) & set(sb.values())
typ = pd.Series([r.firms_type for r in recs]); lat = pd.Series([r.latitude for r in recs]); lon = pd.Series([r.longitude for r in recs])
diff = [v for v in sa.values() if v not in same]; idx = sorted(set().union(*diff)) if diff else []
from humo_platform.engine.reference_sources import match_reference_volcano as mv
anch = [e for e, v in sa.items() if (lambda m: m and m[1] <= 2.0)(mv(lat[min(v)], lon[min(v)])) and typ[min(v)] == 0]
save("s3_associator_volcano", {"events_with_anchor": len(sa), "events_without": len(sb), "events_with_anchor_that_change": len(diff), "events_without_anchor_that_change": len([v for v in sb.values() if v not in same]),
     "detections_involved": len(idx), "their_firms_types": typ[idx].value_counts().to_dict(), "their_bounds": [lat[idx].min(), lat[idx].max(), lon[idx].min(), lon[idx].max()] if idx else None,
     "events_founded_within_2km_of_a_catalogue_volcano_by_a_vegetation_type_detection": len(anch)})
