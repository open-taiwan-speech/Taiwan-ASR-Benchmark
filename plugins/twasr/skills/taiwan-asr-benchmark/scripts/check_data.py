"""Check a benchmark data directory against the rebuild manifest committed in a twasr checkout.

    python3 check_data.py DATA_DIR --checkout TWASR_HOME

Every reference is hashed and compared with the manifest, so a download and a rebuild that both pass
hold the same references. Prints ids and counts only, never reference text. Standard library only.
Exit status: 0 when every segment matches, 1 when some are only missing, 2 when the copy is not the
benchmark's (a reference differs, a segment is extra, an audio file is absent, or scoring status differs).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

LANGUAGES = ("nan-TW", "hak-TW", "zh-TW", "en")
SHOWN = 5


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("data_dir", type=Path, help="directory with <language>/metadata.jsonl and audio")
    parser.add_argument("--checkout", type=Path, required=True, help="the Taiwan-ASR-Benchmark checkout")
    args = parser.parse_args(argv)

    manifest_dir = args.checkout / "dataset" / "rebuild_manifest"
    params = json.loads((manifest_dir / "params.json").read_text(encoding="utf-8"))
    expected = {row["id"]: row for row in _jsonl(manifest_dir / "segments.jsonl")}
    print(f"Rebuild manifest: dataset version {params['dataset_version']}, {len(expected)} segments")
    report = args.data_dir / "build_report.json"
    if report.exists():
        built = json.loads(report.read_text(encoding="utf-8")).get("dataset_version")
        print(f"{report}: dataset version {built}")

    counts: dict[str, Counter] = {language: Counter() for language in LANGUAGES}
    problems: dict[str, list[str]] = {}
    seen: set[str] = set()
    for language in LANGUAGES:
        metadata = args.data_dir / language / "metadata.jsonl"
        if not metadata.exists():
            continue
        for record in _jsonl(metadata):
            clip_id = record["id"]
            seen.add(clip_id)
            row = expected.get(clip_id)
            if row is None or row["language"] != language:
                outcome = "extra"
            elif hashlib.sha256(record["text"].encode("utf-8")).hexdigest() != row["text_sha256"]:
                outcome = "differ"
            elif record.get("scored", True) != row["scored"]:
                outcome = "scored status differs"
            elif not (args.data_dir / language / record["file_name"]).is_file():
                outcome = "no audio"
            else:
                outcome = "match"
            counts[language][outcome] += 1
            if outcome == "match":
                counts[language]["scored"] += bool(row["scored"])
            else:
                problems.setdefault(outcome, []).append(clip_id)
    for clip_id, row in expected.items():
        if clip_id not in seen:
            counts[row["language"]]["missing"] += 1
            problems.setdefault("missing", []).append(clip_id)

    print(f"\n{'language':<9}{'match':>7}{'scored':>8}{'missing':>9}  other problems")
    for language in LANGUAGES:
        c = counts[language]
        other = ", ".join(f"{c[k]} {k}" for k in ("differ", "extra", "no audio", "scored status differs") if c[k])
        print(f"{language:<9}{c['match']:>7}{c['scored']:>8}{c['missing']:>9}  {other or 'none'}")
    for outcome, ids in problems.items():
        shown = ", ".join(ids[:SHOWN]) + (f" and {len(ids) - SHOWN} more" if len(ids) > SHOWN else "")
        print(f"{outcome}: {shown}", file=sys.stderr)

    if set(problems) - {"missing"}:
        print("\nNOT the benchmark's data: some segments differ from the published manifest. Do not score on it.")
        return 2
    if problems:
        print("\nEvery segment present matches; some are missing. Scores cover the matched segments only.")
        return 1
    print("\nEvery segment matches the published manifest.")
    return 0


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


if __name__ == "__main__":
    raise SystemExit(main())
