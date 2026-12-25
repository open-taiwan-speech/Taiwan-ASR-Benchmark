"""Merge cleaned cues into 5-30 s segments and build each segment's reference.

A run is a stretch of kept cues with no dropped cue and no gap above MAX_GAP_MS between
neighbours. Segments never cross a run boundary. Inside a run, each segment ends at the
widest gap that keeps it within MIN_SEGMENT_MS..MAX_SEGMENT_MS, preferring cuts that leave
a usable remainder, so cuts fall in pauses rather than mid-phrase where the run allows it.

Most cues touch their neighbour with no gap, and caption timing then puts a word on the wrong
side of the boundary now and then. Among touching boundaries, a segment ends at the one where the
audio is quietest at the caption's time: there the timing holds, because nobody is speaking.
Cut times stay caption times, so the audio is needed to plan segments but not to rebuild them.
"""

import hashlib
import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from dataset.captions import CleanCue

MIN_SEGMENT_MS = 5_000
MAX_SEGMENT_MS = 30_000
MAX_GAP_MS = 1_000
TOUCH_MS = 100  # cues closer than this leave no pause in the caption timing
FRAME_MS = 10  # one energy value per 10 ms of audio
PAUSE_FRAMES = 10  # loudness at a boundary: mean energy of the 100 ms centred on it


@dataclass(frozen=True, order=True)
class Span:
    start_ms: int
    end_ms: int


def plan_spans(cues: Sequence[CleanCue], energy: Sequence[int] = ()) -> list[Span]:
    """Spans for kept cues. `energy` holds the sum of squared samples of each FRAME_MS frame of the
    audio; without it, touching boundaries all look alike and the longest segment wins."""
    return [span for run in _runs(cues) for span in _split(run, energy)]


def loudness(energy: Sequence[int], at_ms: int) -> float:
    """Mean energy of the PAUSE_FRAMES frames centred on at_ms."""
    f = at_ms // FRAME_MS
    window = energy[max(0, f - PAUSE_FRAMES // 2) : f + PAUSE_FRAMES // 2]
    return sum(window) / len(window) if len(window) else 0.0


def _runs(cues: Sequence[CleanCue]) -> list[list[CleanCue]]:
    runs: list[list[CleanCue]] = []
    current: list[CleanCue] = []
    for cue in cues:
        if cue.drop is not None or (current and cue.start_ms - current[-1].end_ms > MAX_GAP_MS):
            if current:
                runs.append(current)
            current = []
        if cue.drop is None:
            current.append(cue)
    if current:
        runs.append(current)
    return runs


def _split(run: list[CleanCue], energy: Sequence[int]) -> list[Span]:
    spans = []
    i = 0
    while i < len(run):
        start = run[i].start_ms
        best: tuple[tuple[bool, float, float, int], int] | None = None
        for j in range(i, len(run)):
            duration = run[j].end_ms - start
            if duration > MAX_SEGMENT_MS:
                break
            if duration < MIN_SEGMENT_MS:
                continue
            last = j + 1 == len(run)
            gap = math.inf if last else run[j + 1].start_ms - run[j].end_ms
            remainder_ok = last or run[-1].end_ms - run[j + 1].start_ms >= MIN_SEGMENT_MS
            touching = not last and gap < TOUCH_MS
            loud = loudness(energy, (run[j].end_ms + run[j + 1].start_ms) // 2) if touching else 0.0
            key = (remainder_ok, 0 if touching else gap, -loud, duration)
            if best is None or key > best[0]:
                best = (key, j)
        if best is None:
            i += 1  # cue i cannot start a segment: the rest of the run is too short, or cue i is too long
            continue
        j = best[1]
        spans.append(Span(start, run[j].end_ms))
        i = j + 1
    return spans


def cues_in(cues: Sequence[CleanCue], span: Span) -> list[CleanCue]:
    """Kept cues whose midpoint lies inside the span: the same set for a fresh build and a rebuild."""
    return [c for c in cues if c.drop is None and 2 * span.start_ms <= c.start_ms + c.end_ms <= 2 * span.end_ms]


def reference(cues: Sequence[CleanCue], span: Span) -> tuple[str, str]:
    """(text, text_raw) for a span: cleaned cue texts joined by spaces, raw payloads by line breaks."""
    inside = cues_in(cues, span)
    return " ".join(c.text for c in inside), "\n".join(c.raw for c in inside)


def repeated_cues(cues: Sequence[CleanCue], span: Span) -> int:
    """Kept cues in the span whose text repeats the cue before them word for word. The audio may say the
    line twice, or the captions may show it twice for one utterance: nothing in the captions tells which."""
    return sum(a.text == b.text for a, b in pairwise(cues_in(cues, span)))


def segment_id(video_id: str, span: Span) -> str:
    return f"{video_id}_{span.start_ms:07d}_{span.end_ms:07d}"


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
