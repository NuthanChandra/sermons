---
name: review-recording
description: Review a recording of a sermon being preached from its phone page. Measures the silences and the time each section really took against the plan, finds the stories and points that were never said, asks the preacher what happened at the worst stops, and turns the answers into changes to the cards. Use when the user attaches or names a recording of a sermon they preached, says they paused, panicked or ran out of time, or asks what to improve in a sermon's page after preaching it.
argument-hint: <recording file> [sermon folder]
---

# Review a recording

Recording and sermon: $ARGUMENTS

The sermons folder is the one that holds `build.py`, three levels above this file (`${CLAUDE_SKILL_DIR}/../../..`).
Run every command below from that folder.

A pause in a recording is a symptom.
The preacher usually cannot say what caused it, so the job is to find the stops, find what was on the card at each one, and ask until the cause is clear.
Fix the cause in the page or the cards, not in the preacher.

## 1. Find the sermon and measure

If no sermon folder is given, ask which one was preached.
Then run:

```bash
python3 recording.py analyze "RECORDING" SERMON_FOLDER --out "$TMPDIR/review"
```

It prints the length, every stop (silences of two seconds or more, joined when close together, with `L` on those of eight seconds or more), the plan with each section's start if kept to time, and writes a rough transcript to `transcript.srt` in the output folder.
Without the sermon folder it prints only the recording's side.

Things to know about the transcript:

- It needs whisper.cpp (`brew install whisper-cpp`), ffmpeg, and the models `ggml-large-v3.bin` and `ggml-silero-v5.1.2.bin` in `~/.cache/sermons/whisper/`. They are about 3 GB and are not in git. If they are missing, download them from the whisper.cpp models on Hugging Face (outside the sandbox) or run with `--no-transcript`, and say the review is by silences and timing only.
- Inside the sandbox the GPU fails, so run the command outside it, or add `--cpu` (slow).
- The default language is Kannada with translation to English (`-l kn -tr`), the only setting that worked on a Kannada sermon. The English is rough and invents sentences where the audio is unclear or in a reading. Use it to locate things by names, numbers and verse references, never as a record of what was said, and never quote it to the preacher as their words.
- A passage read by someone else (a scripture reading, a prayer) shows as a stretch of different speech. Note it, and do not count it as the preacher's time.

## 2. Build the timeline

Read the sermon's cards (`python3 build.py chain NAME`) and the transcript together.
For each section, find where the preacher really started it: the first anchor from its text (a name, a number, the refrain, a verse) that the transcript shows.
Write a table: section, planned start and minutes, actual start and minutes, difference.
Say where a boundary is a guess.

Then list, from the cards' own anchors, what was never said: stories, examples, the climax, the invitation, the closing prayer, the refrain's return.
Be careful with this list. A poor transcript misses things that were said, so call an item "not found" and keep "never said" for items whose anchors are clearly absent where they should be.

Then place each stop on the timeline: which section, and which card, was on the screen.
Stops that sit at section boundaries mean the preacher could not see what came next.
A stop inside a story means the story's names or turns were missing.
A stop before a verse means they were finding it.
Count how many cards had so little text that they gave under 25 seconds of speech: the preacher cannot be kept moving by cards like that.

## 3. Ask what happened

Do not guess the cause.
Use AskUserQuestion with up to four questions, each with four options and a recommended first one, built from what you found:

- the worst stops, and what they were doing (looking for the next point, for a verse, for a word, deciding what to skip);
- why cards or whole pieces were skipped;
- how the page was used (which tab, which toggles, whether the screen was in reach);
- whether time was the issue.

Before you ask the user a question about their preferences, check the `nuthan` skill and the memory notes: a rule they have already given is not asked again.
Quote the stops and times in the question, so they can answer from memory.
Their free-text answers usually say more than the option they picked. Read them closely.

## 4. Decide the change

Name the diagnosis in one sentence, in the preacher's terms.
Then choose between page changes (`theme/`, `build.py`) and card changes (the sermon file).
When there is a real design choice, offer two or three options with a recommendation, and let the user pick.

Card changes follow `.claude/skills/add-sermon/chain.md`, and a sermon that needs new cues, key points or notes goes through the add-sermon skill's refresh steps, including the independent check.
Page changes need a phone-size preview in dark and light with Kannada on and off.
Keep what the preacher said worked.

## 5. Report

Tell the user, briefly:

- the timeline table and the stops that mattered, with the caveat about the transcript;
- the diagnosis, in their words;
- what you changed, or propose to change, and what you left alone;
- anything the recording could not show.

Keep the recording, the transcript and the models out of git.
Do not commit or push unless asked.
When the recording is of a new sermon, add one line to chain.md's opening paragraph about what the preacher learned, only if it changes a rule.
