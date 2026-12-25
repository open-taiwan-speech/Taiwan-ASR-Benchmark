"""Normaliser for Han text: Taiwan Mandarin, and the Mandarin renderings of Hokkien and Hakka.

Steps 1 to 6 and 8 of twasr-norm are the Open ASR Leaderboard's ChineseTextNormalizer, run
unchanged and in its order. Step 7 then removes fillers from its output, the whitespace that
punctuation left next to Han characters goes, and step 9 tokenises.
"""

import json
import unicodedata
from functools import cache
from importlib.resources import files
from typing import NamedTuple

import regex

from twasr.normalize._openasr.chinese_normalizer import BRACKETS_RE, SPACE_NEXT_TO_HAN_RE, ChineseTextNormalizer

FILLERS = regex.compile(r"[呃嗯唔]|(?<![\p{Latin}\d])(?:uh|um|hmm|mm|mhm|mmm)(?![\p{Latin}\d])")
TOKEN = regex.compile(r"\p{Han}|[^\s\p{Han}]+")

_leaderboard = ChineseTextNormalizer()


def normalize_han(text: str) -> str:
    text = _leaderboard(text)
    text = FILLERS.sub("", text)
    return SPACE_NEXT_TO_HAN_RE.sub("", " ".join(text.split()))


def tokenize_han(normalized: str) -> list[str]:
    """One token per Han character, one per maximal run of other non-space characters."""
    return TOKEN.findall(normalized)


class ScriptCounts(NamedTuple):
    traditional: int
    simplified: int


@cache
def _script_chars() -> tuple[frozenset[str], frozenset[str]]:
    tables = json.loads(files("twasr.normalize").joinpath("script_chars.json").read_text(encoding="utf-8"))
    return frozenset(tables["traditional_only"]), frozenset(tables["simplified_only"])


def script_counts(text: str) -> ScriptCounts:
    """Han characters of raw text whose form only Traditional, or only Simplified, uses.

    Counted after steps 1 and 2 (width, bracketed tags) and before the t2s fold.
    """
    text = BRACKETS_RE.sub("", unicodedata.normalize("NFKC", text))
    traditional, simplified = _script_chars()
    return ScriptCounts(sum(c in traditional for c in text), sum(c in simplified for c in text))
