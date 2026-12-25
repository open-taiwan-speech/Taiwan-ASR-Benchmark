"""Randomised differential test of twasr.score arithmetic against independent implementations.

Checks, on random Han / Latin / mixed pairs:
  * errors (S+D+I) == brute-force Wagner-Fischer DP written here
  * errors == jiwer, kaldialign, editdistance, meeteval on the same token sequences
  * S/D/I split vs jiwer and kaldialign (splits are not unique; report disagreements)
  * hits + S + D == N, alignment replays to the two token sequences
  * pooled rate == sum(errors)/sum(N)
"""
import random, sys, itertools, collections
import jiwer, kaldialign, editdistance
from meeteval.wer import wer as mwer
from twasr.score import Utterance, score
from twasr.normalize import normalize_han, tokenize_han, normalize_english, tokenize_english

def dp(ref, hyp):
    n, m = len(ref), len(hyp)
    d = [[0]*(m+1) for _ in range(n+1)]
    for i in range(n+1): d[i][0] = i
    for j in range(m+1): d[0][j] = j
    for i in range(1, n+1):
        for j in range(1, m+1):
            d[i][j] = min(d[i-1][j]+1, d[i][j-1]+1, d[i-1][j-1] + (ref[i-1] != hyp[j-1]))
    return d[n][m]

def min_sdi_sets(ref, hyp):
    """all (S,D,I) triples achievable by optimal alignments (brute force DP over sets)."""
    n, m = len(ref), len(hyp)
    best = [[None]*(m+1) for _ in range(n+1)]
    best[0][0] = (0, {(0,0,0)})
    for i in range(n+1):
        for j in range(m+1):
            if i == 0 and j == 0: continue
            cands = []
            if i: c, s = best[i-1][j]; cands.append((c+1, {(a,b+1,cc) for a,b,cc in s}))
            if j: c, s = best[i][j-1]; cands.append((c+1, {(a,b,cc+1) for a,b,cc in s}))
            if i and j:
                c, s = best[i-1][j-1]
                if ref[i-1] == hyp[j-1]: cands.append((c, s))
                else: cands.append((c+1, {(a+1,b,cc) for a,b,cc in s}))
            mn = min(c for c, _ in cands)
            best[i][j] = (mn, set().union(*[s for c, s in cands if c == mn]))
    return best[n][m]

HAN = "今天天氣很好我們在臺灣開會你他她的是不了人有這個上來到時大地為子中說生國年著就那和要出也得裡後自以會家可下而過天去能對小多然於心學麼之都好看起發當沒成只如事把還用第樣道想作種開美總從無情己面最女但現前些所同日手又行意動方期它頭經長兒回位分愛老因很給名法間斯知世什兩次使身者被高已親其進此話常與活正感"
LAT = ["iphone","app","line","ai","ok","covid","taiwan","the","a","of","new","york","b","c","x","3c"]
def rand_text(rng, mixed):
    n = rng.randint(0, 14)
    out = []
    for _ in range(n):
        if mixed and rng.random() < 0.2: out.append(" " + rng.choice(LAT) + " ")
        else: out.append(rng.choice(HAN[:40] if rng.random()<0.7 else HAN))
    return "".join(out)
def mutate(rng, s, mixed):
    toks = list(s)
    for _ in range(rng.randint(0, 5)):
        op = rng.random()
        if op < 0.33 and toks: toks.pop(rng.randrange(len(toks)))
        elif op < 0.66: toks.insert(rng.randint(0, len(toks)), rng.choice(HAN[:40]))
        elif toks: toks[rng.randrange(len(toks))] = rng.choice(HAN[:40])
    return "".join(toks)

def main(n=20000, seed=1):
    rng = random.Random(seed)
    stats = collections.Counter()
    utts = []
    for k in range(n):
        lang = rng.choice(["zh-TW", "nan-TW", "en"])
        if lang == "en":
            ref = " ".join(rng.choice(LAT) for _ in range(rng.randint(0, 10)))
            hyp = " ".join(w for w in (rng.choice(LAT) if rng.random()<0.25 else w for w in ref.split()) if rng.random() > 0.1)
            if rng.random() < 0.2: hyp += " " + rng.choice(LAT)
        else:
            ref = rand_text(rng, True); hyp = mutate(rng, ref, True) if rng.random() < 0.9 else rand_text(rng, True)
        utts.append(Utterance(str(k), lang, ref, hyp, f"b{k%7}", "verbatim"))
    res = score(utts, bootstrap_samples=10)
    pooled = collections.defaultdict(lambda: [0, 0])
    for u, row in zip(utts, res.utterances):
        norm, tok = (normalize_english, tokenize_english) if u.language == "en" else (normalize_han, tokenize_han)
        r, h = tok(norm(u.reference)), tok(norm(u.hypothesis))
        errs = row.substitutions + row.deletions + row.insertions
        stats["pairs"] += 1
        assert row.reference_length == len(r), (u, row)
        # alignment replay
        assert [t.ref for t in row.alignment if t.ref is not None] == r
        assert [t.hyp for t in row.alignment if t.hyp is not None] == h
        for t in row.alignment:
            assert (t.op == "match") == (t.ref == t.hyp and t.ref is not None)
            assert (t.op == "deletion") == (t.hyp is None) and (t.op == "insertion") == (t.ref is None)
        hits = sum(t.op == "match" for t in row.alignment)
        assert hits + row.substitutions + row.deletions == len(r)
        assert hits + row.substitutions + row.insertions == len(h)
        assert errs == dp(r, h), (u, errs, dp(r, h)); stats["== brute-force DP"] += 1
        assert errs == editdistance.eval(r, h); stats["== editdistance"] += 1
        ka = kaldialign.edit_distance(r, h)
        assert errs == ka["total"] and ka["ref_len"] == len(r); stats["== kaldialign total"] += 1
        if (row.insertions, row.deletions, row.substitutions) != (ka["ins"], ka["del"], ka["sub"]): stats["S/D/I split differs from kaldialign"] += 1
        cost, triples = min_sdi_sets(r, h)
        assert (row.substitutions, row.deletions, row.insertions) in triples; stats["S/D/I in optimal set"] += 1
        if len(triples) > 1: stats["pairs with >1 optimal S/D/I split"] += 1
        if r and h:
            jw = jiwer.process_words(" ".join(r), " ".join(h))
            assert errs == jw.substitutions + jw.deletions + jw.insertions; stats["== jiwer total"] += 1
            if (row.substitutions, row.deletions, row.insertions) != (jw.substitutions, jw.deletions, jw.insertions): stats["S/D/I split differs from jiwer"] += 1
        if r:
            mw = mwer.siso_word_error_rate(" ".join(r), " ".join(h))
            assert mw.errors == errs and mw.length == len(r); stats["== meeteval total"] += 1
            if (mw.substitutions, mw.deletions, mw.insertions) != (row.substitutions, row.deletions, row.insertions): stats["S/D/I split differs from meeteval"] += 1
        pooled[u.language][0] += errs; pooled[u.language][1] += len(r)
    for s in res.summaries:
        e, n_ = pooled[s.language]
        assert s.error_rate == e / n_ and s.reference_length == n_
        assert s.substitutions + s.deletions + s.insertions == e
        print(s.language, "pooled rate", s.error_rate, "matches sum(errors)/sum(N)")
    for k, v in stats.items(): print(f"{k:45} {v}")

main(int(sys.argv[1]) if len(sys.argv) > 1 else 20000)
