"""Independent verification V3: scientific results and burned-area code (synthetic, offline)."""
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point

from humo_platform.burn.delineate import Params, change_index, delineate
from humo_platform.validation import s2_dnbr

THERMAL = Path(s2_dnbr.__file__).resolve().parents[2] / "research" / "swarm" / "thermal"


def test_delineation_of_an_unobserved_image_is_not_zero_hectares():
    """Fully clouded image: the result must differ from an observed image without scar."""
    p, no = Params(), np.zeros((40, 40), bool)
    x = np.full((40, 40), 0.6)
    clouded = delineate(change_index(x, x, no, p), p, 0.04)
    clean = delineate(change_index(x, x, ~no, p), p, 0.04)
    f = lambda r: (r.area_ha, r.lower_ha, r.upper_ha, r.touches_edge, r.unobserved_inside_ha)
    assert f(clouded) != f(clean)


def test_dnbr_unread_scene_among_cloudy_ones_is_not_reported_as_clouds(monkeypatch):
    """burn/imagery.py calls this 'failed'; s2_dnbr still says there were no clear observations."""
    t0, t1 = datetime(2020, 2, 10, 15, tzinfo=timezone.utc), datetime(2020, 2, 12, 15, tzinfo=timezone.utc)
    item = lambda day: {"id": f"S2A_19GBP_{day}_0_L2A", "properties": {"datetime": f"{day}T14:30:00Z", "s2:processing_baseline": "05.00"},
                        "assets": {a: {"href": a} for a in ("nir08", "swir22", "scl")}}
    monkeypatch.setattr(s2_dnbr, "search_items", lambda b, s, e: [item(k) for k in (("2020-02-05", "2020-01-31") if e < t1 else ("2020-02-20", "2020-02-25"))])
    monkeypatch.setattr(s2_dnbr, "_offset_state", lambda i, h: ("already_applied", 0.1))

    def read(self, items, asset):
        if items[0]["id"].split("_")[2] in ("2020-02-05", "2020-02-20"):
            return np.full(self.shape, 9, np.uint16)   # cloud
        raise s2_dnbr.SceneAccessError("timeout")
    monkeypatch.setattr(s2_dnbr.Grid, "read", read)
    det = pd.DataFrame({"longitude": [-71.5], "latitude": [-42.0], "acq_datetime_utc": [pd.Timestamp(t0)], "event_id": ["EVT-1"]})
    r = s2_dnbr.verify_event_s2_dnbr("EVT-1", Point(-71.5, -42.0).buffer(0.004), -42.0, -71.5, t0, t1, det)
    assert r["unreadable_scenes"] == 2 and r["status"] != "insufficient_clear_observations"


@pytest.mark.parametrize("name", ["t1", "t3", "t4"])
def test_published_thermal_results_do_not_come_from_shuffled_labels(name):
    done = [json.loads(f.read_text(encoding="utf-8")) for f in (THERMAL / "results").glob(f"{name}_*.json")]
    assert any(not d["dry"] for d in done)
