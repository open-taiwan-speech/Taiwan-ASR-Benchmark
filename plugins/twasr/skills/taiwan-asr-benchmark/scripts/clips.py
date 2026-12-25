"""Show each clip's reference beside the engine's raw output, with warnings for the usual adapter faults.

    python3 clips.py RUN_DIR --dataset DATA_DIR [--scores SCORES_DIR] [--worst N]

The output holds reference text and transcripts of copyrighted broadcasts. Read it on this machine;
never paste it into a commit, issue, pull request or anything public. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

LANGUAGES = ("nan-TW", "hak-TW", "zh-TW", "en")
MARKUP = re.compile(r"<\|[^|]*\|>|\[[^\]]*\]|\d{1,2}:\d{2}(?:[:.]\d+)?|\bspeaker[ _]?\w+\s*:|^\s*\w+\s*:\s", re.I)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run_dir", type=Path, help="run directory with predictions.jsonl")
    parser.add_argument("--dataset", type=Path, required=True, help="data directory with <language>/metadata.jsonl")
    parser.add_argument("--scores", type=Path, help="folder twasr score wrote, for each clip's error rate")
    parser.add_argument("--worst", type=int, metavar="N", help="only the N clips with the highest error per language")
    args = parser.parse_args(argv)

    references = {}
    for language in LANGUAGES:
        path = args.dataset / language / "metadata.jsonl"
        if path.exists():
            references.update((r["id"], r) for r in _jsonl(path))
    predictions = {p["id"]: p for p in _jsonl(args.run_dir / "predictions.jsonl")}
    rates = {}
    if args.scores:
        for u in _jsonl(args.scores / "private" / "utterances.private.jsonl"):
            errors = u["substitutions"] + u["deletions"] + u["insertions"]
            rates[u["id"]] = errors / u["reference_length"] if u["reference_length"] else None

    for language in LANGUAGES:
        ids = [i for i in predictions if i in references and references[i]["language"] == language]
        if args.worst:
            ids = sorted((i for i in ids if rates.get(i) is not None), key=lambda i: -rates[i])[: args.worst]
        for clip_id in ids:
            _show(clip_id, references[clip_id], predictions[clip_id], rates.get(clip_id))
    return 0


def _show(clip_id: str, reference: dict, prediction: dict, rate: float | None) -> None:
    text, ref = prediction["text"], reference["text"]
    warnings = []
    if prediction.get("error"):
        warnings.append(f"FAILED: {prediction['error']}")
    elif not text.strip():
        warnings.append("EMPTY output")
    if MARKUP.search(text):
        warnings.append("markup? timestamps, tags or speaker labels")
    if len(text) > 2 * len(ref) + 10:
        warnings.append("runs far past the reference: a loop or added text?")
    elif text.strip() and len(text) < 0.6 * len(ref) and reference.get("duration", 0) >= 20:
        warnings.append("much shorter than the reference on a long clip: cut off?")
    if not reference.get("scored", True):
        warnings.append(f"not scored: review flag {reference.get('flag')}")
    score = "" if rate is None else f", error {rate:.0%}"
    print(f"== {clip_id} [{reference['language']}, {reference.get('duration', 0):.1f} s{score}]")
    print(f"   ref: {ref}")
    print(f"   out: {text}")
    for warning in warnings:
        print(f"   !! {warning}")


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


if __name__ == "__main__":
    raise SystemExit(main())
