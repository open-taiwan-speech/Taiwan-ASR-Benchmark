"""Compare twasr's Han scoring with the Open ASR Leaderboard's Chinese CER on the same text.

Input is a results manifest from the leaderboard's run_eval_ml.py (raw "text" and "pred_text").
twasr runs the leaderboard's ChineseTextNormalizer and then departs from it on purpose: it
removes the fillers 呃 嗯 唔 (and uh, um, hmm, mm, mhm, mmm), and it counts a run of Latin
letters or digits as one token where the leaderboard counts each letter. The script prints both
CERs and sorts every text by which departure, if any, changed its tokens. Any other difference
is a bug and makes the script exit non-zero.

  uv run --with kaldialign --with num2words --with datasets \
      python scripts/check_chinese_cer.py MANIFEST.jsonl path/to/open_asr_leaderboard
"""

import json
import sys
from collections import Counter

from twasr.normalize import normalize_han, tokenize_han
from twasr.normalize.han import FILLERS
from twasr.score import Utterance, score


def main(manifest_path: str, leaderboard_dir: str) -> int:
    manifest = [json.loads(line) for line in open(manifest_path, encoding="utf-8")]
    sys.path.insert(0, leaderboard_dir)
    from normalizer.chinese_normalizer import ChineseTextNormalizer
    from normalizer.eval_utils import align_manifests, split_characters

    results = score(
        Utterance(str(i), "zh-TW", row["text"], row["pred_text"], str(i), "verbatim") for i, row in enumerate(manifest)
    )
    (ours,) = results.summaries
    theirs = align_manifests([manifest], "zh", num_workers=1)[0]
    print(f"utterances {len(manifest)}")
    print(
        f"twasr        CER {ours.error_rate:.6f}  S {ours.substitutions} D {ours.deletions} I {ours.insertions} "
        f"N {ours.reference_length}  script fidelity {ours.script_fidelity:.4f} "
        f"({ours.traditional_chars} traditional, {ours.simplified_chars} simplified)"
    )
    print(
        f"leaderboard  CER {theirs['err_rate']:.6f}  S {theirs['sub']} D {theirs['del']} I {theirs['ins']} "
        f"N {theirs['ref_len']}"
    )

    normalizer = ChineseTextNormalizer()
    causes = Counter()
    unexplained = []
    for side in ("text", "pred_text"):
        for row in manifest:
            their_text = normalizer(row[side])
            our_tokens = tokenize_han(normalize_han(row[side]))
            our_chars = tuple("".join(our_tokens))
            if split_characters(their_text) == tuple(our_tokens):
                causes[side, "identical tokens"] += 1
            elif split_characters(their_text) == our_chars:
                causes[side, "Latin run counted as one token"] += 1
            elif split_characters(FILLERS.sub("", their_text)) == our_chars:
                causes[side, "filler removed"] += 1
            else:
                unexplained.append((row[side], their_text, normalize_han(row[side])))
    for (side, cause), count in sorted(causes.items()):
        print(f"{side:9}  {cause:31} {count}")
    print(f"unexplained differences: {len(unexplained)}")
    for raw, their_text, our_text in unexplained[:10]:
        print(f"  {raw!r}\n    leaderboard {their_text!r}\n    twasr       {our_text!r}")
    return 1 if unexplained else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
