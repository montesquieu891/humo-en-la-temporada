"""Event card view model: Findings + resolver conclusion -> what a person reads. Pure: no clock, no network, no storage.

The card adds no conclusion of its own. It refuses (ValueError) a conclusion that no finding supports, shows every
contradiction first, and turns a missing or failed result into "falta", never into a negative.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass, replace
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Mapping, Optional, Sequence
from urllib.parse import urlsplit

from humo_platform.engine.product_text import BURN, COVERAGE_NOTE_ES, UnknownCode, say
from humo_platform.epistemic.types import CalibratedProbability, _Assertion
from humo_platform.intelligence.contracts import Finding
from humo_platform.intelligence.resolver import Conclusion, finding_id
from humo_platform.product import language as L
from humo_platform.product import vocabulary as V
from humo_platform.product.vocabulary import Source
from humo_platform.time_utils import ensure_utc


@dataclass(frozen=True)
class EventFacts:
    """Where and when. Everything may be missing except the id and how far the processed data reach."""

    event_id: str
    data_through: datetime
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    position_uncertainty_m: Optional[float] = None
    place_name: Optional[str] = None
    place_distance_km: Optional[float] = None


@dataclass(frozen=True)
class Document:
    title: L.External
    agency: L.External
    published: str = ""
    reported_area: str = ""
    url: Optional[L.External] = None


@dataclass(frozen=True)
class Item:
    title: str
    text: str
    facts: tuple[tuple[str, str], ...] = ()
    documents: tuple[Document, ...] = ()
    stance: str = ""
    notes: tuple[str, ...] = ()
    method: str = ""


@dataclass(frozen=True)
class Section:
    level: str = ""
    title: str = ""
    symbol: str = ""
    what: str = ""
    items: tuple[Item, ...] = ()
    empty: str = ""


@dataclass(frozen=True)
class SourceLine:
    name: str
    licence: str
    url: Optional[L.External] = None


@dataclass(frozen=True)
class EventCard:
    event_id: L.External
    synthetic: bool
    headline: str
    meaning: str
    contradictions: tuple[str, ...]
    sides: tuple[tuple[str, tuple[str, ...]], ...]
    where: tuple[tuple[str, str], ...]
    when: tuple[tuple[str, str], ...]
    freshness: str
    missing: tuple[str, ...]
    verify: tuple[str, ...]
    sections: tuple[Section, ...]
    sources: tuple[SourceLine, ...]
    footer: tuple[str, ...]


FOOTER = (
    "Esta ficha no es una alerta y no dice si el fuego sigue activo. Ante humo o fuego, llamar a bomberos (100) o a Defensa Civil (103).",
    "HUMO no tiene validación científica independiente.",
    COVERAGE_NOTE_ES,
)
SYNTHETIC_NOTE = "EJEMPLO CON DATOS INVENTADOS. No describe un evento real."


def _url(raw: object) -> Optional[L.External]:
    """Only http(s) becomes a link. Anything else is dropped from links."""
    s = "".join(str(raw or "").split())
    parts = urlsplit(s)
    return L.External(s) if parts.scheme in {"http", "https"} and parts.netloc else None


def _count(v: Any, key: str) -> str:
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise ValueError(f"{key} must be a non-negative integer, got {v!r}")
    return L.number(v)


def _documents(rows: Any) -> tuple[Document, ...]:
    out = []
    for r in rows:
        ha = r.get("reported_burned_ha")
        out.append(Document(
            title=L.clean(r.get("title") or "Documento sin título"), agency=L.clean(r.get("agency") or "Fuente sin nombre"),
            published=L.clean(r["published_date"], 40) if r.get("published_date") else "",
            reported_area="" if ha is None else f"El documento informa {L.number(ha, 1 if ha >= 10 else 0.1)} ha. HUMO no lo midió.",
            url=_url(r.get("url"))))
    return tuple(out)


def _value(value: Any, unit: Optional[str], unc: Any, group: str) -> tuple[str, tuple[tuple[str, str], ...], tuple[Document, ...]]:
    """(sentence, facts, documents) for any supported value shape."""
    if isinstance(value, str):
        return say(f"{group} value", V.VALUES.get(group, {}), value), (), ()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        t = L.quantity(value, say("unit", V.UNITS, unit or ""), unc)
        return t[0].upper() + t[1:] + ".", (), ()
    if not isinstance(value, Mapping):
        raise ValueError(f"unsupported value shape for {group}: {type(value).__name__}")
    text, facts, docs = "", [], ()
    for k, v in value.items():
        if k in V.REFUSED_KEYS:
            raise ValueError(f"{k} is not shown to people: {V.REFUSED_KEYS[k]}")
        try:
            key = V.KEYS[k]
        except KeyError:
            raise UnknownCode("value key", k) from None
        if v is None:
            facts.append((key.label, "sin dato"))
        elif key.kind == "code":
            text = f"{text} {say(k, V.VALUES[key.arg], v)}".strip()
        elif key.kind == "documents":
            docs = _documents(v)
        elif key.kind == "codes":
            facts.append((key.label, ", ".join(say(k, V.VALUES[key.arg], c) for c in v) or "sin dato"))
        elif key.kind == "list":
            facts.append((key.label, ", ".join(L.clean(c) for c in v) or "sin dato"))
        elif key.kind == "count":
            facts.append((key.label, _count(v, k)))
        elif key.kind == "date":
            facts.append((key.label, f"{date.fromisoformat(v):%d/%m/%Y}"))
        elif key.kind == "share":
            facts.append((key.label, L.share(float(v))))
        elif key.kind == "number":
            facts.append((key.label, L.quantity(v, V.UNITS[key.arg], unc)))
        else:
            facts.append((key.label, L.clean(v)))
    return text, tuple(facts), docs


def _notes(codes: Iterable[str], unc: Any) -> tuple[str, ...]:
    codes = list(codes) + ([unc.reason] if unc.kind == "not_quantified" else [])
    return tuple(dict.fromkeys(say("note", V.NOTES, c) for c in codes))


def _status_text(f: Any) -> str:
    text = say("result status", V.STATUS, f.result_status)
    return text.format(share=L.share(f.coverage.fraction)) if f.result_status == "verified_absence" else text


def _finding(f: Finding) -> Item:
    docs, facts = (), ()
    if f.result_status != "value":
        text = _status_text(f)
    elif isinstance(f.uncertainty, CalibratedProbability):
        text = L.calibrated(f.uncertainty, say("probability", V.PROBABILITY_MEANING, f.question),
                            say("calibration", V.CALIBRATIONS, f.uncertainty.calibration_ref))
        if isinstance(f.value, Mapping):
            extra, facts, docs = _value(f.value, f.unit, f.uncertainty, f.question)
            text = f"{extra} {text}".strip()
    else:
        text, facts, docs = _value(f.value, f.unit, f.uncertainty, f.question)
    return Item(V.QUESTIONS[f.question], text, facts, docs, V.STANCES[f.stance], _notes([*f.basis, *f.limitations], f.uncertainty),
                f"{V.MATURITY[f.maturity]} ({L.clean(f.engine_id, 60)} {L.clean(f.engine_version, 30)})".replace("_", "-"))


def _assertion(a: _Assertion) -> Item:
    title = say("predicate", V.PREDICATES, a.predicate)
    text, facts, docs = (_status_text(a), (), ()) if a.result_status != "value" else _value(a.value, a.unit, a.uncertainty, a.predicate)
    if a.scenario:
        facts += tuple((f"Supuesto: {k.lower()}", v) for k, v in _value(a.scenario, None, a.uncertainty, a.predicate)[1])
    if a.issued_at and a.epistemic_level in {"simulation", "forecast"}:
        facts += (("Emitido", L.when(a.issued_at)),)
    return Item(title, text, facts, docs, "", _notes(a.limitations, a.uncertainty))


def _where(e: EventFacts) -> tuple[tuple[str, str], ...]:
    out = []
    if e.place_name:
        d = "" if e.place_distance_km is None else f" (a unos {L.number(max(1, round(e.place_distance_km)))} km en línea recta)"
        out.append(("Lugar de referencia", L.External(L.clean(e.place_name, 200) + d)))
    if (e.latitude is None) != (e.longitude is None):
        raise ValueError("latitude and longitude go together")
    pos = "sin dato" if e.latitude is None else L.coordinates(e.latitude, e.longitude, e.position_uncertainty_m)
    return (*out, ("Centro aproximado de los focos de calor", pos))


def _when(e: EventFacts, as_of: datetime) -> tuple[tuple[tuple[str, str], ...], str]:
    given = [t for t in (e.first_seen, e.last_seen, e.data_through, as_of) if t is not None]
    if [ensure_utc(t) for t in given] != sorted(ensure_utc(t) for t in given):
        raise ValueError("times out of order: first_seen <= last_seen <= data_through <= as_of")
    rows = (("Primer foco de calor", L.when(e.first_seen) if e.first_seen else "sin dato"),
            ("Último foco de calor", L.when(e.last_seen) if e.last_seen else "sin dato"),
            ("Datos procesados hasta", L.when(e.data_through)), ("Ficha generada", L.when(as_of)))
    fresh = f"El último foco de calor es de hace {L.age(as_of - e.last_seen)}. " if e.last_seen else ""
    lag = as_of - e.data_through
    fresh += (f"Atención: los datos tienen {L.age(lag)} de atraso. Lo que pasó después no está en esta ficha." if lag > timedelta(hours=24)
              else "Que no haya focos de calor nuevos no dice que el fuego se haya apagado.")
    return rows, fresh


def _sources(ids: Iterable[str], extra: Sequence[Source]) -> tuple[SourceLine, ...]:
    out = [V.SOURCES[i] if i in V.SOURCES else None for i in dict.fromkeys(ids)]
    if None in out:
        raise UnknownCode("source", [i for i in ids if i not in V.SOURCES])
    lines = [SourceLine(s.name, s.licence, _url(s.url)) for s in out]
    lines += [SourceLine(L.clean(s.name), L.clean(s.licence) if s.licence else "Licencia sin declarar: citar, no redistribuir", _url(s.url)) for s in extra]
    if not lines:
        raise ValueError("a card needs at least one source")
    return tuple(lines)


def _own_strings(o: Any) -> Iterable[str]:
    if isinstance(o, L.External):
        return
    if isinstance(o, str):
        yield o
    elif is_dataclass(o):
        for f in fields(o):
            if f.name not in {"level", "method"}:
                yield from _own_strings(getattr(o, f.name))
    elif isinstance(o, tuple):
        for x in o:
            yield from _own_strings(x)


def check_wording(card: EventCard) -> None:
    """Our own sentences may not claim what HUMO cannot support. Quoted external text is not checked."""
    bad = {s: p for s in _own_strings(card) if (p := L.forbidden_phrases(s))}
    if bad:
        raise ValueError(f"forbidden wording: {bad}")


def missing_codes(findings: Sequence[Finding], conclusion: Optional[Conclusion] = None) -> list[str]:
    """Every problem that would stop these findings from being shown, at once. For integration work."""
    out = []
    for f in findings:
        for c in (*f.basis, *f.limitations, *([f.uncertainty.reason] if f.uncertainty.kind == "not_quantified" else [])):
            if c not in V.NOTES:
                out.append(f"note:{c}")
        try:
            _finding(f)
        except (UnknownCode, ValueError) as exc:
            if not out or "note code" not in str(exc):
                out.append(f"{f.question}:{exc.args[0]}")
    if conclusion:
        out += [f"conclusion:{conclusion.conclusion}"] * (conclusion.conclusion not in V.CONCLUSIONS)
        out += [f"contradiction:{c.code}" for c in conclusion.contradictions if c.code not in V.CONTRADICTIONS]
        out += [f"caveat:{c}" for c in conclusion.caveats if c not in V.CAVEATS]
    return sorted(set(out))


def build_card(
    facts: EventFacts,
    findings: Sequence[Finding],
    conclusion: Conclusion,
    *,
    as_of: datetime,
    assertions: Sequence[_Assertion] = (),
    source_ids: Sequence[str] = (),
    extra_sources: Sequence[Source] = (),
    synthetic: bool = False,
) -> EventCard:
    """`assertions` carry what engines do not emit: observations, detections and any simulation or forecast."""
    as_of = ensure_utc(as_of)
    if any(a.phenomenon_end > as_of for a in assertions if a.epistemic_level != "forecast"):
        raise ValueError("an assertion about something later than as_of must be a forecast")
    for x in (*findings, *assertions):
        if x.subject.type == "event" and x.subject.id != facts.event_id:
            raise ValueError(f"{x.subject.id} is not the event of this card ({facts.event_id})")
    order = list(V.QUESTIONS)
    by_id = {finding_id(f): f for f in sorted(findings, key=lambda f: order.index(f.question))}
    aside = {a.finding_id: a.reason for a in conclusion.set_aside}
    if {i.ref for i in conclusion.inputs} | set(aside) != set(by_id):
        raise ValueError("this conclusion was not resolved from these findings")
    try:
        c = V.CONCLUSIONS[conclusion.conclusion]
    except KeyError:
        raise UnknownCode("conclusion", conclusion.conclusion) from None
    if c.requires and c.requires not in {(by_id[i].question, by_id[i].stance) for i in conclusion.decisive}:
        raise ValueError(f"{conclusion.conclusion} needs a finding {c.requires}; none given")
    origins = {by_id[i].value.get("phenomenon") for i in conclusion.decisive if by_id[i].question == "documentary_evidence" and isinstance(by_id[i].value, Mapping)}
    if conclusion.conclusion in {"documented_fire", "documented_other_origin"} and origins == {BURN}:
        c = V.CONTROLLED_BURN

    items = {}
    for i, f in by_id.items():
        item = _finding(f)
        if f.result_status in {"value", "verified_absence"} and i in aside:
            item = replace(item, stance=say("set-aside reason", V.SET_ASIDE, aside[i]))
        items[i] = item
    all_items = [(a.epistemic_level, _assertion(a)) for a in assertions] + [(by_id[i].epistemic_level, x) for i, x in items.items()]
    sections = tuple(Section(k, t, s, w, tuple(x for lv, x in all_items if lv == k), e) for k, (t, s, w, e) in V.SECTIONS.items())

    codes = [x.code for x in conclusion.contradictions]
    if conclusion.conclusion == "contradictory_evidence" and not codes:
        raise ValueError("contradictory_evidence without any contradiction")
    involved = {i for x in conclusion.contradictions for i in x.finding_ids}
    sides = tuple((title, rows) for title, stance in (("A favor de un incendio o una quema", "supports"), ("En contra", "contradicts"),
                                                      ("Discutido", "contested"), ("Sobre el lugar", "neutral"))
                  if (rows := tuple(f"{items[i].title} {items[i].text}".strip() for i in by_id if i in involved and by_id[i].stance == stance)))

    missing = []
    for q in conclusion.missing:
        mine = [items[i] for i, f in by_id.items() if f.question == q]
        said = [" ".join([x.text, *x.notes]) if x.stance == "" else x.stance for x in mine] or [V.STATUS["not_evaluated"]]
        missing.append(" ".join([say("question", V.QUESTIONS, q), *dict.fromkeys(said)]))
    missing += [say("caveat", V.CAVEATS, k) for k in conclusion.caveats]

    verify = ["contradiction"] * bool(codes)
    verify += {"documented_fire": ["document"], "documented_other_origin": ["document"], "recurrent_source_to_verify": ["recurrent"],
               "burned_surface_observed": ["scar_without_document"]}.get(conclusion.conclusion, [])
    verify += [q for q in ("documentary_evidence", "burned_surface", "site_context", "event_grouping") if q in conclusion.missing]

    when, fresh = _when(facts, as_of)
    card = EventCard(
        event_id=L.clean(facts.event_id, 120), synthetic=synthetic, headline=c.headline, meaning=c.meaning,
        contradictions=tuple(say("contradiction", V.CONTRADICTIONS, k) for k in codes), sides=sides,
        where=_where(facts), when=when, freshness=fresh, missing=tuple(missing), verify=tuple(dict.fromkeys(V.VERIFY[k] for k in verify)),
        sections=sections, sources=_sources([*source_ids, *(s for a in assertions for s in a.source_ids)], extra_sources), footer=FOOTER)
    check_wording(card)
    return card
