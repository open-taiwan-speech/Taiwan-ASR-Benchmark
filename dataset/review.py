"""Per-segment review status: which segments are doubtful, why, and whether they are scored.

dataset/review.tsv holds one row per flagged segment, keyed by segment id, sorted by id:

    id  review  flag  spoken_language  evidence

A detector writes a row with review `auto`, which keeps the segment out of the scored set. Nobody
listens to clips, so these flags are final by default. The owner can override one by hand: `cleared`
puts the segment back in the scored set, and a `manual` row excludes a segment no detector flagged.
Either is a one-line edit. A segment with no row is scored. Evidence is numbers only, `name=value`
pairs separated by spaces, never caption text or transcripts.

A `manual` row may name a video id instead of a segment id: it excludes every segment of that video
that has no row of its own. A segment's own row always wins, so the owner can still clear one.

    uv run python -m dataset.review                  # check review.tsv and copy its statuses into the manifest
    uv run python -m dataset.review --data-dir data  # ... and into the metadata of a built data directory
"""

import argparse
import json
import re
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

from dataset.registry import VIDEO_ID, Language

REVIEW_PATH = Path(__file__).with_name("review.tsv")
COLUMNS = ("id", "review", "flag", "spoken_language", "evidence")

_LANGUAGE_TAG = re.compile(r"[a-z]{2,3}(-[A-Z]{2})?")
_EVIDENCE = re.compile(r"([a-z][a-z0-9_]*)=(-?\d+(?:\.\d+)?)")


class Flag(StrEnum):
    """Why a segment is doubtful. Closed list: dataset/README.md says what each one means."""

    MARKUP = "markup"  # the reference holds text nobody said: caption timing, tags, entities, odd code points
    REPEATED_CUE = "repeated_cue"  # a cue repeats the one before it word for word: said once or twice?
    LANGUAGE_MISMATCH = "language_mismatch"  # the speech is not in the programme's language
    REFERENCE_MISMATCH = "reference_mismatch"  # the reference does not follow the speech, or there is none
    BOUNDARY_MISMATCH = "boundary_mismatch"  # words cross the cut: the clip's edge and its reference's disagree


class Review(StrEnum):
    """Who decided. dataset/flag.py rewrites `auto` rows and keeps the other two."""

    AUTO = "auto"  # a detector raised the flag: not scored
    MANUAL = "manual"  # the owner flagged the segment or confirmed the flag: not scored
    CLEARED = "cleared"  # the owner overrode the flag: scored


@dataclass(frozen=True)
class Status:
    flag: Flag
    review: Review
    spoken_language: str | None = None  # the language heard, where a detector or the owner says it differs

    @property
    def scored(self) -> bool:
        return self.review is Review.CLEARED


def scored(status: Status | None) -> bool:
    return status is None or status.scored


def status_fields(status: Status | None) -> dict:
    """The status as it appears in metadata and in the manifest: the same four keys for every segment."""
    return {
        "spoken_language": status and status.spoken_language,
        "scored": scored(status),
        "flag": status and str(status.flag),
        "review": status and str(status.review),
    }


@dataclass(frozen=True)
class Entry:
    id: str
    status: Status
    evidence: Mapping[str, float]


class ReviewError(ValueError):
    pass


def status_for(review: Mapping[str, Entry], segment_id: str, video_id: str) -> Status | None:
    """A segment's status: its own row, else its video's row, else None (scored)."""
    entry = review.get(segment_id) or review.get(video_id)
    return entry and entry.status


def load_review(path: Path = REVIEW_PATH) -> dict[str, Entry]:
    if not path.exists():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or tuple(lines[0].split("\t")) != COLUMNS:
        raise ReviewError(f"{path.name}: the first line must be the header {' '.join(COLUMNS)}, tab-separated")
    entries: dict[str, Entry] = {}
    for n, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        entry = _parse(line, where=f"{path.name}:{n}")
        if entry.id in entries:
            raise ReviewError(f"{path.name}:{n}: {entry.id} has a second row")
        entries[entry.id] = entry
    return entries


def _parse(line: str, where: str) -> Entry:
    cells = [c.strip() for c in line.split("\t")]
    if len(cells) > len(COLUMNS):
        raise ReviewError(f"{where}: {len(cells)} columns, expected {len(COLUMNS)}")
    seg_id, review, flag, language, evidence = cells + [""] * (len(COLUMNS) - len(cells))
    try:
        status = Status(Flag(flag), Review(review), language or None)
    except ValueError as e:
        raise ReviewError(f"{where}: {e}") from None
    if VIDEO_ID.fullmatch(seg_id) and status.review is not Review.MANUAL:
        raise ReviewError(f"{where}: a video row excludes the whole video, so its review must be manual")
    if language and not _LANGUAGE_TAG.fullmatch(language):
        raise ReviewError(f"{where}: spoken_language {language!r} is not a language tag such as zh-TW or ami")
    pairs = evidence.split()
    if bad := [p for p in pairs if not _EVIDENCE.fullmatch(p)]:
        raise ReviewError(f"{where}: evidence must be name=number pairs, got {bad}")
    return Entry(seg_id, status, {k: float(v) for k, v in (p.split("=") for p in pairs)})


def write_review(path: Path, entries: Iterable[Entry]) -> None:
    rows = ["\t".join(COLUMNS)]
    for e in sorted(entries, key=lambda e: e.id):
        evidence = " ".join(f"{k}={_number(v)}" for k, v in e.evidence.items())
        s = e.status
        rows.append("\t".join((e.id, s.review, s.flag, s.spoken_language or "", evidence)))
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def _number(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".") if value != int(value) else str(int(value))


def main(argv: list[str] | None = None) -> int:
    from dataset.manifest import MANIFEST_DIR, read_manifest, write_manifest
    from dataset.media import write_atomic

    parser = argparse.ArgumentParser(prog="python -m dataset.review", description=__doc__.split("\n\n")[0])
    parser.add_argument("--data-dir", type=Path, help="also copy the statuses into this data directory's metadata")
    parser.add_argument("--review", type=Path, default=REVIEW_PATH, help=argparse.SUPPRESS)
    parser.add_argument("--manifest-dir", type=Path, default=MANIFEST_DIR, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    entries = load_review(args.review)
    manifest = read_manifest(args.manifest_dir)
    if unknown := sorted(set(entries) - {r.id for r in manifest.rows} - {r.video_id for r in manifest.rows}):
        print(f"{len(unknown)} review rows name segments or videos the manifest lacks: {unknown[:10]}", file=sys.stderr)
        return 1
    rows = tuple(replace(r, status=status_for(entries, r.id, r.video_id)) for r in manifest.rows)
    metadata = {}
    if args.data_dir:
        fields = {r.id: status_fields(r.status) for r in rows}
        metadata = {path: _with_status(path, fields) for path in _metadata_paths(args.data_dir)}
        if unknown := sorted(i for _, missing in metadata.values() for i in missing):
            print(f"{len(unknown)} metadata records name segments the manifest lacks: {unknown[:10]}", file=sys.stderr)
            return 1
    write_manifest(args.manifest_dir, replace(manifest, rows=rows))
    changed = [path for path, (text, _) in metadata.items() if text != path.read_text(encoding="utf-8")]
    for path in changed:
        write_atomic(path, metadata[path][0])
    excluded = sum(not scored(r.status) for r in rows)
    print(f"{len(entries)} review rows, {excluded} of {len(rows)} segments excluded from scoring")
    if args.data_dir:
        print(f"metadata rewritten: {len(changed)} of {len(metadata)} files")
    return 0


def _metadata_paths(data_dir: Path) -> list[Path]:
    return [p for language in Language if (p := data_dir / language / "metadata.jsonl").exists()]


def _with_status(path: Path, fields: Mapping[str, dict]) -> tuple[str, list[str]]:
    """The file's text with each record's status fields replaced, and the ids the manifest lacks."""
    lines, missing = [], []
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record["id"] in fields:
            record.update(fields[record["id"]])
        else:
            missing.append(record["id"])
        lines.append(json.dumps(record, ensure_ascii=False) + "\n")
    return "".join(lines), missing


if __name__ == "__main__":
    raise SystemExit(main())
