"""Check that twasr scores English exactly as the Open ASR Leaderboard's normaliser plus jiwer do.

Input is a results manifest written by the leaderboard's own runner (one JSON object per line
with raw "text" and "pred_text"), so the hypotheses are whatever a GPU run produced. Prints:

  twasr                 twasr.score.score(), WER and S/D/I
  leaderboard + jiwer   the leaderboard's EnglishTextNormalizer, then jiwer, pooled
  leaderboard scorer    the leaderboard's own align_manifests (kaldialign, merge_compounds=True)

and exits non-zero unless the first two agree exactly. Needs a checkout of
https://github.com/huggingface/open_asr_leaderboard at the commit in docs/scoring.md:

  uv run --with jiwer --with kaldialign --with num2words --with datasets \
      python scripts/check_english_wer.py MANIFEST.jsonl path/to/open_asr_leaderboard
"""

import json
import sys

import jiwer

from twasr.score import Utterance, score


def main(manifest_path: str, leaderboard_dir: str) -> int:
    manifest = [json.loads(line) for line in open(manifest_path, encoding="utf-8")]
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

    print(f"utterances {len(manifest)}, speakers (blocks) {ours.blocks}")
    print(
        f"twasr                WER {ours.error_rate:.6f}  S {ours.substitutions} D {ours.deletions} "
        f"I {ours.insertions} N {ours.reference_length}  95% CI {ours.ci95[0]:.6f}-{ours.ci95[1]:.6f}"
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
    agree = (
        ours.reference_length == theirs_length
        and ours.substitutions + ours.deletions + ours.insertions
        == theirs.substitutions + theirs.deletions + theirs.insertions
        and ours.error_rate == theirs.wer
    )
    print("twasr equals leaderboard + jiwer:", agree)
    return 0 if agree else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
