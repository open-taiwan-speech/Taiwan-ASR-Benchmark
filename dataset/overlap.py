"""Checks that no source video repeats another, so the dataset never holds the same speech twice.

Two videos repeat each other when they share a programme and a broadcast episode, or when their captions
overlap: a re-upload, a segment of an episode already used whole, a highlight cut or a trailer. Caption
overlap is the share of the shorter video's caption shingles that the other video also has. A shingle is
8 Han characters in a row, punctuation and spaces removed, or 6 English words. Among the 37 videos of
version 0.3.0 the largest share between any two is 0.0065 (2026-12-26), and among the 86 of version 0.4.0 it
is 0.0143 (2026-12-27), so THRESHOLD leaves a wide margin while any repeated passage of a few sentences
still crosses it.

Version 0.3.0 holds three broadcast episodes cut into several videos, each a different story of the
episode. They are listed in SHARED_EPISODES and are the only programme and episode pairs that may repeat.

    uv run python -m dataset.overlap --data-dir data    # check every registered video's cached captions
"""

import argparse
import itertools
import re
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from dataset.captions import CleanCue, clean_cues, parse_vtt
from dataset.registry import REGISTRY_PATH, Language, Source, load_registry

THRESHOLD = 0.05
HAN_SHINGLE = 8
WORD_SHINGLE = 6

SHARED_EPISODES = (
    frozenset({"nn7WZCnIeNg", "qn6eBu5p8zk", "Rfyuzu1Zgj8"}),  # 客家新聞雜誌 1024
    frozenset({"Q0Do_tJmsX8", "F8QY8oPtM-Y", "vGs003-AZZ0"}),  # 客家新聞雜誌 1022
    frozenset({"V-QgQZ1nV_4", "CyDnQAoT1vc"}),  # 我們的島 1386
)

_NOT_HAN_OR_ALNUM = re.compile(r"[^\u3400-\u9fffA-Za-z0-9]")
_WORD = re.compile(r"[a-z0-9']+")


@dataclass(frozen=True)
class Repeat:
    a: str
    b: str
    kind: str  # "episode" or "captions"
    share: float  # caption overlap; 1.0 for an episode repeat


def shingles(text: str, language: Language) -> frozenset[str]:
    if language == Language.EN:
        words = _WORD.findall(text.lower())
        return frozenset(" ".join(words[i : i + WORD_SHINGLE]) for i in range(len(words) - WORD_SHINGLE + 1))
    chars = _NOT_HAN_OR_ALNUM.sub("", text)
    return frozenset(chars[i : i + HAN_SHINGLE] for i in range(len(chars) - HAN_SHINGLE + 1))


def caption_shingles(cues: Iterable[CleanCue], language: Language) -> frozenset[str]:
    return shingles("\n".join(c.text for c in cues if c.drop is None), language)


def share(a: frozenset[str], b: frozenset[str]) -> float:
    """The share of the smaller set that the other set also holds; 0 when either is empty."""
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def episode_repeats(sources: Iterable[Source]) -> list[Repeat]:
    groups = defaultdict(list)
    for s in sources:
        if s.episode is not None:
            groups[s.programme, s.episode].append(s.video_id)
    repeats = []
    for ids in groups.values():
        if len(ids) > 1 and not any(set(ids) <= allowed for allowed in SHARED_EPISODES):
            repeats += [Repeat(a, b, "episode", 1.0) for a, b in itertools.combinations(sorted(ids), 2)]
    return repeats


def caption_repeats(texts: Mapping[str, tuple[Language, frozenset[str]]]) -> list[Repeat]:
    """Every pair of videos in the same language whose captions overlap by THRESHOLD or more."""
    repeats = []
    for a, b in itertools.combinations(sorted(texts), 2):
        (lang_a, set_a), (lang_b, set_b) = texts[a], texts[b]
        if lang_a == lang_b and (s := share(set_a, set_b)) >= THRESHOLD:
            repeats.append(Repeat(a, b, "captions", round(s, 4)))
    return repeats


def check(sources: Iterable[Source], cues: Mapping[str, list[CleanCue]]) -> list[Repeat]:
    """Episode repeats among `sources`, and caption repeats among those whose cues are given."""
    sources = list(sources)
    texts = {
        s.video_id: (s.language, caption_shingles(cues[s.video_id], s.language)) for s in sources if s.video_id in cues
    }
    return episode_repeats(sources) + caption_repeats(texts)


def describe(repeats: Iterable[Repeat]) -> str:
    return "\n  ".join(f"{r.a} {r.b} {r.kind} {r.share}" for r in repeats)


def _cached_cues(source: Source, data_dir: Path) -> list[CleanCue] | None:
    vtt = data_dir / "cache" / source.video_id / f"subtitles.{source.subtitle_track}.vtt"
    if not vtt.exists():
        return None
    exclude = [(e.start_ms, e.end_ms) for e in source.exclude]
    cues = parse_vtt(vtt.read_text(encoding="utf-8"))
    return clean_cues(cues, duration_ms=10**10, exclude=exclude, timing=source.caption_timing)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dataset.overlap", description=__doc__.split("\n\n")[0])
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--registry", type=Path, default=REGISTRY_PATH, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    sources = load_registry(args.registry).sources
    cues = {s.video_id: c for s in sources if (c := _cached_cues(s, args.data_dir)) is not None}
    repeats = check(sources, cues)
    print(f"videos checked: {len(cues)} with captions of {len(sources)}; repeats: {len(repeats)}")
    if repeats:
        print("  " + describe(repeats), file=sys.stderr)
    return 2 if repeats else 0


if __name__ == "__main__":
    raise SystemExit(main())
