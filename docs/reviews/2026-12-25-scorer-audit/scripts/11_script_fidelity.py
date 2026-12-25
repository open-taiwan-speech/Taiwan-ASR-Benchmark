"""Script-fidelity diagnostic: does Taiwan Traditional text score 1.0? Which Taiwan-standard characters are tabled as Simplified-only?"""
import json, os, collections
from importlib.resources import files
import opencc
from twasr.normalize import script_counts
from twasr.score import Utterance, score
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
t = json.loads(files("twasr.normalize").joinpath("script_chars.json").read_text(encoding="utf-8"))
s2tw = opencc.OpenCC("s2tw"); tw2s = opencc.OpenCC("tw2s"); t2tw = opencc.OpenCC("t2tw")
# A character tabled Simplified-only that the s2tw (Taiwan standard) conversion leaves unchanged is a Taiwan-standard form.
tw_standard_but_simplified = [c for c in t["simplified_only"] if s2tw.convert(c) == c]
print(f"simplified_only table: {len(t['simplified_only'])} chars; of these, {len(tw_standard_but_simplified)} are unchanged by OpenCC s2tw (i.e. are the Taiwan-standard form):")
print("  ", "".join(tw_standard_but_simplified))
for text in ["一群人在床上", "山峰裡的群眾", "我們在臺灣開會"]:
    print("  synthetic Taiwan Traditional:", text, tuple(script_counts(text)))
s = score([Utterance("a", "zh-TW", "一群人躺在床上", "一群人躺在床上", "b", "verbatim")], bootstrap_samples=1).summaries[0]
print("  score(ref == hyp == '一群人躺在床上'): script_fidelity", s.script_fidelity, "traditional", s.traditional_chars, "simplified", s.simplified_chars)
# Real references are Taiwan broadcaster subtitles: their fidelity should be 1.0. Count characters only.
for lang in ["zh-TW", "nan-TW", "hak-TW"]:
    rows = [json.loads(x) for x in open(f"{ROOT}/realdata/meta/{lang}.jsonl", encoding="utf-8")]
    trad = simp = 0; which = collections.Counter(); st = set(t["simplified_only"])
    for r in rows:
        c = script_counts(r["text"]); trad += c.traditional; simp += c.simplified
        which.update(ch for ch in r["text"] if ch in st)
    print(f"{lang}: references themselves -> traditional {trad}, simplified {simp}, fidelity {trad/(trad+simp):.4f}; 'simplified' characters found in the Taiwan subtitles: {which.most_common(30)}")
