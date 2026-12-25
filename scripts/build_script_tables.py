"""Regenerate src/twasr/normalize/script_chars.json from the installed opencc wheel.

The script-fidelity diagnostic needs to know which characters only one script uses.
OpenCC's character tables say so: a Simplified character whose Traditional candidates
do not include itself (国 -> 國) is Simplified-only, and a Traditional character whose
Simplified candidates do not include itself (國 -> 国) is Traditional-only. Characters
listed as their own candidate (台 -> 臺 檯 颱 台, 於 -> 于 於) are valid in both scripts.
OpenCC's base Traditional is not Taiwan's, so Simplified-only characters that Taiwan writes
(群, 床) are listed under written_in_taiwan instead and count for neither script.

The wheel ships the tables compiled; its own opencc_dict tool turns them back into text.
Run with `uv run python scripts/build_script_tables.py` after changing the opencc pin.
"""

import json
import subprocess
import tempfile
from importlib.metadata import version
from pathlib import Path

import opencc

OPENCC_DIR = Path(opencc.__file__).parent / "clib"
OUTPUT = Path(__file__).resolve().parents[1] / "src" / "twasr" / "normalize" / "script_chars.json"
# These four are changed by s2tw yet appear in Taiwan broadcast subtitles.
WRITTEN_IN_TAIWAN = set("庄晒霉祢")


def only_in_one_script(dictionaries: list[str]) -> set[str]:
    chars = set()
    with tempfile.TemporaryDirectory() as tmp:
        for name in dictionaries:
            text = Path(tmp) / f"{name}.txt"
            subprocess.run(
                [
                    OPENCC_DIR / "bin" / "opencc_dict",
                    "-i",
                    OPENCC_DIR / "share" / "opencc" / f"{name}.ocd2",
                    "-o",
                    text,
                    "-f",
                    "ocd2",
                    "-t",
                    "text",
                ],
                check=True,
            )
            for line in text.read_text(encoding="utf-8").splitlines():
                key, candidates = line.split("\t")
                if key not in candidates.split(" "):
                    chars.add(key)
    return chars


def main() -> None:
    traditional = only_in_one_script(["TSCharacters", "TSCharactersExt"])
    simplified = only_in_one_script(["STCharacters"])
    s2tw = opencc.OpenCC("s2tw")
    taiwan = {char for char in simplified if s2tw.convert(char) == char} | WRITTEN_IN_TAIWAN
    ambiguous = traditional & simplified
    tables = {
        "opencc": version("opencc"),
        "traditional_only": "".join(sorted(traditional - ambiguous)),
        "simplified_only": "".join(sorted(simplified - ambiguous - taiwan)),
        "written_in_taiwan": "".join(sorted(taiwan - ambiguous)),
    }
    OUTPUT.write_text(json.dumps(tables, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(tables['traditional_only'])} traditional-only, {len(tables['simplified_only'])} simplified-only")


if __name__ == "__main__":
    main()
