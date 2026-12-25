"""Block bootstrap: independent reimplementation, edge cases, and coverage simulation."""
import random, math, statistics, json
import numpy as np
from twasr.score import Utterance, score, _block_bootstrap

def utt(i, ref, hyp, block, lang="zh-TW"): return Utterance(str(i), lang, ref, hyp, block, "verbatim")
def ci(utts, **kw): return score(utts, **kw).summaries[0]

# 1. independent reimplementation with the same draw stream
def ref_impl(blocks, samples, seed):
    rng = random.Random(seed); rates = []
    for _ in range(samples):
        idx = [int(rng.random() * len(blocks)) for _ in blocks]
        n = sum(blocks[i][1] for i in idx)
        if n: rates.append(sum(blocks[i][0] for i in idx) / n)
    if not rates: return None
    lo, hi = np.percentile(rates, [2.5, 97.5])   # numpy default = linear interpolation
    return float(lo), float(hi)
rng = random.Random(3)
worst = 0.0
for t in range(300):
    blocks = [(rng.randint(0, 50), rng.randint(0, 200)) for _ in range(rng.randint(1, 20))]
    a, b = _block_bootstrap(blocks, 1000, t) or (None, None), ref_impl(blocks, 1000, t) or (None, None)
    if a[0] is None or b[0] is None: assert a == b; continue
    worst = max(worst, abs(a[0]-b[0]), abs(a[1]-b[1]))
print("1. 300 random block sets: max |twasr - numpy.percentile reimplementation| =", worst)

# 2. edge cases
s = ci([utt(0, "今天天氣很好", "今天天氣不好", "ep1"), utt(1, "你好嗎", "你好", "ep1")])
print("2a. ONE block, rate", s.error_rate, "ci95", s.ci95, "blocks", s.blocks, "<- zero-width interval, no warning")
s = ci([utt(0, "今天天氣很好", "今天天氣不好", "ep1"), utt(1, "你好嗎你好嗎", "你好嗎你好嗎", "ep2")])
print("2b. TWO blocks, rate", s.error_rate, "ci95", s.ci95)
s = ci([utt(i, "今天天氣很好", "今天天氣不好" if i % 3 == 0 else "今天天氣很好", f"ep{i}") for i in range(3)])
print("2c. THREE blocks (1/6,0,0): rate", s.error_rate, "ci95", s.ci95)
s = ci([utt(0, "。", "幻覺", "ep1"), utt(1, "，", "", "ep2")])
print("2d. all references normalise to empty: rate", s.error_rate, "ci95", s.ci95, "ins", s.insertions, "N", s.reference_length)
s = ci([utt(0, "。", "幻覺幻覺幻覺", "ep1"), utt(1, "你好", "你好", "ep2"), utt(2, "你好", "你好", "ep3")])
print("2e. one block has N=0 with 6 insertions: rate", s.error_rate, "ci95", s.ci95, "(replicates with total N=0 are dropped silently)")
s = ci([utt(0, "你好", "你好", "ep1")], bootstrap_samples=0)
print("2f. bootstrap_samples=0:", s.ci95)
s1 = ci([utt(i, "你好嗎", "你好" if i % 2 else "你好嗎", f"ep{i%4}") for i in range(40)], seed=0).ci95
s2 = ci([utt(39 - i, "你好嗎", "你好" if (39 - i) % 2 else "你好嗎", f"ep{(39-i)%4}") for i in range(40)], seed=0).ci95
print("2g. order-invariance:", s1 == s2, s1)

# 3. coverage simulation: blocks = episodes with their own true error rate (between-episode variance),
#    utterances within an episode share it. 'Truth' is the super-population pooled rate.
def simulate(K, trials=1500, between_sd=0.03, mean=0.12, utts_per_block=60, toks=40, seed=0, samples=1000):
    rng = np.random.default_rng(seed); cover = 0; widths = []; cover_utt = 0
    for t in range(trials):
        p = np.clip(rng.normal(mean, between_sd, K), 0.005, 0.9)
        errs = rng.binomial(toks, p[:, None], size=(K, utts_per_block))
        blocks = [(int(e.sum()), utts_per_block * toks) for e in errs]
        lo, hi = _block_bootstrap(blocks, samples, t)
        cover += lo <= mean <= hi; widths.append(hi - lo)
        # utterance-level bootstrap for contrast
        flat = errs.ravel(); idx = rng.integers(0, len(flat), size=(300, len(flat)))
        r = flat[idx].sum(1) / (len(flat) * toks); ulo, uhi = np.percentile(r, [2.5, 97.5])
        cover_utt += ulo <= mean <= uhi
    return cover / trials, float(np.mean(widths)), cover_utt / trials
print("3. coverage of the nominal-95% interval for the programme-level mean rate (true 12%, between-episode sd 3 points)")
print("   K blocks | block-bootstrap coverage | mean width | utterance-bootstrap coverage")
for K in (1, 2, 3, 5, 8, 10, 20, 50):
    c, w, cu = simulate(K, trials=600, samples=500)
    print(f"   {K:8} | {c:24.3f} | {w:10.4f} | {cu:.3f}")
