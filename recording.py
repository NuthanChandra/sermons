#!/usr/bin/env python3
"""Measure a recording of a sermon being preached against the sermon's plan.

    python3 recording.py analyze RECORDING.mp3 SERMON_FOLDER [--out DIR]

It does the mechanical half of a review and prints it:

- the length of the recording and every silence of two seconds or more, with the long ones
  (eight seconds or more) marked, because those are where the preacher stopped to find the next
  thing to say;
- the plan: each section's planned minutes and where it would start if the preacher kept to time;
- a rough English transcript with timestamps, when whisper.cpp and a model are installed.

Deciding what the silences mean, and where each section really began, is judgment: see
.claude/skills/review-recording/SKILL.md.
Standard library only; ffmpeg and whisper-cli are used when present.
"""

from __future__ import annotations

import argparse
import array
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import sermon as reader

QUIET_DB = -33.0  # a hop quieter than this counts as silence (voice is about -25 to -20 dB)
MIN_GAP = 2.0  # seconds of silence that count as a pause
LONG_GAP = 8.0  # seconds of silence that count as lost
BLIP = 3  # hops (0.3 s) of noise that do not end a silence: a cough, a page, a breath
HOP = 0.1  # seconds per envelope step
CACHE = Path(os.environ.get("SERMONS_CACHE", Path.home() / ".cache" / "sermons")) / "whisper"
MODEL = "ggml-large-v3.bin"
VAD_MODEL = "ggml-silero-v5.1.2.bin"


def clock(seconds: float) -> str:
    return f"{int(seconds // 60):02d}:{seconds % 60:04.1f}"


def to_wav(recording: Path, wav: Path) -> None:
    """Mono 16 kHz, the format both the envelope and whisper.cpp want."""
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is needed to read the recording (brew install ffmpeg)")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(recording), "-ac", "1", "-ar", "16000", str(wav)],
        check=True,
    )


def envelope(wav: Path) -> list[float]:
    """Loudness in dB for every tenth of a second."""
    values: list[float] = []
    with wave.open(str(wav)) as audio:
        hop = int(audio.getframerate() * HOP)
        while True:
            data = audio.readframes(hop)
            if not data:
                break
            samples = array.array("h", data)
            rms = math.sqrt(sum(s * s for s in samples) / len(samples)) or 1e-9
            values.append(20 * math.log10(rms / 32768))
    return values


def find_gaps(values: list[float], quiet: float = QUIET_DB, minimum: float = MIN_GAP) -> list[tuple[float, float]]:
    """Silences of at least `minimum` seconds as (start, end), ignoring blips of up to 0.3 s."""
    gaps: list[tuple[float, float]] = []
    i, n = 0, len(values)
    while i < n:
        if values[i] >= quiet:
            i += 1
            continue
        j, last = i, i
        while j < n and (values[j] < quiet or j - last <= BLIP):
            if values[j] < quiet:
                last = j
            j += 1
        end = last + 1
        if (end - i) * HOP >= minimum:
            gaps.append((i * HOP, end * HOP))
        i = end
    return gaps


def join_gaps(gaps: list[tuple[float, float]], within: float = 2.0) -> list[tuple[float, float, int]]:
    """Pauses less than `within` seconds apart are one stop: (start, end, pauses)."""
    stops: list[tuple[float, float, int]] = []
    for start, end in gaps:
        if stops and start - stops[-1][1] < within:
            stops[-1] = (stops[-1][0], end, stops[-1][2] + 1)
        else:
            stops.append((start, end, 1))
    return stops


def plan_rows(sermon: reader.Sermon) -> list[tuple[str, float, float]]:
    """(title, planned start in seconds, planned minutes) for each section that has time."""
    rows, at = [], 0.0
    for section in sermon.sections:
        if section.minutes <= 0:
            continue
        rows.append((reader.plain(reader.strip_emoji(section.title)), at, section.minutes))
        at += section.minutes * 60
    return rows


def transcribe(wav: Path, out: Path, model: Path, vad: Path | None, language: str, gpu: bool) -> Path | None:
    if not shutil.which("whisper-cli"):
        print("No transcript: whisper-cli is not installed (brew install whisper-cpp).")
        return None
    if not model.exists():
        print(f"No transcript: {model} is missing (download {MODEL} from the ggerganov/whisper.cpp models).")
        return None
    cmd = ["whisper-cli", "-m", str(model), "-f", str(wav), "-l", language, "-tr", "-osrt", "-of", str(out / "transcript")]
    if vad and vad.exists():
        cmd += ["--vad", "-vm", str(vad)]
    if not gpu:
        cmd.append("-ng")
    print("Transcribing (a 30 minute recording takes several minutes)...", flush=True)
    result = subprocess.run(cmd, capture_output=True, text=True)
    srt = out / "transcript.srt"
    if result.returncode != 0 or not srt.exists():
        print("Transcription failed. The log tail follows; inside a sandbox the GPU fails, so try --cpu.")
        print("\n".join((result.stderr or result.stdout).splitlines()[-8:]))
        return None
    return srt


def analyze(args: argparse.Namespace) -> int:
    recording = Path(args.recording).expanduser()
    if not recording.exists():
        sys.exit(f"{recording} does not exist")
    sermon = None
    if args.sermon:
        folder = Path(args.sermon)
        path = folder if folder.suffix == ".md" else folder / f"{folder.name}.md"
        sermon = reader.load_sermon(path)
        if sermon is None:
            sys.exit(f"{path} is not a sermon with front matter")
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="recording-"))
    out.mkdir(parents=True, exist_ok=True)

    wav = out / "recording16k.wav"
    to_wav(recording, wav)
    values = envelope(wav)
    total = len(values) * HOP
    gaps = find_gaps(values)
    (out / "gaps.json").write_text(json.dumps(gaps), encoding="utf-8")

    print(f"Recording: {clock(total)} ({total / 60:.1f} minutes)")
    if sermon:
        planned = sermon.minutes
        print(f"Plan: {sermon.title}, {planned:.0f} minutes, {len(sermon.cards)} cards")
    stops = join_gaps(gaps)
    print(f"\nStops: silences of {MIN_GAP:.0f} seconds or more, joined when under 2 seconds apart (L = {LONG_GAP:.0f} seconds or more across):")
    for start, end, count in stops:
        extra = f"  ({count} pauses)" if count > 1 else ""
        print(f"  {clock(start)} - {clock(end)}  {end - start:5.1f}s{'  L' if end - start >= LONG_GAP else ''}{extra}")
    lost = sum(end - start for start, end in gaps)
    long_ones = [s for s in stops if s[1] - s[0] >= LONG_GAP]
    print(f"  {len(gaps)} pauses in {len(stops)} stops, {lost:.0f} seconds of silence, {len(long_ones)} long")

    if sermon:
        print("\nPlan (where each section would start on time):")
        for title, start, minutes in plan_rows(sermon):
            print(f"  {clock(start)}  {minutes:4.1f} min  {title}")

    srt = None
    if not args.no_transcript:
        srt = transcribe(wav, out, Path(args.model) if args.model else CACHE / MODEL, CACHE / VAD_MODEL, args.language, not args.cpu)
    print(f"\nFiles are in {out}")
    if srt:
        print(f"Transcript: {srt}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("analyze", help="silences, plan and transcript for one recording")
    one.add_argument("recording", help="an audio file ffmpeg can read")
    one.add_argument("sermon", nargs="?", help="the sermon's folder (or .md) to compare with")
    one.add_argument("--out", help="folder for the wav, gaps.json and transcript (default: a new temp folder)")
    one.add_argument("--language", default="kn", help="spoken language for whisper (default kn, Kannada)")
    one.add_argument("--model", help=f"whisper model file (default {CACHE / MODEL})")
    one.add_argument("--cpu", action="store_true", help="run whisper without the GPU (slower, works in a sandbox)")
    one.add_argument("--no-transcript", action="store_true", help="only the silences and the plan")
    args = parser.parse_args(argv)
    return analyze(args)


if __name__ == "__main__":
    sys.exit(main())
