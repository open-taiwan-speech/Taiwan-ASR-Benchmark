"""Score recognition hypotheses against references, one summary per language and reference type.

The method and its citations are in docs/scoring.md. There is no cross-language total: the
languages measure different tasks, so each summary stands alone.
"""

import dataclasses
import json
import math
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal

from kaldialign import align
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
PREDICTIONS = ("ok", "missing", "failed")
# Chosen by scripts/simulate_ci_coverage.py; see docs/scoring.md.
MIN_CI_BLOCKS = 6


@dataclass(frozen=True)
class Utterance:
    id: str
    language: str  # "zh-TW" | "nan-TW" | "hak-TW" | "en"
    reference: str  # raw, un-normalised
    hypothesis: str  # raw, un-normalised; "" when the engine gave nothing
    block: str  # interval block, normally the episode / source video id
    reference_type: str  # "verbatim" | "mandarin_rendering"
    prediction: str = "ok"  # "missing": the engine returned nothing for this id; "failed": it reported an error

    def __post_init__(self):
        if self.language not in LANGUAGES:
            raise ValueError(f"utterance {self.id!r}: language {self.language!r} is not one of {list(LANGUAGES)}")
        if self.reference_type not in REFERENCE_TYPES:
            raise ValueError(
                f"utterance {self.id!r}: reference_type {self.reference_type!r} is not one of {list(REFERENCE_TYPES)}"
            )
        if self.prediction not in PREDICTIONS:
            raise ValueError(f"utterance {self.id!r}: prediction {self.prediction!r} is not one of {list(PREDICTIONS)}")
        if self.prediction != "ok" and self.hypothesis:
            raise ValueError(f"utterance {self.id!r}: a {self.prediction} prediction has no hypothesis text")


@dataclass(frozen=True)
class AlignedToken:
    op: Literal["match", "substitution", "deletion", "insertion"]
    ref: str | None  # English compound matches may span space-separated words.
    hyp: str | None


@dataclass(frozen=True)
class UtteranceScore:
    id: str
    language: str
    reference_type: str
    block: str
    prediction: str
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
    # Approximate 95% interval over blocks (docs/scoring.md); None below MIN_CI_BLOCKS blocks or when N is 0.
    ci95: tuple[float, float] | None
    substitutions: int
    deletions: int
    insertions: int
    reference_length: int
    utterances: int
    blocks: int
    # Missing and failed predictions are scored as empty hypotheses, so every reference token is a deletion.
    missing_predictions: int
    failed_predictions: int
    chrf: float | None  # pooled chrF in [0, 1]; nan-TW and hak-TW only
    script_fidelity: float | None  # traditional_chars / (traditional_chars + simplified_chars); Han languages only
    traditional_chars: int | None
    simplified_chars: int | None
    normaliser_version: str


@dataclass(frozen=True)
class Results:
    summaries: tuple[LanguageSummary, ...]
    utterances: tuple[UtteranceScore, ...]

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, allow_nan=False, indent=indent)


@dataclass(frozen=True)
class Comparison:
    language: str
    reference_type: str
    metric: Literal["cer", "wer"]
    error_rate_a: float | None
    error_rate_b: float | None
    difference: float | None  # error_rate_a - error_rate_b; below zero, system A makes fewer errors
    # Approximate 95% interval of the difference and the two-sided p-value of an exact sign-flip test
    # over blocks (docs/scoring.md); both None below MIN_CI_BLOCKS blocks.
    ci95: tuple[float, float] | None
    p_value: float | None
    utterances: int
    blocks: int


def compare(a: Results, b: Results) -> tuple[Comparison, ...]:
    """Difference in pooled error rate between two systems scored on the same utterances.

    The two results must hold the same utterances with the same normalised references.
    """
    rows_b = {row.id: row for row in b.utterances}
    if rows_b.keys() != {row.id for row in a.utterances}:
        raise ValueError("the two results do not score the same utterance ids")
    blocks = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for row_a in a.utterances:
        row_b = rows_b[row_a.id]
        if (row_a.language, row_a.reference_type, row_a.block, row_a.reference) != (
            row_b.language,
            row_b.reference_type,
            row_b.block,
            row_b.reference,
        ):
            raise ValueError(f"utterance {row_a.id!r} has a different reference or block in the two results")
        block = blocks[row_a.language, row_a.reference_type][row_a.block]
        block[0] += row_a.substitutions + row_a.deletions + row_a.insertions
        block[0] -= row_b.substitutions + row_b.deletions + row_b.insertions
        block[1] += row_a.reference_length

    summaries_b = {(summary.language, summary.reference_type): summary for summary in b.summaries}
    comparisons = []
    for summary_a in a.summaries:
        summary_b = summaries_b[summary_a.language, summary_a.reference_type]
        by_block = blocks[summary_a.language, summary_a.reference_type]
        group = [tuple(by_block[name]) for name in sorted(by_block)]
        enough = len(group) >= MIN_CI_BLOCKS
        comparisons.append(
            Comparison(
                language=summary_a.language,
                reference_type=summary_a.reference_type,
                metric=summary_a.metric,
                error_rate_a=summary_a.error_rate,
                error_rate_b=summary_b.error_rate,
                difference=None if summary_a.error_rate is None else summary_a.error_rate - summary_b.error_rate,
                ci95=_interval(group, log_scale=False) if enough else None,
                p_value=_sign_flip_p([errors for errors, _ in group]) if enough else None,
                utterances=summary_a.utterances,
                blocks=summary_a.blocks,
            )
        )
    return tuple(comparisons)


def score(utterances: Iterable[Utterance]) -> Results:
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
    summaries = tuple(_summarise(*key, groups[key]) for key in order)
    return Results(summaries, tuple(rows))


_OPS = {"equal": "match", "replace": "substitution", "delete": "deletion", "insert": "insertion"}


def _score_utterance(utterance: Utterance) -> UtteranceScore:
    rules = LANGUAGES[utterance.language]
    reference = rules.normalize(utterance.reference)
    hypothesis = rules.normalize(utterance.hypothesis)
    ref_tokens, hyp_tokens = rules.tokenize(reference), rules.tokenize(hypothesis)
    alignment = []
    if rules.metric == "wer":
        # Empty strings cannot occur in whitespace tokens, so they are an unambiguous gap.
        for ref, hyp in align(ref_tokens, hyp_tokens, "", merge_compounds=True):
            if not ref:
                op = "insertion"
            elif not hyp:
                op = "deletion"
            elif ref.replace(" ", "") == hyp.replace(" ", ""):
                op = "match"
            else:
                op = "substitution"
            alignment.append(AlignedToken(op, ref or None, hyp or None))
    else:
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
        prediction=utterance.prediction,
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
) -> LanguageSummary:
    rules = LANGUAGES[language]
    rows = [row for _, row in group]
    substitutions = sum(row.substitutions for row in rows)
    deletions = sum(row.deletions for row in rows)
    insertions = sum(row.insertions for row in rows)
    reference_length = sum(row.reference_length for row in rows)

    blocks = defaultdict(lambda: [0, 0])
    for row in rows:
        blocks[row.block][0] += row.substitutions + row.deletions + row.insertions
        blocks[row.block][1] += row.reference_length
    block_counts = [tuple(blocks[name]) for name in sorted(blocks)]
    errors = sum(block_errors for block_errors, _ in block_counts)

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
        ci95=_interval(block_counts, log_scale=True) if len(block_counts) >= MIN_CI_BLOCKS else None,
        substitutions=substitutions,
        deletions=deletions,
        insertions=insertions,
        reference_length=reference_length,
        utterances=len(rows),
        blocks=len(blocks),
        missing_predictions=sum(row.prediction == "missing" for row in rows),
        failed_predictions=sum(row.prediction == "failed" for row in rows),
        chrf=chrf,
        script_fidelity=fidelity,
        traditional_chars=traditional,
        simplified_chars=simplified,
        normaliser_version=normaliser_version,
    )


def _interval(blocks: list[tuple[int, int]], *, log_scale: bool) -> tuple[float, float] | None:
    """Approximate 95% interval of sum(errors) / sum(reference_length), treating blocks as the sample.

    Linearised cluster-robust standard error with a K/(K-1) correction and Student's t with K-1
    degrees of freedom. On the log scale the interval stays above zero and its geometric centre
    is the pooled rate. Errors may be a difference between two systems, on the linear scale.
    """
    total = sum(length for _, length in blocks)
    if not total:
        return None
    rate = sum(errors for errors, _ in blocks) / total
    k = len(blocks)
    se = math.sqrt(k / (k - 1) * sum((errors - rate * length) ** 2 for errors, length in blocks)) / total
    half = _t_quantile_975(k - 1) * se
    if not log_scale:
        return rate - half, rate + half
    if rate == 0:
        return 0.0, 0.0
    factor = math.exp(half / rate)
    return rate / factor, rate * factor


def _sign_flip_p(differences: list[int]) -> float:
    """Exact two-sided p-value for "the blocks' error differences are symmetric about zero".

    Counts the 2**K sign assignments whose summed difference is at least as far from zero as the
    observed one, by tracking how many assignments reach each possible sum.
    """
    ways = {0: 1}
    for difference in differences:
        reached = defaultdict(int)
        for total, count in ways.items():
            reached[total + difference] += count
            reached[total - difference] += count
        ways = reached
    observed = abs(sum(differences))
    return sum(count for total, count in ways.items() if abs(total) >= observed) / 2 ** len(differences)


def _t_quantile_975(df: int) -> float:
    """0.975 quantile of Student's t, by bisection on its exact CDF for integer df."""
    low, high = 0.0, 1000.0
    for _ in range(200):
        middle = (low + high) / 2
        if _t_central_mass(middle, df) < 0.95:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def _t_central_mass(t: float, df: int) -> float:
    """P(-t < T < t) for Student's t with integer df (Abramowitz and Stegun 26.7.3 and 26.7.4)."""
    theta = math.atan(t / math.sqrt(df))
    sine, cosine = math.sin(theta), math.cos(theta)
    if df % 2:
        series = term = cosine if df > 1 else 0.0
        for k in range(1, (df - 1) // 2):
            term *= cosine * cosine * (2 * k) / (2 * k + 1)
            series += term
        return 2 / math.pi * (theta + sine * series)
    series = term = 1.0
    for k in range(1, df // 2):
        term *= cosine * cosine * (2 * k - 1) / (2 * k)
        series += term
    return sine * series
