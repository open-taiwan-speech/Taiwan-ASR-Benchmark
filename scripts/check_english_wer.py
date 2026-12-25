"""Compare English scoring with the pinned Open ASR Leaderboard and attribute departures.

Input is a results manifest written by the leaderboard's own runner (one JSON object per line
with raw "text" and "pred_text"), so the hypotheses are whatever a GPU run produced. Prints:

  twasr                 twasr.score.score(), WER and S/D/I
  leaderboard + jiwer   the leaderboard's EnglishTextNormalizer, then jiwer, pooled
  leaderboard scorer    the leaderboard's own align_manifests (kaldialign, merge_compounds=True)

Also checks our reported S/D/I/N against kaldialign on our normalized strings. Reports
the compound-merging and wrapper-correction deltas separately. Needs a checkout of
https://github.com/huggingface/open_asr_leaderboard at the commit in docs/scoring.md:

  uv run --with jiwer --with num2words --with datasets \
      python scripts/check_english_wer.py MANIFEST.jsonl path/to/open_asr_leaderboard
"""

import hashlib
import json
import sys
from importlib.metadata import version
from pathlib import Path

import jiwer
from kaldialign import batch_error_rate

from twasr.score import Utterance, score


def main(manifest_path: str, leaderboard_dir: str) -> int:
    raw = Path(manifest_path).read_bytes()
    manifest = [json.loads(line) for line in raw.splitlines() if line.strip()]
    sys.path.insert(0, leaderboard_dir)
    from normalizer.eval_utils import align_manifests
    from normalizer.normalizer import EnglishTextNormalizer

    results = score(
        Utterance(
            id=row["audio_filepath"],
            language="en",
            reference=row["text"],
            hypothesis=row["pred_text"],
            block=row["audio_filepath"].split("-")[0],
            reference_type="verbatim",
        )
        for row in manifest
    )
    (ours,) = results.summaries

    normalizer = EnglishTextNormalizer()
    refs = [normalizer(row["text"]) for row in manifest]
    hyps = [normalizer(row["pred_text"]) for row in manifest]
    theirs = jiwer.process_words(refs, hyps)
    theirs_length = theirs.hits + theirs.substitutions + theirs.deletions
    leaderboard = align_manifests([manifest], "en", num_workers=1)[0]

    print(f"manifest SHA256 {hashlib.sha256(raw).hexdigest()}")
    print(f"normaliser {ours.normaliser_version}, kaldialign {version('kaldialign')}")
    print("Model revision must be verified separately against the inference run record.")
    print(f"utterances {len(manifest)}, speakers (blocks) {ours.blocks}")
    interval = f"{ours.ci95[0]:.6f}-{ours.ci95[1]:.6f}" if ours.ci95 else "null (too few blocks)"
    print(
        f"twasr                WER {ours.error_rate:.6f}  S {ours.substitutions} D {ours.deletions} "
        f"I {ours.insertions} N {ours.reference_length}  approximate 95% interval {interval}"
    )
    print(
        f"leaderboard + jiwer  WER {theirs.wer:.6f}  S {theirs.substitutions} D {theirs.deletions} "
        f"I {theirs.insertions} N {theirs_length}"
    )
    print(
        f"leaderboard scorer   WER {leaderboard['err_rate']:.6f}  S {leaderboard['sub']} D {leaderboard['del']} "
        f"I {leaderboard['ins']} N {leaderboard['ref_len']}"
    )

    same_text = sum(
        row.reference == " ".join(ref.split()) and row.hypothesis == " ".join(hyp.split())
        for row, ref, hyp in zip(results.utterances, refs, hyps, strict=True)
    )
    print(f"utterances whose normalised text matches the leaderboard's: {same_text}/{len(manifest)}")
    expected = batch_error_rate(
        [row.reference.split() for row in results.utterances],
        [row.hypothesis.split() for row in results.utterances],
        merge_compounds=True,
    )
    agree = (ours.substitutions, ours.deletions, ours.insertions, ours.reference_length) == (
        expected["sub"],
        expected["del"],
        expected["ins"],
        expected["ref_len"],
    )
    print("twasr alignment/counts equal compound-aware kaldialign on twasr text:", agree)
    print(f"compound merging WER delta (percentage points): {100 * (leaderboard['err_rate'] - theirs.wer):.6f}")
    print(f"wrapper corrections WER delta (percentage points): {100 * (ours.error_rate - leaderboard['err_rate']):.6f}")
    if same_text == len(manifest):
        official_agreement = (ours.substitutions, ours.deletions, ours.insertions, ours.reference_length) == (
            leaderboard["sub"],
            leaderboard["del"],
            leaderboard["ins"],
            leaderboard["ref_len"],
        )
        print("twasr equals unmodified leaderboard scorer:", official_agreement)
        agree = agree and official_agreement
    return 0 if agree else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
