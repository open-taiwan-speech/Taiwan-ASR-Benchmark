"""Count reference patterns without printing or copying any reference text.

Run with a dataset directory containing LANGUAGE/metadata.jsonl. Counts describe
surface patterns, not scoring errors or the audio's pronunciation. Each file is
read once, hashed, and checked for modification while reading. Missing languages
are reported as unavailable, never as zero pattern incidence.
"""

import argparse
import hashlib
import html
import json
import re
import unicodedata
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

LANGUAGES = ("zh-TW", "en", "nan-TW", "hak-TW")
HAN = re.compile(r"[\u3400-\u9fff\U00020000-\U000323af]")
NUMERAL = r"[0-9零〇一二兩两三四五六七八九十百千萬万億亿幺]+"
PATTERNS = {
    "roc_year": rf"民[國国]\s*{NUMERAL}\s*年",
    "short_digit_year": r"(?<!\d)\d{2,3}\s*年",
    "western_year_candidate": r"(?<!\d)(?:19|20)\d{2}(?!\d)",
    "digit_run": r"\d+",
    "long_digit_run": r"\d{3,}",
    "percentage": rf"(?:\d+(?:\.\d+)?\s*%|百分之\s*{NUMERAL}(?:[點点]{NUMERAL})?)",
    "decimal": rf"(?:\d+\.\d+|{NUMERAL}[點点]{NUMERAL})",
    "thousands_separator": r"(?<!\d)\d{1,3}(?:,\d{3})+(?!\d)",
    "date_candidate": rf"(?:\d{{1,4}}[-/]\d{{1,2}}(?:[-/]\d{{1,2}})?|{NUMERAL}月{NUMERAL}[日號号])",
    "ordinal": rf"第\s*{NUMERAL}",
    "digit_measure": r"\d+\s*(?:公斤|公尺|公里|[個个位次件隻只本張张台臺套家戶户人名歲岁元塊块克米])",
    "latin_word": r"[A-Za-z]+",
    "editorial_bracket_span": r"\([^)]*\)|\[[^]]*\]|<[^>]*>|【[^】]*】",
    "oclock": r"\bo['’]clock\b",
}
COMPILED = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in PATTERNS.items()}
CHARACTERS = "兩两二幺一台臺裡裏著着呃嗯唔啊喔欸吧啦囉耶"


def audit_texts(texts):
    """Return only aggregate counters; suitable for synthetic tests or metadata."""
    occurrences = Counter(dict.fromkeys([*PATTERNS, "latin_in_han", "fullwidth"], 0))
    utterances = occurrences.copy()
    characters = Counter(dict.fromkeys(CHARACTERS, 0))
    character_utterances = characters.copy()
    count = raw_characters = 0
    for raw in texts:
        count += 1
        raw_characters += len(raw)
        text = unicodedata.normalize("NFKC", raw)
        hits = {name: len(pattern.findall(text)) for name, pattern in COMPILED.items()}
        hits["latin_in_han"] = hits["latin_word"] if HAN.search(text) else 0
        hits["fullwidth"] = len(re.findall(r"[\u3000\uff01-\uff60\uffe0-\uffe6]", raw))
        occurrences.update(hits)
        utterances.update({name: int(value > 0) for name, value in hits.items()})
        characters.update({char: raw.count(char) for char in CHARACTERS})
        character_utterances.update({char: int(char in raw) for char in CHARACTERS})
    return {
        "utterances": count,
        "raw_characters": raw_characters,
        "pattern_occurrences": dict(occurrences),
        "pattern_utterances": dict(utterances),
        "character_occurrences": dict(characters),
        "character_utterances": dict(character_utterances),
    }


def audit_metadata(root: Path, field: str = "text") -> dict:
    report = {
        "observed_at_utc": datetime.now(UTC).isoformat(),
        "unit": "benchmark_utterances",
        "field": field,
        "languages": {},
    }
    for language in LANGUAGES:
        path = root / language / "metadata.jsonl"
        if not path.is_file():
            report["languages"][language] = {"status": "metadata_unavailable"}
            continue
        before = path.stat()
        content = path.read_bytes()
        after = path.stat()
        records = []
        for line_number, line in enumerate(content.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError):
                raise ValueError(f"invalid JSON in {language}/metadata.jsonl at line {line_number}") from None
            if not isinstance(record, dict) or not isinstance(record.get(field), str):
                raise ValueError(f"missing string field {field!r} in {language}, line {line_number}")
            records.append(record)
        report["languages"][language] = {
            "status": "available",
            "file": f"{language}/metadata.jsonl",
            "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            "unchanged_during_read": (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
            "reference_types": dict(Counter(record.get("reference_type", "unspecified") for record in records)),
            **audit_texts(record[field] for record in records),
        }
    return report


def audit_cached_cues(root: Path) -> dict:
    """Audit cached captions from videos already represented in per-language audio.

    This is an explicitly selected fallback during dataset construction. These
    counts include editorial text that the build may remove and are NOT counts
    of the final benchmark references. No audio or subtitle text is emitted.
    """
    report = {
        "observed_at_utc": datetime.now(UTC).isoformat(),
        "unit": "cached_subtitle_cues_not_benchmark_utterances",
        "languages": {},
    }
    for language in LANGUAGES:
        videos = {path.name[:11] for path in (root / language / "audio").glob("*.flac")}
        texts, snapshots = [], []
        for video in sorted(videos):
            paths = sorted((root / "cache" / video).glob("subtitles*.vtt"))
            if len(paths) != 1:
                raise ValueError(f"expected one subtitle file for {video}; found {len(paths)}")
            path = paths[0]
            before = path.stat()
            content = path.read_bytes()
            after = path.stat()
            snapshots.append(
                {
                    "file": str(path.relative_to(root)),
                    "bytes": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "unchanged_during_read": (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
                }
            )
            for block in re.split(r"\n\s*\n", content.decode("utf-8-sig").replace("\r", "")):
                lines = block.splitlines()
                timestamps = [i for i, line in enumerate(lines) if "-->" in line]
                if timestamps:
                    text = html.unescape(re.sub(r"<[^>]+>", "", " ".join(lines[timestamps[0] + 1 :])))
                    if text.strip():
                        texts.append(text)
        counts = audit_texts(texts)
        counts["cues"] = counts.pop("utterances")
        counts["pattern_cues"] = counts.pop("pattern_utterances")
        counts["character_cues"] = counts.pop("character_utterances")
        report["languages"][language] = {"videos": len(snapshots), "snapshots": snapshots, **counts}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path)
    parser.add_argument("--field", default="text", choices=("text", "text_raw"))
    parser.add_argument("--cached-cues", action="store_true", help="audit cached cues, not final benchmark references")
    args = parser.parse_args()
    if not args.data_root.is_dir():
        parser.error("data_root must be an existing dataset directory")
    report = audit_cached_cues(args.data_root) if args.cached_cues else audit_metadata(args.data_root, args.field)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
