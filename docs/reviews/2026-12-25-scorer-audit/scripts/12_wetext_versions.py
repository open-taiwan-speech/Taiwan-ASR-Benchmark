"""Dump the leaderboard ChineseTextNormalizer output for a fixed input list, to diff wetext 0.1.8 against 0.2.1.
usage: 12_wetext_versions.py OUT.json   (run once per venv; inputs = adversarial refs/hyps + real refs + real hyps)"""
import json, os, sys, glob, importlib.util, importlib.metadata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/refs/open_asr_leaderboard/normalizer")
spec = importlib.util.spec_from_file_location("normalizer_pkg", f"{ROOT}/refs/open_asr_leaderboard/normalizer/normalizer.py")
import types
pkg = types.ModuleType("lb"); pkg.__path__ = [f"{ROOT}/refs/open_asr_leaderboard/normalizer"]; sys.modules["lb"] = pkg
import importlib
cn = importlib.import_module("lb.chinese_normalizer")
norm = cn.ChineseTextNormalizer()
texts = []
for line in open(f"{ROOT}/out/adversarial_results.tsv", encoding="utf-8").read().splitlines()[1:]:
    f = line.split("\t")
    if f[1] != "en": texts += [f[3], f[4]]
for l in ["zh-TW", "nan-TW", "hak-TW"]:
    texts += [json.loads(x)["text"] for x in open(f"{ROOT}/realdata/meta/{l}.jsonl", encoding="utf-8")]
    for p in sorted(glob.glob(f"{ROOT}/realdata/preds/*/{l}.jsonl")): texts += [json.loads(x)["text"] for x in open(p, encoding="utf-8")]
json.dump({"wetext": importlib.metadata.version("wetext"), "n": len(texts), "out": [norm(t) for t in texts]}, open(sys.argv[1], "w"), ensure_ascii=False)
print(importlib.metadata.version("wetext"), len(texts))
