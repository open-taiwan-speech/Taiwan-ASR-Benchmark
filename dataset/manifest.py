"""The public rebuild manifest: where each segment sits in its source video and a hash of its
reference. It never holds caption text, so it can live in git while the text does not.

    rebuild_manifest/params.json     pinned parameters (dataset and cleaning versions, tracks, caption timing)
    rebuild_manifest/segments.jsonl  one row per segment, sorted by id
"""

import json
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path

from dataset.captions import CLEANING_VERSION, NO_SHIFT, Timing
from dataset.media import AUDIO_FORMAT, SAMPLE_RATE, write_atomic
from dataset.registry import Language, ReferenceType, Registry
from dataset.review import Flag, Review, Status, status_fields
from dataset.segments import MAX_GAP_MS, MAX_SEGMENT_MS, MIN_SEGMENT_MS, PAUSE_FRAMES, TOUCH_MS, Span

MANIFEST_DIR = Path(__file__).with_name("rebuild_manifest")
ROW_KEYS = (
    "id",
    "video_id",
    "start",
    "end",
    "language",
    "spoken_language",
    "reference_type",
    "scored",
    "flag",
    "review",
    "text_sha256",
)


@dataclass(frozen=True)
class Row:
    id: str
    video_id: str
    span: Span
    language: Language
    reference_type: ReferenceType
    text_sha256: str
    status: Status | None = None  # from dataset/review.tsv; None: nothing doubts the segment

    def to_json(self) -> dict:
        status = status_fields(self.status)
        return {
            "id": self.id,
            "video_id": self.video_id,
            "start": self.span.start_ms / 1000,
            "end": self.span.end_ms / 1000,
            "language": str(self.language),
            "spoken_language": status["spoken_language"],
            "reference_type": str(self.reference_type),
            "scored": status["scored"],
            "flag": status["flag"],
            "review": status["review"],
            "text_sha256": self.text_sha256,
        }

    @classmethod
    def from_json(cls, d: dict) -> "Row":
        if tuple(d) != ROW_KEYS:
            raise ValueError(f"manifest row has keys {sorted(d)}, expected {list(ROW_KEYS)}")
        status = None
        if d["flag"] is not None or d["review"] is not None:
            status = Status(Flag(d["flag"]), Review(d["review"]), d["spoken_language"])
        if {k: d[k] for k in ("spoken_language", "scored", "flag", "review")} != status_fields(status):
            raise ValueError(f"manifest row {d['id']}: inconsistent status fields")
        return cls(
            id=d["id"],
            video_id=d["video_id"],
            span=Span(round(d["start"] * 1000), round(d["end"] * 1000)),
            language=Language(d["language"]),
            reference_type=ReferenceType(d["reference_type"]),
            text_sha256=d["text_sha256"],
            status=status,
        )


@dataclass(frozen=True)
class Manifest:
    dataset_version: str
    cleaning_version: str
    subtitle_tracks: Mapping[str, str]  # video_id -> manual caption track
    rows: tuple[Row, ...]
    caption_timing: Mapping[str, Timing] = field(default_factory=dict)  # video_id -> correction cut with


def write_manifest(directory: Path, manifest: Manifest) -> None:
    rows = sorted(manifest.rows, key=lambda r: r.id)
    counts: dict[str, int] = {}
    for r in rows:
        counts[r.video_id] = counts.get(r.video_id, 0) + 1
    params = {
        "dataset_version": manifest.dataset_version,
        "cleaning_version": manifest.cleaning_version,
        "text_sha256": "SHA-256 of the UTF-8 reference text after cleaning (the `text` field)",
        "segmentation": {
            "min_segment_ms": MIN_SEGMENT_MS,
            "max_segment_ms": MAX_SEGMENT_MS,
            "max_gap_ms": MAX_GAP_MS,
            "touch_ms": TOUCH_MS,
            "pause_frames": PAUSE_FRAMES,
        },
        "audio": {"yt_dlp_format": AUDIO_FORMAT, "sample_rate": SAMPLE_RATE, "channels": 1, "codec": "flac"},
        "videos": {vid: _video(manifest, vid, counts.get(vid, 0)) for vid in sorted(manifest.subtitle_tracks)},
    }
    write_atomic(directory / "params.json", json.dumps(params, ensure_ascii=False, indent=2) + "\n")
    lines = "".join(json.dumps(r.to_json(), ensure_ascii=False) + "\n" for r in rows)
    write_atomic(directory / "segments.jsonl", lines)


def _video(manifest: Manifest, vid: str, segments: int) -> dict:
    timing = manifest.caption_timing.get(vid, NO_SHIFT)
    shifted = {"caption_timing": asdict(timing)} if timing != NO_SHIFT else {}
    return {"subtitle_track": manifest.subtitle_tracks[vid], "segments": segments, **shifted}


def read_manifest(directory: Path = MANIFEST_DIR) -> Manifest:
    params = json.loads((directory / "params.json").read_text(encoding="utf-8"))
    videos = params["videos"]
    with (directory / "segments.jsonl").open(encoding="utf-8") as f:
        rows = tuple(Row.from_json(json.loads(line)) for line in f if line.strip())
    return Manifest(
        dataset_version=params["dataset_version"],
        cleaning_version=params["cleaning_version"],
        subtitle_tracks={vid: v["subtitle_track"] for vid, v in videos.items()},
        rows=rows,
        caption_timing={vid: Timing(**v["caption_timing"]) for vid, v in videos.items() if "caption_timing" in v},
    )


@dataclass(frozen=True)
class Verdict:
    matched: tuple[str, ...]
    mismatched: tuple[str, ...]
    missing: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.mismatched and not self.missing


def compare(expected: Iterable[Row], rebuilt: Mapping[str, str]) -> Verdict:
    """Check rebuilt reference hashes (segment id -> sha256) against the manifest rows."""
    matched, mismatched, missing = [], [], []
    for row in expected:
        if row.id not in rebuilt:
            missing.append(row.id)
        elif rebuilt[row.id] == row.text_sha256:
            matched.append(row.id)
        else:
            mismatched.append(row.id)
    return Verdict(tuple(matched), tuple(mismatched), tuple(missing))


def check_compatible(manifest: Manifest, registry: Registry) -> list[str]:
    """Reasons the manifest cannot be verified with this registry and code; empty when it can."""
    problems = []
    if manifest.cleaning_version != CLEANING_VERSION:
        problems.append(f"manifest uses cleaning version {manifest.cleaning_version}, code is {CLEANING_VERSION}")
    if manifest.dataset_version != registry.version:
        problems.append(f"manifest is dataset version {manifest.dataset_version}, registry is {registry.version}")
    sources = {s.video_id: s for s in registry.sources}
    for vid, track in manifest.subtitle_tracks.items():
        if vid not in sources:
            problems.append(f"manifest video {vid} is not in the registry")
            continue
        if sources[vid].subtitle_track != track:
            problems.append(f"{vid}: manifest track {track}, registry track {sources[vid].subtitle_track}")
        if (cut := manifest.caption_timing.get(vid, NO_SHIFT)) != (wanted := sources[vid].caption_timing):
            problems.append(f"{vid}: manifest cut with caption timing {cut}, registry has {wanted}")
    for row in manifest.rows:
        if row.video_id not in manifest.subtitle_tracks:
            problems.append(f"segment {row.id} belongs to no manifest video")
            break
    return problems
