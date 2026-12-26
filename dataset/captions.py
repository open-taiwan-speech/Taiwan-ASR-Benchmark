"""WebVTT parsing and reference cleaning (step 0 of docs/research/03-methodology.md section 8.2).

Cleaning decides, per cue, the reference text and whether the cue is dropped. A dropped cue
also ends the segment it would have joined, so a segment never contains audio its reference
leaves out. Changing any rule here changes reference hashes: bump CLEANING_VERSION.
"""

import html
import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise

import regex

CLEANING_VERSION = "2"


class Drop(StrEnum):
    MUSIC = "music"  # cue marked with a music note: music only, or a sung lyric
    EXCLUDED_SPAN = "excluded_span"  # inside a span the registry excludes, e.g. an unmarked sung lyric
    SOUND_TAG_ONLY = "sound_tag_only"  # nothing but tags such as [掌聲] or (laughter)
    PARENTHETICAL_ONLY = "parenthetical_only"  # the whole cue is an editorial parenthesis
    EMPTY = "empty"  # nothing left after cleaning
    BEYOND_MEDIA = "beyond_media"  # the cue ends after the audio does


class Edit(StrEnum):
    SOUND_TAG = "sound_tag"
    PARENTHETICAL = "parenthetical"
    SPEAKER_DASH = "speaker_dash"
    SLASH_LINE_BREAK = "slash_line_break"


@dataclass(frozen=True)
class Cue:
    start_ms: int
    end_ms: int
    raw: str  # payload as published: markup stripped, entities decoded, line breaks kept


@dataclass(frozen=True)
class Timing:
    """Where a caption track's times fall in the audio: speech time = caption time + offset + drift.

    Some tracks run a constant distance ahead of or behind the speech, and one drifts like a track
    timed at 30 frames per second on 29.97 fps video. dataset/timing.py measures both from the audio.
    """

    offset_ms: int = 0
    drift_ms_per_min: int = 0

    def speech_ms(self, caption_ms: int) -> int:
        return max(0, caption_ms + self.offset_ms + caption_ms * self.drift_ms_per_min // 60_000)


NO_SHIFT = Timing()


@dataclass(frozen=True)
class CleanCue:
    start_ms: int
    end_ms: int
    raw: str
    text: str
    drop: Drop | None
    edits: frozenset[Edit]


# WebVTT writes milliseconds after a dot, SRT after a comma. Both forms are matched because an SRT
# cue pasted into a caption file shows up inside another cue's payload, with its arrow entity-escaped.
_TIMING = re.compile(r"((?:\d+:)?\d{2}:\d{2}[.,]\d{3})\s*-->\s*((?:\d+:)?\d{2}:\d{2}[.,]\d{3})")
_CUE_NUMBER = re.compile(r"\s*\d+\s*")
_TAG = re.compile(r"<[^>]*>")

_MUSIC = re.compile(r"[♪♫♬]")
_SOUND_WORDS = (
    "音樂|音乐|笑|笑聲|掌聲|鼓掌|歡呼|music|laughter|laughs|laughing|applause|cheering|cheers|inaudible|crosstalk"
)
_SOUND_TAG = re.compile(rf"\[[^\[\]]*\]|［[^［］]*］|[(（]\s*(?:{_SOUND_WORDS})\s*[)）]", re.IGNORECASE)
_PARENTHETICAL = re.compile(r"[(（][^()（）]*[)）]")
_SPEAKER_DASH = re.compile(r"^[ \t]*[-–—－]+[ \t]*(?!\d)", re.MULTILINE)
_SLASH_LINE_BREAK = re.compile(r"\s+[/／]\s+")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.;:!?，。、；：！？])")
_WHITESPACE = re.compile(r"\s+")


def parse_vtt(text: str) -> list[Cue]:
    """Cues of a WebVTT file. A timing line inside a payload starts a new cue, as in the WebVTT parser,
    and a bare number just before it is that cue's SRT index, not caption text."""
    cues = []
    for block in re.split(r"\n[ \t]*\n", text.replace("\r\n", "\n")):
        lines = [html.unescape(_TAG.sub("", line)) for line in block.strip("\n").split("\n")]
        starts = [i for i, line in enumerate(lines) if _TIMING.search(line)]
        for i, end in pairwise([*starts, len(lines)]):
            payload = lines[i + 1 : end]
            if end < len(lines) and payload and _CUE_NUMBER.fullmatch(payload[-1]):
                payload.pop()
            m = _TIMING.search(lines[i])
            cues.append(Cue(_timestamp_ms(m.group(1)), _timestamp_ms(m.group(2)), "\n".join(payload).strip("\n")))
    return sorted(cues, key=lambda c: (c.start_ms, c.end_ms))


def _timestamp_ms(value: str) -> int:
    *hm, sec = value.split(":")
    hours, minutes = (int(hm[0]), int(hm[1])) if len(hm) == 2 else (0, int(hm[0]))
    seconds, millis = re.split(r"[.,]", sec)
    return ((hours * 60 + minutes) * 60 + int(seconds)) * 1000 + int(millis)


def clean_text(raw: str) -> tuple[str, Drop | None, frozenset[Edit]]:
    """Reference text for one cue, the reason it is dropped (if it is), and the rules that changed it."""
    if _MUSIC.search(raw):
        return "", Drop.MUSIC, frozenset()
    edits = set()
    text, n = _SPEAKER_DASH.subn("", raw)
    if n:
        edits.add(Edit.SPEAKER_DASH)
    text = text.replace("\n", " ")
    text, n = _SOUND_TAG.subn("", text)
    if n:
        edits.add(Edit.SOUND_TAG)
        if not text.strip():
            return "", Drop.SOUND_TAG_ONLY, frozenset(edits)
    text, n = _PARENTHETICAL.subn("", text)
    if n:
        edits.add(Edit.PARENTHETICAL)
        if not text.strip():
            return "", Drop.PARENTHETICAL_ONLY, frozenset(edits)
    text, n = _SLASH_LINE_BREAK.subn(" ", text)
    if n:
        edits.add(Edit.SLASH_LINE_BREAK)
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", _WHITESPACE.sub(" ", text)).strip()
    if not text:
        return "", Drop.EMPTY, frozenset(edits)
    return text, None, frozenset(edits)


class Residue(StrEnum):
    """Text in a cleaned reference that no speaker said and no system should write."""

    TIMING = "timing"  # a cue timing line or timestamp
    TAG = "tag"  # markup such as <i>, <c.colour> or {\an8}
    ENTITY = "entity"  # an HTML entity left encoded
    INVISIBLE = "invisible"  # a control, zero-width or other format character
    PRIVATE_USE = "private_use"  # a code point a broadcaster font maps to a glyph: no system can output it


_RESIDUE = {
    Residue.TIMING: regex.compile(r"-->|\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3}"),
    Residue.TAG: regex.compile(r"<[^<>]*>|\{\\[^}]*\}"),
    Residue.ENTITY: regex.compile(r"&(?:[a-zA-Z][a-zA-Z0-9]*|#[0-9]+|#[xX][0-9a-fA-F]+);"),
    Residue.INVISIBLE: regex.compile(r"[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]"),
    Residue.PRIVATE_USE: regex.compile(r"\p{Co}"),
}


def residue(text: str) -> frozenset[Residue]:
    return frozenset(kind for kind, pattern in _RESIDUE.items() if pattern.search(text))


def clean_cues(
    cues: Iterable[Cue], *, duration_ms: int, exclude: Iterable[tuple[int, int]] = (), timing: Timing = NO_SHIFT
) -> list[CleanCue]:
    """Cleaned cues in audio time: `timing` moves each cue onto its speech before the checks run, so
    `exclude` spans and `duration_ms` are read in the video's own time."""
    exclude = tuple(exclude)
    out = []
    for cue in cues:
        start_ms, end_ms = timing.speech_ms(cue.start_ms), timing.speech_ms(cue.end_ms)
        if end_ms > duration_ms:
            text, drop, edits = "", Drop.BEYOND_MEDIA, frozenset()
        elif any(2 * start <= start_ms + end_ms <= 2 * end for start, end in exclude):
            text, drop, edits = "", Drop.EXCLUDED_SPAN, frozenset()
        else:
            text, drop, edits = clean_text(cue.raw)
        out.append(CleanCue(start_ms, end_ms, cue.raw, text, drop, edits))
    return out
