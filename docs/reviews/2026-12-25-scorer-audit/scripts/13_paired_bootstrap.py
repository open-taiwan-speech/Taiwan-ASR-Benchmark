"""Per-model block-bootstrap intervals overlap although the paired difference is clear: twasr has no paired test."""
import json, os, random, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = json.load(open(f"{ROOT}/out/real_whisper-large-v3-turbo_twasr_results.json")); B = json.load(open(f"{ROOT}/out/real_breeze-asr-25_twasr_results.json"))
for lang in ["zh-TW", "en", "nan-TW", "hak-TW"]:
    blocks = collections.defaultdict(lambda: [0, 0, 0])
    for ua, ub in zip(A["utterances"], B["utterances"]):
        assert ua["id"] == ub["id"]
        if ua["language"] != lang: continue
        b = blocks[ua["block"]]; b[0] += ua["substitutions"] + ua["deletions"] + ua["insertions"]; b[1] += ub["substitutions"] + ub["deletions"] + ub["insertions"]; b[2] += ua["reference_length"]
    bl = [tuple(blocks[k]) for k in sorted(blocks)]; rng = random.Random(0); diffs = []
    for _ in range(10000):
        d = [bl[int(rng.random() * len(bl))] for _ in bl]; n = sum(x[2] for x in d); diffs.append((sum(x[0] for x in d) - sum(x[1] for x in d)) / n)
    diffs.sort(); ea, eb, n = (sum(x[i] for x in bl) for i in range(3))
    sa = next(s for s in A["summaries"] if s["language"] == lang); sb = next(s for s in B["summaries"] if s["language"] == lang)
    print(f"{lang}: turbo {100*ea/n:.2f} CI [{100*sa['ci95'][0]:.2f}, {100*sa['ci95'][1]:.2f}]  breeze {100*eb/n:.2f} CI [{100*sb['ci95'][0]:.2f}, {100*sb['ci95'][1]:.2f}]"
          f"  | paired block bootstrap of (turbo - breeze): {100*(ea-eb)/n:+.2f} CI [{100*diffs[250]:+.2f}, {100*diffs[9749]:+.2f}], P(diff<=0) = {sum(d <= 0 for d in diffs)/len(diffs):.4f}; blocks where turbo is worse: {sum(x[0] > x[1] for x in bl)}/{len(bl)}")
