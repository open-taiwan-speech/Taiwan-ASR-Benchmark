"""Mutation-test the scorer's tests: copy src/ and tests/ to a scratch dir, break one behaviour, run pytest.

Nothing in the repository is modified. A mutant "survives" when tests/test_score.py and tests/test_normalize.py still pass.
"""
import os, shutil, subprocess, sys, tempfile
REPO = sys.argv[1]; PY = sys.argv[2]
SCORE = "src/twasr/score.py"; HAN = "src/twasr/normalize/han.py"; ZH = "src/twasr/normalize/_openasr/chinese_normalizer.py"; EN = "src/twasr/normalize/english.py"
M = [
 ("pooled rate -> mean of per-utterance rates", SCORE, "error_rate=errors / reference_length if reference_length else None,",
  "error_rate=(sum((r.substitutions + r.deletions + r.insertions) / r.reference_length for r in rows if r.reference_length) / max(1, sum(1 for r in rows if r.reference_length))) if reference_length else None,"),
 ("denominator = hypothesis length", SCORE, "reference_length=len(ref_tokens),", "reference_length=len(hyp_tokens),"),
 ("insertions not counted", SCORE, 'insertions=ops.count("insertion"),', "insertions=0,"),
 ("deletion/insertion labels swapped", SCORE, '"delete": "deletion", "insert": "insertion"', '"delete": "insertion", "insert": "deletion"'),
 ("bootstrap resamples utterances, not blocks", SCORE, "blocks[row.block][0] += row.substitutions + row.deletions + row.insertions\n        blocks[row.block][1] += row.reference_length",
  "blocks[row.id][0] += row.substitutions + row.deletions + row.insertions\n        blocks[row.id][1] += row.reference_length"),
 ("90% interval instead of 95%", SCORE, "_percentile(rates, 0.025), _percentile(rates, 0.975)", "_percentile(rates, 0.05), _percentile(rates, 0.95)"),
 ("bootstrap draws n-1 blocks", SCORE, "for _ in blocks]", "for _ in blocks[1:]] or blocks"),
 ("bootstrap ignores the seed", SCORE, "rng = random.Random(seed)", "rng = random.Random(0)"),
 ("bootstrap blocks not sorted (order dependent)", SCORE, "for name in sorted(blocks)]", "for name in blocks]"),
 ("percentile without interpolation", SCORE, "return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (position - low)", "return sorted_values[low]"),
 ("CI is of mean of block rates, not pooled", SCORE, "rates.append(sum(errors for errors, _ in draw) / reference_length)", "rates.append(sum(e / n for e, n in draw if n) / max(1, sum(1 for _, n in draw if n)))"),
 ("chrF++ (word_order=2) instead of chrF", SCORE, "CHRF().corpus_score", "CHRF(word_order=2).corpus_score"),
 ("chrF beta=1", SCORE, "CHRF().corpus_score", "CHRF(beta=1).corpus_score"),
 ("chrF char_order=2", SCORE, "CHRF().corpus_score", "CHRF(char_order=2).corpus_score"),
 ("chrF keeps whitespace", SCORE, "CHRF().corpus_score", "CHRF(whitespace=True).corpus_score"),
 ("chrF on raw text, not normalised", SCORE, "[row.hypothesis for row in rows], [[row.reference for row in rows]]", "[u.hypothesis for u, _ in group], [[u.reference for u, _ in group]]"),
 ("chrF hypothesis/reference swapped", SCORE, "[row.hypothesis for row in rows], [[row.reference for row in rows]]", "[row.reference for row in rows], [[row.hypothesis for row in rows]]"),
 ("chrF = mean of sentence scores", SCORE, "chrf = CHRF().corpus_score([row.hypothesis for row in rows], [[row.reference for row in rows]]).score / 100",
  "chrf = sum(CHRF().sentence_score(row.hypothesis, [row.reference]).score for row in rows) / len(rows) / 100"),
 ("script fidelity read from the reference", SCORE, "script_counts(utterance.hypothesis)", "script_counts(utterance.reference)"),
 ("script fidelity read after the fold", SCORE, "counts = [script_counts(utterance.hypothesis) for utterance, _ in group]", "counts = [script_counts(row.hypothesis) for _, row in group]"),
 ("reference types pooled into one summary", SCORE, "groups[utterance.language, utterance.reference_type].append", "groups[utterance.language, 'verbatim'].append"),
 ("duplicate ids accepted", SCORE, 'raise ValueError(f"duplicate utterance id {utterance.id!r}")', "pass"),
 ("hypothesis not normalised", SCORE, "hypothesis = rules.normalize(utterance.hypothesis)", "hypothesis = utterance.hypothesis"),
 ("empty-reference utterances dropped", SCORE, "rows = [_score_utterance(utterance) for utterance in utterances]", "utterances = [u for u in utterances if LANGUAGES[u.language].normalize(u.reference)]\n    rows = [_score_utterance(utterance) for utterance in utterances]"),
 ("empty group rate 0.0 instead of None", SCORE, "error_rate=errors / reference_length if reference_length else None,", "error_rate=errors / reference_length if reference_length else 0.0,"),
 ("nan-TW chrF switched off", SCORE, '"nan-TW": _Rules(normalize_han, tokenize_han, "cer", chrf=True', '"nan-TW": _Rules(normalize_han, tokenize_han, "cer", chrf=False'),
 ("Latin scored per letter (pure CER)", HAN, r'TOKEN = regex.compile(r"\p{Han}|[^\s\p{Han}]+")', r'TOKEN = regex.compile(r"\S")'),
 ("digit runs and Latin runs split apart", HAN, r'TOKEN = regex.compile(r"\p{Han}|[^\s\p{Han}]+")', r'TOKEN = regex.compile(r"\p{Han}|\d+|[^\s\d\p{Han}]+")'),
 ("filler removal dropped", HAN, 'text = FILLERS.sub("", text)', "pass"),
 ("啊 added to fillers (SpeechIO list)", HAN, "[呃嗯唔]", "[呃嗯唔啊]"),
 ("唔 dropped from fillers", HAN, "[呃嗯唔]", "[呃嗯]"),
 ("Latin filler word boundaries dropped (um in umbrella)", HAN, r"(?<![\p{Latin}\d])(?:uh|um|hmm|mm|mhm|mmm)(?![\p{Latin}\d])", "(?:uh|um|hmm|mm|mhm|mmm)"),
 ("whitespace next to Han kept", HAN, 'return SPACE_NEXT_TO_HAN_RE.sub("", " ".join(text.split()))', 'return " ".join(text.split())'),
 ("no Traditional->Simplified fold", ZH, "s = self._t2s.convert(s)", "pass"),
 ("fold with tw2sp (rewrites vocabulary)", ZH, 'opencc.OpenCC("t2s")', 'opencc.OpenCC("tw2sp")'),
 ("no number normalisation", ZH, "s = self._number_normalizer.normalize(s)", "pass"),
 ("no lowercasing", ZH, "s = s.lower()", "pass"),
 ("no NFKC", ZH, 's = unicodedata.normalize("NFKC", s)', "pass"),
 ("[..] <..> kept", ZH, 's = BRACKETS_RE.sub("", s)', "pass"),
 ("(..) content deleted (Whisper style)", ZH, 's = re.sub(r"[()]", " ", s)', 's = re.sub(r"\\([^)]*\\)", " ", s)'),
 ("〇 not mapped to 零", ZH, 's = s.replace("〇", "零")', "pass"),
 ("两 folded to 二", ZH, 's = s.replace("〇", "零")', 's = s.replace("〇", "零").replace("两", "二")'),
 ("punctuation kept", ZH, 's = regex.sub(r"[^\\w\\s]", " ", s)', "pass"),
 ("English: Whisper basic normaliser instead of English", EN, "from twasr.normalize._openasr.normalizer import EnglishTextNormalizer\n\n_normalizer = EnglishTextNormalizer()", "from twasr.normalize._openasr.normalizer import BasicTextNormalizer\n\n_normalizer = BasicTextNormalizer()"),
 ("English scored per character", EN, "return normalized.split()", "return list(normalized.replace(' ', ''))"),
]
results = []
for name, path, old, new in M:
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(f"{REPO}/src", f"{d}/src"); shutil.copytree(f"{REPO}/tests", f"{d}/tests")
        p = f"{d}/{path}"; s = open(p, encoding="utf-8").read()
        if s.count(old) != 1: results.append((name, f"MUTATION NOT APPLIED ({s.count(old)} matches)")); continue
        open(p, "w", encoding="utf-8").write(s.replace(old, new))
        r = subprocess.run([PY, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests/test_score.py", "tests/test_normalize.py"], cwd=d, capture_output=True, text=True,
                           env={**os.environ, "PYTHONPATH": f"{d}/src", "PYTHONDONTWRITEBYTECODE": "1"})
        tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()[-200:]
        failed = [l.split(" - ")[0].replace("FAILED tests/", "") for l in r.stdout.splitlines() if l.startswith("FAILED")]
        results.append((name, "killed by " + ", ".join(failed)[:110] if r.returncode else "SURVIVED"))
w = max(len(n) for n, _ in results)
for n, r in results: print(f"{n:{w}}  {r}")
print(f"\n{sum(r == 'SURVIVED' for _, r in results)} of {len(results)} mutants survived")
