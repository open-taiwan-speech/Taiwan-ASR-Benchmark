"""A benchmark data folder: <language>/metadata.jsonl and the audio files it names, as the Hugging
Face dataset and `python -m dataset.build` lay it out.

`twasr manifest` turns the folder into the manifest an engine reads, which holds no reference text.
`twasr check-data` compares it with the rebuild manifest the benchmark publishes, which holds a hash
of each reference and never its text. A copy that matches holds exactly the published references,
however it was obtained.

Standard library only, like `twasr run` and `twasr validate`.
"""

import hashlib
import json
import wave
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from twasr.contract import LANGUAGES, ContractError, ManifestEntry, check, read_jsonl

PACKAGE = Path(__file__).parent


def shipped(folder: str) -> Path | None:
    """A folder of the repository that twasr reads, such as `adapters/models`.

    An installed package carries a copy in `twasr/_shipped/`, which pyproject.toml puts there. A
    source checkout has no copy and reads the folder in place.
    """
    for path in (PACKAGE / "_shipped" / Path(folder).name, PACKAGE.parents[1] / folder):
        if path.is_dir():
            return path
    return None


REBUILD_MANIFEST = shipped("dataset/rebuild_manifest")


@dataclass(frozen=True)
class AudioFormat:
    codec: str
    sampling_rate: int
    channels: int


def audio_format(path: Path) -> AudioFormat | None:
    """The codec, sample rate and channel count in a FLAC or WAV header; None for anything else."""
    with path.open("rb") as file:
        head = file.read(26)
    if head[:4] == b"fLaC" and len(head) == 26 and head[4] & 0x7F == 0:
        # STREAMINFO, always the first block: 20 bits of sample rate, then 3 bits of channels - 1.
        bits = int.from_bytes(head[18:26], "big")
        return AudioFormat("flac", bits >> 44, ((bits >> 41) & 0b111) + 1)
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        try:
            with wave.open(str(path)) as file:
                return AudioFormat("wav", file.getframerate(), file.getnchannels())
        except (wave.Error, EOFError):
            return None
    return None


def build_manifest(data: Path, languages: Iterable[str], per_language: int | None = None) -> list[ManifestEntry]:
    """Every clip of `languages` in `data`, or `per_language` clips of each spread evenly over the clip
    lengths, so a small sample still holds the shortest and the longest audio."""
    entries: list[ManifestEntry] = []
    problems: list[str] = []
    for language in languages:
        path = data / language / "metadata.jsonl"
        if not path.exists():
            problems.append(f"{path}: not found")
            continue
        records, found = read_jsonl(path, "metadata")
        problems += found
        clips = sorted((record for _, record in records), key=lambda clip: (clip.get("duration") or 0, clip["id"]))
        if per_language is not None and per_language < len(clips):
            clips = [clips[(2 * index + 1) * len(clips) // (2 * per_language)] for index in range(per_language)]
        for clip in sorted(clips, key=lambda clip: clip["id"]):
            audio = (data / language / _file_name(clip)).resolve()
            found_format = audio_format(audio) if audio.is_file() else None
            if found_format is None:
                problems.append(f"{audio}: {'not FLAC or WAV' if audio.is_file() else 'not found'}")
                continue
            entry = ManifestEntry(clip["id"], str(audio), language, found_format.sampling_rate, clip.get("duration"))
            found = check(asdict(entry), "manifest")
            problems += [f"{path}: id {clip['id']!r}: {problem}" for problem in found]
            if not found:
                entries.append(entry)
    if problems:
        raise ContractError(problems)
    return entries


@dataclass(frozen=True)
class DataCheck:
    version: str  # dataset_version of the rebuild manifest
    counts: dict[str, Counter]  # language -> outcome -> segments, plus "scored" among the matches
    problems: dict[str, list[str]]  # outcome -> segment ids, or file:line for an unreadable line

    @property
    def is_benchmark(self) -> bool:
        """Every segment present matches the rebuild manifest. Some may be missing."""
        return set(self.problems) <= {"missing"}


OUTCOMES = ("reference differs", "status differs", "extra", "unreadable", "no audio", "audio format differs")
"""What makes a segment not the benchmark's, besides being missing."""


def check_data(data: Path, rebuild_manifest: Path) -> DataCheck:
    """Compare every segment in `data` with the rebuild manifest: id and language, reference hash,
    reference type and scoring status, and an audio file in the format the manifest names."""
    params = json.loads((rebuild_manifest / "params.json").read_text(encoding="utf-8"))
    expected = {row["id"]: row for row in _jsonl(rebuild_manifest / "segments.jsonl")}
    audio = params["audio"]
    expected_format = AudioFormat(audio["codec"], audio["sample_rate"], audio["channels"])

    counts: dict[str, Counter] = {language: Counter() for language in LANGUAGES}
    problems: dict[str, list[str]] = {}
    seen: set[str] = set()
    found_any = False
    for language in LANGUAGES:
        path = data / language / "metadata.jsonl"
        if not path.exists():
            continue
        found_any = True
        records, unreadable = read_jsonl(path, "metadata")
        counts[language]["unreadable"] += len(unreadable)
        if unreadable:
            problems.setdefault("unreadable", []).extend(problem.split(": ")[0] for problem in unreadable)
        for _, record in records:
            seen.add(record["id"])
            outcome = _outcome(record, expected.get(record["id"]), data / language, expected_format)
            counts[language][outcome] += 1
            if outcome == "match":
                counts[language]["scored"] += record.get("scored", True)
            else:
                problems.setdefault(outcome, []).append(record["id"])
    if not found_any:
        raise ContractError([f"{data}: no <language>/metadata.jsonl"])
    for clip_id, row in expected.items():
        if clip_id not in seen:
            counts[row["language"]]["missing"] += 1
            problems.setdefault("missing", []).append(clip_id)
    return DataCheck(params["dataset_version"], counts, problems)


def read_rebuild_manifest(folder: Path) -> list[dict[str, Any]]:
    """The rows of a rebuild manifest: one per segment of the benchmark, with no reference text."""
    return _jsonl(folder / "segments.jsonl")


@dataclass(frozen=True)
class Revision:
    """The identity of a rebuild manifest: its dataset version and a hash of everything it pins."""

    version: str  # dataset_version in params.json
    sha256: str  # of params.json and segments.jsonl, parsed, so line endings and layout do not count

    @property
    def name(self) -> str:
        """The revision to cite, and the tag of the Hugging Face copy that matches it."""
        return f"v{self.version}-{self.sha256[:8]}"


def manifest_revision(folder: Path) -> Revision:
    params = json.loads((folder / "params.json").read_text(encoding="utf-8"))
    content = {"params": params, "segments": read_rebuild_manifest(folder)}
    canonical = json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return Revision(params["dataset_version"], hashlib.sha256(canonical.encode("utf-8")).hexdigest())


def _outcome(record: dict[str, Any], row: dict[str, Any] | None, folder: Path, expected: AudioFormat) -> str:
    if row is None or not row["language"] == record["language"] == folder.name:
        return "extra"
    if hashlib.sha256(record["text"].encode("utf-8")).hexdigest() != row["text_sha256"]:
        return "reference differs"
    if record["reference_type"] != row["reference_type"] or record.get("scored", True) != row["scored"]:
        return "status differs"
    audio = folder / _file_name(record)
    if not audio.is_file():
        return "no audio"
    return "match" if audio_format(audio) == expected else "audio format differs"


def _file_name(record: dict[str, Any]) -> str:
    return record.get("file_name") or f"audio/{record['id']}.flac"


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
