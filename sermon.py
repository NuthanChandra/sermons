"""Read a sermon's Markdown into sections and cards, and lint it.

build.py turns what this reads into the phone page. README.md describes the format.
Only the Python standard library is used (Python 3.11 or newer).
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent


# Speaking pace used to estimate minutes when a section gives none.
# Slower than conversation: sermons pause, and key words are said twice, in English and Kannada.
WORDS_PER_MINUTE = 110

KANNADA = re.compile(r"[\u0C80-\u0CFF]")
LETTER = re.compile(r"[A-Za-z\u0C80-\u0CFF]")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
SUBTITLE = re.compile(r"^\*(?!\*)(.+?)(?<!\*)\*$")
MARKER = re.compile(r"^(Ask|Cue|Key|Tag|Time):\s*(.*?)\s*$")
NOTE = re.compile(r"^Note:\s*(.*)$")
META_LINE = re.compile(r"^\*\*([^*]{1,30}):\*\*\s*(.*)$")
MINUTES = re.compile(r"(\d+(?:\.\d+)?)\s*min", re.I)
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2190-\u21FF\u2300-\u23FF\u2460-\u27BF\u2B00-\u2BFF\uFE0F\u200D]+")
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
CODE = re.compile(r"`([^`]+)`")
REF = re.compile(r"\b((?:[1-3] )?[A-Z][a-z]+\.? \d+:\d+(?:[–-]\d+)?(?:[,;] ?\d+(?::\d+)?(?:[–-]\d+)?)*)")
VERSES = re.compile(r"\((verses? [\d–\-, and]+)\)")
LIST_ITEM = re.compile(r"^\s*(?:[*-]|\d+\.)\s+")
RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")

# A cue is read at a glance from a phone lying on the pulpit, so it stays short.
MAX_CUE_WORDS = 15
MAX_ASK_WORDS = 30
MAX_TAG_WORDS = 2
# Key points are what you preach from: a name, a date, the turn of the story. Fragments, not sentences.
MAX_KEY_WORDS = 12
MAX_KEYS = 8
# A card with this many words of text (about 45 seconds) is too long to preach from its cue alone.
NEEDS_KEYS_WORDS = 80

# The marker lines a card needs, by kind. Every card that is preached needs a Cue.
# Sections and points also need an Ask, the forcing question of the necessity chain.
NEEDS_ASK = {"intro", "movement", "christ", "conclusion", "point"}
SECTION_KINDS = {"intro", "movement", "christ", "conclusion", "cover"}
# Cards whose bold line is meant to be said word for word: it is their cue.
SAYS_ITSELF = {"question", "refrain", "truth", "memorable"}
# Cards whose text is already what you read out or point at, however long it is: they need no key points.
NO_KEYS = SAYS_ITSELF | {"cover", "map", "scripture"}
KIND_LABELS = {
    "cover": "Start",
    "question": "Central question",
    "refrain": "Refrain",
    "map": "Sermon map",
    "truth": "Main truth",
    "scripture": "Scripture",
    "intro": "Introduction",
    "movement": "Movement",
    "christ": "Christ",
    "conclusion": "Conclusion",
    "point": "Point",
    "story": "Story",
    "example": "Example",
    "apply": "Application",
    "memorable": "Say it",
    "transition": "Transition",
    "invite": "Invitation",
    "prayer": "Prayer",
    "notes": "Notes",
}

# ---------------------------------------------------------------- model


@dataclass
class Node:
    """One heading and the lines under it, up to the next heading."""

    level: int
    raw: str
    line: int
    subtitle: str = ""
    meta: dict[str, str] = field(default_factory=dict)
    keys: list[str] = field(default_factory=list)
    body: list[str] = field(default_factory=list)


@dataclass
class Card:
    """One thing to preach: a section opening or a point inside it."""

    id: str
    index: int
    section: int
    kind: str
    title: str
    subtitle: str
    ask: str
    cue: str
    body: list[str]
    words: int
    keys: list[str] = field(default_factory=list)
    minutes: float = 0.0
    start: float = 0.0
    letter: str = ""


@dataclass
class Section:
    kind: str
    title: str
    tag: str
    cards: list[Card]
    minutes: float = 0.0
    timed: bool = False


@dataclass
class Sermon:
    slug: str
    path: Path
    front: dict
    sections: list[Section]
    notes: list[Node]
    warnings: list[str]
    refrain: str = ""

    @property
    def cards(self) -> list[Card]:
        return [card for section in self.sections for card in section.cards]

    @property
    def title(self) -> str:
        return str(self.front.get("title", self.slug))

    @property
    def minutes(self) -> float:
        return sum(section.minutes for section in self.sections)

    @property
    def estimated(self) -> bool:
        if self.front.get("length"):
            return False
        return not all(section.timed for section in self.sections if section.kind != "cover")


# ---------------------------------------------------------------- text helpers


def is_kannada(text: str) -> bool:
    """True when most letters in the text are Kannada."""
    letters = LETTER.findall(text)
    if not letters:
        return False
    return sum(1 for ch in letters if KANNADA.match(ch)) * 2 > len(letters)


def plain(text: str) -> str:
    """Markdown inline text as plain words: glosses keep their English, links their label."""

    def code(match: re.Match) -> str:
        inner = match.group(1)
        english, _, other = inner.partition(" / ")
        return english if other and KANNADA.search(other) else inner

    text = CODE.sub(code, text)
    text = LINK.sub(lambda m: m.group(1), text)
    text = re.sub(r"\*\*|(?<!\w)\*|\*(?!\w)|\\$|</?mark>", "", text)
    text = EMOJI.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def strip_emoji(text: str) -> str:
    return re.sub(r"\s+", " ", EMOJI.sub("", text)).strip()


def slugify(text: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", plain(text).lower()).strip("-")
    return text[:40].rstrip("-") or "x"


# ---------------------------------------------------------------- reading a sermon


def split_front(text: str) -> tuple[dict | None, list[str], int]:
    """Split off the +++ TOML front matter. Returns (front or None, body lines, first body line number)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "+++":
        return None, lines, 1
    for end in range(1, len(lines)):
        if lines[end].strip() == "+++":
            front = tomllib.loads("\n".join(lines[1:end]))
            return front, lines[end + 1 :], end + 2
    raise ValueError("front matter starts with +++ but never ends")


def read_nodes(lines: list[str], first_line: int) -> tuple[list[str], list[Node]]:
    """Cut the body into headings. Lines before the first heading are returned separately."""
    preamble: list[str] = []
    nodes: list[Node] = []
    for number, line in enumerate(lines, first_line):
        match = HEADING.match(line)
        if match:
            nodes.append(Node(len(match.group(1)), match.group(2), number))
        elif nodes:
            nodes[-1].body.append(line)
        else:
            preamble.append(line)
    for node in nodes:
        take_header(node)
    return preamble, nodes


def take_header(node: Node) -> None:
    """Move the italic subtitle and the marker lines from the top of a node's body into fields."""
    body = node.body
    i = 0
    while i < len(body) and not body[i].strip():
        i += 1
    if i < len(body) and SUBTITLE.match(body[i].strip()) and not MARKER.match(body[i].strip()):
        node.subtitle = SUBTITLE.match(body[i].strip()).group(1)
        i += 1
    while i < len(body):
        stripped = body[i].strip()
        marker = MARKER.match(stripped)
        if marker and marker.group(1) == "Key":
            node.keys.append(marker.group(2))
        elif marker:
            node.meta[marker.group(1).lower()] = marker.group(2)
        elif stripped:
            break
        i += 1
    node.body = body[i:]


def kind_of(level: int, raw: str) -> str:
    title = raw.lower()
    if "📋" in raw or "preacher's notes" in title:
        return "notes"
    if level == 1:
        if "✝" in raw:
            return "christ"
        if "🎯" in raw or "conclusion" in title:
            return "conclusion"
        if "introduction" in title:
            return "intro"
        return "movement"
    if "↪" in raw or "transition" in title:
        return "transition"
    if "⚡" in raw or "application" in title:
        return "apply"
    if "memorable" in title:
        return "memorable"
    if "💬" in raw or "story" in title:
        return "story"
    if "🏠" in raw or "example" in title:
        return "example"
    if "prayer" in title:
        return "prayer"
    if "invitation" in title:
        return "invite"
    name = plain(strip_emoji(raw)).lower()
    if "central question" in name:
        return "question"
    if name in {"refrain", "the refrain"}:
        return "refrain"
    if name.startswith("sermon map"):
        return "map"
    if name == "main truth":
        return "truth"
    if name == "scripture":
        return "scripture"
    return "point"


def has_content(lines: list[str]) -> bool:
    return any(line.strip() and not RULE.match(line) for line in lines)


def count_words(lines: list[str]) -> int:
    total = 0
    for line in lines:
        stripped = line.strip().lstrip(">").strip()
        if not stripped or NOTE.match(stripped) or RULE.match(stripped) or is_ref_line(stripped):
            continue
        total += len(plain(stripped).split())
    return total


def is_ref_line(text: str) -> bool:
    """A line that only links to Bible versions, like [Psalm 1:1 · NIV](...) · [KANJV-BSI](...)."""
    rest = LINK.sub("", text).replace("·", "").replace("\\", "").strip()
    return bool(LINK.search(text)) and not rest


def section_minutes(node: Node) -> float | None:
    for source in (node.meta.get("time", ""), node.subtitle):
        match = MINUTES.search(source)
        if match:
            return float(match.group(1))
    return None


def load_sermon(path: Path) -> Sermon | None:
    try:
        front, lines, first_line = split_front(path.read_text(encoding="utf-8"))
    except (ValueError, tomllib.TOMLDecodeError) as error:
        raise SystemExit(f"{path.parent.name}/{path.name}: front matter: {error}") from None
    if front is None:
        return None
    warnings: list[str] = []
    preamble, nodes = read_nodes(lines, first_line)
    sections: list[Section] = []
    notes: list[Node] = []
    used_ids: set[str] = set()
    notes_level = 0

    def new_id(base: str) -> str:
        candidate, n = base, 2
        while candidate in used_ids:
            candidate, n = f"{base}-{n}", n + 1
        used_ids.add(candidate)
        return candidate

    def add_card(section: Section, node: Node | None, kind: str, title: str, body: list[str]) -> None:
        meta = node.meta if node else {}
        index = sum(len(s.cards) for s in sections)
        sid = len(sections) - 1
        base = f"s{sid}" if node is None or node.level == 1 else f"s{sid}-{slugify(node.raw)}"
        section.cards.append(
            Card(
                id=new_id(base),
                index=index,
                section=sid,
                kind=kind,
                title=title,
                subtitle=node.subtitle if node else "",
                ask=meta.get("ask", ""),
                cue=meta.get("cue", ""),
                body=body,
                words=count_words(body),
                keys=list(node.keys) if node else [],
            )
        )

    cover = Section("cover", str(front.get("title", path.stem)), "Start", [])
    sections.append(cover)
    add_card(cover, None, "cover", cover.title, preamble)

    for node in nodes:
        where = f"{path.name}:{node.line}"
        if notes_level and node.level > notes_level:
            notes.append(node)
            continue
        notes_level = 0
        kind = kind_of(node.level, node.raw)
        if kind == "notes":
            notes_level = node.level
            notes.append(node)
            continue
        for lineno, line in enumerate(node.body, 1):
            if MARKER.match(line.strip()):
                warnings.append(f"{where}: '{line.strip()[:20]}...' must sit right under its heading")
        if node.level == 1:
            tag = node.meta.get("tag") or plain(strip_emoji(node.raw)).split(" - ")[0].split(" — ")[0]
            section = Section(kind, node.raw, tag, [])
            sections.append(section)
            add_card(section, node, kind, node.raw, node.body)
            minutes = section_minutes(node)
            if minutes is not None:
                section.minutes, section.timed = minutes, True
        else:
            if not has_content(node.body) and not node.meta and not node.keys:
                continue  # a heading that only groups the points under it
            add_card(sections[-1], node, kind, node.raw, node.body)
        card = sections[-1].cards[-1]
        if kind in NEEDS_ASK and not card.ask:
            warnings.append(f"{where}: {KIND_LABELS[kind].lower()} '{plain(node.raw)[:40]}' has no Ask: line")
        if not card.cue and not (kind in SAYS_ITSELF and bold_line(card)) and not unwritten(card):
            warnings.append(f"{where}: '{plain(node.raw)[:40]}' has no Cue: line")
        warnings.extend(f"{where}: {problem}" for problem in marker_problems(node, card))

    for section in sections:
        letters = iter("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        for card in section.cards[1:]:
            if card.kind == "point":
                card.letter = next(letters)
        if not section.timed:
            section.minutes = sum(card.words for card in section.cards) / WORDS_PER_MINUTE

    # The written sermon is shorter than the spoken one, so a known total length
    # stretches the estimated sections to fit around the timed ones.
    length = front.get("length")
    if length:
        timed = sum(s.minutes for s in sections if s.timed)
        guessed = sum(s.minutes for s in sections if not s.timed)
        if guessed and length >= timed:
            for section in sections:
                if not section.timed:
                    section.minutes *= (length - timed) / guessed

    for section in sections:
        words = sum(card.words for card in section.cards)
        for card in section.cards:
            card.minutes = section.minutes * (card.words / words) if words else 0.0

    start = 0.0
    for card in (card for section in sections for card in section.cards):
        card.start = start
        start += card.minutes

    sermon = Sermon(path.parent.name, path, front, sections, notes, warnings)
    refrain_card = next((c for c in sermon.cards if c.kind == "refrain"), None)
    if refrain_card:
        sermon.refrain = plain(bold_line(refrain_card) or "")
    return sermon


def marker_problems(node: Node, card: Card) -> list[str]:
    """What is wrong with a card's Ask, Cue and Tag lines, in plain words."""
    problems = []
    name = plain(node.raw)[:40]
    if card.ask and not card.ask.rstrip().endswith("?"):
        problems.append(f"the Ask: of '{name}' should end with a question mark")
    if len(plain(card.ask).split()) > MAX_ASK_WORDS:
        problems.append(f"the Ask: of '{name}' is {len(plain(card.ask).split())} words; keep it to {MAX_ASK_WORDS} or fewer")
    if len(plain(card.cue).split()) > MAX_CUE_WORDS:
        problems.append(f"the Cue: of '{name}' is {len(plain(card.cue).split())} words; keep it to {MAX_CUE_WORDS} or fewer so it reads at a glance")
    if card.cue and plain(card.cue).lower() == re.sub(r"^\w+ \d+\s*[-—:]\s*|^[A-Z]\.\s*", "", plain(node.raw)).lower():
        problems.append(f"the Cue: of '{name}' only repeats its heading")
    tag = node.meta.get("tag", "")
    if len(tag.split()) > MAX_TAG_WORDS:
        problems.append(f"the Tag: of '{name}' is {len(tag.split())} words; keep it to {MAX_TAG_WORDS}")
    for key in ("ask", "cue", "tag"):
        if "—" in node.meta.get(key, ""):
            problems.append(f"the {key.title()}: of '{name}' has an em dash; use a plain dash")
    for key in card.keys:
        words = len(plain(key).split())
        if not words:
            problems.append(f"'{name}' has an empty Key: line")
        elif words > MAX_KEY_WORDS:
            problems.append(f"the Key: '{plain(key)[:30]}...' of '{name}' is {words} words; keep it to {MAX_KEY_WORDS} or fewer")
        if "—" in key:
            problems.append(f"the Key: '{plain(key)[:30]}...' of '{name}' has an em dash; use a plain dash")
    if len(card.keys) > MAX_KEYS:
        problems.append(f"'{name}' has {len(card.keys)} Key: lines; keep it to {MAX_KEYS} or split the point")
    if card.kind not in NO_KEYS and card.words >= NEEDS_KEYS_WORDS and len(card.keys) < 2:
        problems.append(
            f"'{name}' has {card.words} words of text and {len(card.keys) or 'no'} Key: line{'' if len(card.keys) == 1 else 's'}; "
            "add 3 to 7 key points to preach it from"
        )
    return problems


def chain_text(sermon: Sermon) -> str:
    """The necessity chain as plain text: every question with its answer, in preaching order."""
    lines = [f"{plain(sermon.title)} - {sum(1 for c in sermon.cards if c.ask)} questions, {round(sermon.minutes)} min", ""]
    for section in sermon.sections:
        head = section.cards[0]
        if section.kind == "cover":
            lines.append("START")
        else:
            lines.append(f"{section.tag.upper()}  {plain(strip_emoji(head.title)).rstrip(':')}  ({round(section.minutes)} min)")
            if head.ask:
                lines += [f"  ? {plain(head.ask)}", f"  = {plain(head.cue)}"]
            lines += [f"    - {plain(key)}" for key in head.keys]
            lines += [f"    note: {plain(note)}" for note in notes_of(head)]
        for card in section.cards[1:]:
            label = card.letter or KIND_LABELS[card.kind]
            answer = plain(card.cue or bold_line(card) or "")
            if card.ask:
                lines += [f"    {label} ? {plain(card.ask)}", f"    {' ' * len(label)} = {answer}"]
            else:
                lines.append(f"    {label}: {answer}")
            lines += [f"    {' ' * len(label)}   - {plain(key)}" for key in card.keys]
            lines += [f"    {' ' * len(label)}   note: {plain(note)}" for note in notes_of(card)]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def shared_accents(sermons: list[Sermon]) -> list[str]:
    """Each sermon should have its own colour, so the index and the pages tell them apart."""
    seen: dict[str, str] = {}
    problems = []
    for sermon in sermons:
        colour = str(sermon.front.get("accent", "")).lower()
        if colour and colour in seen:
            problems.append(f"{sermon.slug} has the same accent {colour} as {seen[colour]}; pick another colour")
        seen.setdefault(colour, sermon.slug)
    return problems


def find_sermons() -> list[Sermon]:
    sermons = []
    for path in sorted(ROOT.glob("*/*.md")):
        if path.parent.name in {"theme", "site"}:
            continue
        sermon = load_sermon(path)
        if sermon:
            sermons.append(sermon)
    slugs = [s.slug for s in sermons]
    for slug in {s for s in slugs if slugs.count(s) > 1}:
        raise SystemExit(f"{slug}/ has more than one sermon with +++ front matter; keep one, the rest are drafts")
    return sermons


# ---------------------------------------------------------------- what a card holds


def bold_line(card: Card) -> str | None:
    """The Markdown of the first bold callout in the card, without its stars."""
    for line in card.body:
        stripped = line.strip()
        if stripped.startswith(">"):
            text = stripped[1:].strip()
            if re.fullmatch(r"\*\*.+\*\*", text):
                return text[2:-2]
    return None


def is_refrain(refrain: str, text: str) -> bool:
    return bool(refrain) and plain(text).replace("*", "").startswith(refrain)


def says_refrain(card: Card, refrain: str) -> bool:
    """True when the card says the refrain as a line of its own, quoted or just in bold."""
    for line in card.body:
        text = line.strip().lstrip(">").strip()
        if re.fullmatch(r"\*\*.+\*\*", text) and is_refrain(refrain, text):
            return True
    return False


def notes_of(card: Card) -> list[str]:
    """Notes to yourself in the card, shown on its face so they are seen at the right moment."""
    return [NOTE.match(line.strip()).group(1) for line in card.body if NOTE.match(line.strip())]


def split_notes(card: Card) -> tuple[list[str], list[str]]:
    """The notes that open a card, and its text without them.

    A note above the first spoken line is about the whole card, so it goes on the card's face.
    A note written after a line belongs to that line ("Last sentence:"), so it stays in the text.
    """
    lead = []
    for at, line in enumerate(card.body):
        note = NOTE.match(line.strip())
        if note:
            lead.append(note.group(1))
        elif count_words([line]):
            return lead, [kept for kept in card.body[:at] if not NOTE.match(kept.strip())] + card.body[at:]
    return lead, [line for line in card.body if not NOTE.match(line.strip())]


def unwritten(card: Card) -> bool:
    """A story or example still to be written: only notes, no words to say, so nothing to cue.

    Sections and points are never unwritten: they carry the argument and always need a cue.
    """
    return card.kind not in NEEDS_ASK and bool(notes_of(card)) and not count_words(card.body)


def refs_of(card: Card, chapter: str = "") -> list[str]:
    """Bible references for the card, short enough for chips.

    A heading like "He acknowledges the problem (verses 4–9)" becomes "2 Chronicles 29:4–9"
    when its section's **Text:** line names the chapter.
    """
    found: list[str] = []

    def add(ref: str) -> None:
        ref = ref.strip().rstrip(".,;")
        if ref and ref not in found:
            found.append(ref)

    for line in card.body:
        stripped = line.strip().lstrip(">").strip()
        meta = META_LINE.match(stripped)
        if meta and meta.group(1).lower() in {"text", "main passage"}:
            for part in re.split(r";", plain(meta.group(2))):
                add(part)
            continue
        for label, _ in LINK.findall(stripped):
            label = plain(label)
            if KANNADA.search(label) or not re.search(r"\d", label):
                continue
            add(label.split("·")[0])
        for match in re.finditer(r"\(([^()]*\d+:\d+[^()]*)\)", LINK.sub("", stripped)):
            for part in match.group(1).split(";"):
                add(plain(part))
        # A reference in bold is one the sermon points at: "**James 1:22** warns us".
        for bold in re.findall(r"\*\*(.+?)\*\*", LINK.sub("", stripped)):
            for ref in REF.findall(plain(bold)):
                add(ref)
    for ref in reversed(REF.findall(plain(card.subtitle))):
        if ref in found:
            found.remove(ref)
        found.insert(0, ref)
    verses = VERSES.search(plain(card.title))
    if verses:
        numbers = re.sub(r"^verses?\s*", "", verses.group(1)).replace(" and ", ", ")
        found.insert(0, f"{chapter}:{numbers}" if chapter else verses.group(0).strip("()"))
    return found[:4]


def chapter_of(sermon: Sermon, card: Card) -> str:
    """The chapter a section is preaching through, from its first **Text:** reference."""
    head = sermon.sections[card.section].cards[0]
    for ref in refs_of(head):
        match = re.match(r"^(.+? \d+):", ref)
        if match:
            return match.group(1)
    return ""
