"""A perfect recogniser that follows a different writing convention: how much CER does twasr charge it?

For each real reference R, build a hypothesis H = convention(R) that a human would call a correct transcript,
score H against R with twasr.score, and report the error rate (should be 0 if the scorer were convention-neutral).
Prints counts and the differing token pairs only (single characters / numerals), never reference lines.
"""
import json, os, sys, collections, re
import zhconv, cn2an, opencc
from twasr.score import Utterance, score
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s2t = opencc.OpenCC("s2t"); tw2sp = opencc.OpenCC("tw2sp"); tw2s = opencc.OpenCC("tw2s")
def an2cn(t):
    try: return cn2an.transform(t, "an2cn")
    except Exception: return t
def cn2an_(t):
    try: return cn2an.transform(t, "cn2an")
    except Exception: return t
CONV = {
    "identity": lambda t: t,
    "Simplified script via zhconv zh-cn (independent converter)": lambda t: zhconv.convert(t, "zh-cn"),
    "Simplified script via OpenCC tw2s": tw2s.convert,
    "Simplified script + PRC vocabulary via OpenCC tw2sp": tw2sp.convert,
    "Chinese numerals written by cn2an an2cn (model verbalises digits)": an2cn,
    "Arabic digits written by cn2an cn2an (model writes digits, ITN style)": cn2an_,
    "full-width punctuation added every 8 chars": lambda t: "，".join(t[i:i+8] for i in range(0, len(t), 8)) + "。",
    "upper-cased Latin": str.upper,
    "all spaces removed": lambda t: t.replace(" ", ""),
}
for lang in ["zh-TW", "nan-TW", "hak-TW"]:
    rows = [json.loads(x) for x in open(f"{ROOT}/realdata/meta/{lang}.jsonl", encoding="utf-8")]
    print(f"\n== {lang}: {len(rows)} references")
    for name, f in CONV.items():
        res = score([Utterance(r["id"], lang, r["text"], f(r["text"]), r["source_video_id"], r["reference_type"]) for r in rows], bootstrap_samples=1)
        s = res.summaries[0]
        pairs = collections.Counter()
        for u in res.utterances:
            for a in u.alignment:
                if a.op != "match": pairs[f"{a.ref or '∅'}>{a.hyp or '∅'}"] += 1
        affected = sum(1 for u in res.utterances if u.substitutions + u.deletions + u.insertions)
        print(f"   {name:70} CER {100*s.error_rate:5.2f}%  errors {s.substitutions+s.deletions+s.insertions:5}  utts affected {affected:4}  top: {pairs.most_common(14)}")
