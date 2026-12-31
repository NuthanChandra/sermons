# Writing a sermon's chain

These are the rules for the judgment calls in add-sermon.
The format itself (front matter, headings, marker lines) is in the README next to `build.py`.

The page serves one preacher in two situations.
Before Sunday, Prepare shows each forcing question with its answer hidden, so the preacher can work out the sermon in their own words.
In the pulpit, Cards and Glance show the cues and the key points on a phone lying flat about 45 cm away, so they never lose their place.
They have panicked in the pulpit before, skipped points and been unable to read dense text quickly.
On 25 December 2026 they preached from cues alone: a one-line cue was about ten seconds of speech, every story that needed names and dates was dropped, and a 45 minute sermon ended in 29.
A cue names a point, but it is the key points under it that let the preacher explain it.
Every rule below serves those two situations.

## Shape

1. **Front matter.** Put `title`, `passage`, `accent` and `length` at the top between `+++` lines, and `subtitle` when there is one.
   - Take the title from the sermon's own `#` title line, then delete that line, along with a label such as "Sermon Title:". If there is no title, use the sermon's main image or phrase and say in step 7 that you chose it.
   - A title longer than about eight words is too big for the cover. Use a short form made only of its own words as `title`, put the full line in `subtitle`, and list both in step 7.
   - `subtitle` is the sermon's own subtitle. If it has none, use its central message or refrain word for word, or leave `subtitle` out. Say which in step 7.
   - `passage` is the main passage only, for the index.
   - `accent` is a colour that suits the sermon and differs from the other sermons' colours. `python3 build.py check` warns when two sermons share one. Use a mid-dark colour that white text can sit on, written like `#a0521c`.
   - `length` is the minutes it will be preached. Take it from the sermon if it says, otherwise use 45 and say so.
   - `supporting` (other passages, shown on the cover) and `date` (when it is or was preached) are optional. Add them only when the sermon states them.
   - Delete a `**Length:**` line once `length` holds it. Leave the other lines above the first heading: they become the cover.
2. **Headings.** The tool reads the headings, so check that they describe the sermon:
   - Every section is a `#` heading, and every point inside it a `##` or `###` heading. Changing a heading's level to get there is allowed; list it in step 7.
   - The Christ climax heading starts with `✝️` and the conclusion with `🎯`: add them where missing, so every sermon marks its two most important sections the same way.
   - Other emoji: the kinds in the README come from the emoji and words. Add one only where the kind would otherwise be wrong, for example `💬` before a story heading that lacks it.
   - Do not reword headings. A trailing colon or full stop, and numbering such as `1.` on a point, are fine: the page drops them.
   - **Promoting lines to headings.** In any sermon, a line that stands on its own and names a section or a point (a bold line such as `**1. They were leaving everything familiar.**`, or a plain line in a raw outline like `endurance` before it was shaped) may become a heading, with its words kept exactly and the bold removed. Without this, a whole section would be one card. Add a new heading only when it just names a kind of card, such as `# Introduction`, `## 📌 Scripture` or `## 📋 Preacher's Notes`. List every promoted and added heading in step 7.
   - **The refrain.** If the sermon repeats one line as its refrain (three times or more) and has no `## The Refrain` heading, you may add `## The Refrain` in the introduction, holding that line word for word as `> **...**`. The page then marks the line in gold wherever it comes back. List it in step 7.
   - **Missing pieces.** If there is no central question, no Christ climax or no conclusion, do not write one. Say so in step 7 so the preacher can decide.
3. **Directions become notes.** A line that tells the preacher what to do rather than what to say starts with `Note:`. Examples:
   - "Then ask:", "Pause.", "Read Matthew 25:1–13.", "Repeat the central message one final time:", "Speak quietly to three groups of people."
   - Meta comments written about the sermon, such as "This keeps the sermon from ending with 'Be more like Hezekiah'".

   A direction that introduces words read aloud, such as `Read **Exodus 13:14**: *"In days to come..."*`, stays as it is: the verse is said, and the reference shows as a chip.
   A line that is said aloud but also implies an action ("Ask the congregation: who here has ever...?") stays as it is. Add a short `Note:` before it for the action ("Note: Ask for a show of hands.").
   When you are not sure whether a line is said aloud, leave it as it is and list it in step 7.
4. **Sources and links** (URLs, "taken from", book titles the preacher will not read out) move into the `📋 Preacher's Notes` section, created at the end if there is none. Left at the top they would land on the cover.
5. **A story or example with no text yet** keeps its heading. Add `Note: Story not written yet.` under it and no Cue, because a cue would invent the story. List it in step 7.
6. **Old gloss forms.** A Kannada gloss written as `word(ಕನ್ನಡ)` or `word (ಕನ್ನಡ)` becomes `` `word / ಕನ್ನಡ` ``, with the same two words. A heading that is wholly a Kannada translation of the English heading above it may move into the italic subtitle line. These are form-only changes: list them in step 7.
   Highlights written as `<mark>...</mark>` stay as they are: the page shows them highlighted.
7. **Nothing else changes.** Never edit the sermon's sentences, verses, stories or the words of its Kannada glosses. Never add em dashes; leave the ones already in headings. Formatting slips you notice, such as a stray bullet, stay as they are and are listed in step 7.

## The chain

A necessity chain is a sequence in which each answer forces the next question.
If the preacher can answer one question, the next one follows on its own, so the order of the sermon can be worked out again rather than remembered.
The chain has two levels: the sections from introduction to conclusion, and the points inside each section.

### Ask: the forcing question

Every section and every point (`📌` or plain `##`/`###` headings that carry an argument) gets an `Ask:`.
Stories, examples and Scripture cards usually take only a Cue.
Give one an Ask too when it carries a step of the argument on its own, so that the next point would not follow without it.

- Start from the answer just before it. For a section, that is the previous section's cue. For the first point in a section, it is the section's own cue.
- Often the best shape is a short premise from that answer, then the question: "The doors are open. But why were they shut in the first place?"
- It must be a real question that this point answers. Avoid questions that could be asked anywhere, like "What does this teach us?"
- It ends with a question mark, stays under 30 words, and uses the sermon's own images (doors, lamps, oil, the shut door).
- The first section's Ask comes out of the central question or the hook.

### Cue: the line to glance at

Every card gets a `Cue:`, except the central question, the refrain, a `📌 Main Truth` and a `💬 Memorable Statement`: their bold line is said word for word, so it is their cue.

- At most 15 words, and better under 12. It is read in under two seconds from 45 cm away.
- Use the sermon's own words and images where you can, so it triggers what was prepared.
- A plain dash separates the claim from its proof: "Someone decides - Hezekiah opens the doors in the first month".
- It answers its Ask. Read them as a pair.
- It must not just repeat the heading.
- Leave Bible references out unless the reference itself is the point. The page shows a card's references as chips when they are in a `**Text:**` line, in bold, in brackets, or in the heading's italic subtitle.

What a cue says depends on the card:

| Card | Its cue says |
|---|---|
| Section | The answer the whole section gives |
| Point | The answer this point gives, with the proof from the text |
| Story | The punchline, and why the story is here: "The experts knew the address and would not walk two hours" |
| Everyday example | The contrast in a phrase: "Two men in the same pew - the difference shows on Monday" |
| Scripture | What the verse says, in a few words |
| Application | The questions squeezed into one line |
| Transition | The bridge into what comes next |
| Invitation, prayer | Who is being spoken to, or what happens in order |
| Sermon map | The ladder: "Hidden · Tested · Personal · Final" |

### Key: the points to preach from

A cue is too little to preach from and the full text is too much to read while preaching, so a card with real content gets `Key:` lines between the two.
They sit right under the `Cue:` line, one key point per line, and show on the card as a short list above the text.
`python3 build.py check` warns when a card with 80 or more words of text has fewer than two.
Short cards need none, and neither do cards that are read out as they are: the central question, the refrain, a main truth, a memorable statement and a scripture.

- Each line is what the preacher glances at to speak the next 20 to 40 seconds: a name, a date, a number, a place, the turn of the story, the reason, the punch line.
- Fragments, not sentences, of 12 words or fewer. A glossed phrase counts as its English words.
- 3 to 7 lines to a card, never more than 8. Together they cover the card from start to end in order, so someone who knows the sermon could preach the card from them alone.
- Use only what the text under that heading says. Never add a fact, an interpretation or an application. Keep every proper name, date and number the text gives, because those are what get forgotten.
- Do not repeat the cue, and do not copy the bold main line or a verse: those are shown in full below. A verse gets at most a pointer: `Luke 2:37 - never left the temple, fasting and praying`.
- When a key point uses a phrase that has Kannada under it in that card's text, copy the gloss exactly: `` Bethlehem: `six miles / ಆರು ಮೈಲಿ` away, a two-hour walk ``. Never write Kannada of your own.
- A moment the preacher must not miss can be a key point of its own: `Ask: what happened on December 26? Wait`, `Say the refrain`.
- Plain dashes only.

For a story the lines are its beats: who and when, what happened in order, the turn, the line that lands it.
For a point they are the steps of the argument and the proof from the text.
For an example they are the two sides of the contrast and the line that names it.
For a prayer or an invitation they are the things said, in order.

### Tag: the section's short name

Every section gets a `Tag:` of one word, two at most, shown on the strip of sections in Cards and in Glance.
If the sermon has a ladder (Hidden, Tested, Personal, Final), the movement tags are the ladder's words.
The ladder the sermon states wins over a heading's wording; if a heading does not fit its rung, keep both and list the mismatch in step 7.

### Delivery notes on the right card

The preacher's notes often say what to do at one moment: "say 'six miles' slowly", "if you run long, shorten the Millerite story first", "read 'And the door was shut' slowly, then pause".
Put each one as a `Note:` line in the card it is about, and choose the place on purpose.
A note about the whole card ("say 'six miles' slowly", "running long? shorten this story first") goes under the marker lines, above the first spoken line: Cards shows it at the top of the card, above the key points, so it is seen before the point starts.
A note about one line ("Wait a few seconds.", "Last sentence:") goes right after or right before that line: Cards keeps it there in the text.
A card is preached from its key points, so a note in the text can be missed: when the moment matters, also name it in a Key line ("Ask: what happened on December 26? Wait").
Leave the preacher's notes themselves unchanged.
If the sermon asks for something to be repeated at every transition (a ladder, a refrain), add a `Note:` to each transition saying exactly what to say there.

## Refreshing a sermon

When the sermon already has its chain and its text has changed:

1. Find what changed. Use `git diff -- NAME/NAME.md` if it is in git; otherwise ask what changed.
2. Lines the preacher wrote or rewrote are theirs. Keep them exactly, even when you would phrase them differently.
3. Draft markers only for new sections and points, and check the links on either side of a change still follow.
4. Where an existing cue or key point no longer matches the changed text, do not rewrite it. List it in step 7 with a suggested replacement.
5. A card that has grown past 80 words and has no key points gets them drafted, like a new card.

## Good and weak, side by side

| Weak | Better | Why |
|---|---|---|
| Ask: What does Hezekiah do next? | Ask: The doors are open. But why were they shut in the first place? | The better one is forced by the previous answer and names the problem. |
| Cue: Hezekiah acknowledges the spiritual problem in verses 4–9 and confesses | Cue: Name the sin - "this is what we have become" | Shorter, in the sermon's own words, and something to say. |
| Cue: Story about Harry Truman | Cue: Harry Truman heard every warning and was sure it would not happen to him | Says why the story is in the sermon. |
| Ask: What is the application? | (no Ask) Cue: Which habits, attitudes or compromises are still inside? | Applications carry a cue, not a question in the chain. |
| Key: He was a preacher who studied prophecy and became convinced about the date | Key: William Miller, American farmer and Baptist preacher, 1830s - studied Daniel | The better one holds the name, the decade and the book: the things that vanish under pressure. |
| Key: Readiness is hidden and cannot be seen from outside | Key: At 8 o'clock you could not tell them apart | The weak one repeats the cue. The better one is the next thing to say. |
