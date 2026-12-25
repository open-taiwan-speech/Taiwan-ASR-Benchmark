"""Cross-check twasr S/D/I/N against NIST sclite (SCTK) on twasr-tokenised text.

usage: 08_sclite.py synthetic | MODEL
sclite aligns with weights sub=4, del=3, ins=3 (not unit costs), so totals can exceed the Levenshtein minimum.
"""
import json, os, random, re, subprocess, sys, tempfile, collections
from twasr.score import Utterance, score
from twasr.normalize import tokenize_han, tokenize_english
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCLITE = f"{ROOT}/refs/SCTK/src/sclite/sclite"

def run_sclite(rows):
    with tempfile.TemporaryDirectory() as d:
        with open(f"{d}/ref.trn", "w", encoding="utf-8") as r, open(f"{d}/hyp.trn", "w", encoding="utf-8") as h:
            for i, (rt, ht) in enumerate(rows):
                r.write(" ".join(rt) + f" (spk-{i:06d})\n"); h.write(" ".join(ht) + f" (spk-{i:06d})\n")
        out = subprocess.run([SCLITE, "-r", f"{d}/ref.trn", "trn", "-h", f"{d}/hyp.trn", "trn", "-i", "rm", "-e", "utf-8", "-s", "-o", "rsum", "stdout"], capture_output=True, text=True).stdout
    m = re.search(r"\|\s*Sum\s*\|\s*(\d+)\s+(\d+)\s*\|\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)", out)
    if not m: print(out[-2000:]); raise SystemExit("could not parse sclite output")
    nsent, nwords, corr, sub, dele, ins, err = m.groups()
    return int(nwords), float(sub), float(dele), float(ins), float(err), out

def compare(name, utts):
    res = score(utts, bootstrap_samples=1)
    for lang in sorted({u.language for u in res.utterances}):
        us = [u for u in res.utterances if u.language == lang and u.reference_length > 0]
        tok = tokenize_english if lang == "en" else tokenize_han
        rows = [(tok(u.reference), tok(u.hypothesis)) for u in us]
        N = sum(u.reference_length for u in us); S = sum(u.substitutions for u in us); D = sum(u.deletions for u in us); I = sum(u.insertions for u in us)
        n, s, d, i, err, out = run_sclite(rows)
        print(f"{name} {lang}: twasr N {N} S {S} D {D} I {I} errors {S+D+I} rate {100*(S+D+I)/N:.3f}% | sclite N {n} S {s:.0f} D {d:.0f} I {i:.0f} errors {err:.0f} rate {100*err/n:.3f}% | sclite - twasr = {err-(S+D+I):+.0f} errors")

if sys.argv[1] == "synthetic":
    rng = random.Random(5); HAN = "今天天氣很好我們在臺灣開會你他她的是不了人有這個上來到時大地為子中說生國年"
    utts = []
    for k in range(3000):
        ref = "".join(rng.choice(HAN) for _ in range(rng.randint(1, 20)))
        hyp = "".join(c for c in (rng.choice(HAN) if rng.random() < 0.2 else c for c in ref) if rng.random() > 0.1) + ("".join(rng.choice(HAN) for _ in range(rng.randint(0, 3))) if rng.random() < 0.3 else "")
        utts.append(Utterance(str(k), "zh-TW", ref, hyp, "b", "verbatim"))
    compare("synthetic", utts)
else:
    model = sys.argv[1]; utts = []
    for l in ["zh-TW", "en", "nan-TW", "hak-TW"]:
        meta = {r["id"]: r for r in map(json.loads, open(f"{ROOT}/realdata/meta/{l}.jsonl", encoding="utf-8"))}
        pred = {r["id"]: r["text"] for r in map(json.loads, open(f"{ROOT}/realdata/preds/{model}/{l}.jsonl", encoding="utf-8"))}
        utts += [Utterance(i, l, m["text"], pred.get(i, ""), m["source_video_id"], m["reference_type"]) for i, m in sorted(meta.items())]
    compare(model, utts)
