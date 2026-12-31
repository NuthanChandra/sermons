---
name: add-sermon
description: Turn a written sermon into its phone page for preparing and preaching. Adds the front matter, drafts the necessity chain (a forcing question and a glanceable cue for every section and point, and the key points each longer card is preached from), turns directions into notes, has a fresh reader check the chain, builds the page and shows it for review. Also refreshes a sermon whose text changed. Use when the user has a sermon in Markdown, pasted text or a draft and wants it ready to preach from, or says a sermon's page, cues, key points or chain need updating.
argument-hint: <sermon file, folder name, or nothing to paste text>
---

# Add a sermon

Sermon to add: $ARGUMENTS

The sermons folder is the one that holds `build.py`, three levels above this file (`${CLAUDE_SKILL_DIR}/../../..`).
Run every command below from that folder.

`build.py` does everything mechanical: reading the sermon, linting it, printing the chain and building the page.
Your part is the judgment, and the rules for it are in [chain.md](chain.md).
Read that file before you write a single `Ask:`, `Cue:` or `Key:` line.

Work through the steps in order.
Do not skip the independent check in step 5 or the review in step 7: they are why this skill exists.

## 1. Find the sermon

- **A folder name** that is already here: use the `.md` in it that has `+++` front matter. If none has front matter and there are several files, ask which one is the sermon to preach. The others are drafts and stay as they are.
- **A loose file at the top of this folder** (like `signs.md`): make a folder named after the file (`signs/signs.md`) and move the file into it, with `git mv` if git tracks it. Keep the file's own name unless it is unclear, and then say in step 7 what you chose.
- **A file somewhere else**: copy it to `NAME/NAME.md` here, where NAME is a few lowercase words of the sermon's subject joined by hyphens (`hezekiah-reform`). Leave the original where it is.
- **Pasted text, or nothing**: ask for the text if there is none, then write it to `NAME/NAME.md`.
- **No sermon written yet**: this skill does not write sermons. Offer `python3 build.py new NAME`, which starts a file from `theme/template.md` with every convention in place, and stop.

Before you edit, copy the file to your scratchpad directory (or `$TMPDIR` if you have none) as `NAME.orig.md`, even when it is in git, so the original can be compared or restored.
Say where the copy is in step 7.

If the file already has front matter and `Ask:`/`Cue:` lines, this is a **refresh**: follow "Refreshing a sermon" in chain.md instead of drafting from scratch.

## 2. Read

1. Read chain.md.
2. Read the whole sermon, including the preacher's notes. You cannot draft a chain from a skim.
3. Run `python3 build.py chain hezekiah-reform` and `python3 build.py chain christmas-second-coming` to see two finished chains: how short the cues are, how each question picks up the answer before it, and how the key points under a card (the `-` lines) carry its names, dates and turns.
4. If the sermon is a raw outline with few headings, also look at `endurance/endurance.md`: it started as one, and shows which lines became headings.

## 3. Shape the file

Follow "Shape" in chain.md: front matter, the title out of the body, headings the tool understands, and directions turned into `Note:` lines.
Change the wording of the sermon itself only where chain.md says so.

## 4. Draft the chain

Follow "The chain" in chain.md.
Write every `Tag:`, `Ask:` and `Cue:` line, then the `Key:` lines for every card that needs them, then place the delivery notes.
Then run:

```bash
python3 build.py check NAME
python3 build.py chain NAME
```

Fix every warning.
Read the printed chain from top to bottom as if you had never seen the sermon.
Each `?` should follow from the `=` above it, and each `=` should answer its `?` in words the preacher could say.
Rewrite any link that does not.
Then read each card's `-` lines without the sermon open: could you tell that story or make that point from them alone, with its names, dates and numbers?
Rewrite any list that could not carry its card.

## 5. Independent check of the chain

Start a fresh subagent with the Agent tool and give it only this, with the paths filled in:

> You are checking the necessity chain of a sermon, independently of whoever wrote it.
> Work in the folder SERMONS_FOLDER.
> Read SKILL_FOLDER/chain.md, then the sermon NAME/NAME.md in full, and the original it was made from, BACKUP_PATH, to compare the wording.
> Run `python3 build.py chain NAME` to print the chain.
> Report, for each link, only the ones with a problem:
> - an Ask that does not follow from the answer just before it, or that could be asked anywhere in the sermon;
> - a Cue that the sermon text does not support, or that answers a different question from its Ask;
> - a Cue a preacher could not take in at a glance;
> - a story, example or transition whose Cue does not say why it is there;
> - a Key point (the `-` lines under a card) that states something the text under its heading does not say, leaves out a name, date or number the text gives, only repeats the Cue, or carries Kannada that is not in that card's text; and a card whose Key points do not cover it from start to end;
> - a direction to the preacher still written as words to say, or a delivery note in the preacher's notes that belongs on a card;
> - any change to the sermon's own wording other than those chain.md allows.
> Quote the line, say what is wrong in one sentence, and suggest a fix. Do not edit any file.

Do not tell it which links you were unsure about.
If you cannot start a subagent, do the check yourself from chain.md and the printed chain alone, and say in step 7 that the check was not independent.

## 6. Settle the findings

For each finding, look at the sermon text and decide.
Fix the ones that hold.
For the ones you reject, keep a one-line reason for step 7.
Run `python3 build.py check NAME` again until it reports no warnings.

## 7. Build, show and wait

```bash
python3 build.py --strict
python3 -m unittest
```

The build rewrites `site/` for every sermon, not only this one; that is expected, and `site/` is generated, so it is never edited by hand.
Show the page at phone size if you can run a local preview (serve `site/` and open `/NAME/`).
Check that the cover, a movement card and a story card in Cards (its key points, then its text), and Glance look right, in light and dark.

Then tell the user, briefly:
- how many cards and questions the sermon has, and its length;
- the chain: paste `python3 build.py chain NAME`, or for a long sermon the section lines and their questions;
- every line of sermon text you changed: titles moved, headings promoted or added, directions turned into notes, delivery notes placed, sources moved, glosses converted;
- anything you were unsure was a direction, stories with no text, a missing central question, Christ climax or conclusion, and any ladder mismatch;
- formatting slips you noticed and left, such as a stray bullet;
- where the backup of the original is;
- the checker's findings you rejected, and why;
- that the cues, questions and key points are drafts to rewrite in their own words.

Then ask whether it is ready, and stop until they answer.
If they rewrite a cue, question or key point, keep their words exactly. Only run the check again and mention a lint warning their wording causes.

## 8. Finish

When they are happy, run step 7's two commands once more.
Do not commit or push unless they ask: once this folder publishes on push, a push makes the sermon public.
