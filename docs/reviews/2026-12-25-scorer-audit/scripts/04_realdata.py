"""Score real hypotheses with twasr and with the reference pipelines; never prints reference text.

usage: 04_realdata.py MODEL_DIR_NAME      (e.g. whisper-large-v3-turbo)
Writes out/real_<model>.json with every number; prints a summary table.
"""
import json, sys, os, importlib.util, collections, statistics, unicodedata, re
import regex
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LB = f"{ROOT}/refs/open_asr_leaderboard"
sys.path.insert(0, LB)
from twasr.score import Utterance, score
from twasr.normalize import normalize_han, tokenize_han, normalize_english
from twasr.normalize.han import FILLERS
from rapidfuzz.distance import Levenshtein
import kaldialign, jiwer, opencc

LANGS = ["zh-TW", "en", "nan-TW", "hak-TW"]
def load(model):
    data = {}
    for l in LANGS:
        meta = {r["id"]: r for r in map(json.loads, open(f"{ROOT}/realdata/meta/{l}.jsonl", encoding="utf-8"))}
        p = f"{ROOT}/realdata/preds/{model}/{l}.jsonl"
        if not os.path.exists(p): continue
        pred = {r["id"]: r["text"] for r in map(json.loads, open(p, encoding="utf-8"))}
        if len(pred) != len(meta): print(f"WARNING {l}: {len(pred)} predictions for {len(meta)} segments", file=sys.stderr)
        data[l] = [(m, pred.get(i, "")) for i, m in sorted(meta.items())]
    return data

def pooled(pairs_tokens):
    e = n = 0
    for r, h in pairs_tokens:
        e += Levenshtein.distance(r, h); n += len(r)
    return e, n, (e / n if n else None)

def main(model):
    data = load(model)
    out = {"model": model, "languages": {}}
    utts = [Utterance(m["id"], l, m["text"], h, m["source_video_id"], m["reference_type"]) for l, rows in data.items() for m, h in rows]
    res = score(utts)
    by_id = {u.id: u for u in res.utterances}
    from normalizer.eval_utils import align_manifests, split_characters
    from normalizer.chinese_normalizer import ChineseTextNormalizer
    import whisper.normalizers as wn
    spec = importlib.util.spec_from_file_location("textnorm_zh", f"{ROOT}/refs/speechio-leaderboard/utils/textnorm_zh.py")
    tz = importlib.util.module_from_spec(spec); spec.loader.exec_module(tz)
    sp_ref = tz.TextNorm(to_banjiao=True, to_upper=True, remove_fillers=True, remove_erhua=True, cc_mode="t2s")
    lbz = ChineseTextNormalizer(); wbasic = wn.BasicTextNormalizer(split_letters=True); wen = wn.EnglishTextNormalizer()
    t2s = opencc.OpenCC("t2s"); s2tw = opencc.OpenCC("s2tw")
    for s in res.summaries:
        l = s.language; rows = data[l]
        d = {"twasr": {"error_rate": s.error_rate, "ci95": s.ci95, "S": s.substitutions, "D": s.deletions, "I": s.insertions, "N": s.reference_length,
                       "utterances": s.utterances, "blocks": s.blocks, "chrf": s.chrf, "script_fidelity": s.script_fidelity,
                       "traditional_chars": s.traditional_chars, "simplified_chars": s.simplified_chars}}
        refs = [m["text"] for m, _ in rows]; hyps = [h for _, h in rows]
        us = [by_id[m["id"]] for m, _ in rows]
        # per-utterance mean (Breeze-Taigi style)
        per = [(u.substitutions + u.deletions + u.insertions) / u.reference_length for u in us if u.reference_length]
        d["mean_of_utterance_rates"] = statistics.mean(per)
        # utterance-level bootstrap for comparison of interval width
        import random
        rng = random.Random(0); items = [(u.substitutions + u.deletions + u.insertions, u.reference_length) for u in us]; rates = []
        for _ in range(1000):
            dr = [items[int(rng.random() * len(items))] for _ in items]; rates.append(sum(a for a, _ in dr) / sum(b for _, b in dr))
        rates.sort(); d["utterance_bootstrap_ci95"] = (rates[25], rates[974])
        per_block = collections.defaultdict(lambda: [0, 0])
        for u in us: per_block[u.block][0] += u.substitutions + u.deletions + u.insertions; per_block[u.block][1] += u.reference_length
        d["block_rates"] = {b: e / n for b, (e, n) in sorted(per_block.items())}
        manifest = [{"text": r, "pred_text": h} for r, h in zip(refs, hyps)]
        if l == "en":
            lb = align_manifests([manifest], "en", num_workers=1)[0]
            d["leaderboard_scorer(kaldialign merge_compounds)"] = {"error_rate": lb["err_rate"], "errors": lb["total"], "N": lb["ref_len"]}
            nr = [" ".join(normalize_english(r).split()) for r in refs]; nh = [" ".join(normalize_english(h).split()) for h in hyps]
            keep = [(a, b) for a, b in zip(nr, nh) if a]
            jw = jiwer.process_words([a for a, _ in keep], [b for _, b in keep])
            d["leaderboard_normaliser+jiwer"] = {"error_rate": jw.wer, "errors": jw.substitutions + jw.deletions + jw.insertions}
            e, n, r_ = pooled([(wen(r).split(), wen(h).split()) for r, h in zip(refs, hyps)]); d["openai_whisper_english_normaliser+plain"] = {"error_rate": r_, "errors": e, "N": n}
            e, n, r_ = pooled([(r.split(), h.split()) for r, h in zip(refs, hyps)]); d["raw_orthographic_wer(ESB style)"] = {"error_rate": r_, "errors": e, "N": n}
            e, n, r_ = pooled([(re.sub(r"[^\w\s']", " ", r.lower()).split(), re.sub(r"[^\w\s']", " ", h.lower()).split()) for r, h in zip(refs, hyps)]); d["lower+strip_punct_only"] = {"error_rate": r_, "errors": e, "N": n}
        else:
            lb = align_manifests([manifest], "zh", num_workers=1)[0]
            d["leaderboard_scorer(zh CER, per-grapheme)"] = {"error_rate": lb["err_rate"], "errors": lb["total"], "N": lb["ref_len"]}
            # twasr text, per-char tokens (isolates the MER departure) ; twasr tokens w/o filler removal (isolates filler departure)
            e, n, r_ = pooled([(list("".join(u.reference.split())), list("".join(u.hypothesis.split()))) for u in us]); d["twasr_text_per_char"] = {"error_rate": r_, "errors": e, "N": n}
            e, n, r_ = pooled([(tokenize_han(regex.sub(r"(?<=\p{Han})\s+|\s+(?=\p{Han})", "", lbz(r))), tokenize_han(regex.sub(r"(?<=\p{Han})\s+|\s+(?=\p{Han})", "", lbz(h)))) for r, h in zip(refs, hyps)]); d["twasr_tokens_without_filler_removal"] = {"error_rate": r_, "errors": e, "N": n}
            d["filler_tokens_removed"] = {"ref": sum(len(FILLERS.findall(lbz(r))) for r in refs), "hyp": sum(len(FILLERS.findall(lbz(h))) for h in hyps)}
            # Whisper paper: basic normaliser, a space between every letter (no script fold, no number TN)
            e, n, r_ = pooled([(wbasic(r).split(), wbasic(h).split()) for r, h in zip(refs, hyps)]); d["whisper_basic_split_letters(no fold,no TN)"] = {"error_rate": r_, "errors": e, "N": n}
            e, n, r_ = pooled([(wbasic(t2s.convert(r)).split(), wbasic(t2s.convert(h)).split()) for r, h in zip(refs, hyps)]); d["whisper_basic+t2s"] = {"error_rate": r_, "errors": e, "N": n}
            # SpeechIO: textnorm_zh (t2s, banjiao, upper, fillers 呃啊, erhua, NSW) + char tokens
            def sp(x):
                try: return [c for c in "".join(sp_ref(x).split())]
                except Exception as ex: return None
            pairs = [(sp(r), sp(h)) for r, h in zip(refs, hyps)]; bad = sum(a is None or b is None for a, b in pairs)
            e, n, r_ = pooled([(a, b) for a, b in pairs if a is not None and b is not None]); d["speechio_textnorm_zh+char"] = {"error_rate": r_, "errors": e, "N": n, "normaliser_failures": bad}
            # FSR-2023 official scorer: nltk edit distance on raw characters with spaces removed, pooled
            e, n, r_ = pooled([(list(r.replace(" ", "")), list(h.replace(" ", ""))) for r, h in zip(refs, hyps)]); d["fsr2023_raw_char_no_norm"] = {"error_rate": r_, "errors": e, "N": n}
            # Taiwan Tongues cer.py-style filter: keep only CJK + Latin letters (after s2tw on hyp), char tokens
            f = lambda x: list(re.sub(r"[^\u4e00-\u9fa5a-zA-Z]", "", unicodedata.normalize("NFKC", x).lower()))
            e, n, r_ = pooled([(f(r), f(s2tw.convert(h))) for r, h in zip(refs, hyps)]); d["traditional_strict(s2tw hyp, CJK+Latin only, char)"] = {"error_rate": r_, "errors": e, "N": n}
            e, n, r_ = pooled([(f(r), f(h)) for r, h in zip(refs, hyps)]); d["no_script_fold(CJK+Latin only, char)"] = {"error_rate": r_, "errors": e, "N": n}
        out["languages"][l] = d
    json.dump(out, open(f"{ROOT}/out/real_{model}.json", "w"), ensure_ascii=False, indent=1)
    # compact per-utterance dump for later analysis (kept in scratch only)
    json.dump(res.to_dict(), open(f"{ROOT}/out/real_{model}_twasr_results.json", "w"), ensure_ascii=False)
    for l, d in out["languages"].items():
        t = d["twasr"]
        print(f"\n== {model} {l}: twasr {100*t['error_rate']:.2f}% CI [{100*t['ci95'][0]:.2f}, {100*t['ci95'][1]:.2f}] S/D/I {t['S']}/{t['D']}/{t['I']} N {t['N']} utts {t['utterances']} blocks {t['blocks']}"
              f" chrF {t['chrf']} fidelity {t['script_fidelity']} (T {t['traditional_chars']}, S {t['simplified_chars']})")
        print(f"   mean of per-utterance rates {100*d['mean_of_utterance_rates']:.2f}%; utterance-bootstrap CI [{100*d['utterance_bootstrap_ci95'][0]:.2f}, {100*d['utterance_bootstrap_ci95'][1]:.2f}]")
        print("   per-block rates:", " ".join(f"{100*v:.1f}" for v in d["block_rates"].values()))
        for k, v in d.items():
            if isinstance(v, dict) and "error_rate" in v and k != "twasr":
                print(f"   {k:55} {100*v['error_rate']:.2f}%  (errors {v.get('errors')}, N {v.get('N')}) {('failures '+str(v['normaliser_failures'])) if v.get('normaliser_failures') else ''}")
        if "filler_tokens_removed" in d: print("   filler tokens removed:", d["filler_tokens_removed"])

main(sys.argv[1])
