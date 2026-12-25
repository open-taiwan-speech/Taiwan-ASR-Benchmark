"""Compare twasr-norm-1.0 and the current scorer without emitting source text.

Examples:
  uv run python scripts/check_scoring_rules.py --english MANIFEST.jsonl --han MANIFEST.jsonl

Manifests use the Open ASR runner's text/pred_text fields. The old normalisers
below reproduce the wrappers at twasr-norm-1.0 using the unchanged vendored
normalisers, original filler list and plain Levenshtein alignment. Only aggregate
counts, input hashes, provenance and original synthetic examples are returned.
"""

import argparse
import hashlib
import json
import unicodedata
from collections import Counter
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import regex
from kaldialign import edit_distance
from rapidfuzz.distance import Levenshtein
from sacrebleu.metrics import CHRF

from twasr.normalize import __version__, normalize_english, normalize_han, tokenize_han
from twasr.normalize._openasr.chinese_normalizer import (
    SPACE_NEXT_TO_HAN_RE,
    VULGAR_FRACTION_RE,
    ChineseTextNormalizer,
    _split_vulgar_fraction,
)
from twasr.normalize._openasr.normalizer import EnglishTextNormalizer
from twasr.normalize.numbers import after_number_tn, before_number_tn
from twasr.score import Utterance, score

BASELINE_VERSION = "twasr-norm-1.0"
BASELINE_COMMIT = "caf3a6b82255b075ae70a6466fcca28735f51752"
OLD_FILLERS = regex.compile(r"[呃嗯唔]|(?<![\p{Latin}\d])(?:uh|um|hmm|mm|mhm|mmm)(?![\p{Latin}\d])")
OLD_ENGLISH = EnglishTextNormalizer()
OLD_HAN = ChineseTextNormalizer()
COUNT_KEYS = ("substitutions", "deletions", "insertions", "reference_length")


def old_normalize(text: str, language: str) -> str:
    if language == "en":
        return " ".join(OLD_ENGLISH(text).split())
    return SPACE_NEXT_TO_HAN_RE.sub("", " ".join(OLD_FILLERS.sub("", OLD_HAN(text)).split()))


def number_rules_without_taiwan_variants(text: str) -> str:
    """Current Han pipeline except tw2t, retaining v1.0 filler deletion for ablation."""
    text = VULGAR_FRACTION_RE.sub(_split_vulgar_fraction, text)
    text = SPACE_NEXT_TO_HAN_RE.sub("", unicodedata.normalize("NFKC", text))
    text = after_number_tn(OLD_HAN(before_number_tn(text)))
    return SPACE_NEXT_TO_HAN_RE.sub("", " ".join(OLD_FILLERS.sub("", text).split()))


def pooled_counts(pairs, language, *, compounds=False):
    totals = Counter(dict.fromkeys(COUNT_KEYS, 0))
    for reference, hypothesis in pairs:
        refs, hyps = (
            (reference.split(), hypothesis.split())
            if language == "en"
            else (
                tokenize_han(reference),
                tokenize_han(hypothesis),
            )
        )
        totals["reference_length"] += len(refs)
        if compounds:
            counts = edit_distance(refs, hyps, merge_compounds=True)
            totals.update(substitutions=counts["sub"], deletions=counts["del"], insertions=counts["ins"])
        else:
            for op, i1, i2, j1, j2 in Levenshtein.opcodes(refs, hyps):
                if op == "replace":
                    totals["substitutions"] += i2 - i1
                elif op == "delete":
                    totals["deletions"] += i2 - i1
                elif op == "insert":
                    totals["insertions"] += j2 - j1
    totals["errors"] = sum(totals[key] for key in COUNT_KEYS[:3])
    result = dict(totals)
    result["error_rate"] = totals["errors"] / totals["reference_length"] if totals["reference_length"] else None
    return result


def compare(pairs: list[tuple[str, str]], language: str) -> dict:
    old_pairs = [(old_normalize(ref, language), old_normalize(hyp, language)) for ref, hyp in pairs]
    normalize = normalize_english if language == "en" else normalize_han
    new_pairs = [(normalize(ref), normalize(hyp)) for ref, hyp in pairs]
    before = pooled_counts(old_pairs, language)
    reference_type = "mandarin_rendering" if language in {"nan-TW", "hak-TW"} else "verbatim"
    current = score(
        [Utterance(str(i), language, ref, hyp, str(i), reference_type) for i, (ref, hyp) in enumerate(pairs)],
    ).summaries[0]
    after = {key: getattr(current, key) for key in (*COUNT_KEYS, "error_rate")}
    after["errors"] = sum(after[key] for key in COUNT_KEYS[:3])
    assert after == pooled_counts(new_pairs, language, compounds=language == "en")
    stages = {}
    if language == "en":
        stages["old_normalizer_compound_alignment"] = pooled_counts(old_pairs, language, compounds=True)
    else:
        number_pairs = [
            (number_rules_without_taiwan_variants(ref), number_rules_without_taiwan_variants(hyp)) for ref, hyp in pairs
        ]
        stages["current_number_rules_without_tw2t_old_filler_deletion"] = pooled_counts(number_pairs, language)
        # Numeric rules plus Taiwan variants, before retaining previously deleted fillers.
        han_pairs = [(OLD_FILLERS.sub("", ref), OLD_FILLERS.sub("", hyp)) for ref, hyp in new_pairs]
        stages["current_han_rules_old_filler_deletion"] = pooled_counts(han_pairs, language)
    if current.chrf is not None:
        before["chrf"] = CHRF().corpus_score([hyp for _, hyp in old_pairs], [[ref for ref, _ in old_pairs]]).score / 100
        after["chrf"] = current.chrf
    return {
        "language": language,
        "reference_type": reference_type,
        "utterances": len(pairs),
        "before": before,
        "after": after,
        "delta_percentage_points": 100 * (after["error_rate"] - before["error_rate"])
        if before["error_rate"] is not None and after["error_rate"] is not None
        else None,
        "changed_normalized_references": sum(old[0] != new[0] for old, new in zip(old_pairs, new_pairs, strict=True)),
        "changed_normalized_hypotheses": sum(old[1] != new[1] for old, new in zip(old_pairs, new_pairs, strict=True)),
        "stages": stages,
    }


def compare_manifest(path: Path, language: str) -> dict:
    before = path.stat()
    content = path.read_bytes()
    after = path.stat()
    rows = [json.loads(line) for line in content.splitlines() if line.strip()]
    if not rows or any(not isinstance(row.get(key), str) for row in rows for key in ("text", "pred_text")):
        raise ValueError("manifest must have nonempty rows with string text and pred_text fields")
    return {
        "manifest": path.name,
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
        "unchanged_during_read": (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
        "model_label_from_filename": path.name.removeprefix("MODEL_").partition("_DATASET_")[0],
        "model_provenance": "filename label only; model identity and revision are not recorded in the manifest",
        "model_revision": None,
        "coverage": "all rows present in this local manifest; dataset revision and expected split IDs unavailable",
        "unique_audio_ids": len({row.get("audio_filepath") for row in rows}),
        "empty_hypotheses": sum(not row["pred_text"].strip() for row in rows),
        "duration_seconds": sum(row.get("duration", 0) for row in rows),
        **compare([(row["text"], row["pred_text"]) for row in rows], language),
    }


def synthetic_checks() -> list[dict]:
    cases = [
        ("compound", "en", "come tomorrow", "come to morrow", True),
        ("compound", "en", "ask anyone", "ask any one", True),
        ("oclock", "en", "meet at 5 o'clock", "meet at five oclock", True),
        ("oclock_false_match", "en", "5 o'clock", "50 clock", False),
        ("width_case", "en", "ＨＥＬＬＯ", "hello", True),
    ]
    han_cases = [
        ("roc_year", "民國114年", "民國一百一十四年", True),
        ("roc_year_digits", "114年", "一一四年", True),
        ("western_year", "2026年", "二零二六年", True),
        ("separators", "1,000", "一千", True),
        ("classifier", "24個", "二十四個", True),
        ("percentage", "3.5%", "百分之三點五", True),
        ("two_variant", "兩個", "二個", True),
        ("number_difference", "114年", "115年", False),
        ("percentage_difference", "3.5%", "35%", False),
        ("retained_filler", "嗯我知道", "我知道", False),
        ("retained_negation", "我唔去", "我去", False),
        ("variant", "台灣裡面", "臺灣裏面", True),
        ("taiwan_variant", "看著他", "看着他", True),
        ("width_case", "使用ＡＩ", "使用ai", True),
        ("particle", "你來吧", "你來", False),
    ]
    for language in ("zh-TW", "nan-TW", "hak-TW"):
        cases.extend((issue, language, ref, hyp, equivalent) for issue, ref, hyp, equivalent in han_cases)
    results = []
    for issue, language, ref, hyp, equivalent in cases:
        measured = compare([(ref, hyp)], language)
        results.append(
            {
                "issue": issue,
                "synthetic_reference": ref,
                "synthetic_hypothesis": hyp,
                "expected_equivalent": equivalent,
                "expectation_passed": (measured["after"]["errors"] == 0) == equivalent,
                **measured,
            }
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--english", type=Path)
    parser.add_argument("--han", type=Path)
    args = parser.parse_args()
    report = {
        "measured_at_utc": datetime.now(UTC).isoformat(),
        "baseline_version": BASELINE_VERSION,
        "baseline_commit": BASELINE_COMMIT,
        "current_version": __version__,
        "installed_versions": {
            package: version(package)
            for package in ("kaldialign", "rapidfuzz", "sacrebleu", "wetext", "opencc", "regex")
        },
        "baseline_definition": "unchanged vendored Open ASR normalisers + v1.0 filler removal + plain Levenshtein",
        "corpora": [],
        "synthetic": synthetic_checks(),
    }
    for path, language in ((args.english, "en"), (args.han, "zh-TW")):
        if path:
            report["corpora"].append(compare_manifest(path, language))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not all(row["expectation_passed"] for row in report["synthetic"]):
        raise SystemExit("synthetic equivalence checks failed; see aggregate report")


if __name__ == "__main__":
    main()
