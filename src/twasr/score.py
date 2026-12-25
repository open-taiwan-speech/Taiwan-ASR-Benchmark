"""Score recognition hypotheses against references, one summary per language and reference type.

The method and its citations are in docs/scoring.md. There is no cross-language total: the
languages measure different tasks, so each summary stands alone.
"""

import dataclasses
import json
import math
import random
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal

from rapidfuzz.distance import Levenshtein
from sacrebleu.metrics import CHRF

from twasr.normalize import __version__ as normaliser_version
from twasr.normalize import normalize_english, normalize_han, script_counts, tokenize_english, tokenize_han


@dataclass(frozen=True)
class _Rules:
    normalize: Callable[[str], str]
    tokenize: Callable[[str], list[str]]
    metric: Literal["cer", "wer"]
    chrf: bool
    script_fidelity: bool


LANGUAGES = {
    "zh-TW": _Rules(normalize_han, tokenize_han, "cer", chrf=False, script_fidelity=True),
    "nan-TW": _Rules(normalize_han, tokenize_han, "cer", chrf=True, script_fidelity=True),
    "hak-TW": _Rules(normalize_han, tokenize_han, "cer", chrf=True, script_fidelity=True),
    "en": _Rules(normalize_english, tokenize_english, "wer", chrf=False, script_fidelity=False),
}
REFERENCE_TYPES = ("verbatim", "mandarin_rendering")


@dataclass(frozen=True)
class Utterance:
    id: str
    language: str  # "zh-TW" | "nan-TW" | "hak-TW" | "en"
    reference: str  # raw, un-normalised
    hypothesis: str  # raw, un-normalised; "" when the engine gave nothing
    block: str  # bootstrap block, normally the episode / source video id
    reference_type: str  # "verbatim" | "mandarin_rendering"

    def __post_init__(self):
        if self.language not in LANGUAGES:
            raise ValueError(f"utterance {self.id!r}: language {self.language!r} is not one of {list(LANGUAGES)}")
        if self.reference_type not in REFERENCE_TYPES:
            raise ValueError(
                f"utterance {self.id!r}: reference_type {self.reference_type!r} is not one of {list(REFERENCE_TYPES)}"
            )


@dataclass(frozen=True)
class AlignedToken:
    op: Literal["match", "substitution", "deletion", "insertion"]
    ref: str | None
    hyp: str | None


@dataclass(frozen=True)
class UtteranceScore:
    id: str
    language: str
    reference_type: str
    block: str
    reference: str  # normalised
    hypothesis: str  # normalised
    alignment: tuple[AlignedToken, ...]
    substitutions: int
    deletions: int
    insertions: int
    reference_length: int


@dataclass(frozen=True)
class LanguageSummary:
    language: str
    reference_type: str
    metric: Literal["cer", "wer"]
    error_rate: float | None  # pooled (S + D + I) / reference_length; None when there are no reference tokens
    ci95: tuple[float, float] | None  # block bootstrap percentile interval of error_rate
    substitutions: int
    deletions: int
    insertions: int
    reference_length: int
    utterances: int
    blocks: int
    chrf: float | None  # pooled chrF in [0, 1]; nan-TW and hak-TW only
    script_fidelity: float | None  # traditional_chars / (traditional_chars + simplified_chars); Han languages only
    traditional_chars: int | None
    simplified_chars: int | None
    normaliser_version: str


@dataclass(frozen=True)
class Results:
    summaries: tuple[LanguageSummary, ...]
    utterances: tuple[UtteranceScore, ...]
    bootstrap_samples: int
    seed: int

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, allow_nan=False, indent=indent)


def score(utterances: Iterable[Utterance], *, bootstrap_samples: int = 1000, seed: int = 0) -> Results:
    """Normalise, align and score every utterance, then summarise each (language, reference_type) group.

    Reference types are never pooled: a group holds one language and one reference type.
    """
    utterances = list(utterances)
    seen = set()
    for utterance in utterances:
        if utterance.id in seen:
            raise ValueError(f"duplicate utterance id {utterance.id!r}")
        seen.add(utterance.id)

    rows = [_score_utterance(utterance) for utterance in utterances]
    groups = defaultdict(list)
    for utterance, row in zip(utterances, rows, strict=True):
        groups[utterance.language, utterance.reference_type].append((utterance, row))
    order = sorted(groups, key=lambda key: (list(LANGUAGES).index(key[0]), REFERENCE_TYPES.index(key[1])))
    summaries = tuple(_summarise(*key, groups[key], bootstrap_samples, seed) for key in order)
    return Results(summaries, tuple(rows), bootstrap_samples, seed)


_OPS = {"equal": "match", "replace": "substitution", "delete": "deletion", "insert": "insertion"}


def _score_utterance(utterance: Utterance) -> UtteranceScore:
    rules = LANGUAGES[utterance.language]
    reference = rules.normalize(utterance.reference)
    hypothesis = rules.normalize(utterance.hypothesis)
    ref_tokens, hyp_tokens = rules.tokenize(reference), rules.tokenize(hypothesis)
    alignment = []
    for tag, i1, i2, j1, j2 in Levenshtein.opcodes(ref_tokens, hyp_tokens):
        refs = ref_tokens[i1:i2] or [None] * (j2 - j1)
        hyps = hyp_tokens[j1:j2] or [None] * (i2 - i1)
        alignment += [AlignedToken(_OPS[tag], ref, hyp) for ref, hyp in zip(refs, hyps, strict=True)]
    ops = [token.op for token in alignment]
    return UtteranceScore(
        id=utterance.id,
        language=utterance.language,
        reference_type=utterance.reference_type,
        block=utterance.block,
        reference=reference,
        hypothesis=hypothesis,
        alignment=tuple(alignment),
        substitutions=ops.count("substitution"),
        deletions=ops.count("deletion"),
        insertions=ops.count("insertion"),
        reference_length=len(ref_tokens),
    )


def _summarise(
    language: str,
    reference_type: str,
    group: list[tuple[Utterance, UtteranceScore]],
    bootstrap_samples: int,
    seed: int,
) -> LanguageSummary:
    rules = LANGUAGES[language]
    rows = [row for _, row in group]
    substitutions = sum(row.substitutions for row in rows)
    deletions = sum(row.deletions for row in rows)
    insertions = sum(row.insertions for row in rows)
    reference_length = sum(row.reference_length for row in rows)
    errors = substitutions + deletions + insertions

    blocks = defaultdict(lambda: [0, 0])
    for row in rows:
        blocks[row.block][0] += row.substitutions + row.deletions + row.insertions
        blocks[row.block][1] += row.reference_length

    chrf = None
    if rules.chrf:
        chrf = CHRF().corpus_score([row.hypothesis for row in rows], [[row.reference for row in rows]]).score / 100

    traditional = simplified = fidelity = None
    if rules.script_fidelity:
        counts = [script_counts(utterance.hypothesis) for utterance, _ in group]
        traditional = sum(count.traditional for count in counts)
        simplified = sum(count.simplified for count in counts)
        fidelity = traditional / (traditional + simplified) if traditional + simplified else None

    return LanguageSummary(
        language=language,
        reference_type=reference_type,
        metric=rules.metric,
        error_rate=errors / reference_length if reference_length else None,
        ci95=_block_bootstrap([tuple(blocks[name]) for name in sorted(blocks)], bootstrap_samples, seed),
        substitutions=substitutions,
        deletions=deletions,
        insertions=insertions,
        reference_length=reference_length,
        utterances=len(rows),
        blocks=len(blocks),
        chrf=chrf,
        script_fidelity=fidelity,
        traditional_chars=traditional,
        simplified_chars=simplified,
        normaliser_version=normaliser_version,
    )


def _block_bootstrap(blocks: list[tuple[int, int]], samples: int, seed: int) -> tuple[float, float] | None:
    """95% percentile interval of the pooled error rate, resampling whole blocks with replacement.

    Each block is (errors, reference_length). Only Random.random() is drawn from, whose sequence
    Python keeps stable across versions for a given seed, so the interval is reproducible.
    """
    rng = random.Random(seed)
    rates = []
    for _ in range(samples):
        draw = [blocks[int(rng.random() * len(blocks))] for _ in blocks]
        reference_length = sum(length for _, length in draw)
        if reference_length:
            rates.append(sum(errors for errors, _ in draw) / reference_length)
    if not rates:
        return None
    rates.sort()
    return _percentile(rates, 0.025), _percentile(rates, 0.975)


def _percentile(sorted_values: list[float], q: float) -> float:
    position = q * (len(sorted_values) - 1)
    low = math.floor(position)
    high = min(low + 1, len(sorted_values) - 1)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (position - low)
