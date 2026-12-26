"""One confirmatory evaluation, in the only allowed order: verify lock, spend the set, compute, decide, record."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping

from .intervals import decide
from .prereg import LockError, verify_lock
from .splits import Registry, Split


def confirm(registry: Registry, lock_path: Path, evaluate: Callable[[Split, dict[str, Any]], Mapping[str, Any]], *, root: Path, split: str, config: dict[str, Any],
            who: str, require_commit: bool = True, env: Mapping[str, str] | None = None) -> dict[str, Any]:
    """`evaluate(split, config)` returns {"metric", "estimate", "ci"}; `ci` must already include unresolved units (see `bounds`).

    The set stays spent if `evaluate` raises. The verdict is pass, fail or inconclusive.
    """
    lock = verify_lock(lock_path, root=root, split=split, config=config, require_commit=require_commit)
    s = registry.open(split, "confirmatory", who, lock["sha256"], env)
    try:
        r = dict(evaluate(s, config))
        if r.get("metric") != lock["rule"]["metric"]:
            raise LockError(f"evaluated {r.get('metric')!r}, registered {lock['rule']['metric']!r}")
    except Exception as e:
        registry.note_result(split, who, error=repr(e)[:300])
        raise
    r["verdict"] = decide(r["ci"], lock["rule"]["threshold"], lock["rule"]["direction"])
    registry.note_result(split, who, metric=r["metric"], estimate=r["estimate"], ci=r["ci"], verdict=r["verdict"], lock=lock["sha256"])
    return r
