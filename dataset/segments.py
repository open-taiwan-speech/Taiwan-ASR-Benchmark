"""Merge cleaned cues into 5-30 s segments and build each segment's reference.

A run is a stretch of kept cues with no dropped cue and no gap above MAX_GAP_MS between
neighbours. Segments never cross a run boundary. Inside a run, each segment ends at the
widest gap that keeps it within MIN_SEGMENT_MS..MAX_SEGMENT_MS, preferring cuts that leave
a usable remainder, so cuts fall in pauses rather than mid-phrase where the run allows it.
"""

import hashlib
import math
from collections.abc import Sequence
from dataclasses import dataclass

from dataset.captions import CleanCue

MIN_SEGMENT_MS = 5_000
MAX_SEGMENT_MS = 30_000
MAX_GAP_MS = 1_000


@dataclass(frozen=True, order=True)
class Span:
    start_ms: int
    end_ms: int


def plan_spans(cues: Sequence[CleanCue]) -> list[Span]:
    return [span for run in _runs(cues) for span in _split(run)]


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


def _split(run: list[CleanCue]) -> list[Span]:
    spans = []
    i = 0
    while i < len(run):
        start = run[i].start_ms
        best: tuple[tuple[bool, float, int], int] | None = None
        for j in range(i, len(run)):
            duration = run[j].end_ms - start
            if duration > MAX_SEGMENT_MS:
                break
            if duration < MIN_SEGMENT_MS:
                continue
            last = j + 1 == len(run)
            gap = math.inf if last else run[j + 1].start_ms - run[j].end_ms
            remainder_ok = last or run[-1].end_ms - run[j + 1].start_ms >= MIN_SEGMENT_MS
            key = (remainder_ok, gap, duration)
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


def segment_id(video_id: str, span: Span) -> str:
    return f"{video_id}_{span.start_ms:07d}_{span.end_ms:07d}"


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
