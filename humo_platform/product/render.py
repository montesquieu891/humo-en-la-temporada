"""Two renderers for an `EventCard`: one self-contained HTML file and plain text. Neither adds or drops content.

The HTML has no script and no external request (a CSP enforces it); links open only if the reader clicks. The class of each
statement is written in words, with a symbol and a border pattern; colour only repeats it.
"""
from __future__ import annotations

import textwrap
from html import escape
from typing import Iterable, Sequence

from humo_platform.product.card import SYNTHETIC_NOTE, Document, EventCard, Item, Section

CSS = """
:root{color-scheme:light dark;--paper:#fbfaf7;--ink:#1d2321;--soft:#56605c;--line:#c9cdc6;--alert:#8a2f10;--alert-bg:#fbeee7;--note-bg:#eef1ec;--link:#1f5673}
@media(prefers-color-scheme:dark){:root{--paper:#151918;--ink:#e8ebe6;--soft:#a9b2ad;--line:#3d4643;--alert:#ffb08f;--alert-bg:#38201a;--note-bg:#1f2624;--link:#8fc6e4}}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:1rem/1.5 system-ui,"Segoe UI",Roboto,sans-serif;overflow-wrap:anywhere}
main{max-width:46rem;margin:0 auto;padding:1.25rem 1rem 3rem}
h1{font-size:1.6rem;line-height:1.2;margin:.25rem 0 .5rem;text-wrap:balance}
h2{font-size:1.1rem;line-height:1.3;margin:0 0 .4rem}
h3{font-size:1rem;margin:0 0 .15rem}
p,ul,dl{margin:0 0 .6rem}ul{padding-left:1.2rem}li{margin-bottom:.3rem}
a{color:var(--link)}a:focus-visible{outline:3px solid var(--link);outline-offset:2px}
.id,.what,.method,.note{color:var(--soft);font-size:.9rem}.id{margin:0}
.synthetic{border:2px dashed var(--ink);padding:.5rem .75rem;font-weight:700;margin-bottom:1rem}
.lead{font-size:1.1rem}
.contra{border:3px solid var(--alert);background:var(--alert-bg);padding:.75rem 1rem;margin:1rem 0}.contra h2{color:var(--alert)}
.todo{background:var(--note-bg);padding:.75rem 1rem;margin:1rem 0}
.block{margin:1.5rem 0}
dl{display:grid;grid-template-columns:minmax(9rem,16rem) 1fr;gap:.2rem 1rem}dt{color:var(--soft)}dd{margin:0;font-variant-numeric:tabular-nums}
.sec{border-top:1px solid var(--line);padding:.9rem 0 .3rem}
.item{border-left:4px solid var(--soft);padding:.1rem 0 .1rem .8rem;margin:.7rem 0}
.inference .item{border-left-style:dashed}.estimate .item{border-left-style:double}.simulation .item,.forecast .item{border-left-style:dotted}
.doc{margin:.4rem 0}
footer{border-top:3px solid var(--ink);margin-top:1.5rem;padding-top:.8rem;font-size:.92rem}
@media(max-width:30rem){dl{grid-template-columns:1fr;gap:0}dd{margin-bottom:.45rem}h1{font-size:1.4rem}}
@media print{:root{--paper:#fff;--ink:#000;--soft:#333;--line:#999;--alert:#000;--alert-bg:#fff;--note-bg:#fff;--link:#000}body{font-size:10.5pt}main{max-width:none;padding:0}
.item,.contra,.todo{break-inside:avoid}h2,h3{break-after:avoid}.todo{border:1px solid #333}a[href]::after{content:" (" attr(href) ")";font-size:.85em}}
""".strip()


def _p(text: str, cls: str = "") -> str:
    return f'<p{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{escape(text)}</p>' if text else ""


def _ul(rows: Iterable[str]) -> str:
    return "<ul>" + "".join(f"<li>{escape(r)}</li>" for r in rows) + "</ul>"


def _dl(rows: Sequence[tuple[str, str]]) -> str:
    return "<dl>" + "".join(f"<dt>{escape(k)}</dt><dd>{escape(v)}</dd>" for k, v in rows) + "</dl>" if rows else ""


def _a(text: str, url: str | None) -> str:
    return f'<a href="{escape(url)}" rel="noopener noreferrer">{escape(text)}</a>' if url else escape(text)


def _doc(d: Document) -> str:
    meta = ", ".join(escape(x) for x in (d.agency, d.published) if x)
    return f'<div class="doc">«{_a(d.title, d.url)}». {meta}.{" " + escape(d.reported_area) if d.reported_area else ""}</div>'


def _item(i: Item) -> str:
    return ('<div class="item">' + f"<h3>{escape(i.title)}</h3>" + _p(i.text) + _dl(i.facts) + "".join(map(_doc, i.documents)) + _p(i.stance)
            + (_ul(i.notes) if i.notes else "") + _p(i.method, "method") + "</div>")


def _section(s: Section) -> str:
    body = "".join(map(_item, s.items)) if s.items else _p(s.empty)
    return (f'<section class="sec {escape(s.level)}"><h2><span aria-hidden="true">{escape(s.symbol)} </span>{escape(s.title)}</h2>'
            + _p(s.what, "what") + body + "</section>")


def render_html(c: EventCard) -> str:
    contra = ""
    if c.contradictions:
        contra = '<section class="contra"><h2>Contradicciones</h2>' + _ul(c.contradictions) + "".join(f"<h3>{escape(t)}</h3>{_ul(v)}" for t, v in c.sides) + "</section>"
    missing = '<section class="todo"><h2>Qué falta</h2>' + (_ul(c.missing) if c.missing else _p("No quedó ninguna pregunta sin responder.")) + "</section>"
    verify = '<section class="todo"><h2>Cómo verificarlo</h2>' + _ul(c.verify) + "</section>" if c.verify else ""
    sources = "<ul>" + "".join(f"<li>{_a(s.name, s.url)}. {escape(s.licence)}.</li>" for s in c.sources) + "</ul>"
    return "\n".join([
        '<!DOCTYPE html>', '<html lang="es-AR">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">""",
        f"<title>{'EJEMPLO: ' if c.synthetic else ''}{escape(c.headline)} ({escape(c.event_id)})</title>", f"<style>{CSS}</style>", "</head>", "<body>", "<main>",
        f'<p class="synthetic">{escape(SYNTHETIC_NOTE)}</p>' if c.synthetic else "",
        "<header>", f'<p class="id">Ficha de evento {escape(c.event_id)}</p>', f"<h1>{escape(c.headline)}</h1>", _p(c.meaning, "lead"), "</header>",
        contra,
        '<section class="block"><h2>Dónde</h2>' + _dl(c.where) + "</section>",
        '<section class="block"><h2>Cuándo</h2>' + _dl(c.when) + _p(c.freshness) + "</section>",
        missing, verify, *map(_section, c.sections),
        '<section class="sec"><h2>Fuentes y licencias</h2>' + sources + "</section>",
        "<footer>" + "".join(map(_p, c.footer)) + "</footer>", "</main>", "</body>", "</html>", ""])


def render_text(c: EventCard) -> str:
    out: list[str] = []

    def add(text: str, lead: str = "") -> None:
        if text:
            out.append(textwrap.fill(text, 88, initial_indent=lead, subsequent_indent=" " * len(lead), break_long_words=False, break_on_hyphens=False))

    def head(text: str) -> None:
        out.extend(["", text.upper()])

    if c.synthetic:
        out += [f"*** {SYNTHETIC_NOTE} ***", ""]
    add(f"Ficha de evento {c.event_id}")
    add(c.headline.upper())
    add(c.meaning)
    if c.contradictions:
        head("Contradicciones")
        for x in c.contradictions:
            add(x, "! ")
        for t, v in c.sides:
            add(t + ":", "  ")
            for x in v:
                add(x, "    - ")
    head("Dónde")
    for k, v in c.where:
        add(f"{k}: {v}", "- ")
    head("Cuándo")
    for k, v in c.when:
        add(f"{k}: {v}", "- ")
    add(c.freshness)
    head("Qué falta")
    for x in c.missing or ("No quedó ninguna pregunta sin responder.",):
        add(x, "- ")
    if c.verify:
        head("Cómo verificarlo")
        for x in c.verify:
            add(x, "- ")
    for s in c.sections:
        head(f"{s.symbol} {s.title}")
        add(s.what)
        if not s.items:
            add(s.empty)
        for i in s.items:
            add(i.title, "* ")
            add(i.text, "  ")
            for k, v in i.facts:
                add(f"{k}: {v}", "  - ")
            for d in i.documents:
                add(f"«{d.title}». {', '.join(x for x in (d.agency, d.published) if x)}. {d.reported_area} {d.url or ''}".strip(), "  - ")
            for x in (i.stance, *i.notes, i.method):
                add(x, "  ")
    head("Fuentes y licencias")
    for s in c.sources:
        add(f"{s.name}. {s.licence}. {s.url or ''}".strip(), "- ")
    out.append("")
    for x in c.footer:
        add(x)
    return "\n".join(out) + "\n"
