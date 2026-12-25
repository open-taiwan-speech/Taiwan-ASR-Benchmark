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

CLEANING_VERSION = "1"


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
class CleanCue:
    start_ms: int
    end_ms: int
    raw: str
    text: str
    drop: Drop | None
    edits: frozenset[Edit]


_TIMING = re.compile(r"((?:\d+:)?\d{2}:\d{2}\.\d{3})\s+-->\s+((?:\d+:)?\d{2}:\d{2}\.\d{3})")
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
    cues = []
    for block in re.split(r"\n[ \t]*\n", text.replace("\r\n", "\n")):
        lines = block.strip("\n").split("\n")
        for i, line in enumerate(lines):
            if m := _TIMING.search(line):
                payload = html.unescape(_TAG.sub("", "\n".join(lines[i + 1 :]))).strip("\n")
                cues.append(Cue(_timestamp_ms(m.group(1)), _timestamp_ms(m.group(2)), payload))
                break
    return sorted(cues, key=lambda c: (c.start_ms, c.end_ms))


def _timestamp_ms(value: str) -> int:
    *hm, sec = value.split(":")
    hours, minutes = (int(hm[0]), int(hm[1])) if len(hm) == 2 else (0, int(hm[0]))
    seconds, millis = sec.split(".")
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


def clean_cues(cues: Iterable[Cue], *, duration_ms: int, exclude: Iterable[tuple[int, int]] = ()) -> list[CleanCue]:
    exclude = tuple(exclude)
    out = []
    for cue in cues:
        mid2 = cue.start_ms + cue.end_ms
        if cue.end_ms > duration_ms:
            text, drop, edits = "", Drop.BEYOND_MEDIA, frozenset()
        elif any(2 * start <= mid2 <= 2 * end for start, end in exclude):
            text, drop, edits = "", Drop.EXCLUDED_SPAN, frozenset()
        else:
            text, drop, edits = clean_text(cue.raw)
        out.append(CleanCue(cue.start_ms, cue.end_ms, cue.raw, text, drop, edits))
    return out
