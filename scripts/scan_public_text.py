"""Scan text meant for the public for reference text, model transcripts and secrets.

    uv run python scripts/scan_public_text.py --protected <dataset or run folder>... --check <file>... \
        [--secrets-env ../.env] [--show]

Every `.jsonl` under a --protected folder is read, and the values of its text fields (text, text_raw,
hypothesis, prediction, reference) are the protected texts: references of every snapshot and the
transcripts of every run. A --check file leaks one when a line of it shares a run of 6 Han characters
(punctuation and spaces ignored) or of 7 English words with any protected text. Runs inside a programme,
channel or rights holder name from dataset/sources.yaml are allowed and counted apart.

It also looks for key and token shapes, and with --secrets-env for the exact values of the variables
that file sets, which are never printed. Hits print as file, line and kind; --show prints the matched
text too, for a local look only: a hit may be caption text. Exit status 1 when anything not allowed hits.
"""

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]")
WORD = re.compile(r"[a-z0-9]+(?:'[a-z0-9]+)*")
HAN_N, WORD_N = 6, 7
TEXT_FIELDS = ("text", "text_raw", "hypothesis", "prediction", "reference")
SECRET_SHAPES = {
    "huggingface token": re.compile(r"hf_[A-Za-z0-9]{30,}"),
    "openai key": re.compile(r"sk-(?:proj-)?[A-Za-z0-9_-]{20,}"),
    "google api key": re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    "elevenlabs key": re.compile(r"sk_[0-9a-f]{40,}"),
    "bearer token": re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{20,}"),
    "assigned secret": re.compile(r"(?i)(?:api[_-]?key|secret|token)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{24,}"),
}


def han_grams(text: str) -> set[str]:
    han = "".join(HAN.findall(text))
    return {han[i : i + HAN_N] for i in range(len(han) - HAN_N + 1)}


def word_grams(text: str) -> set[str]:
    words = WORD.findall(text.lower())
    return {" ".join(words[i : i + WORD_N]) for i in range(len(words) - WORD_N + 1)}


def protected_texts(folders: list[Path]):
    for folder in folders:
        for path in sorted(folder.rglob("*.jsonl")):
            with path.open(encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(row, dict):
                        yield from (row[k] for k in TEXT_FIELDS if isinstance(row.get(k), str))


def allowed_names() -> list[str]:
    import yaml

    registry = yaml.safe_load((Path(__file__).parents[1] / "dataset" / "sources.yaml").read_text(encoding="utf-8"))
    fields = ("programme", "channel", "rights_holder")
    return [str(s[k]) for s in registry["sources"] for k in fields if s.get(k)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--protected", type=Path, nargs="+", required=True)
    parser.add_argument("--check", type=Path, nargs="+", required=True)
    parser.add_argument("--secrets-env", type=Path, help="an env file whose values must not appear")
    parser.add_argument("--show", action="store_true", help="print matched text (local use only)")
    args = parser.parse_args(argv)

    # The n-grams of the checked files, with where they occur; protected texts stream past them.
    where: dict[str, list[tuple[str, int]]] = defaultdict(list)
    lines: dict[tuple[str, int], str] = {}
    for path in args.check:
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            lines[str(path), number] = line
            for gram in han_grams(line) | word_grams(line):
                where[gram].append((str(path), number))
    found: set[str] = set()
    texts = 0
    for text in protected_texts(args.protected):
        texts += 1
        found |= (han_grams(text) | word_grams(text)) & where.keys()

    names = allowed_names()
    name_grams = set().union(*(han_grams(n) | word_grams(n) for n in names))
    hits = [(loc, gram, gram in name_grams) for gram in sorted(found) for loc in where[gram]]
    leaks = [h for h in hits if not h[2]]
    print(f"{texts:,} protected texts; {len(where):,} n-grams in {len(args.check)} checked files")
    print(f"text hits: {len(leaks)} not allowed, {len(hits) - len(leaks)} inside programme or channel names")
    for (path, number), gram, allowed in hits:
        label = "allowed name" if allowed else "TEXT"
        print(f"  {label}: {path}:{number}" + (f"  [{gram}]" if args.show else ""))

    secrets = []
    if args.secrets_env:
        for line in args.secrets_env.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            value = value.strip().strip("'\"")
            if len(value) >= 8:
                secrets.append((f"value of {name.strip()}", re.compile(re.escape(value))))
    secret_hits = [
        (kind, loc)
        for loc, line in lines.items()
        for kind, pattern in [*SECRET_SHAPES.items(), *secrets]
        if pattern.search(line)
    ]
    print(f"secret hits: {len(secret_hits)}")
    for kind, (path, number) in secret_hits:
        print(f"  {kind}: {path}:{number}")
    return 1 if leaks or secret_hits else 0


if __name__ == "__main__":
    sys.exit(main())
