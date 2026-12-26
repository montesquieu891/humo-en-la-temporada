"""Rules a draft must meet to be publishable (EPISTEMIC_CORE_SPEC section 6). Publishing itself needs PostgreSQL (D2)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping, Optional

from humo_platform.epistemic.types import revalidate


@dataclass(frozen=True)
class Violation:
    rule: str
    message: str


@dataclass(frozen=True)
class StoredRef:
    epistemic_level: str
    publication_state: str


def check_publishable(a, methods: Mapping, predicates: Mapping,
                      lookup: Callable[[str], Optional[StoredRef]]) -> list[Violation]:
    """All violations, not only the first. Empty list = publishable."""
    a = revalidate(a)  # model_copy and model_construct skip the type rules
    out: list[Violation] = []
    m = methods.get((a.method_id, a.method_version))
    if m is None:
        return [Violation("E-01", f"unregistered method: {a.method_id} {a.method_version}")]
    if m.output_level != a.epistemic_level:
        out.append(Violation("E-01", f"{a.method_id} produces {m.output_level}, not {a.epistemic_level}"))
    if m.gate_status not in ("approved", "approved_with_scope"):
        out.append(Violation("E-08", f"{a.method_id} {a.method_version}: gate {m.gate_status}"))

    p = predicates.get(a.predicate)
    if p is None:
        out.append(Violation("E-09", f"predicate without a registered label: {a.predicate}"))
    else:
        if p.level != a.epistemic_level:
            out.append(Violation("E-01", f"{a.predicate} is {p.level}"))
        if a.result_status == "value":
            keys = set(a.value) if isinstance(a.value, dict) else set()
            if keys != set(p.keys) or (not p.keys and isinstance(a.value, dict)):
                out.append(Violation("E-09", f"{a.predicate}: keys {sorted(keys)}"))
            if a.unit != p.unit:
                out.append(Violation("E-09", f"{a.predicate}: unit {a.unit!r}"))

    for i in a.inputs:
        if i.kind != "assertion":
            if i.ref.startswith("ASR-"):  # otherwise a simulation could enter declared as a file
                out.append(Violation("E-02", f"{i.ref} is an assertion declared as {i.kind}"))
            continue
        s = lookup(i.ref)
        if s is None or s.publication_state != "published":
            out.append(Violation("E-06", f"input not published: {i.ref}"))
        elif s.epistemic_level != i.epistemic_level:
            out.append(Violation("E-02", f"declared class of {i.ref} does not match"))

    if a.result_status == "verified_absence":
        need = 1.0 if m.min_coverage is None else m.min_coverage
        if (a.coverage.fraction or 0.0) < need:
            out.append(Violation("E-05", f"coverage {a.coverage.fraction} < {need}"))

    if a.result_status == "value":
        vals = a.value if isinstance(a.value, dict) else {"value": a.value}
        for k, (lo, hi) in m.valid_range.items():
            v = vals.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                out.append(Violation("E-10", f"{k}: a number was expected"))
            elif (lo is not None and v < lo) or (hi is not None and v > hi):
                out.append(Violation("E-10", f"{k}={v} outside [{lo}, {hi}]"))
    return out
