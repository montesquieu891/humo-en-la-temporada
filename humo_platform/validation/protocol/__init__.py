"""Evaluation protocol: which data may support which claim, and how the numbers are computed.

Rules and rationale: docs/science/EVALUATION_PROTOCOL.md. Nothing here changes engine labels or published files.
"""
from .bounds import bounds, rogan_gladen
from .calibration import calibration_report
from .intervals import cluster_ci, decide, widest_ci
from .power import required_units, simulate_power
from .prereg import LockError, make_lock, verify_lock
from .run import confirm
from .selective import risk_coverage, selective_report
from .splits import Registry, Split, SplitError

__all__ = ["Registry", "Split", "SplitError", "LockError", "make_lock", "verify_lock", "confirm", "cluster_ci", "widest_ci", "decide",
           "bounds", "rogan_gladen", "risk_coverage", "selective_report", "calibration_report", "simulate_power", "required_units"]
