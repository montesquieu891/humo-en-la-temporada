"""Provenance graph: which items rest on the same origin.

Each item is reduced to the set of its ORIGINS: the bodies that speak in it, everything those bodies compile from, and any
upstream document it cites. Two items are independent only if their origins do not overlap, so the number of independent
lines is the largest group of items with pairwise disjoint origins. An item that repeats or relays another contains its
origins and can never raise that number. An item whose origin cannot be established overlaps with everything: it can be
the only line, never an additional one. Nobody declares independence.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Iterable, Sequence

from humo_platform.evidence.model import EvidenceItem, canonical_url, valid_sha256
from humo_platform.evidence.registry import SourceRegistry

SATELLITE_WORDS = re.compile(r"focos? de calor|hot ?spots?|\bviirs\b|\bmodis\b|\bfirms\b|satelital|sat[eé]lites?\b|anomal[ií]as? t[eé]rmicas?|\bsentinel\b|\blandsat\b", re.I)
MAX_EXACT = 16


@dataclass(frozen=True)
class Provenance:
    origins: frozenset[str]
    determined: bool
    satellite: bool     # everything it says comes from satellites (or from HUMO): circular as confirmation
    level: str          # primary | secondary | derived, from the graph and not from the declaration
    inconsistent: bool = False


def document_keys(it: EvidenceItem) -> set[str]:
    keys = {f"sha:{it.content_sha256}"} if valid_sha256(it.content_sha256) else set()
    if it.source_url:
        keys.add(f"url:{canonical_url(it.source_url)}")
    return keys


def _own(it: EvidenceItem, index: dict[str, list[EvidenceItem]], reg: SourceRegistry, seen: frozenset[str]) -> Provenance:
    issuer, known = reg.resolve(it.issuing_body)
    speakers, determined, relayed = set(issuer), known, False
    for name in it.attributed_to:
        ids, ok = reg.resolve(name)
        determined &= ok
        relayed |= not ids <= issuer or not ok
        speakers |= ids
    press = any(reg.kind(s) == "press" for s in issuer)
    parents: list[Provenance] = []
    origins: set[str] = set()
    for ref in it.derived_from:
        if ref in seen:              # a citation loop has no first source
            determined = False
        elif ref in index:
            parents += [_own(p, index, reg, seen | {ref}) for p in index[ref]]
        else:                        # an upstream we do not hold still links everyone who cites it
            origins.add(f"ref:{canonical_url(ref) if '://' in ref else ref.strip().lower()}")
    if press and not (it.attributed_to or it.derived_from) and not (it.basis == "field" and it.reviewed_by):
        determined = False           # a note that names no source may be copying any of them
    institutions = [s for s in speakers if reg.kind(s) != "press"]
    satellite = (it.basis == "satellite_only" or (bool(institutions) and all(reg.satellite(s) == "only" for s in institutions))
                 or (it.basis not in {"field", "mixed"} and bool(SATELLITE_WORDS.search(f"{it.statement} {it.excerpt or ''}")))
                 or (it.basis not in {"field", "mixed"} and bool(parents) and all(p.satellite for p in parents)))
    for p in parents:
        origins |= p.origins
        determined &= p.determined
    primary = it.declared_level == "primary" and known and not press and not relayed and not it.derived_from
    level = "derived" if it.declared_level == "derived" else "primary" if primary else "secondary"
    return Provenance(frozenset(origins | reg.upstream(speakers)), determined, satellite, level)


def trace(items: Sequence[EvidenceItem], reg: SourceRegistry) -> list[Provenance]:
    """Provenance of each item. Items that are the same document (hash or address) share one, the weakest of them."""
    index: dict[str, list[EvidenceItem]] = {}
    for it in items:
        index.setdefault(it.item_id, []).append(it)
    out = [_own(it, index, reg, frozenset({it.item_id})) for it in items]
    group = list(range(len(items)))
    owner: dict[str, int] = {}
    for i, it in enumerate(items):
        for k in document_keys(it):
            j = owner.setdefault(k, i)
            a, b = group[i], group[j]
            if a != b:
                group = [min(a, b) if g in (a, b) else g for g in group]
    for g in set(group):
        idx = [i for i, x in enumerate(group) if x == g]
        if len(idx) > 1:
            ps = [out[i] for i in idx]
            merged = Provenance(
                origins=frozenset().union(*(p.origins for p in ps)), determined=all(p.determined for p in ps),
                satellite=any(p.satellite for p in ps), level=max((p.level for p in ps), key=("primary", "secondary", "derived").index),
                inconsistent=len({(p.origins, p.level) for p in ps}) > 1)
            for i in idx:
                out[i] = replace(merged)
    return out


def independent_lines(provs: Iterable[Provenance]) -> int:
    """Size of the largest set of items with pairwise disjoint origins; 1 when none has a determined origin."""
    provs = list(provs)
    known = {p.origins for p in provs if p.determined and p.origins}
    minimal = sorted((s for s in known if not any(o < s for o in known)), key=lambda s: (len(s), sorted(s)))

    def best(sets: list[frozenset[str]]) -> int:
        if not sets:
            return 0
        head, rest = sets[0], sets[1:]
        apart = [s for s in rest if not s & head]
        with_head = 1 + best(apart)
        return with_head if len(apart) == len(rest) else max(with_head, best(rest))

    if len(minimal) > MAX_EXACT:     # never expected for one event; keep the cheap lower bound
        n, used = 0, set()
        for s in minimal:
            if not s & used:
                n, used = n + 1, used | s
        return max(n, 1)
    return max(best(minimal), 1 if provs else 0)
