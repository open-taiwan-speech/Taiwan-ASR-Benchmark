"""Parse dataset/sources.yaml into typed records.

The registry is the only home of rights information. Parsing is strict: an unknown key,
a missing required field or a record without a rights holder is a RegistryError.

A record with `withdrawn: YYYY-MM-DD` names a video a rights holder's takedown removed on that
date. It stays in the file as the record of the takedown, and the pipeline skips it.
"""

import datetime as dt
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import yaml

from dataset.captions import NO_SHIFT, Timing

REGISTRY_PATH = Path(__file__).with_name("sources.yaml")

VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_TIMESTAMP = re.compile(r"(\d+):([0-5]\d):([0-5]\d)\.(\d{3})")


class Language(StrEnum):
    NAN_TW = "nan-TW"
    HAK_TW = "hak-TW"
    ZH_TW = "zh-TW"
    EN = "en"


class ReferenceType(StrEnum):
    VERBATIM = "verbatim"
    MANDARIN_RENDERING = "mandarin_rendering"


class Genre(StrEnum):
    NEWS = "news"
    DOCUMENTARY = "documentary"
    TALK = "talk"


class RegistryError(ValueError):
    pass


@dataclass(frozen=True)
class ExcludedSpan:
    start_ms: int
    end_ms: int
    reason: str


@dataclass(frozen=True)
class Source:
    video_id: str
    url: str
    language: Language
    reference_type: ReferenceType
    subtitle_track: str
    channel: str
    programme: str
    episode: str | None
    genre: Genre
    publish_date: dt.date
    rights_holder: str
    rights_note: str | None
    terms_url: str | None
    license: str
    exclude: tuple[ExcludedSpan, ...]
    caption_timing: Timing = NO_SHIFT
    withdrawn: dt.date | None = None  # the date a rights holder's takedown removed the video


@dataclass(frozen=True)
class Registry:
    version: str
    sources: tuple[Source, ...]  # active sources only: what build, verify and flag read
    withdrawn: tuple[Source, ...] = ()  # sources a takedown removed


_REQUIRED = {
    "video_id",
    "url",
    "language",
    "reference_type",
    "subtitle_track",
    "channel",
    "programme",
    "genre",
    "publish_date",
    "rights_holder",
    "license",
}
_OPTIONAL = {"episode", "rights_note", "terms_url", "exclude", "caption_timing", "withdrawn"}
_TIMING_KEYS = {"offset_ms", "drift_ms_per_min"}
MAX_SHIFT_MS = 5_000  # a measured correction larger than this is a wrong caption track, not a timing error


def load_registry(path: Path = REGISTRY_PATH) -> Registry:
    return parse_registry(path.read_text(encoding="utf-8"))


def parse_registry(text: str) -> Registry:
    try:
        doc = yaml.safe_load(text)
    except ValueError as e:  # PyYAML raises it for an impossible date such as 2026-13-01
        raise RegistryError(f"registry: {e}") from None
    if not isinstance(doc, dict) or set(doc) != {"version", "sources"}:
        raise RegistryError("registry must be a mapping with exactly the keys 'version' and 'sources'")
    if not isinstance(doc["version"], str) or not doc["version"]:
        raise RegistryError("'version' must be a non-empty string")
    if not isinstance(doc["sources"], list) or not doc["sources"]:
        raise RegistryError("'sources' must be a non-empty list")
    sources = tuple(_parse_source(i, rec) for i, rec in enumerate(doc["sources"]))
    seen: set[str] = set()
    for s in sources:
        if s.video_id in seen:
            raise RegistryError(f"duplicate video_id {s.video_id}")
        seen.add(s.video_id)
    return Registry(
        version=doc["version"],
        sources=tuple(s for s in sources if s.withdrawn is None),
        withdrawn=tuple(s for s in sources if s.withdrawn is not None),
    )


def _parse_source(index: int, rec: object) -> Source:
    where = f"sources[{index}]"
    if not isinstance(rec, dict):
        raise RegistryError(f"{where} must be a mapping")
    where = f"{where} ({rec.get('video_id', '?')})"
    if unknown := set(rec) - _REQUIRED - _OPTIONAL:
        raise RegistryError(f"{where}: unknown keys {sorted(unknown)}")
    if missing := sorted(k for k in _REQUIRED if rec.get(k) in (None, "")):
        raise RegistryError(f"{where}: missing required {missing}")
    for key in (_REQUIRED | _OPTIONAL) - {"publish_date", "exclude", "caption_timing", "withdrawn"}:
        value = rec.get(key)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise RegistryError(f"{where}: '{key}' must be a non-empty string")

    video_id = rec["video_id"]
    if not VIDEO_ID.fullmatch(video_id):
        raise RegistryError(f"{where}: malformed video_id")
    if rec["url"] != f"https://www.youtube.com/watch?v={video_id}":
        raise RegistryError(f"{where}: url must be the canonical watch URL of {video_id}")
    if not isinstance(rec["publish_date"], dt.date):
        raise RegistryError(f"{where}: publish_date must be a YYYY-MM-DD date")
    if "withdrawn" in rec and not isinstance(rec["withdrawn"], dt.date):
        raise RegistryError(f"{where}: withdrawn must be a YYYY-MM-DD date")
    try:
        language = Language(rec["language"])
        reference_type = ReferenceType(rec["reference_type"])
        genre = Genre(rec["genre"])
    except ValueError as e:
        raise RegistryError(f"{where}: {e}") from None

    return Source(
        video_id=video_id,
        url=rec["url"],
        language=language,
        reference_type=reference_type,
        subtitle_track=rec["subtitle_track"],
        channel=rec["channel"],
        programme=rec["programme"],
        episode=rec.get("episode"),
        genre=genre,
        publish_date=rec["publish_date"],
        rights_holder=rec["rights_holder"].strip(),
        rights_note=rec.get("rights_note"),
        terms_url=rec.get("terms_url"),
        license=rec["license"],
        exclude=tuple(_parse_span(where, span) for span in rec.get("exclude") or ()),
        caption_timing=_parse_timing(where, rec["caption_timing"]) if "caption_timing" in rec else NO_SHIFT,
        withdrawn=rec.get("withdrawn"),
    )


def _parse_timing(where: str, timing: object) -> Timing:
    if not isinstance(timing, dict) or not timing or set(timing) - _TIMING_KEYS:
        raise RegistryError(f"{where}: caption_timing takes offset_ms and drift_ms_per_min")
    values = {k: timing.get(k, 0) for k in _TIMING_KEYS}
    if not all(type(v) is int and abs(v) <= MAX_SHIFT_MS for v in values.values()):
        raise RegistryError(f"{where}: caption_timing values must be whole milliseconds within {MAX_SHIFT_MS}")
    return Timing(**values)


def _parse_span(where: str, span: object) -> ExcludedSpan:
    if not isinstance(span, dict) or set(span) != {"start", "end", "reason"}:
        raise RegistryError(f"{where}: each exclude entry needs exactly start, end and reason")
    start, end = _timestamp_ms(where, span["start"]), _timestamp_ms(where, span["end"])
    if start >= end:
        raise RegistryError(f"{where}: exclude span must end after it starts")
    if not isinstance(span["reason"], str) or not span["reason"]:
        raise RegistryError(f"{where}: exclude reason must be a non-empty string")
    return ExcludedSpan(start_ms=start, end_ms=end, reason=span["reason"])


def _timestamp_ms(where: str, value: object) -> int:
    m = _TIMESTAMP.fullmatch(value) if isinstance(value, str) else None
    if not m:
        raise RegistryError(f"{where}: timestamp {value!r} is not HH:MM:SS.mmm")
    h, mi, s, ms = map(int, m.groups())
    return ((h * 60 + mi) * 60 + s) * 1000 + ms
