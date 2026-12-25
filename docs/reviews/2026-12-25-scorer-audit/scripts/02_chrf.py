"""chrF configuration and behaviour: twasr vs sacrebleu used directly vs a brute-force chrF written here."""
import collections, random, inspect
import sacrebleu
from sacrebleu.metrics import CHRF
from twasr.score import Utterance, score
from twasr.normalize import normalize_han

_c = CHRF(); _c.corpus_score(["a"], [["a"]]); print("sacrebleu", sacrebleu.__version__, "signature", _c.get_signature())
c = CHRF(); print("char_order", c.char_order, "word_order", c.word_order, "beta", c.beta, "lowercase", c.lowercase, "whitespace", c.whitespace, "eps_smoothing", c.eps_smoothing)

SACREBLEU_QUIRK = True
def my_chrf(hyps, refs, order=6, beta=2.0):
    """Pooled chrF: char n-grams n=1..6 on whitespace-stripped text, per-order P/R from pooled counts,
    averaged over orders that have any hyp/ref n-grams (sacrebleu 'effective order'), F-beta on averages."""
    match = collections.Counter(); hlen = collections.Counter(); rlen = collections.Counter()
    for h, r in zip(hyps, refs):
        h = "".join(h.split()); r = "".join(r.split())
        for n in range(1, order+1):
            hc = collections.Counter(h[i:i+n] for i in range(len(h)-n+1)); rc = collections.Counter(r[i:i+n] for i in range(len(r)-n+1))
            match[n] += sum((hc & rc).values()); rlen[n] += sum(rc.values())
            # sacrebleu quirk: a segment's hypothesis n-grams are not counted at an order its reference is too short to have
            hlen[n] += sum(hc.values()) if (rc or not SACREBLEU_QUIRK) else 0
    return match, hlen, rlen

def f_from(match, hlen, rlen, order=6, beta=2.0):
    """As sacrebleu 2.x with eps_smoothing=False: average precision and recall over the orders that have
    n-grams on both sides ('effective order'), then one F-beta. Written from the chrF definition, not copied."""
    ps, rs = [], []
    for n in range(1, order+1):
        if hlen[n] > 0 and rlen[n] > 0:
            ps.append(match[n]/hlen[n]); rs.append(match[n]/rlen[n])
    if not ps: return 0.0
    p, r = sum(ps)/len(ps), sum(rs)/len(rs)
    return (1+beta**2)*p*r/(beta**2*p+r) if p+r else 0.0

def twasr_chrf(pairs, lang="nan-TW"):
    res = score([Utterance(str(i), lang, r, h, "b", "mandarin_rendering") for i, (r, h) in enumerate(pairs)], bootstrap_samples=1)
    return res.summaries[0].chrf, res.utterances

rng = random.Random(0)
HAN = "今天天氣很好我們在臺灣開會你他她的是不了人有這個上來到時大地為子中說生國年著就那和要出也得裡後自以會家可下而過"
worst = 0
for trial in range(300):
    pairs = []
    for _ in range(rng.randint(1, 30)):
        r = "".join(rng.choice(HAN) for _ in range(rng.randint(1, 25)))
        h = "".join(ch if rng.random() > 0.3 else rng.choice(HAN) for ch in r)[: rng.randint(0, 30)]
        if rng.random() < 0.2: h = h[:3] + " iPhone " + h[3:]; 
        pairs.append((r, h))
    ours, rows = twasr_chrf(pairs)
    direct = CHRF().corpus_score([row.hypothesis for row in rows], [[row.reference for row in rows]]).score / 100
    mine = f_from(*my_chrf([row.hypothesis for row in rows], [row.reference for row in rows]))
    assert ours == direct
    worst = max(worst, abs(ours - mine))
print("300 random corpora: twasr == sacrebleu direct exactly; max |twasr - brute-force chrF| =", worst)

# Note on sacrebleu per-order averaging: sacrebleu averages F over orders (not P and R first). Document which.

# Behaviour cases
def show(name, pairs, lang="nan-TW"):
    ours, rows = twasr_chrf(pairs, lang)
    sent = [CHRF().sentence_score(row.hypothesis, [row.reference]).score/100 for row in rows]
    print(f"{name:55} pooled={ours:.4f}  mean-of-sentences={sum(sent)/len(sent):.4f}")
show("identical", [("今天天氣很好", "今天天氣很好")])
show("all empty hyps", [("今天天氣很好", ""), ("明天", "")])
show("one long perfect + one short wrong", [("今天天氣很好我們在臺灣開會你他她的是不了", "今天天氣很好我們在臺灣開會你他她的是不了"), ("好", "壞")])
show("word order swapped (same chars)", [("我們今天在臺灣開會", "今天我們在臺灣開會")])
show("simplified hyp vs traditional ref", [("我們今天在臺灣開會", "我们今天在台湾开会")])
show("spaces between han in hyp", [("我們今天在臺灣開會", "我們 今天 在 臺灣 開會")])
show("latin word wrong inside han: iphone vs android", [("我用iPhone手機拍照", "我用Android手機拍照")])
show("latin word 1 letter off: iphone vs iphome", [("我用iPhone手機拍照", "我用iPhome手機拍照")])
show("han 1 char off in 8", [("我用蘋果手機拍照片", "我用蘋果手雞拍照片")])
show("2-char ref, 1 wrong", [("你好", "你號")])
show("hyp is ref repeated twice (hallucinated repeat)", [("今天天氣很好", "今天天氣很好今天天氣很好")])
show("hyp in Tai-lo romanisation", [("今天天氣很好", "kin-á-ji̍t thinn-khì tsin hó")])

# Effect of the sacrebleu short-reference quirk: hypothesis n-grams are dropped at orders the segment's reference lacks.
pairs = [("好", "好" + "今天天氣很好我們在臺灣開會" * 3)] * 5 + [("今天天氣很好我們在臺灣開會", "今天天氣很好我們在臺灣開會")] * 5
ours, rows = twasr_chrf(pairs)
SACREBLEU_QUIRK = False
strict = f_from(*my_chrf([r.hypothesis for r in rows], [r.reference for r in rows]))
print(f"short refs with long hallucinated hyps: sacrebleu/twasr pooled chrF={ours:.4f}; counting all hyp n-grams={strict:.4f}")
