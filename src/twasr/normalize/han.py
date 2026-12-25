"""Normaliser for Han text: Taiwan Mandarin, and the Mandarin renderings of Hokkien and Hakka.

Wrap the unchanged Open ASR normaliser with bounded numeric spelling rules.
Fillers and particles are retained: subtitle omission does not establish silence.
"""

import json
import unicodedata
from functools import cache
from importlib.resources import files
from typing import NamedTuple

import regex
from opencc import OpenCC

from twasr.normalize._openasr.chinese_normalizer import (
    BRACKETS_RE,
    SPACE_NEXT_TO_HAN_RE,
    VULGAR_FRACTION_RE,
    ChineseTextNormalizer,
    _split_vulgar_fraction,
)
from twasr.normalize.numbers import after_number_tn, before_number_tn

TOKEN = regex.compile(r"\p{Han}|[^\s\p{Han}]+")
# The inherited normaliser deletes everything inside <…>.
ANGLE_TAG = regex.compile(r"<(?:\|[^<>|]*\||/?[A-Za-z_][A-Za-z0-9_:.\-]*)>")
ANGLE_SPAN = regex.compile(r"<([^<>\]]*)>")
# A hyphen between a Latin letter and a digit joins a name to its number (COVID-19, F-16).
# Anywhere else before a digit it stays a minus sign for WeText to read.
LATIN_HYPHEN_DIGIT = regex.compile(r"(?<=\p{Latin})-(?=\d)")
# The number rules turn digits into Han numerals before WeText reads an operator between them, so the
# operator is spelled out first, as WeText would read it.
DIGIT_OPERATOR = regex.compile(r"(?<=\d)\s*([<>=×÷+≤≥])\s*(?=\d)")
OPERATOR_WORDS = {
    "<": "小於",
    ">": "大於",
    "=": "等於",
    "×": "乘",
    "÷": "除以",
    "+": "加",
    "≤": "小於等於",
    "≥": "大於等於",
}
# Spellings that OpenCC t2s leaves apart although a correct Simplified transcript of Taiwan text
# writes one for the other. Taiwan writes 著 for both 著 and 着, and OpenCC only separates them
# inside phrases it knows.
SPELLINGS_AFTER_T2S = {
    "着": "著",
    "牠": "它",
    "妳": "你",
    "祂": "他",
    "祢": "你",
    "甚么": "什么",
    "揹": "背",
    "甦": "苏",
    "砲": "炮",
    "暱": "昵",
    "銲": "焊",
    "瞇": "眯",
}
_SPELLING_AFTER_T2S = regex.compile("|".join(SPELLINGS_AFTER_T2S))

_leaderboard = ChineseTextNormalizer()
_taiwan_variants = OpenCC("tw2t")


def normalize_han(text: str) -> str:
    text = VULGAR_FRACTION_RE.sub(_split_vulgar_fraction, text)
    text = DIGIT_OPERATOR.sub(lambda match: OPERATOR_WORDS[match[1]], unicodedata.normalize("NFKC", text))
    text = _keep_angle_text(SPACE_NEXT_TO_HAN_RE.sub("", text))
    text = LATIN_HYPHEN_DIGIT.sub(" ", text.replace("−", "-"))
    text = _taiwan_variants.convert(text)
    text = after_number_tn(_leaderboard(before_number_tn(text)))
    text = _SPELLING_AFTER_T2S.sub(lambda match: SPELLINGS_AFTER_T2S[match[0]], text)
    return SPACE_NEXT_TO_HAN_RE.sub("", " ".join(text.split()))


def _keep_angle_text(text: str) -> str:
    return ANGLE_SPAN.sub(r" \1 ", ANGLE_TAG.sub(" ", text))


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
    text = BRACKETS_RE.sub("", _keep_angle_text(unicodedata.normalize("NFKC", text)))
    traditional, simplified = _script_chars()
    return ScriptCounts(sum(c in traditional for c in text), sum(c in simplified for c in text))
