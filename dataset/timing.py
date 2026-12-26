"""Measure how far each video's captions run ahead of or behind its speech, from the audio alone.

    uv run python -m dataset.timing --data-dir data                 # measure every cached video
    uv run python -m dataset.timing --data-dir data --report R.json # ... and plan what a rebuild would cut

Most cues touch the next one, and a touching boundary usually falls in a pause between phrases. When a track is
shifted, those pauses sit a fixed distance from the boundaries. For each video this averages the loudness around
every touching boundary at each lag in LAGS_MS and takes the quietest lag, in up to WINDOWS stretches along the
video, so a track that drifts shows a lag that grows with time. The evidence is loudness and cue times: no
model and no caption text, so it works the same for Taigi and Hakka, whose captions are Mandarin renderings.

A correction is proposed when at least three windows agree within MAX_SPREAD_MS, none sits at the edge of the
lag range, and the shift reaches MIN_SHIFT_MS somewhere in the video. The owner copies a proposal into
`caption_timing` in sources.yaml, and the build reads it from there, so a rebuild needs no audio analysis.
"""

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from dataset.captions import NO_SHIFT, CleanCue, Timing, clean_cues, parse_vtt
from dataset.manifest import MANIFEST_DIR, read_manifest
from dataset.media import SAMPLE_RATE, frame_energy, num_samples
from dataset.registry import REGISTRY_PATH, load_registry
from dataset.review import scored
from dataset.segments import FRAME_MS, PAUSE_FRAMES, TOUCH_MS, plan_spans, segment_id

LAGS_MS = np.arange(-2000, 2001, FRAME_MS)
WINDOWS = 10  # stretches of the video measured separately
MIN_WINDOW = 40  # touching boundaries in a stretch, at least
MIN_WINDOWS = 3  # fewer stretches than this: no estimate
MAX_SPREAD_MS = 100  # windows further than this (rms) from the fitted line: the track has no single timing
MIN_SHIFT_MS = 250  # a smaller shift is left alone: see dataset/README.md for what 200 ms costs


@dataclass(frozen=True)
class Measurement:
    boundaries: int
    windows: tuple[tuple[int, int], ...]  # (minute of the video, quietest lag in ms) per window
    offset_ms: int  # the fitted lag at the start of the video
    drift_ms_per_min: int
    spread_ms: int  # rms distance of the windows from the fitted line

    def proposal(self, duration_ms: int) -> Timing:
        """The correction the rule proposes, NO_SHIFT when the timing is unclear or close enough."""
        edge = LAGS_MS[-1] - PAUSE_FRAMES * FRAME_MS  # a quietest lag this far out found no pause at all
        if len(self.windows) < MIN_WINDOWS or self.spread_ms > MAX_SPREAD_MS:
            return NO_SHIFT
        if any(abs(lag) >= edge for _, lag in self.windows):
            return NO_SHIFT
        timing = Timing(self.offset_ms, self.drift_ms_per_min)
        largest = max(abs(timing.speech_ms(0)), abs(timing.speech_ms(duration_ms) - duration_ms))
        return timing if largest >= MIN_SHIFT_MS else NO_SHIFT


def loudness(energy: Sequence[int], cues: Sequence[CleanCue]) -> np.ndarray:
    """Per-frame loudness in dB, scaled so the 10th and 90th percentiles of the captioned frames are 0 and 1."""
    db = 10 * np.log10(np.asarray(energy, dtype=np.float64) / (SAMPLE_RATE * FRAME_MS // 1000) + 1)
    captioned = np.zeros(len(db), dtype=bool)
    for c in cues:
        if c.drop is None:
            captioned[c.start_ms // FRAME_MS : c.end_ms // FRAME_MS] = True
    low, high = np.percentile(db[captioned], [10, 90]) if captioned.any() else (0.0, 1.0)
    return (db - low) / max(high - low, 1e-9)


def quietest_lag(scale: np.ndarray, at_ms: Sequence[int]) -> int:
    """The lag at which the mean loudness of the 100 ms around the given times is lowest."""
    smooth = np.convolve(scale, np.ones(PAUSE_FRAMES) / PAUSE_FRAMES, mode="same")
    lags = LAGS_MS // FRAME_MS
    frames = np.array(
        [t // FRAME_MS for t in at_ms if 0 <= t // FRAME_MS + lags[0] and t // FRAME_MS + lags[-1] < len(smooth)]
    )
    if not len(frames):
        return 0
    return int(LAGS_MS[smooth[frames[:, None] + lags[None, :]].mean(axis=0).argmin()])


def touching(cues: Sequence[CleanCue]) -> list[int]:
    """Midpoints of the boundaries between kept cues that leave no pause in the caption timing."""
    kept = [c for c in cues if c.drop is None]
    return [
        (a.end_ms + b.start_ms) // 2
        for a, b in zip(kept, kept[1:], strict=False)
        if 0 <= b.start_ms - a.end_ms < TOUCH_MS
    ]


def measure(cues: Sequence[CleanCue], energy: Sequence[int], duration_ms: int) -> Measurement:
    """The timing of a caption track against its audio. `cues` are in caption time (no correction applied)."""
    scale, bounds = loudness(energy, cues), touching(cues)
    chunks = [c for c in np.array_split(np.array(bounds), max(1, min(WINDOWS, len(bounds) // MIN_WINDOW))) if len(c)]
    windows = tuple((int(np.median(c)) // 60_000, quietest_lag(scale, c)) for c in chunks)
    if len(windows) < 2:
        return Measurement(len(bounds), windows, windows[0][1] if windows else 0, 0, 0)
    minutes = np.array([float(np.median(c)) / 60_000 for c in chunks])
    lags = np.array([lag for _, lag in windows], dtype=np.float64)
    drift, offset = np.polyfit(minutes, lags, 1)
    if abs(drift) * duration_ms / 60_000 < MIN_SHIFT_MS:  # no drift worth correcting: a constant offset
        drift, offset = 0.0, float(np.median(lags))
    spread = float(np.sqrt(np.mean((lags - (offset + drift * minutes)) ** 2)))
    return Measurement(len(bounds), windows, int(round(offset, -1)), int(round(drift)), int(round(spread)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dataset.timing", description=__doc__.split("\n\n")[0])
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--report", type=Path, help="write the measurements and the rebuild plan here as JSON")
    parser.add_argument("--registry", type=Path, default=REGISTRY_PATH, help=argparse.SUPPRESS)
    parser.add_argument("--manifest-dir", type=Path, default=MANIFEST_DIR, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    registry, manifest = load_registry(args.registry), read_manifest(args.manifest_dir)
    rows = {}
    for r in manifest.rows:
        rows.setdefault(r.video_id, []).append(r)
    report = {}
    for source in registry.sources:
        video = args.data_dir / "cache" / source.video_id
        flac, vtt = video / "audio_16k.flac", video / f"subtitles.{source.subtitle_track}.vtt"
        if not (flac.exists() and vtt.exists()):
            print(f"{source.video_id}: not in the cache", file=sys.stderr)
            continue
        duration_ms = num_samples(flac) * 1000 // SAMPLE_RATE
        energy = frame_energy(flac)
        raw = parse_vtt(vtt.read_text(encoding="utf-8"))
        exclude = [(e.start_ms, e.end_ms) for e in source.exclude]
        m = measure(clean_cues(raw, duration_ms=duration_ms, exclude=exclude), energy, duration_ms)
        proposal = m.proposal(duration_ms)
        entry = {"language": str(source.language), **asdict(m), "proposal": asdict(proposal)}
        entry["registry"] = asdict(source.caption_timing)
        if proposal != source.caption_timing:
            cues = clean_cues(raw, duration_ms=duration_ms, exclude=exclude, timing=proposal)
            entry["rebuild"] = _plan(rows.get(source.video_id, []), cues, energy, source.video_id)
        report[source.video_id] = entry
        flag = " -> propose" if proposal != source.caption_timing else ""
        print(
            f"{source.video_id} {source.language:6} boundaries {m.boundaries:4} offset {m.offset_ms:+5} ms"
            f" drift {m.drift_ms_per_min:+4} ms/min spread {m.spread_ms:4} ms{flag} {asdict(proposal)}"
        )
    if args.report:
        args.report.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return 0


def _plan(rows, cues: list[CleanCue], energy, video_id: str) -> dict:
    """What a rebuild with this correction would change for one video: segment ids kept, removed and added, and
    how many new segments share most of their time with a flagged one, a rough guide to what dataset.flag will
    find again once the new segments are transcribed."""
    spans = {segment_id(video_id, span): span for span in plan_spans(cues, energy)}
    before = {r.id: r for r in rows}
    removed = [before[i] for i in sorted(set(before) - set(spans))]
    flagged = [r.span for r in rows if not scored(r.status)]

    def mostly_flagged(span) -> bool:
        shared = max((min(span.end_ms, f.end_ms) - max(span.start_ms, f.start_ms) for f in flagged), default=0)
        return shared >= 0.6 * (span.end_ms - span.start_ms)

    return {
        "segments_before": len(before),
        "segments_after": len(spans),
        "unchanged": len(set(before) & set(spans)),
        "removed": len(removed),
        "added": len(set(spans) - set(before)),
        "removed_scored": sum(scored(r.status) for r in removed),
        "removed_flags": dict(Counter(str(r.status.flag) for r in removed if r.status)),
        "after_mostly_flagged": sum(mostly_flagged(span) for span in spans.values()),
    }


if __name__ == "__main__":
    raise SystemExit(main())
