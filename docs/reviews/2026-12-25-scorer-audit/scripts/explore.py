import sys
from twasr.normalize import normalize_han, tokenize_han, normalize_english
from twasr.score import Utterance, score
def P(ref, hyp, lang="zh-TW"):
    r = score([Utterance("a", lang, ref, hyp, "b", "verbatim")], bootstrap_samples=1)
    u = r.utterances[0]
    e = u.substitutions + u.deletions + u.insertions
    print(f"{e}/{u.reference_length}\t{ref!r} | {hyp!r}\n\t\t-> {u.reference!r} | {u.hypothesis!r}")
if __name__ == "__main__":
    pairs = [l.rstrip("\n").split("\t") for l in sys.stdin if l.strip() and not l.startswith("#")]
    for p in pairs:
        P(p[0], p[1] if len(p) > 1 else "", p[2] if len(p) > 2 else "zh-TW")
