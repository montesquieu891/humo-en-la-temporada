"""Loaded by Python children of the test process (see scripts/reserved.py): they get the same barrier, except the wrappers of
native readers (pyarrow, GDAL): importing those libraries in every child would be too slow."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import reserved
finally:
    sys.path.pop(0)
reserved.install(native=False)
