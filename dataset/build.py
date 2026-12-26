"""Build the benchmark dataset from the source registry, or rebuild it and verify every segment.

    uv run python -m dataset.build                         # build into data/ from the captions
    uv run python -m dataset.build --update-manifest       # ... and rewrite dataset/rebuild_manifest/
    uv run python -m dataset.build --verify --data-dir D   # rebuild the manifest's segments, check hashes

Layout of the data directory:

    cache/<video_id>/        original audio track, manual captions, 16 kHz mono FLAC of the whole video
    <language>/audio/        one FLAC per segment, <id>.flac
    <language>/metadata.jsonl
    rebuild_manifest/        the manifest this run produced (build mode)
    build_report.json
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import deno
import yt_dlp

try:
    import fcntl
except ImportError:  # Windows has no flock: one build per data directory is then up to the user
    fcntl = None

from dataset import media, overlap
from dataset.captions import CLEANING_VERSION, CleanCue, Residue, clean_cues, parse_vtt, residue
from dataset.manifest import MANIFEST_DIR, Manifest, Row, check_compatible, compare, read_manifest, write_manifest
from dataset.registry import REGISTRY_PATH, Language, Registry, Source, load_registry
from dataset.review import REVIEW_PATH, Entry, Status, load_review, scored, status_fields, status_for
from dataset.segments import (
    MAX_SEGMENT_MS,
    Span,
    cues_in,
    plan_spans,
    reference,
    segment_id,
    text_sha256,
)


@dataclass(frozen=True)
class Segment:
    id: str
    source: Source
    span: Span
    text: str
    text_raw: str
    status: Status | None


@dataclass(frozen=True)
class Prepared:
    flac: Path
    duration_ms: int
    cues: list[CleanCue]
    audio_format: dict


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dataset.build", description=__doc__.split("\n\n")[0])
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="output directory (default: data)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="rebuild the manifest's segments and check every hash")
    mode.add_argument("--update-manifest", action="store_true", help="also rewrite the committed manifest")
    parser.add_argument("--registry", type=Path, default=REGISTRY_PATH, help=argparse.SUPPRESS)
    parser.add_argument("--manifest-dir", type=Path, default=MANIFEST_DIR, help=argparse.SUPPRESS)
    parser.add_argument("--review", type=Path, default=REVIEW_PATH, help=argparse.SUPPRESS)
    parser.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 1), help="parallel audio cuts")
    args = parser.parse_args(argv)

    registry = load_registry(args.registry)
    with _lock(args.data_dir):
        if args.verify:
            return verify(registry, read_manifest(args.manifest_dir), args.data_dir, args.jobs)
        review = load_review(args.review)
        return build(registry, args.data_dir, args.jobs, args.manifest_dir if args.update_manifest else None, review)


def build(registry: Registry, data_dir: Path, jobs: int, manifest_dir: Path | None, review: Mapping[str, Entry]) -> int:
    def segment(source: Source, prep: Prepared) -> list[Segment]:
        spans = plan_spans(prep.cues, media.frame_energy(prep.flac))
        ids = [segment_id(source.video_id, span) for span in spans]
        return [
            Segment(i, source, span, *reference(prep.cues, span), status_for(review, i, source.video_id))
            for i, span in zip(ids, spans, strict=True)
        ]

    def no_repeats(prepared: dict[str, Prepared]) -> list[overlap.Repeat]:
        return overlap.check(registry.sources, {vid: prep.cues for vid, prep in prepared.items()})

    try:
        prepared, failed, segments = _produce(registry.sources, data_dir, jobs, segment, no_repeats)
    except RepeatedSources as e:
        print(f"sources repeat each other, nothing cut:\n  {overlap.describe(e.repeats)}", file=sys.stderr)
        return 2
    manifest = Manifest(
        dataset_version=registry.version,
        cleaning_version=CLEANING_VERSION,
        subtitle_tracks={s.video_id: s.subtitle_track for s in registry.sources if s.video_id in prepared},
        rows=tuple(_row(s) for s in segments),
        caption_timing={s.video_id: s.caption_timing for s in registry.sources if s.video_id in prepared},
    )
    write_manifest(data_dir / "rebuild_manifest", manifest)
    if manifest_dir and not failed:
        write_manifest(manifest_dir, manifest)
    elif manifest_dir:
        print("manifest NOT updated: some videos failed", file=sys.stderr)

    report = _report("build", registry, prepared, failed, segments)
    report["segmentation_losses"] = _segmentation_losses(prepared, segments)
    used = {s.id for s in segments} | {s.source.video_id for s in segments}
    report["review_rows_without_segment"] = sorted(set(review) - used)
    _write_report(data_dir, report)
    return 1 if failed else 0


def verify(registry: Registry, manifest: Manifest, data_dir: Path, jobs: int) -> int:
    by_video = {s.video_id: s for s in registry.sources}
    if problems := check_compatible(manifest, registry):
        print("manifest cannot be verified:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 2

    rows_by_video: dict[str, list[Row]] = defaultdict(list)
    for row in manifest.rows:
        rows_by_video[row.video_id].append(row)
    rebuilt: dict[str, str] = {}

    def segment(source: Source, prep: Prepared) -> list[Segment]:
        matched = []
        for row in rows_by_video[source.video_id]:
            if row.span.end_ms > prep.duration_ms:
                continue
            text, text_raw = reference(prep.cues, row.span)
            rebuilt[row.id] = text_sha256(text)
            if rebuilt[row.id] == row.text_sha256:
                matched.append(Segment(row.id, source, row.span, text, text_raw, row.status))
        return matched

    sources = [by_video[vid] for vid in manifest.subtitle_tracks]
    prepared, failed, segments = _produce(sources, data_dir, jobs, segment)
    verdict = compare(manifest.rows, rebuilt)
    report = _report("verify", registry, prepared, failed, segments)
    report["verify"] = {
        "manifest_videos": len(manifest.subtitle_tracks),
        "manifest_segments": len(manifest.rows),
        "matched": len(verdict.matched),
        "mismatched": list(verdict.mismatched),
        "missing": list(verdict.missing),
    }
    _write_report(data_dir, report)
    return 0 if verdict.ok else 1


class RepeatedSources(Exception):
    def __init__(self, repeats: list[overlap.Repeat]):
        super().__init__(overlap.describe(repeats))
        self.repeats = repeats


def _produce(
    sources, data_dir: Path, jobs: int, segment, check=None
) -> tuple[dict[str, Prepared], dict[str, str], list[Segment]]:
    """Fetch and decode every source, run `check` on them, then cut each source's segments and write the
    dataset. A failing video is recorded, not fatal; a failed check raises before anything is cut."""
    prepared, failed, segments = {}, {}, []
    for source in sources:
        try:
            prepared[source.video_id] = _prepare(source, data_dir)
        except (RuntimeError, OSError, subprocess.CalledProcessError) as e:
            failed[source.video_id] = str(e)
            print(f"{source.video_id}: FAILED {e}", file=sys.stderr)
    if check is not None and (repeats := check(prepared)):
        raise RepeatedSources(repeats)
    for source in sources:
        if (prep := prepared.get(source.video_id)) is None:
            continue
        chosen = segment(source, prep)
        _cut_all(data_dir, prep.flac, chosen, jobs)
        segments += chosen
        print(f"{source.video_id}: {len(chosen)} segments", file=sys.stderr)
    _write_dataset(data_dir, segments)
    return prepared, failed, segments


def _lock(data_dir: Path):
    """Stop a second build from writing the same data directory. The OS releases the lock when the process ends."""
    data_dir.mkdir(parents=True, exist_ok=True)
    handle = (data_dir / ".lock").open("w")
    if fcntl is not None:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"another build is running in {data_dir}") from None
    return handle


def _prepare(source: Source, data_dir: Path) -> Prepared:
    video_dir = data_dir / "cache" / source.video_id
    fetched = media.fetch(source, video_dir)
    flac = video_dir / "audio_16k.flac"
    media.decode_16k(fetched.audio, flac)
    duration_ms = media.num_samples(flac) * 1000 // media.SAMPLE_RATE
    cues = clean_cues(
        parse_vtt(fetched.subtitles.read_text(encoding="utf-8")),
        duration_ms=duration_ms,
        exclude=[(e.start_ms, e.end_ms) for e in source.exclude],
        timing=source.caption_timing,
    )
    return Prepared(flac, duration_ms, cues, fetched.audio_format)


def _cut_all(data_dir: Path, flac: Path, segments: list[Segment], jobs: int) -> None:
    def cut(seg: Segment) -> None:
        media.cut(flac, _audio_path(data_dir, seg), seg.span)

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(cut, segments))


def _audio_path(data_dir: Path, seg: Segment) -> Path:
    return data_dir / seg.source.language / "audio" / f"{seg.id}.flac"


def _write_dataset(data_dir: Path, segments: list[Segment]) -> None:
    """Write each language's metadata and delete segment audio this run did not produce."""
    for language in Language:
        mine = sorted((s for s in segments if s.source.language == language), key=lambda s: s.id)
        keep = {_audio_path(data_dir, s).name for s in mine}
        audio_dir = data_dir / language / "audio"
        if audio_dir.exists():
            for path in audio_dir.iterdir():
                if path.name not in keep:
                    path.unlink()
        metadata = data_dir / language / "metadata.jsonl"
        if mine:
            media.write_atomic(metadata, "".join(json.dumps(_record(s), ensure_ascii=False) + "\n" for s in mine))
        else:
            metadata.unlink(missing_ok=True)


def _row(seg: Segment) -> Row:
    s = seg.source
    return Row(seg.id, s.video_id, seg.span, s.language, s.reference_type, text_sha256(seg.text), seg.status)


def _record(seg: Segment) -> dict:
    """One utterance in the shape of docs/research/03-methodology.md section 8.3, as far as captions allow."""
    s = seg.source
    return {
        "id": seg.id,
        "file_name": f"audio/{seg.id}.flac",
        "text": seg.text,
        "text_raw": seg.text_raw,
        "language": str(s.language),  # the programme's language config; spoken_language says where it differs
        "reference_type": str(s.reference_type),
        **status_fields(seg.status),
        "duration": (seg.span.end_ms - seg.span.start_ms) / 1000,
        "source_video_id": s.video_id,
        "start": seg.span.start_ms / 1000,
        "end": seg.span.end_ms / 1000,
        "channel": s.channel,
        "programme": s.programme,
        "episode": s.episode,
        "publish_date": s.publish_date.isoformat(),
        "genre": str(s.genre),
        "speaking_style": None,
        "speaker_role": None,
        "accent": None,
        "has_code_switch": _has_code_switch(seg.text, s.language),
        "verification": "caption_only",
        "num_verifiers": 0,
        "reference_edited": False,
        "rights_holder": s.rights_holder,
        "license": s.license,
        "cleaning_version": CLEANING_VERSION,
        "norm_version": None,
    }


def _has_code_switch(text: str, language: Language) -> bool:
    foreign = r"[\u3400-\u9fff]" if language == Language.EN else r"[A-Za-z]"
    return re.search(foreign, text) is not None


def _report(
    mode: str, registry: Registry, prepared: dict[str, Prepared], failed: dict, segments: list[Segment]
) -> dict:
    dropped, edited, kept = Counter(), Counter(), 0
    for prep in prepared.values():
        for cue in prep.cues:
            if cue.drop:
                dropped[str(cue.drop)] += 1
            else:
                kept += 1
            edited.update(str(e) for e in cue.edits)
    languages = {}
    for language in Language:
        mine = [s for s in segments if s.source.language == language]
        durations = sorted(_seconds(s) for s in mine)
        counted = [s for s in mine if scored(s.status)]
        languages[str(language)] = {
            "videos": len({s.source.video_id for s in mine}),
            "segments": len(durations),
            "hours": round(sum(durations) / 3600, 3),
            "duration_s": _quantiles(durations),
            "scored_segments": len(counted),
            "scored_hours": round(sum(map(_seconds, counted)) / 3600, 3),
            "excluded": dict(Counter(str(s.status.flag) for s in mine if not scored(s.status))),
            "reference_residue": {str(kind): sorted(s.id for s in mine if kind in residue(s.text)) for kind in Residue},
        }
    return {
        "mode": mode,
        "dataset_version": registry.version,
        "cleaning_version": CLEANING_VERSION,
        "tools": {
            "yt_dlp": yt_dlp.version.__version__,
            "deno": _first_line(deno.find_deno_bin(), "--version"),
            "ffmpeg": _first_line("ffmpeg", "-version"),
        },
        "videos": {
            "attempted": len(prepared) + len(failed),
            "retrieved": len(prepared),
            "failed": failed,
            "audio_formats": {vid: prep.audio_format for vid, prep in sorted(prepared.items())},
        },
        "languages": languages,
        "cues": {"total": kept + sum(dropped.values()), "kept": kept, "dropped": dropped, "edited": edited},
    }


def _segmentation_losses(prepared: dict[str, Prepared], segments: list[Segment]) -> dict:
    """Kept cues that ended up in no segment: runs shorter than the minimum, or single cues above the maximum."""
    spans = defaultdict(list)
    for seg in segments:
        spans[seg.source.video_id].append(seg.span)
    covered = {(vid, c.start_ms) for vid, ss in spans.items() for span in ss for c in cues_in(prepared[vid].cues, span)}
    losses = Counter()
    for vid, prep in prepared.items():
        for c in prep.cues:
            if c.drop is None and (vid, c.start_ms) not in covered:
                reason = "cue_too_long" if c.end_ms - c.start_ms > MAX_SEGMENT_MS else "run_too_short"
                losses[reason] += 1
                losses[f"{reason}_ms"] += c.end_ms - c.start_ms
    return dict(losses)


def _seconds(seg: Segment) -> float:
    return (seg.span.end_ms - seg.span.start_ms) / 1000


def _quantiles(values: list[float]) -> dict:
    if not values:
        return {}
    n = len(values)
    return {
        "min": values[0],
        "p10": values[n // 10],
        "median": values[n // 2],
        "p90": values[9 * n // 10],
        "max": values[-1],
    }


def _first_line(*cmd: str) -> str:
    return subprocess.run(cmd, capture_output=True, text=True).stdout.split("\n")[0]


def _write_report(data_dir: Path, report: dict) -> None:
    media.write_atomic(data_dir / "build_report.json", json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    v = report["videos"]
    print(f"videos retrieved: {v['retrieved']}/{v['attempted']}")
    for language, stats in report["languages"].items():
        print(
            f"  {language:7} {stats['videos']:3} videos {stats['segments']:5} segments {stats['hours']:6.2f} h,"
            f" scored {stats['scored_segments']:5} segments {stats['scored_hours']:6.2f} h"
        )
    if "verify" in report:
        r = report["verify"]
        print(f"segments matched: {r['matched']}/{r['manifest_segments']}")
        print(f"  mismatched: {len(r['mismatched'])} {r['mismatched'][:20]}")
        print(f"  missing:    {len(r['missing'])} {r['missing'][:20]}")
    print(f"report: {data_dir / 'build_report.json'}")


if __name__ == "__main__":
    raise SystemExit(main())
