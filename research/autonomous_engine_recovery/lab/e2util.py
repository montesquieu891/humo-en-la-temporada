import numpy as np, pandas as pd
from .data import AOI, firms, match, perimeters


def labelled():
    """Detections in AOI and, for those inside a reference fire, its complex. Ambiguous detections (2 complexes) are dropped."""
    d, per = firms("viirs-snpp", AOI), perimeters()
    a, b = match(d, per)
    m = pd.DataFrame({"i": a, "complex_id": per.complex_id.to_numpy()[b], "split": per.split.to_numpy()[b]}).drop_duplicates()
    m = m[~m.i.duplicated(keep=False)].sort_values("i").reset_index(drop=True)
    return d, m
