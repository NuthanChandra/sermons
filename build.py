#!/usr/bin/env python3
"""Build a phone page for each sermon from its Markdown file.

Usage:
    python3 build.py               build site/: one page per sermon plus an index
    python3 build.py --strict      same, but fail if any sermon has a warning
    python3 build.py check [NAME]  lint every sermon, or just the one in folder NAME
    python3 build.py chain [NAME]  print the necessity chain: every question and its answer
    python3 build.py new NAME      start a sermon in NAME/NAME.md from theme/template.md

A sermon is a Markdown file in a folder of its own here, for example
hezekiah-reform/hezekiah-reform.md, that starts with a +++ front matter block.
Drafts without front matter are ignored. README.md describes the format.

Only the Python standard library is used (Python 3.11 or newer).
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import re
import sys


from sermon import (
    CODE,
    Card,
    HEADING,
    KANNADA,
    KIND_LABELS,
    LINK,
    LIST_ITEM,
    META_LINE,
    NOTE,
    ROOT,
    RULE,
    SECTION_KINDS,
    Sermon,
    VERSES,
    bold_line,
    chain_text,
    chapter_of,
    find_sermons,
    has_content,
    is_kannada,
    is_ref_line,
    is_refrain,
    notes_of,
    split_notes,
    plain,
    refs_of,
    shared_accents,
    strip_emoji,
)

THEME = ROOT / "theme"
SITE = ROOT / "site"

# ---------------------------------------------------------------- HTML helpers


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def inline(text: str) -> str:
    """Render Markdown inline text: glosses, code, links, bold and italic."""
    spans: list[str] = []

    def keep(markup: str) -> str:
        spans.append(markup)
        return f"\x00{len(spans) - 1}\x00"

    glosses: dict[int, tuple[str, str]] = {}

    def code(match: re.Match) -> str:
        inner = match.group(1)
        english, _, other = inner.partition(" / ")
        if other and KANNADA.search(other):
            marker = keep("")
            glosses[len(spans) - 1] = (english, other)
            return marker
        return keep(f"<code>{esc(inner)}</code>")

    def gloss(match: re.Match) -> str:
        # Quotes and punctuation touching a glossed phrase go inside its box,
        # so they never end up alone at the end or start of a line.
        before, number, after = match.group(1), int(match.group(2)), match.group(3)
        english, other = glosses[number]
        return (
            f'<span class="gl"><span>{esc(before)}{inline(english)}{esc(after)}</span>'
            f'<span class="gl-kn" lang="kn">{esc(other)}</span></span>'
        )

    def link(match: re.Match) -> str:
        label, url = match.groups()
        return keep(f'<a href="{esc(url)}" target="_blank" rel="noopener">{inline(label)}</a>')

    text = CODE.sub(code, text)
    if glosses:
        text = re.sub("([\"“‘'(]*)\x00(\\d+)\x00([,.;:!?\"”’')]*)", lambda m: keep(gloss(m)) if int(m.group(2)) in glosses else m.group(0), text)
    text = LINK.sub(link, text)
    text = esc(text)
    text = re.sub(r"&lt;mark&gt;(.+?)&lt;/mark&gt;", r"<mark>\1</mark>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![*\w])\*(?![\s*])(.+?)(?<![\s*])\*(?![*\w])", r"<em>\1</em>", text)
    text = re.sub(r"\\$", "", text)
    return re.sub("\x00(\\d+)\x00", lambda m: spans[int(m.group(1))], text)


def heading_text(raw: str) -> str:
    return inline(strip_emoji(raw))


# ---------------------------------------------------------------- rendering Markdown blocks


def block_start(line: str) -> bool:
    stripped = line.strip()
    return bool(
        HEADING.match(stripped)
        or stripped.startswith(">")
        or stripped.startswith("|")
        or LIST_ITEM.match(line)
        or RULE.match(stripped)
        or NOTE.match(stripped)
    )


def line_html(text: str, tag: str = "p", cls: str = "") -> str:
    text = text.rstrip("\\").rstrip()
    classes = [cls] if cls else []
    attrs = ""
    if is_ref_line(text):
        classes.append("ref")
    elif is_kannada(text):
        classes.append("kn")
        attrs = ' lang="kn"'
    class_attr = f' class="{" ".join(classes)}"' if classes else ""
    return f"<{tag}{class_attr}{attrs}>{inline(text)}</{tag}>"


def quote_kind(lines: list[str], refrain: str = "") -> str:
    first = lines[0].strip()
    if not re.fullmatch(r"\*\*.+\*\*", first):
        return "verse"
    return "truth refrain" if is_refrain(refrain, first) else "truth"


def render_body(lines: list[str], refrain: str = "") -> str:
    out: list[str] = []
    para: list[str] = []
    i, n = 0, len(lines)

    def flush() -> None:
        if para:
            out.append('<div class="para">' + "".join(line_html(line) for line in para) + "</div>")
            para.clear()

    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped or RULE.match(stripped):
            flush()
            i += 1
        elif stripped.startswith(">"):
            flush()
            quote: list[str] = []
            while i < n:
                current = lines[i].strip()
                if current.startswith(">"):
                    text = current[1:].strip()
                    if text:
                        quote.append(text)
                elif current and quote and not block_start(lines[i]):
                    quote.append(current)  # lazy continuation, like a Kannada line under an English verse
                else:
                    break
                i += 1
            if quote:
                kind = quote_kind(quote, refrain)
                inner = "".join(line_html(q) for q in quote)
                out.append(f'<blockquote class="{kind}">{inner}</blockquote>')
        elif LIST_ITEM.match(line):
            flush()
            ordered = bool(re.match(r"^\s*\d+\.", line))
            items: list[str] = []
            while i < n and LIST_ITEM.match(lines[i]):
                items.append(LIST_ITEM.sub("", lines[i], count=1))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(line_html(item, "li") for item in items) + f"</{tag}>")
        elif stripped.startswith("|"):
            flush()
            rows: list[list[str]] = []
            while i < n and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            head, *rest = rows or [[]]
            table = "<tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>"
            table += "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>" for row in rest)
            out.append(f'<div class="tbl"><table>{table}</table></div>')
        elif NOTE.match(stripped):
            flush()
            out.append(f'<p class="note">{inline(NOTE.match(stripped).group(1))}</p>')
            i += 1
        elif META_LINE.match(stripped):
            flush()
            label, value = META_LINE.match(stripped).groups()
            out.append(f'<p class="meta"><span>{esc(label)}</span> {inline(value)}</p>')
            i += 1
        elif refrain and re.fullmatch(r"\*\*.+\*\*", stripped) and is_refrain(refrain, stripped):
            flush()
            out.append(f'<blockquote class="truth refrain">{line_html(stripped)}</blockquote>')
            i += 1
        else:
            para.append(stripped)
            i += 1
    flush()
    return "".join(out)


# ---------------------------------------------------------------- what a card shows


def truth_of(card: Card) -> str:
    """The first bold callout in the card: the main line to land."""
    line = bold_line(card)
    return inline(line) if line else ""


def notes_html(card: Card, cls: str, tag: str = "p") -> str:
    return "".join(f'<{tag} class="{cls}">{inline(note)}</{tag}>' for note in notes_of(card)[:3])


def keys_html(card: Card, cls: str) -> str:
    """The card's key points: what to glance at and preach from."""
    if not card.keys:
        return ""
    return f'<ul class="{cls}">' + "".join(f"<li>{inline(key)}</li>" for key in card.keys) + "</ul>"


def card_refs(sermon: Sermon, card: Card) -> str:
    return refs_html(refs_of(card, chapter_of(sermon, card)))


GENERIC_TITLES = {
    "application", "application questions", "memorable statement", "transition", "main truth", "scripture",
    "the central question", "the refrain", "refrain", "everyday example", "invitation", "closing prayer",
}


def shown_title(card: Card) -> str:
    """The heading to show, or nothing when it only repeats the card's label."""
    return "" if plain(strip_emoji(card.title)).lower() in GENERIC_TITLES else title_html(card)


def title_html(card: Card) -> str:
    title = strip_emoji(card.title)
    if card.letter:
        title = re.sub(r"^(?:[A-Z]|\d+)\.\s*", "", title)
    title = VERSES.sub("", title).strip().rstrip(":").rstrip()
    title = re.sub(r"(?<!\.)\.$", "", title)
    if card.kind == "story":
        title = re.sub(r"^Story:\s*", "", title)
    return inline(title)


def subtitle_html(card: Card, cls: str) -> str:
    """The heading's italic subtitle, without the timing that already sets the minutes.

    A Kannada subtitle (the heading in Kannada) hides with the Kannada switch.
    """
    sub = re.sub(r"\s*·?\s*\babout \d+ minutes?\b\s*·?\s*", " ", card.subtitle, flags=re.I).strip(" ·")
    if not sub or not shown_title(card):
        return ""
    kn = is_kannada(plain(sub))
    return f'<p class="{cls}{" kn" if kn else ""}"{' lang="kn"' if kn else ""}>{inline(sub)}</p>'


def label_of(sermon: Sermon, card: Card) -> str:
    section = sermon.sections[card.section]
    kind = KIND_LABELS[card.kind]
    if card.kind in SECTION_KINDS:
        return kind if card.kind == "cover" else section.tag
    if card.letter:
        return f"{section.tag} · {card.letter}"
    return f"{section.tag} · {kind}"


def count(n: int, noun: str) -> str:
    """"1 sermon", "3 sermons"."""
    return f"{n} {noun}{'' if n == 1 else 's'}"


def fmt_minutes(minutes: float) -> str:
    return f"{max(1, round(minutes))} min"


def refs_html(refs: list[str]) -> str:
    if not refs:
        return ""
    return '<div class="refs">' + "".join(f"<span>{esc(r)}</span>" for r in refs) + "</div>"


# ---------------------------------------------------------------- the three modes


def render_cover(sermon: Sermon) -> str:
    front = sermon.front
    rows = []
    preamble = sermon.cards[0].body
    if has_content(preamble):
        rows.append(f'<div class="cv-pre">{render_body(preamble)}</div>')
    else:
        for key, label in (("passage", "Main passage"), ("supporting", "Supporting")):
            if front.get(key):
                rows.append(f'<p class="cv-row"><span>{label}</span> {inline(str(front[key]))}</p>')
    length = ("about " if sermon.estimated else "") + fmt_minutes(sermon.minutes)
    sub = f'<p class="cv-sub">{inline(str(front["subtitle"]))}</p>' if front.get("subtitle") else ""
    return (
        f'<h1 class="cv-t">{inline(sermon.title)}</h1>{sub}'
        + "".join(rows)
        + f'<p class="cv-len">{length}{" (estimated from length)" if sermon.estimated else ""}</p>'
    )


def render_prepare(sermon: Sermon) -> str:
    out = ['<div class="p-cover">', render_cover(sermon)]
    asks = sum(1 for c in sermon.cards if c.ask)
    out.append(
        f'<p class="p-how">Read each question, explain the answer to yourself, then tap <b>Reveal</b>. '
        f"The {asks} questions form a chain: each answer forces the next question.</p>"
        '<div class="p-stats" role="group" aria-label="Show">'
        '<button type="button" data-filter="all" aria-pressed="true">All <b data-count="all"></b></button>'
        '<button type="button" data-filter="new" aria-pressed="false">New <b data-count="new"></b></button>'
        '<button type="button" data-filter="shaky" aria-pressed="false">Shaky <b data-count="shaky"></b></button>'
        '<button type="button" data-filter="got" aria-pressed="false">Got it <b data-count="got"></b></button>'
        "</div></div>"
    )
    for section in sermon.sections:
        cards = section.cards if section.kind != "cover" else section.cards[1:]
        if not cards:
            continue
        out.append(f'<section class="p-sec k-{section.kind}">')
        for card in cards:
            label = label_of(sermon, card)
            title = shown_title(card)
            if card.ask:
                out.append(
                    f'<div class="p-q k-{card.kind}{" p-head" if card.kind in SECTION_KINDS else ""}" data-i="{card.index}" data-id="{card.id}">'
                    f'<p class="p-lbl"><span class="dot"></span>{esc(label)}<span class="p-rate"></span></p>'
                    f'<p class="p-ttl">{title}</p>'
                    + subtitle_html(card, "p-sub")
                    + f'<p class="p-ask">{inline(card.ask)}</p>'
                    '<button type="button" class="btn reveal">Reveal</button>'
                    f'<div class="p-ans" hidden><p class="p-cue">{inline(card.cue)}</p>{keys_html(card, "p-keys")}{card_refs(sermon, card)}'
                    '<div class="p-acts">'
                    f'<button type="button" class="btn ft-btn" data-ft="{card.id}" aria-expanded="false">Full text</button>'
                    '<span class="sp"></span>'
                    '<button type="button" class="btn rate" data-r="shaky">Shaky</button>'
                    '<button type="button" class="btn rate" data-r="got">Got it</button>'
                    '</div><div class="ft" hidden></div></div></div>'
                )
            else:
                cue = inline(card.cue) if card.cue else truth_of(card)
                out.append(
                    f'<div class="p-say k-{card.kind}" data-i="{card.index}" data-id="{card.id}">'
                    f'<p class="p-lbl"><span class="dot"></span>{esc(label)}</p>'
                    + (f'<p class="p-ttl">{title}</p>' if title else "")
                    + subtitle_html(card, "p-sub")
                    + (f'<p class="p-cue">{cue}</p>' if cue else "")
                    + keys_html(card, "p-keys")
                    + f'<button type="button" class="btn ft-btn" data-ft="{card.id}" aria-expanded="false">Full text</button>'
                    '<div class="ft" hidden></div></div>'
                )
        out.append("</section>")
    if sermon.notes:
        # The first notes heading labels the fold; the headings under it stay as headings.
        first, *rest = sermon.notes
        notes = [render_body(first.body)]
        for node in rest:
            tag = f"h{min(node.level + 1, 4)}"
            notes.append(f"<{tag}>{heading_text(node.raw)}</{tag}>{render_body(node.body)}")
        out.append(f'<details class="p-notes"><summary>{heading_text(first.raw)}</summary>{"".join(notes)}</details>')
    return "".join(out)


def render_cards(sermon: Sermon) -> str:
    """One column of cards with nothing hidden: the question, the cue, the key points, then the text."""
    cards = sermon.cards
    out = []
    for card in cards:
        label = label_of(sermon, card)
        nxt = cards[card.index + 1] if card.index + 1 < len(cards) else None
        if card.kind == "cover":
            question = next((c for c in cards if c.kind == "question"), None)
            out.append(
                f'<article class="cd k-cover" data-i="{card.index}" data-id="{card.id}">'
                f"{render_cover(sermon)}"
                + (f'<blockquote class="cd-truth">{truth_of(question)}</blockquote>' if question and truth_of(question) else "")
                + '<button type="button" class="btn start" data-act="start">Start the timer</button>'
                '<p class="cd-tip">Scroll, or tap <b>Next</b> to bring the next point to the top. '
                "Tap a section name above to jump to it. The screen stays on while you preach.</p>"
                f'<p class="cd-next" hidden>{next_html(nxt)}</p></article>'
            )
            continue
        section = sermon.sections[card.section]
        head = card.kind in SECTION_KINDS
        minutes = section.minutes if head else card.minutes
        classes = f"cd k-{card.kind}" + (" cd-sec" if head else "") + (" has-keys" if card.keys else "")
        lead, text = split_notes(card)
        out.append(
            f'<article class="{classes}" data-i="{card.index}" data-id="{card.id}">'
            + (f'<p class="cd-ask">{inline(card.ask)}</p>' if card.ask else "")
            + f'<p class="cd-k"><span class="dot"></span>{esc(label)}'
            + (f'<span class="cd-min">{fmt_minutes(minutes)}</span>' if minutes >= 0.75 else "")
            + "</p>"
            + (f'<h2 class="cd-h">{shown_title(card)}</h2>' if shown_title(card) else "")
            + subtitle_html(card, "cd-sub")
            + (f'<p class="cd-cue">{inline(card.cue)}</p>' if card.cue else "")
            + "".join(f'<p class="cd-note">{inline(note)}</p>' for note in lead)
            + keys_html(card, "cd-keys")
            + card_refs(sermon, card)
            + (f'<div class="cd-text ft">{render_body(text, sermon.refrain)}</div>' if has_content(text) else "")
            + f'<p class="cd-next" hidden>{next_html(nxt)}</p>'
            + "</article>"
        )
    return "".join(out)


def next_html(card: Card | None) -> str:
    """One plain line about the card that follows, for the foot of the screen."""
    if card is None:
        return "<b>End</b> This is the last card"
    if card.ask:
        return f"<b>Next</b> {esc(plain(card.ask))}"
    what = plain(card.cue or bold_line(card) or strip_emoji(card.title))
    return f"<b>Next · {esc(KIND_LABELS[card.kind])}</b> {esc(what)}"


def render_glance(sermon: Sermon) -> str:
    out = []
    for section in sermon.sections:
        head = section.cards[0]
        if section.kind == "cover":
            out.append(f'<div class="g-cover">{render_cover(sermon)}</div>')
            cards = section.cards[1:]
        else:
            out.append(
                f'<section class="g-sec k-{section.kind}"><button type="button" class="g-row g-head" data-i="{head.index}">'
                f'<span class="g-tag">{esc(section.tag)}</span><span class="g-min">{fmt_minutes(section.minutes)}</span>'
                f'<span class="g-t">{title_html(head)}</span></button>'
                + (f'<p class="g-hc">{inline(head.cue)}</p>' if head.cue else "")
                + f'<div class="ft" data-ft-for="{head.id}" hidden></div>'
            )
            cards = section.cards[1:]
        if cards:
            out.append("<ol>")
            for card in cards:
                truth = truth_of(card)
                cue = inline(card.cue) if card.cue else ""
                out.append(
                    f'<li class="k-{card.kind}"><button type="button" class="g-row" data-i="{card.index}">'
                    f'<span class="g-k"><span class="dot"></span>{esc(card.letter or KIND_LABELS[card.kind])}</span>'
                    + (f'<span class="g-t">{shown_title(card)}</span>' if shown_title(card) else "")
                    + (f'<span class="g-c">{cue}</span>' if cue else "")
                    + (f'<span class="g-tr">{truth}</span>' if truth and truth != cue else "")
                    + notes_html(card, "g-note", "span")
                    + f'</button><div class="ft" data-ft-for="{card.id}" hidden></div></li>'
                )
            out.append("</ol>")
        if section.kind != "cover":
            out.append("</section>")
    return "".join(out)


def render_templates(sermon: Sermon) -> str:
    return "".join(
        f'<template id="ft-{card.id}">{render_body(card.body, sermon.refrain)}</template>' for card in sermon.cards if has_content(card.body)
    )


def page_data(sermon: Sermon) -> str:
    data = {
        "id": sermon.slug,
        "minutes": round(sermon.minutes, 2),
        "sections": [{"tag": s.tag, "kind": s.kind, "first": s.cards[0].index, "count": len(s.cards)} for s in sermon.sections],
        "cards": [
            {"id": c.id, "s": c.section, "start": round(c.start, 2), "min": round(c.minutes, 2), "ask": bool(c.ask)}
            for c in sermon.cards
        ],
    }
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


# ---------------------------------------------------------------- pages


def inline_fonts(css: str) -> str:
    def data_url(match: re.Match) -> str:
        font = (THEME / "fonts" / match.group(1)).read_bytes()
        return f"url(data:font/woff2;base64,{base64.b64encode(font).decode()})"

    return re.sub(r"url\(([^)]+\.woff2)\)", data_url, css)


def fill(template: str, values: dict[str, str]) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)


def accent(sermon: Sermon) -> str:
    value = str(sermon.front.get("accent", "#1e4d3b"))
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise SystemExit(f"{sermon.path.name}: accent must look like #a0521c, not {value!r}")
    return value


def theme_css() -> str:
    return inline_fonts((THEME / "fonts" / "fonts.css").read_text()) + (THEME / "sermon.css").read_text()


def render_page(sermon: Sermon, css: str) -> str:
    return fill(
        (THEME / "page.html").read_text(),
        {
            "id": esc(sermon.slug),
            "title": esc(plain(sermon.title)),
            "accent": accent(sermon),
            "css": css,
            "js": (THEME / "sermon.js").read_text(),
            "data": page_data(sermon),
            "prepare": render_prepare(sermon),
            "cards": render_cards(sermon),
            "glance": render_glance(sermon),
            "templates": render_templates(sermon),
        },
    )


def render_index(sermons: list[Sermon], css: str) -> str:
    def sort_key(sermon: Sermon) -> tuple:
        return (str(sermon.front.get("date", "")), sermon.title)

    items = []
    for sermon in sorted(sermons, key=sort_key, reverse=True):
        front = sermon.front
        details = " · ".join(
            part
            for part in (
                plain(str(front.get("passage", ""))),
                str(front.get("date", "")),
                ("about " if sermon.estimated else "") + fmt_minutes(sermon.minutes),
            )
            if part
        )
        items.append(
            f'<li><a href="{esc(sermon.slug)}/" style="--acc-item:{accent(sermon)}"><span class="ix-t">{inline(sermon.title)}</span>'
            + (f'<span class="ix-s">{inline(str(front["subtitle"]))}</span>' if front.get("subtitle") else "")
            + f'<span class="ix-d">{esc(details)}</span></a></li>'
        )
    return fill((THEME / "index.html").read_text(), {"css": css, "items": "".join(items), "count": count(len(sermons), "sermon")})


# ---------------------------------------------------------------- commands


def report(sermons: list[Sermon]) -> int:
    count = 0
    for sermon in sermons:
        for warning in sermon.warnings:
            print(f"warning: {sermon.slug}/{warning}", file=sys.stderr)
            count += 1
    for warning in shared_accents(find_sermons()):
        if any(warning.startswith(f"{s.slug} ") for s in sermons):
            print(f"warning: {warning}", file=sys.stderr)
            count += 1
    return count


def build(strict: bool) -> int:
    sermons = find_sermons()
    warnings = report(sermons)
    if strict and warnings:
        print(f"{count(warnings, 'warning')}; not building because of --strict", file=sys.stderr)
        return 1
    css = theme_css()
    SITE.mkdir(exist_ok=True)
    for sermon in sermons:
        folder = SITE / sermon.slug
        folder.mkdir(exist_ok=True)
        (folder / "index.html").write_text(render_page(sermon, css), encoding="utf-8")
        cards = len(sermon.cards)
        asks = sum(1 for c in sermon.cards if c.ask)
        print(f"built site/{sermon.slug}/  {cards} cards, {asks} questions, {fmt_minutes(sermon.minutes)}")
    (SITE / "index.html").write_text(render_index(sermons, css), encoding="utf-8")
    print(f"built site/index.html  {count(len(sermons), 'sermon')}")
    return 0


def pick(name: str | None) -> list[Sermon]:
    sermons = find_sermons()
    if name is None:
        return sermons
    chosen = [s for s in sermons if s.slug == name.strip("/")]
    if not chosen:
        known = ", ".join(s.slug for s in sermons) or "none yet"
        raise SystemExit(f"no sermon in {name}/ (a sermon needs +++ front matter). Sermons: {known}")
    return chosen


def check(name: str | None) -> int:
    sermons = pick(name)
    warnings = report(sermons)
    print(f"{count(len(sermons), 'sermon')}, {count(warnings, 'warning')}")
    return 1 if warnings else 0


def chain(name: str | None) -> int:
    print("\n\n".join(chain_text(sermon) for sermon in pick(name)), end="")
    return 0


def new(name: str) -> int:
    slug = name.strip("/")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise SystemExit(f"use lowercase words joined by hyphens for the folder name, like hezekiah-reform, not {name!r}")
    target = ROOT / slug / f"{slug}.md"
    if target.exists():
        raise SystemExit(f"{slug}/{slug}.md already exists")
    target.parent.mkdir(exist_ok=True)
    title = slug.replace("-", " ").capitalize()
    target.write_text((THEME / "template.md").read_text().replace("{{title}}", title), encoding="utf-8")
    print(f"started {slug}/{slug}.md from theme/template.md")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", nargs="?", choices=["build", "check", "chain", "new"], default="build")
    parser.add_argument("name", nargs="?", help="a sermon's folder name")
    parser.add_argument("--strict", action="store_true", help="fail on any warning")
    args = parser.parse_args(argv)
    if args.command == "check":
        return check(args.name)
    if args.command == "chain":
        return chain(args.name)
    if args.command == "new":
        if not args.name:
            parser.error("new needs a folder name, like: python3 build.py new hezekiah-reform")
        return new(args.name)
    if args.name:
        parser.error("build takes no name: it always builds every sermon so the index stays complete")
    return build(args.strict)


if __name__ == "__main__":
    sys.exit(main())
