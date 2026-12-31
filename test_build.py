"""Tests for sermon.py and build.py. Run with: python3 -m unittest -v"""

from __future__ import annotations

import contextlib
import io
import re
import tempfile
import textwrap
import unittest
from pathlib import Path

import build
import recording
import sermon as reader

FRONT = '+++\ntitle = "Test"\naccent = "#a0521c"\n+++\n'


def sermon_from(text: str, front: str = FRONT) -> reader.Sermon:
    folder = Path(tempfile.mkdtemp()) / "test-sermon"
    folder.mkdir()
    path = folder / "test-sermon.md"
    path.write_text(front + textwrap.dedent(text), encoding="utf-8")
    sermon = reader.load_sermon(path)
    assert sermon is not None
    return sermon


SAMPLE = """
## The Central Question

> **What does it take?**

# 🔑 Movement 1 - Seeing
*Kannada subtitle · about 6 minutes*

Tag: See
Ask: Where does it begin?
Cue: With seeing

**Text:** 2 Chronicles 29:1–11

## 📌 What happens?

### A. He decides (verses 1–3)

Ask: What comes first?
Cue: A decision

He opens the doors.

> **We can obey `without delay / ತಡಮಾಡದೆ`.**

> *"I will hasten and not delay."*\\
> ಆಲಸ್ಯಮಾಡಲಿಲ್ಲ.\\
> [Psalm 119:60 · NIV](https://www.bible.com/bible/111/PSA.119.NIV) · [KANJV-BSI](https://www.bible.com/bible/1684/PSA.119.KANJV-BSI)

## 💬 Memorable Statement

> **A closed door does not open itself.**

## ↪️ Transition

Cue: Now the inside

What is left inside?

# 🎯 Conclusion

Tag: Close
Ask: Where does it end?
Cue: With Christ

Note: Repeat the central message.

## 📋 Preacher's Notes

### Timing

Keep it short.
"""


class FrontMatter(unittest.TestCase):
    def test_drafts_without_front_matter_are_not_sermons(self):
        folder = Path(tempfile.mkdtemp()) / "draft"
        folder.mkdir()
        (folder / "draft.md").write_text("# Just a draft\n\nText.\n")
        self.assertIsNone(reader.load_sermon(folder / "draft.md"))

    def test_unclosed_front_matter_is_an_error(self):
        with self.assertRaises(ValueError):
            reader.split_front("+++\ntitle = 'x'\n# heading\n")


class Structure(unittest.TestCase):
    def setUp(self):
        self.sermon = sermon_from(SAMPLE)
        self.kinds = [c.kind for c in self.sermon.cards]

    def test_cards_follow_the_headings(self):
        self.assertEqual(
            self.kinds, ["cover", "question", "movement", "point", "memorable", "transition", "conclusion"]
        )

    def test_grouping_heading_without_text_is_not_a_card(self):
        titles = [reader.plain(c.title) for c in self.sermon.cards]
        self.assertNotIn("What happens?", titles)

    def test_markers_and_subtitle_come_off_the_body(self):
        movement = self.sermon.cards[2]
        self.assertEqual((movement.ask, movement.cue), ("Where does it begin?", "With seeing"))
        self.assertEqual(self.sermon.sections[1].tag, "See")
        self.assertTrue(movement.subtitle.startswith("Kannada subtitle"))
        self.assertFalse(any(line.startswith(("Ask:", "Cue:", "Tag:")) for line in movement.body))

    def test_points_are_lettered(self):
        self.assertEqual(self.sermon.cards[3].letter, "A")

    def test_notes_are_kept_out_of_the_cards(self):
        self.assertEqual([reader.plain(n.raw) for n in self.sermon.notes], ["Preacher's Notes", "Timing"])
        self.assertNotIn("notes", self.kinds)

    def test_a_complete_sermon_has_no_warnings(self):
        self.assertEqual(self.sermon.warnings, [])

    def test_timed_section_keeps_its_minutes(self):
        self.assertEqual(self.sermon.sections[1].minutes, 6)

    def test_card_start_times_add_up(self):
        cards = self.sermon.cards
        for before, after in zip(cards, cards[1:]):
            self.assertAlmostEqual(after.start, before.start + before.minutes)


class Lint(unittest.TestCase):
    def test_point_without_ask_or_cue_warns(self):
        sermon = sermon_from("# 🔑 Movement 1\n\nTag: One\nAsk: Why?\nCue: Because\n\n### A. A point\n\nText.\n")
        self.assertEqual(len(sermon.warnings), 2)
        self.assertIn("has no Ask: line", sermon.warnings[0])
        self.assertIn("has no Cue: line", sermon.warnings[1])

    def test_memorable_statement_is_its_own_cue(self):
        sermon = sermon_from("# 🔑 Movement 1\n\nAsk: Why?\nCue: Because\n\n## 💬 Memorable Statement\n\n> **Say this.**\n")
        self.assertEqual(sermon.warnings, [])

    def test_marker_below_the_text_warns(self):
        sermon = sermon_from("# 🔑 Movement 1\n\nAsk: Why?\n\nSome text.\n\nCue: too late\n")
        self.assertTrue(any("must sit right under its heading" in w for w in sermon.warnings))


class Length(unittest.TestCase):
    def test_known_length_stretches_the_estimates(self):
        text = "# 🔑 One\n\nAsk: a\nCue: b\n\n" + "word " * 220 + "\n\n# 🔑 Two\n\nAsk: c\nCue: d\n\n" + "word " * 110 + "\n"
        sermon = sermon_from(text, '+++\ntitle = "Test"\nlength = 30\n+++\n')
        self.assertAlmostEqual(sermon.minutes, 30)
        self.assertAlmostEqual(sermon.sections[1].minutes, 20)
        self.assertFalse(sermon.estimated)

    def test_without_length_minutes_are_estimated(self):
        sermon = sermon_from("# 🔑 One\n\nAsk: a\nCue: b\n\n" + "word " * 220 + "\n")
        self.assertAlmostEqual(sermon.minutes, 220 / reader.WORDS_PER_MINUTE)
        self.assertTrue(sermon.estimated)


class Inline(unittest.TestCase):
    def test_gloss_puts_kannada_under_the_english(self):
        out = build.inline("the `temple / ಆಲಯ` here")
        self.assertEqual(out, 'the <span class="gl"><span>temple</span><span class="gl-kn" lang="kn">ಆಲಯ</span></span> here')

    def test_punctuation_stays_with_the_gloss(self):
        out = build.inline('say, "`this is us / ನಾವು`," and')
        self.assertIn("<span>&quot;this is us,&quot;</span>", out)

    def test_code_without_kannada_stays_code(self):
        self.assertEqual(build.inline("`a / b`"), "<code>a / b</code>")

    def test_bold_can_span_a_gloss(self):
        out = build.inline("**the `temple / ಆಲಯ` stands**")
        self.assertTrue(out.startswith("<strong>the <span class=\"gl\">"))
        self.assertTrue(out.endswith("stands</strong>"))

    def test_text_is_escaped(self):
        self.assertEqual(build.inline("<b> & co"), "&lt;b&gt; &amp; co")

    def test_plain_keeps_the_english_of_a_gloss(self):
        self.assertEqual(reader.plain("**Open** `the door / ಬಾಗಿಲು` [now](x) 🔑"), "Open the door now")


class Refs(unittest.TestCase):
    def test_heading_verses_use_the_section_chapter(self):
        sermon = sermon_from(SAMPLE)
        point = sermon.cards[3]
        self.assertEqual(reader.refs_of(point, reader.chapter_of(sermon, point)), ["2 Chronicles 29:1–3", "Psalm 119:60"])

    def test_verses_are_dropped_from_the_title(self):
        sermon = sermon_from(SAMPLE)
        self.assertEqual(build.title_html(sermon.cards[3]), "He decides")


class Blocks(unittest.TestCase):
    def test_verse_with_kannada_and_links(self):
        out = build.render_body(
            [
                '> *"I will hasten."*\\',
                "> ಆಲಸ್ಯಮಾಡಲಿಲ್ಲ.\\",
                "> [Psalm 119:60 · NIV](https://x) · [KANJV-BSI](https://y)",
            ]
        )
        self.assertTrue(out.startswith('<blockquote class="verse">'))
        self.assertIn('<p class="kn" lang="kn">', out)
        self.assertIn('<p class="ref">', out)

    def test_lazy_kannada_line_joins_the_quote(self):
        out = build.render_body(['> *"Ahaz shut the doors."*', "ಆಹಾಜನು ಬಾಗಿಲುಗಳನ್ನು ಮುಚ್ಚಿದನು."])
        self.assertEqual(out.count("<blockquote"), 1)
        self.assertIn('lang="kn"', out)

    def test_bold_quote_is_a_truth(self):
        self.assertIn('class="truth"', build.render_body(["> **Main line.**"]))

    def test_note_meta_and_lists(self):
        out = build.render_body(["Note: Pause here.", "**Text:** John 3:16", "", "* one", "* two", "", "1. first"])
        self.assertIn('<p class="note">Pause here.</p>', out)
        self.assertIn('<p class="meta"><span>Text</span> John 3:16</p>', out)
        self.assertIn("<ul><li>one</li><li>two</li></ul>", out)
        self.assertIn("<ol><li>first</li></ol>", out)

    def test_each_source_line_stays_its_own_line(self):
        out = build.render_body(["It is Christmas Eve, 1914.", "Belgium, the Western Front."])
        self.assertEqual(out.count("<p>"), 2)

    def test_table(self):
        out = build.render_body(["| Part | Minutes |", "|---|---|", "| Intro | 6 |"])
        self.assertIn("<th>Part</th>", out)
        self.assertIn("<td>6</td>", out)


class Page(unittest.TestCase):
    def test_page_has_all_modes_and_no_leftover_placeholders(self):
        sermon = sermon_from(SAMPLE)
        page = build.render_page(sermon, "")
        for part in ('id="m-prepare"', 'id="m-cards"', 'id="m-glance"', 'id="data"'):
            self.assertIn(part, page)
        self.assertNotRegex(page, r"\{\{\w+\}\}")
        self.assertEqual(page.count('class="cd '), len(sermon.cards))

    def test_every_full_text_button_has_a_template(self):
        sermon = sermon_from(SAMPLE)
        page = build.render_page(sermon, "")
        templates = set(re.findall(r'<template id="ft-([^"]+)"', page))
        for card_id in re.findall(r'data-ft="([^"]+)"', page) + re.findall(r'data-ft-for="([^"]+)"', page):
            self.assertIn(card_id, templates)

    def test_bad_accent_is_refused(self):
        sermon = sermon_from(SAMPLE, FRONT.replace("#a0521c", "orange"))
        with self.assertRaises(SystemExit):
            build.accent(sermon)


OPENING = """
**Main passage:** [Matthew 25:1–13](https://x) (The Ten Virgins)

## The Central Question

> **Ready, or only looking ready?**

## The Refrain

> **He came once. He is coming again.**

Note: Use this line three times.

## Sermon Map - "Readiness Is..."

Cue: Hidden · Tested

1. **Hidden**
2. **Tested**

# 🔑 Movement 1 - Readiness Is Hidden
*about 6 minutes*

Tag: Hidden
Ask: Can you tell who is ready?
Cue: No

## 💬 Story: Six Miles

Cue: They would not walk two hours

Note: Say "six miles" slowly.

It was six miles (1 Thessalonians 5:2; 2 Peter 3:10).

## 📌 Main Truth

> **You can look ready without being ready.**

## 📌 Mistake 1: Setting a date

Ask: What is the first mistake?
Cue: Setting a date - pinning faith to a calculation

## 💬 Story: The Great Disappointment

Cue: The date failed

> **He came once. He is coming again.**

## 📋 Preacher's Notes

### Timing

| Section | Minutes |
| --- | --- |
| Movement 1 | 6 |
"""


class Opening(unittest.TestCase):
    """A sermon that opens with passages, a refrain and a map, like the Christmas one."""

    def setUp(self):
        self.sermon = sermon_from(OPENING, '+++\ntitle = "Test"\nlength = 6\n+++\n')
        self.cards = {reader.plain(c.title): c for c in self.sermon.cards}

    def test_opening_cards_have_their_own_kinds(self):
        kinds = [c.kind for c in self.sermon.cards]
        self.assertEqual(kinds[:4], ["cover", "question", "refrain", "map"])
        self.assertEqual(self.cards["Main Truth"].kind, "truth")
        self.assertEqual(self.sermon.warnings, [])

    def test_lines_above_the_first_heading_go_on_the_cover(self):
        cover = build.render_cover(self.sermon)
        self.assertIn('<span>Main passage</span>', cover)
        self.assertIn("The Ten Virgins", cover)

    def test_the_refrain_is_marked_where_it_comes_back(self):
        self.assertEqual(self.sermon.refrain, "He came once. He is coming again.")
        page = build.render_page(self.sermon, "")
        story = self.cards["Story: The Great Disappointment"]
        self.assertIn('class="truth refrain"', build.render_body(story.body, self.sermon.refrain))
        self.assertIn('<div class="cd-text ft"><blockquote class="truth refrain">', page)

    def test_a_heading_with_only_markers_is_still_a_point(self):
        mistake = self.cards["Mistake 1: Setting a date"]
        self.assertEqual((mistake.kind, mistake.letter), ("point", "A"))

    def test_notes_show_on_the_card_face(self):
        story = self.cards["Story: Six Miles"]
        self.assertEqual(reader.notes_of(story), ['Say "six miles" slowly.'])
        self.assertIn('<p class="cd-note">Say &quot;six miles&quot; slowly.</p>', build.render_cards(self.sermon))

    def test_story_title_drops_its_prefix(self):
        self.assertEqual(build.shown_title(self.cards["Story: Six Miles"]), "Six Miles")

    def test_two_references_in_one_bracket_are_two_chips(self):
        story = self.cards["Story: Six Miles"]
        self.assertEqual(reader.refs_of(story), ["1 Thessalonians 5:2", "2 Peter 3:10"])

    def test_length_equal_to_the_timed_sections_leaves_nothing_for_the_opening(self):
        self.assertAlmostEqual(self.sermon.minutes, 6)
        self.assertEqual(self.sermon.sections[0].minutes, 0)

    def test_notes_fold_is_labelled_by_its_heading(self):
        prepare = build.render_prepare(self.sermon)
        self.assertIn("<summary>Preacher&#x27;s Notes</summary>", prepare)
        self.assertNotIn("<h3>Preacher", prepare)

    def test_broken_front_matter_names_the_file(self):
        with self.assertRaises(SystemExit) as caught:
            sermon_from("# x\n", "+++\ntitle = 'it's'\n+++\n")
        self.assertIn("test-sermon.md: front matter", str(caught.exception))


class MarkerLint(unittest.TestCase):
    def warnings_for(self, markers: str) -> list[str]:
        return sermon_from(f"# 🔑 Movement 1 - Doors\n\n{markers}\n\nText.\n").warnings

    def test_good_markers_pass(self):
        self.assertEqual(self.warnings_for("Tag: Doors\nAsk: Why were they shut?\nCue: Name the sin"), [])

    def test_ask_needs_a_question_mark(self):
        self.assertIn("should end with a question mark", " ".join(self.warnings_for("Ask: Why\nCue: Because")))

    def test_long_cue_warns(self):
        cue = " ".join(["word"] * (reader.MAX_CUE_WORDS + 1))
        self.assertIn("reads at a glance", " ".join(self.warnings_for(f"Ask: Why?\nCue: {cue}")))

    def test_cue_that_repeats_the_heading_warns(self):
        self.assertIn("only repeats its heading", " ".join(self.warnings_for("Ask: Why?\nCue: Doors")))

    def test_long_tag_warns(self):
        self.assertIn("keep it to 2", " ".join(self.warnings_for("Tag: One two three\nAsk: Why?\nCue: Because")))

    def test_em_dash_warns(self):
        self.assertIn("em dash", " ".join(self.warnings_for("Ask: Why?\nCue: Because — so")))


class TestRunFixes(unittest.TestCase):
    """Gaps found by running the add-sermon skill on a raw outline."""

    def test_speech_bubble_heading_is_a_story(self):
        self.assertEqual(reader.kind_of(2, "💬 Poland's famous concert pianist"), "story")
        self.assertEqual(reader.kind_of(2, "💬 Memorable Statement"), "memorable")

    def test_trailing_colon_is_dropped_from_a_heading(self):
        sermon = sermon_from("# 🎯 Conclusion:\n\nTag: Close\nAsk: Where?\nCue: Home\n")
        self.assertEqual(build.title_html(sermon.cards[1]), "Conclusion")
        self.assertIn("CLOSE  Conclusion  (", reader.chain_text(sermon))

    def test_two_sermons_with_one_colour_are_reported(self):
        one = sermon_from("# 🔑 A\n\nAsk: a?\nCue: b\n")
        two = sermon_from("# 🔑 A\n\nAsk: a?\nCue: b\n")
        two.slug = "other-sermon"
        self.assertEqual(reader.shared_accents([one, two]), ["other-sermon has the same accent #a0521c as test-sermon; pick another colour"])

    def test_a_story_not_written_yet_needs_no_cue(self):
        sermon = sermon_from("# 🔑 A\n\nAsk: a?\nCue: b\n\n## 💬 A story to come\n\nNote: Story not written yet.\n")
        story = sermon.cards[-1]
        self.assertEqual(story.kind, "story")
        self.assertEqual(sermon.warnings, [])
        self.assertIn("Story not written yet.", build.render_cards(sermon))

    def test_heading_subtitles_reach_the_page_without_their_timing(self):
        sermon = sermon_from(
            "# 🔑 Movement 4 - Final\n*The Shut Door · about 7 minutes*\n\nTag: Final\nAsk: a?\nCue: b\n\n"
            "## 📌 A. Christ is greater\n*ಕ್ರಿಸ್ತನು ಶ್ರೇಷ್ಠನು*\n\nAsk: c?\nCue: d\n\n"
            "## ⚡ Application\n*ಅನ್ವಯ*\n\nCue: e\n"
        )
        page = build.render_cards(sermon) + build.render_prepare(sermon)
        self.assertIn('<p class="cd-sub">The Shut Door</p>', page)
        self.assertNotIn("about 7 minutes", page)
        self.assertIn('<p class="cd-sub kn" lang="kn">ಕ್ರಿಸ್ತನು ಶ್ರೇಷ್ಠನು</p>', page)
        self.assertIn('<p class="p-sub kn" lang="kn">ಕ್ರಿಸ್ತನು ಶ್ರೇಷ್ಠನು</p>', page)
        self.assertNotIn("ಅನ್ವಯ", page)  # its English heading is hidden as generic, so its translation is too
        timed = sermon_from("# 🔑 Introduction - The doors\n*About 6 minutes*\n\nTag: Doors\nAsk: a?\nCue: b\n")
        self.assertEqual(timed.cards[1].subtitle, "About 6 minutes")
        self.assertEqual(build.subtitle_html(timed.cards[1], "cd-sub"), "")

    def test_mark_highlights_render_and_are_not_counted_as_words(self):
        self.assertEqual(build.inline("a <mark>terrifying unknown</mark>"), "a <mark>terrifying unknown</mark>")
        self.assertEqual(build.inline("<b>x</b>"), "&lt;b&gt;x&lt;/b&gt;")
        self.assertEqual(reader.plain("a <mark>terrifying</mark> b"), "a terrifying b")

    def test_references_in_bold_parentheses_and_subtitles_become_chips(self):
        sermon = sermon_from(
            "# 🔑 Part 4 - The Long Path\n*Exodus 13:21–22 — \"By day the Lord went ahead\"*\n\nTag: Path\nAsk: a?\nCue: b\n\n"
            "When Joshua crossed (**Joshua 4:6-7**), and **James 1:22** warns us.\n"
        )
        self.assertEqual(reader.refs_of(sermon.cards[1]), ["Exodus 13:21–22", "Joshua 4:6-7", "James 1:22"])

    def test_numbered_point_headings_are_not_numbered_twice(self):
        sermon = sermon_from("# 🔑 Part 1\n\nTag: A\nAsk: a?\nCue: b\n\n## 1. They were leaving everything familiar.\n\nAsk: c?\nCue: d\n")
        self.assertEqual(sermon.cards[-1].letter, "A")
        self.assertEqual(build.title_html(sermon.cards[-1]), "They were leaving everything familiar")

    def test_a_refrain_said_in_bold_without_a_quote_is_marked(self):
        sermon = sermon_from(
            "# 🔑 Introduction\n\nTag: Start\nAsk: a?\nCue: b\n\n## The Refrain\n\n> **Remember what God has done.**\n\n"
            "# 🔑 Part 1\n\nTag: One\nAsk: c?\nCue: d\n\nSome text.\n**Remember what God has done.**\n"
        )
        part = sermon.cards[-1]
        self.assertIn('<blockquote class="truth refrain"><p><strong>Remember', build.render_body(part.body, sermon.refrain))
        self.assertIn('<blockquote class="truth refrain"><p><strong>Remember what God has done.', build.render_cards(sermon))
        self.assertNotIn("refrain", build.render_body(["**Something else.**"], sermon.refrain))

    def test_the_last_card_does_not_assume_a_prayer(self):
        self.assertEqual(build.next_html(None), "<b>End</b> This is the last card")

    def test_a_written_story_or_a_bare_point_still_needs_a_cue(self):
        written = sermon_from("# 🔑 A\n\nAsk: a?\nCue: b\n\n## 💬 A story\n\nNote: Slowly.\nOnce there was a man.\n")
        self.assertEqual(len(written.warnings), 1)
        self.assertIn("has no Cue", written.warnings[0])
        point = sermon_from("# 🔑 A\n\nAsk: a?\nCue: b\n\n## 📌 A point\n\nAsk: why?\nNote: Pause.\n")
        self.assertTrue(any("has no Cue" in w for w in point.warnings))


LONG_TEXT = " ".join(["word"] * reader.NEEDS_KEYS_WORDS)

KEYED = f"""
# 🔑 Movement 1 - Hidden

Tag: Hidden
Ask: Can you tell who is ready?
Cue: No

## 💬 Story: Six Miles

Cue: They would not walk two hours
Key: The `wise men / ಜ್ಞಾನಿಗಳು` follow a star
Key: Bethlehem: six miles away

Note: Say "six miles" slowly.

{LONG_TEXT}

> **They had the lamp. They had no oil.**

## ↪️ Transition

Cue: Hidden things do not stay hidden

The delay tests them.
"""


class Keys(unittest.TestCase):
    """Key points: the lines a card is preached from, shown with its text always open."""

    def setUp(self):
        self.sermon = sermon_from(KEYED)
        self.story = self.sermon.cards[2]

    def test_key_lines_come_off_the_body_in_order(self):
        self.assertEqual(self.story.keys, ["The `wise men / ಜ್ಞಾನಿಗಳು` follow a star", "Bethlehem: six miles away"])
        self.assertFalse(any(line.startswith("Key:") for line in self.story.body))
        self.assertEqual(self.sermon.warnings, [])

    def test_a_card_shows_its_question_key_points_and_text_with_nothing_to_tap(self):
        cards = build.render_cards(self.sermon)
        self.assertIn('<p class="cd-ask">Can you tell who is ready?</p>', cards)
        self.assertIn('<ul class="cd-keys"><li>The <span class="gl">', cards)
        self.assertIn("<li>Bethlehem: six miles away</li></ul>", cards)
        self.assertIn('class="cd k-story has-keys"', cards)
        self.assertIn('<blockquote class="truth"><p><strong>They had the lamp. They had no oil.</strong></p></blockquote>', cards)
        self.assertIn('<div class="cd-text ft"><div class="para"><p>The delay tests them.</p></div></div>', cards)
        self.assertNotIn("ft-btn", cards)
        self.assertNotIn("hidden></div>", cards)

    def test_a_note_above_the_text_leads_the_card_and_a_note_after_a_line_stays_there(self):
        cards = build.render_cards(sermon_from(KEYED.replace("The delay tests them.", "The delay tests them.\n\nNote: Then ask:\n\nWho is ready?")))
        self.assertIn('<p class="cd-note">Say &quot;six miles&quot; slowly.</p><ul class="cd-keys">', cards)
        self.assertEqual(cards.count("slowly."), 1)
        self.assertNotIn('<p class="cd-note">Then ask:</p>', cards)
        self.assertIn('<p>The delay tests them.</p></div><p class="note">Then ask:</p><div class="para"><p>Who is ready?</p>', cards)

    def test_prepare_reveals_the_key_points_with_the_cue(self):
        self.assertIn('<ul class="p-keys"><li>The <span class="gl">', build.render_prepare(self.sermon))

    def test_the_chain_lists_the_key_points(self):
        self.assertIn("- The wise men follow a star", reader.chain_text(self.sermon))

    def test_the_next_line_is_plain_text(self):
        gloss = sermon_from("# 🔑 A\n\nTag: A\nAsk: Is it `hidden / ಕಣ್ಣಿಗೆ ಕಾಣುವುದಿಲ್ಲ`?\nCue: b\n")
        self.assertEqual(build.next_html(gloss.cards[1]), "<b>Next</b> Is it hidden?")
        self.assertEqual(build.next_html(self.story), "<b>Next · Story</b> They would not walk two hours")

    def test_a_long_card_without_key_points_warns(self):
        bare = sermon_from(KEYED.replace("Key: The `wise men / ಜ್ಞಾನಿಗಳು` follow a star\nKey: Bethlehem: six miles away\n", ""))
        self.assertEqual(len(bare.warnings), 1)
        self.assertIn("no Key: lines", bare.warnings[0])
        one = sermon_from(KEYED.replace("Key: Bethlehem: six miles away\n", ""))
        self.assertIn("1 Key: line;", one.warnings[0])

    def test_a_short_card_or_a_scripture_needs_no_key_points(self):
        self.assertEqual(self.sermon.cards[-1].keys, [])
        verse = sermon_from(f"# 🔑 A\n\nTag: A\nAsk: a?\nCue: b\n\n## 📌 Scripture\n\nCue: The verse\n\n> {LONG_TEXT}\n")
        self.assertEqual(verse.warnings, [])

    def test_key_points_stay_short_and_few(self):
        wordy = sermon_from(KEYED.replace("Key: Bethlehem: six miles away", "Key: " + " ".join(["word"] * 13)))
        self.assertTrue(any("is 13 words" in w for w in wordy.warnings))
        many = sermon_from(KEYED.replace("Key: Bethlehem: six miles away\n", "Key: Bethlehem\n" * 8))
        self.assertTrue(any("has 9 Key: lines" in w for w in many.warnings))
        dash = sermon_from(KEYED.replace("Bethlehem: six miles away", "Bethlehem — six miles away"))
        self.assertTrue(any("em dash" in w for w in dash.warnings))

    def test_a_key_line_below_the_text_warns(self):
        late = sermon_from(KEYED.replace("The delay tests them.", "The delay tests them.\nKey: Too late"))
        self.assertTrue(any("must sit right under its heading" in w for w in late.warnings))


class Chain(unittest.TestCase):
    def test_chain_lists_questions_and_answers_in_order(self):
        text = reader.chain_text(sermon_from(SAMPLE))
        self.assertIn("SEE  Movement 1 - Seeing  (6 min)", text)
        self.assertLess(text.index("? Where does it begin?"), text.index("= With seeing"))
        self.assertLess(text.index("= With seeing"), text.index("A ? What comes first?"))
        self.assertIn("Say it: A closed door does not open itself.", text)
        self.assertIn("note: Repeat the central message.", text)


class Commands(unittest.TestCase):
    def test_new_sermon_from_the_template_builds_without_warnings(self):
        root = Path(tempfile.mkdtemp())
        original = build.ROOT
        try:
            build.ROOT = root
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build.new("test-sermon"), 0)
            with self.assertRaises(SystemExit):
                build.new("test-sermon")
            with self.assertRaises(SystemExit):
                build.new("Bad Name")
        finally:
            build.ROOT = original
        sermon = reader.load_sermon(root / "test-sermon" / "test-sermon.md")
        self.assertEqual(sermon.title, "Test sermon")
        self.assertEqual(sermon.warnings, [])

    def test_unknown_sermon_name_lists_the_known_ones(self):
        with self.assertRaises(SystemExit) as caught:
            build.pick("no-such-sermon")
        self.assertIn("hezekiah-reform", str(caught.exception))


class RealSermons(unittest.TestCase):
    """Every sermon with front matter in this folder must build cleanly."""

    def test_sermons_have_no_warnings(self):
        sermons = reader.find_sermons()
        self.assertTrue(sermons)
        for sermon in sermons:
            with self.subTest(sermon=sermon.slug):
                self.assertEqual(sermon.warnings, [])
                self.assertEqual(sermon.cards[0].kind, "cover")
                for card in sermon.cards[1:]:
                    self.assertTrue(card.cue or build.truth_of(card), card.id)


class Recording(unittest.TestCase):
    """The silence finder behind recording.py, on made-up loudness."""

    LOUD, QUIET = -22.0, -50.0

    def values(self, *parts: tuple[float, float]) -> list[float]:
        return [level for seconds, level in parts for _ in range(round(seconds / recording.HOP))]

    def test_finds_a_pause_and_ignores_a_short_one(self):
        v = self.values((5, self.LOUD), (1.5, self.QUIET), (5, self.LOUD), (3, self.QUIET), (5, self.LOUD))
        gaps = recording.find_gaps(v)
        self.assertEqual(len(gaps), 1)
        self.assertAlmostEqual(gaps[0][0], 11.5, places=1)
        self.assertAlmostEqual(gaps[0][1] - gaps[0][0], 3.0, places=1)

    def test_a_cough_does_not_end_a_silence(self):
        v = self.values((5, self.LOUD), (2, self.QUIET), (0.2, self.LOUD), (2, self.QUIET), (5, self.LOUD))
        gaps = recording.find_gaps(v)
        self.assertEqual(len(gaps), 1)
        self.assertGreater(gaps[0][1] - gaps[0][0], 4.0)

    def test_close_pauses_become_one_stop(self):
        stops = recording.join_gaps([(10.0, 13.0), (14.0, 19.0), (40.0, 43.0)])
        self.assertEqual(stops, [(10.0, 19.0, 2), (40.0, 43.0, 1)])

    def test_plan_lists_sections_with_their_start(self):
        sermon = sermon_from(
            "# 🔑 Movement 1\n\nTag: One\nAsk: Why?\nCue: Because\nTime: 5 min\n\n"
            "# 🔑 Movement 2\n\nTag: Two\nAsk: Then?\nCue: So\nTime: 7 min\n"
        )
        rows = recording.plan_rows(sermon)
        self.assertEqual([round(r[1]) for r in rows], [0, 300])
        self.assertEqual([round(r[2]) for r in rows], [5, 7])


if __name__ == "__main__":
    unittest.main()
