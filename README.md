# Sermons

Each sermon is one Markdown file, and one command turns it into a phone page for preparing and preaching.

```bash
python3 build.py
```

That writes `site/<sermon>/index.html` for every sermon plus `site/index.html` listing them.
Each page is one self-contained file with the fonts built in, so it works offline and can be sent to a phone as is.

| Command | What it does |
|---|---|
| `python3 build.py` | Build every page. Add `--strict` to stop on any warning. |
| `python3 build.py check [NAME]` | Lint every sermon, or just the one in folder `NAME`. |
| `python3 build.py chain [NAME]` | Print the necessity chain: every question with its answer, in order. The quickest way to review a sermon. |
| `python3 build.py new NAME` | Start `NAME/NAME.md` from [theme/template.md](theme/template.md), with every convention in place. |
| `python3 -m unittest -v` | Run the tests. |

`sermon.py` reads and lints a sermon, and `build.py` renders the pages.
Only the Python standard library is used (Python 3.11 or newer).

## Publishing

Every push to `main` runs the tests and `python3 build.py --strict`, then publishes `site/` to https://nuthanchandra.github.io/sermons/.
A warning in any sermon stops the publish, so a broken page never goes live.
Only files with `+++` front matter become pages; drafts stay in the repository without a page.

## Add a sermon with Claude Code

Give Claude Code a finished sermon and it makes the page.
The skill for it lives in [.claude/skills/add-sermon/](.claude/skills/add-sermon/SKILL.md):

```text
/add-sermon endurance
/add-sermon ~/Downloads/new-sermon.md
```

Saying it in words works too: "make the page for the endurance sermon".

What happens, in order:

1. The sermon is found or copied into its own folder, and an untracked original is saved first.
2. Front matter goes on top, the title moves into it, and directions like "Pause." become `Note:` lines. The sermon's own sentences are not touched.
3. Claude drafts the necessity chain, following the rules in [chain.md](.claude/skills/add-sermon/chain.md): a `Tag:`, `Ask:` and `Cue:` for every section, an `Ask:` and `Cue:` for every point, a `Cue:` for every story, example and transition, and `Key:` lines for every card long enough to need them. Delivery notes from the preacher's notes go on the cards they are about.
4. `check` and `chain` run until there are no warnings and every link follows from the one before.
5. A second reader that did not write the chain checks every link and reports weak ones.
6. The page is built and shown, with the chain and every changed line listed, and nothing is final until you say so.

Run it again after editing a sermon and it refreshes the chain: it fills in new points and flags cues that no longer match, but never rewrites a cue or question you wrote yourself.
Nothing is committed or pushed unless you ask.

## Review a recording of a sermon you preached

```text
/review-recording ~/Downloads/sunday.mp3 hezekiah-reform
```

The skill in [.claude/skills/review-recording/](.claude/skills/review-recording/SKILL.md) measures the recording with `recording.py`:

```bash
python3 recording.py analyze sunday.mp3 hezekiah-reform --out "$TMPDIR/review"
```

It prints every silence of two seconds or more, with the long stops marked, next to the plan's section times, and writes a rough English transcript when whisper.cpp and its models are installed (`~/.cache/sermons/whisper/`).
Claude then builds the timeline, finds what was never said, asks you what happened at the worst stops and turns your answers into changes to the cards.

## The three modes

| Mode | When | What it does |
|---|---|---|
| Prepare | Before Sunday | Each section and point starts as a forcing question. Explain the answer to yourself, tap **Reveal** to check it against the cue, then **Full text** to read the sermon text. Mark it **Got it** or **Shaky**, and filter to the shaky ones next time. |
| Cards | Preaching, prepared | One column of cards with nothing to open: each card shows its forcing question, the cue, the key points, then the sermon's own text with the main lines and verses at full size. **Next** brings the following card to the top, and scrolling past what you already said works just the same. The strip of section names on top jumps to any section in one tap, and the bottom shows what comes next. Start the timer on the first card to see whether you are early or late against the plan; a section with a point you passed over gets a red dot. |
| Glance | Preaching, on the spot | The whole outline with the section you are in pinned at the top. Tap any line to open its full text. |

All three share your place, so switching mode keeps you on the same point.
Whatever you last tapped in one mode is the point the others open at and highlight.
Swipe left anywhere to move to the mode on the right (Prepare, then Cards, then Glance), and swipe right to come back.
In Cards a sideways swipe changes mode, not card: scroll or use **Next** to move through the cards.
The card at the top of the screen is the one you are on, and it counts as preached once it has stayed there for a moment.
The screen stays on in Cards and Glance.
**Aa** holds text size, Kannada under words on or off, dark colours, and the timer reset.
Everything is remembered on that device only.

## Writing a sermon for it

A file becomes a sermon when it starts with front matter between `+++` lines.
Files without it, such as drafts, are ignored.
Keep one sermon file per folder; the folder name is the page's address.

```toml
+++
title = "Hezekiah's Reform"
subtitle = "When the doors were shut"
passage = "2 Chronicles 29"
supporting = "John 2:19–21 · Hebrews 10:1–14"
accent = "#a0521c"   # the sermon's colour
length = 45          # optional: minutes when preached
date = "2026-12-14"  # optional: sorts the index
+++
```

The headings make the cards:

- Lines above the first heading, like `**Main passage:** ...`, go on the cover.
- `##` headings before the first `#` heading open the sermon: `The Central Question`, `The Refrain` and `Sermon Map`.
- `#` headings are sections: introduction, each movement, the Christ climax (`✝️`) and the conclusion (`🎯`).
- `##` and `###` headings with text under them are points. A heading with no text of its own, like `## 📌 What happens?`, only groups the points below it.
  A heading with only `Ask:` and `Cue:` lines under it, like `## 📌 Mistake 1: Setting a date` before its story, is still a point.
- The emoji and words in a heading set its kind and colour: `💬 Story`, `💬 Memorable Statement`, `📌 Main Truth`, `📌 Scripture`, `⚡ Application`, `🏠 Everyday Example`, `↪️ Transition`, `Invitation`, `Closing Prayer`.
- `## 📋 Preacher's Notes` and everything under it stays out of the cards and shows at the end of Prepare.

Right under a heading, and its italic subtitle if it has one, these lines drive the page:

```text
Tag: Recognise
Ask: The doors are open. But why were they shut in the first place?
Cue: Name the sin - "this is what we have become"
Key: Doors open - he gathers the `priests and Levites / ಯಾಜಕರು ಮತ್ತು ಲೇವಿಯರು`
Key: Verses 6 and 7 - "Our parents were unfaithful"
Key: He names it openly - why the Lord was angry
Time: 8 min
```

- `Ask:` is the forcing question of the necessity chain: what the previous answer forces you to ask next. Every section and point needs one.
- `Cue:` is the one line to glance at while preaching. It is also the answer that Reveal shows. Every card needs one, except the central question, the refrain, a main truth and a memorable statement, whose bold line is said word for word.
  A story or example that is not written yet needs no cue either: give it only a line like `Note: Story not written yet.`
- `Key:` lines are the key points you preach the card from, one per line and in order: a name, a date, a number, the turn of the story, the punch line.
  They are fragments of 12 words or fewer, 3 to 7 to a card, and they use only what the text under the heading says.
  A phrase that has Kannada under it in the text keeps it in the key point.
  A cue names the point, and the key points are what let you explain it, so every card with 80 or more words of text needs at least two.
  Short cards, and cards that are read out as they are (the central question, the refrain, a main truth, a memorable statement, a scripture), need none.
- `Tag:` is a short name for a section, shown on the progress bar.
- `Time:` sets a section's minutes. Without it, minutes come from `about 6 minutes` in the section's subtitle, or are estimated from its length and scaled to `length`.

The italic subtitle itself shows under the heading in Prepare and Cards, without its timing.
A subtitle in Kannada hides with the Kannada switch, and a generic heading such as `⚡ Application` shows neither.

In the text:

- `` `restored / ಪುನಃಸ್ಥಾಪಿತ` `` puts the Kannada under the English word.
- `> **A bold quote**` is a main line. The first one in a point shows on its card.
- A quote with a Kannada line and Bible links becomes a verse card.
- `<mark>terrifying unknown</mark>` is highlighted in the sermon's colour.
- The refrain's bold line is marked **Refrain** in gold wherever it comes back, as a quote or as a bold line of its own, so you can see each place you planned to say it.
- `Note: Pause here.` is a note to yourself, styled so you never read it out.
  Where you put it decides where it shows in Cards.
  A note under the marker lines, above the card's first spoken line, is about the whole card: it shows at the top, above the key points, so a reminder like `Note: Say "six miles" slowly.` or `Note: Running long? Shorten this story first.` is in front of you before the point starts.
  A note written after a line belongs to that line (`Note: Last sentence:`), so it stays right there in the text.
  Glance has no text, so it lists every note of the card.
- `**Text:** 2 Chronicles 29:1–11` names a section's passage. A point heading ending in `(verses 4–9)` then shows `2 Chronicles 29:4–9`.
- Bible references also show as chips when they are in bold (`**James 1:22** warns us`), in brackets, or in the heading's subtitle.
