"""Composition of twasr errors on real data: loops, inserted/deleted runs. Prints hypothesis-side tokens and single reference characters only."""
import json, sys, os, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
model = sys.argv[1]
res = json.load(open(f"{ROOT}/out/real_{model}_twasr_results.json", encoding="utf-8"))
def runs(u, op, side):
    out, cur = [], []
    for a in u["alignment"]:
        if a["op"] == op: cur.append(a[side])
        elif cur: out.append("".join(cur) if all(len(t) == 1 for t in cur) else " ".join(cur)); cur = []
    if cur: out.append("".join(cur) if all(len(t) == 1 for t in cur) else " ".join(cur))
    return out
def is_loop(u):
    # a repetition loop: some token n-gram (n<=4) repeats >= 8 times consecutively in the hypothesis
    import re
    h = u["hypothesis"].replace(" ", "")
    return bool(re.search(r"(.{1,6}?)\1{7,}", h))
for lang in ["zh-TW", "en", "nan-TW", "hak-TW"]:
    us = [u for u in res["utterances"] if u["language"] == lang]
    E = sum(u["substitutions"] + u["deletions"] + u["insertions"] for u in us); N = sum(u["reference_length"] for u in us)
    loops = [u for u in us if is_loop(u)]
    le = sum(u["substitutions"] + u["deletions"] + u["insertions"] for u in loops); ln = sum(u["reference_length"] for u in loops)
    rest = [u for u in us if not is_loop(u)]
    re_, rn = E - le, N - ln
    worst = sorted(us, key=lambda u: -(u["substitutions"] + u["deletions"] + u["insertions"]))
    top1pct = worst[: max(1, len(us) // 100)]
    print(f"\n== {model} {lang}: {E} errors / {N} = {100*E/N:.2f}%")
    print(f"   repetition-loop hypotheses: {len(loops)} utterances ({100*len(loops)/len(us):.1f}%), {le} errors = {100*le/E:.1f}% of all errors; rate without them {100*re_/rn:.2f}%")
    print(f"   loop ids: {[u['id'] for u in loops][:12]}")
    print(f"   worst 1% of utterances ({len(top1pct)}) hold {100*sum(u['substitutions']+u['deletions']+u['insertions'] for u in top1pct)/E:.1f}% of errors")
    empty_h = sum(1 for u in us if not u["hypothesis"]); print(f"   empty hypotheses after normalisation: {empty_h}; empty references: {sum(1 for u in us if not u['reference'])}")
    S = sum(u["substitutions"] for u in rest); D = sum(u["deletions"] for u in rest); I = sum(u["insertions"] for u in rest)
    print(f"   without loops: S {S} D {D} I {I}")
    ins = collections.Counter(r for u in rest for r in runs(u, "insertion", "hyp")); dele = collections.Counter(r for u in rest for r in runs(u, "deletion", "ref"))
    sub = collections.Counter((a["ref"], a["hyp"]) for u in rest for a in u["alignment"] if a["op"] == "substitution")
    print("   top inserted runs (hypothesis side):", ins.most_common(40))
    print("   top deleted runs of length<=2 (reference side):", [(k, v) for k, v in dele.most_common(200) if len(k) <= 2][:40])
    print("   top substitutions ref>hyp:", [(f"{a}>{b}", c) for (a, b), c in sub.most_common(50)])
