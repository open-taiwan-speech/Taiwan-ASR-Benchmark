# 03 — Benchmark methodology: metrics, normalisation, format, statistics

Survey date: 2026-12-25. Scope: how to score, normalise, package and statistically report the Taiwan ASR Benchmark (台語 / 客語 / 繁體中文 / 英文). Source data, licensing, models and tooling belong to the other survey reports.

Claim labels:

- **[V]** verified: I read it in the cited paper, code or page on the survey date. Sources are keyed `[S#]` and listed at the end.
- **[I]** inferred: a conclusion I draw from verified facts. Not stated by a source.
- **[G]** guess: a judgement or number with no direct support. Treat as a starting value.

Where a fact comes from the sibling report `01-source-probe.md` it is marked `[S51]` and keeps that report's own confidence.

## 0. What changes the design most

1. **台語 and 客語 references are Mandarin renderings, not transcripts.** The probe of the candidate videos found this with high confidence `[S51]`. Scoring against them is closer to speech translation than ASR. Every precedent that did this (FSR-2020 Track 1, Breeze Taigi, HK-LegiCoST, Swiss German corpora) either called it translation or warned that the error floor is above zero. [V, see section 3]
2. **A current, citable Chinese scoring pipeline already exists.** The Open ASR Leaderboard added Mandarin in 2026 with a published normaliser (NFKC, OpenCC `t2s`, lowercase, bracket removal, digits to Chinese numerals with `wetext`, symbol removal) and CER. [V][S2] Adopting it with small, documented changes gives the owner a citation for almost every step.
3. **Caption text is not verbatim, and every credible benchmark re-transcribes its test set by hand.** GigaSpeech, WenetSpeech and MGB all filter training data automatically but use human-made test references. [V, see section 4]
4. **Programme diversity, not hours, limits the confidence interval.** The current candidates are one programme per language for 台語 and 繁中 `[S51]`. Errors inside one programme are correlated, so the honest resampling unit is the episode or programme. [V][S35] for the correlation argument, [I] for the consequence.

## 1. Metrics in established benchmarks

### 1.1 What each one reports

| Benchmark | Chinese | English | Code-switch | Aggregation | Label |
|---|---|---|---|---|---|
| Open ASR Leaderboard (paper, Oct 2025) | not covered | WER | — | "average WER across all datasets" of a track | [V][S1] |
| Open ASR Leaderboard (repo, Dec 2026) | CER on FLEURS `cmn_hans_cn` and AISHELL-1 (`CER_LANGUAGES = {"zh"}`) | WER | none; Latin letters inside Chinese are scored per character | error counts pooled inside a dataset, plain mean of per-dataset scores across datasets, RTFx pooled | [V][S2] |
| ESB | — | orthographic WER (punctuation and casing kept) | — | macro-average of per-dataset WER | [V][S4] |
| Whisper | "a space between every letter" for Chinese, Japanese, Thai, Lao, Burmese, "effectively measuring the character error rate" | WER after the English normaliser | — | per dataset | [V][S5] |
| FLEURS | CER for all 102 locales | CER | — | per locale and per geographic group average | [V][S6] |
| ML-SUPERB | CER (PER for a few languages) | CER | — | average CER over languages | [V][S7] |
| Common Voice | baseline reports CER | CER | — | per language | [V][S8] |
| AISHELL-1 | CER | — | — | corpus | [V][S9] |
| WenetSpeech | MER, "which considers Mandarin characters and English words as the tokens" | — | yes, inside MER | per test set | [V][S10] |
| SpeechIO / SpeechColab leaderboard | CER with `--tokenizer char` | WER with `--tokenizer whitespace` | — | corpus-level token error rate plus sentence error rate | [V][S11] |
| ASRU 2019 CS challenge | CH error rate (reference only) | EN error rate (reference only) | **MER**, the ranking metric | corpus | [V][S12] |
| ASCEND | CER | — | "mixed error rate" | corpus | [V][S13] |
| Breeze ASR 25 | MER on all tables | MER | "CER for Mandarin segments and WER for English segments" | per test set | [V][S14] |
| Breeze Taigi (Breeze ASR 26) | CER of Taigi speech against **Mandarin** references | — | — | "average CER" over 30 clips | [V][S15] |
| Taiwan Tongues ASR CE | model card reports no test set, metric or score | — | — | — | [V][S16] |
| FSR-2020 (TAT, 台語) | Track 1 台語 speech to 繁體中文字 ("即翻譯任務"); Track 2 台文漢字, CER; Track 3 台羅, syllable error rate | — | — | — | [V][S17] |
| FSR-2023 (HAT, 客語) | Track 1 客語漢字, CER; Track 2 客語拼音, SER | — | — | — | [V][S18] |

Notes:

- **MER naming.** ASRU 2019 and WenetSpeech write "mixture error rate"; ASCEND writes "mixed error rate"; Breeze ASR 25 writes MER. All mean the same token definition: one Han character or one English word is one token in a single edit-distance alignment. [V][S10][S12][S13][S14]
- **SEAME.** I did not open the SEAME paper. ASCEND cites SEAME results in MER (24.2% from Li and Vu 2019) and CER. [V, second-hand][S13]
- **Breeze Taigi averaging.** The paper gives "average CER" over 30 clips with per-clip ranges and does not say whether it is a mean of per-clip CERs or pooled counts. [V][S15] A per-clip mean is the likelier reading. [I]
- **Taiwan Tongues.** Because the card publishes no evaluation, there is no Taiwan Tongues protocol to align with. [V][S16]

### 1.2 Micro or macro, utterance or corpus

- **Inside one test set: pool the counts.** WER is defined on totals, the sum of edits over the sum of reference tokens. [V][S35, equation 1] The Open ASR Leaderboard scorer sums `ins`, `del`, `sub` and `ref_len` over all utterances of a dataset before dividing. [V][S2] SpeechIO prints the same pooled form (`%WER ... [ errs / ref_tokens ]`). [V][S11] Earnings-22 states it micro-averages "such that long files are weighted more than shorter files". [V][S30]
- **Across test sets: macro-average.** ESB: "We average WERs over individual datasets ... a macro-average", and it averages a dataset's own sub-splits first so no dataset counts twice. [V][S4] The leaderboard does the same, and macro-averages by data provider for its private sets. [V][S2][S3]
- **A mean of per-utterance error rates is not standard** for a headline number. It gives a 2-second clip the same weight as a 30-second clip. [I]
- **Recommendation.** Pool counts inside each language and track. Do not publish one cross-language number as the headline, because the four columns measure different tasks (section 3). If an aggregate is wanted, macro-average the per-language scores and say so. [I]

## 2. Text normalisation

### 2.1 What the reference pipelines do

| Step | Whisper basic (non-English) [S5] | Open ASR Leaderboard `zh` [S2] | SpeechIO `textnorm_zh.py` as called by `benchmark.sh` [S11] |
|---|---|---|---|
| Unicode / width | NFKC | NFKC ("full-width -> half-width") | `--to_banjiao` |
| Script | none | OpenCC `t2s` on references and predictions | `--cc_mode=t2s` on hypotheses "if charset is traditional (e.g. whisper & google USM model)" |
| Case | lower | lower | `--to_upper` |
| Brackets | remove `[...]` and `(...)` with content | remove `[...]` and `<...>` with content; `(` `)` become spaces, content kept | — |
| Numbers | none | Arabic to Chinese numerals with `wetext` (`Normalizer(lang="zh", operator="tn")`), then `〇` to `零` | `normalize_nsw` (non-standard words to spoken form) |
| Fillers | none | none for `zh` | `--remove_fillers`: removes `呃` and `啊` everywhere |
| Erhua | none | none | `--remove_erhua` with a whitelist (儿子, 女儿, ...) |
| Punctuation, symbols | Unicode categories M, S, P become spaces | symbols and punctuation become spaces | punctuation table becomes spaces |
| Tokens | one grapheme per token | one grapheme per token, all whitespace dropped | `char` tokenizer |

All rows [V]. The order shown for the leaderboard is the order in its code.

English: Whisper's English normaliser removes bracketed text, the fillers `hmm, mm, mhm, mmm, uh, um`, expands contractions, converts spelled numbers to digits, maps British to American spelling and strips symbols. [V][S5] The Open ASR Leaderboard uses "an English text normalization pipeline closely following that of Whisper". [V][S1] ESB shows the size of the effect: orthographic 17.8 → 14.8 after removing punctuation for one system, about 2 points or more for all systems, with a further ~0.5 from full normalisation. [V][S4]

### 2.2 Per-topic practice and pitfalls

**Punctuation and whitespace.** Removed by every pipeline above before scoring. [V][S2][S5][S11] The candidate Chinese subtitles carry almost no sentence punctuation, only a space between phrases `[S51]`, so punctuation cannot be scored for Chinese anyway. [I] ESB's orthographic WER is the precedent if the owner later wants a punctuation-and-case-sensitive English column. [V][S4]

**Full-width and half-width.** NFKC in Whisper and the leaderboard, `to_banjiao` in SpeechIO. [V] Pitfall: NFKC merges a vulgar fraction with the digit before it (`29¾` → `293⁄4`); the leaderboard splits these first. [V][S2]

**Simplified and Traditional.**

- Both Chinese leaderboards fold to **Simplified** with `t2s`. Neither converts to Traditional. [V][S2][S11]
- OpenCC configurations: `s2t`, `t2s`, `s2tw` (Taiwan standard characters), `s2twp` (Taiwan standard "with Taiwan phrases"), `tw2s`, `tw2sp`, `t2tw`, and others. [V][S45]
- **`s2twp` rewrites vocabulary.** Its phrase table maps `視頻→影片/視訊`, `軟件→軟體`, `信息→資訊`, `網絡→網路`, `激光→雷射`, `出租車→計程車`. [V][S45, `TWPhrases.txt`] If a speaker actually says 視頻 and the model writes 视频, `s2twp` turns a correct word into an error. `s2twp` must not be used in a scorer. [I]
- **Simplified to Traditional is one-to-many; Traditional to Simplified is many-to-one.** `發` and `髮` both map to `发`; `臺`, `檯`, `颱` all map to `台`; `後→后`, `裡→里`, `鐘/鍾→钟`. [V][S45, `TSCharacters.txt`] So `t2s` is nearly deterministic, and `s2t`/`s2tw` must guess from context.
- Consequence of folding to Simplified: it hides real Traditional-only mistakes such as `頭發` for `頭髮`. [I]
- **`wetext`/WeTextProcessing default to Simplified.** `tn.chinese.normalizer.Normalizer` has `traditional_to_simple=True`, `remove_interjections=True`, `remove_erhua=True`, `full_to_half=True` by default. [V][S46] Calling it with defaults on Traditional text silently changes script and deletes interjections. The leaderboard avoids the ambiguity by converting to Simplified first and only then running number normalisation. [V][S2] Running number TN in Simplified space is the safe order. [I]

**Digits and Chinese numerals.**

- Chinese practice is to verbalise: digits become Chinese numerals. AISHELL-1 transcripts were normalised that way at source ("123 are normalized to yi1 er4 san1"). [V][S9] The leaderboard and SpeechIO both do it at scoring time. [V][S2][S11] Breeze Taigi names "五千 v.s. 5000" as its first source of unfairness and normalises it. [V][S15]
- English practice is the opposite direction: words to digits. [V][S5]
- Tools: `wetext` 0.1.8 (the version the leaderboard pins in `requirements/requirements_jobs.txt`, which gives the same output as 0.2.1 on 4,579 test texts) and WeTextProcessing (TN and ITN for zh, en, ja, ko, de, vi), which credits NeMo Text Processing's Chinese TN and SpeechIO's `chinese_text_normalization` as upstream. [V][S46] `cn2an` converts in both directions with `strict`, `normal`, `smart` and `direct` modes; it is a numeral converter, not a context-aware normaliser. [V][S47]
- The need is real in this data: `YenAKXjslWk` writes the same number of years in digits at 00:02:21 and in Chinese numerals at 00:02:51 `[S51]`. An invented pair of the same kind, not quoted from the captions: `每35年換一次` and `每三十五年就換一次`.
- Pitfalls [I]: readings are ambiguous without audio (`110` as 一百一十 or 一一零; `2026年` digit by digit; `2個` as 兩個); `兩` versus `二`; `〇` versus `零` (the leaderboard folds this one [V][S2]); TN rules were written for Mandarin and are untested on 台文/客語 text.

**Variant characters (異體字).**

- OpenCC's Taiwan variant table maps `裏→裡`, `着→著`, `爲→為`, `羣→群`, `峯→峰`, `啓→啟`, `麪→麵`, `牀→床`, `衆→眾`. It has **no `臺→台` rule**. [V][S45, `TWVariants.txt`]
- Both `台` and `臺` occur in the candidate subtitles (客家新聞 uses 臺, 公視 uses 台) `[S51]`.
- After `t2s`, `臺/台`, `裡/裏` and `為/爲` each collapse to one character, so folding to Simplified also solves most variants. `著/着` does not collapse, so twasr folds it separately (see `docs/scoring.md`). [V for the mappings][S45], [I] for the conclusion.
- FSR-2023 Track 1 states that synonymous characters are handled before scoring ("同義字也會先處理"). [V][S18] That is the Taiwan precedent for an explicit equivalence table.

**Fillers and particles.**

- Contested across pipelines: Whisper removes six English hesitations; SpeechIO removes `呃` and `啊` anywhere they occur; WeTextProcessing removes interjections by default; the leaderboard removes none for Chinese. [V][S5][S11][S46][S2]
- Captions drop them. GigaSpeech lists "fillers ignored", "conjunctions ignored" and "disfluency removed" as the three common transcriber behaviours. [V][S28] MGB measured BBC subtitles at about 33% WER against verbatim transcripts, 26 points of it deletions. [V][S27]
- So a faithful ASR that writes `呃` or `嗯` is charged insertions against a caption reference. [I]
- Removing `啊` everywhere, as SpeechIO does, also deletes a real sentence-final particle. [I]

**English casing inside Chinese text.** Lowercased by Whisper and the leaderboard, uppercased by SpeechIO; either way case is ignored. [V] Breeze Taigi lists English case as its third source of unfairness. [V][S15] ASCEND transcribes abbreviations as capitals "or separated by a space", which is why a letter-by-letter abbreviation can tokenise differently from a word. [V][S13]

**Units, dates, percentages.** Handled inside the TN step in both Chinese pipelines (`2007年` → `二零零七年` is the leaderboard's own example). [V][S2] Symbols such as `%` and `℃` need the TN step to run before symbol removal, which is the order the leaderboard uses. [V][S2]

**Editorial parentheses.** In the candidate subtitles, parentheses hold words that were not spoken, glosses, or whole unspoken cues `[S51]`. Invented examples of the first two, not quoted from the captions: `我們(其實)明天要` and `GPS(衛星定位)`. Whisper deletes parenthesised content; the leaderboard's Chinese normaliser keeps it. [V][S5][S2] For this data the content must be dropped from references, and that is a reference-building rule, not a scoring rule. [I]

**Normalisation is itself a risk.** Whisper's authors warn that their normaliser may be "overfitted to fixing Whisper's peculiarities" and checked it against an independent one. [V][S5, section 4.4] Manohar and Pillai show Whisper-style normalisation corrupting Indic scripts and distorting reported WER. [V][S44] The leaderboard stores raw `text` and `pred_text` and normalises at scoring time so results can be rescored when the normaliser changes. [V][S2]

### 2.3 Recommended pipeline (`twasr-norm` v1)

Two normalisers, both applied identically to reference and hypothesis at scoring time. Raw strings are stored. Each step lists its precedent.

**Han normaliser — used for 繁體中文, 台語, 客語**

| # | Step | Precedent | Status |
|---|---|---|---|
| 0 | Reference building only: drop parenthesised editorial text, `- ` speaker dashes and `/` line breaks; keep the untouched caption in `text_raw` | Whisper removes parenthesised phrases [S5]; data facts [S51] | [I] |
| 1 | Split vulgar fractions, then Unicode NFKC | leaderboard [S2]; Whisper [S5] | settled |
| 2 | Remove `[...]` and `<...>` spans; turn remaining `(` `)` into spaces | leaderboard [S2] | settled |
| 3 | OpenCC `t2s` (pin `opencc` 1.4.2) | leaderboard [S2]; SpeechIO [S11] | **contested**, see below |
| 4 | Lowercase | leaderboard [S2]; Whisper [S5] | settled |
| 5 | Remove whitespace next to Han characters | leaderboard [S2] | settled |
| 6 | Digits to Chinese numerals with `wetext` 0.1.8 `Normalizer(lang="zh", operator="tn")`; then `〇→零` | leaderboard [S2]; SpeechIO [S11]; AISHELL-1 [S9] | **contested** in the details |
| 7 | Remove a closed filler list from both sides: `呃 嗯 唔` and Latin `uh um hmm mm mhm mmm` | Whisper list [S5]; SpeechIO [S11] | **contested** |
| 8 | Replace punctuation and symbols with a space; collapse whitespace | all three [S2][S5][S11] | settled |
| 9 | Tokenise: each Han character is one token; each maximal run of Latin letters or digits is one token | MER definition [S10][S12][S14] | differs from leaderboard, see below |

**English normaliser — used for 英文**

Use the Open ASR Leaderboard's `EnglishTextNormalizer` at a pinned commit (`8a1fd3247e`, 2026-12-23), then whitespace tokens. [V][S2] It is the Whisper normaliser lineage [V][S1][S5], so English numbers stay directly comparable with the leaderboard. [I]

**Versioning.** Publish the normaliser as a package with a version string, pin `opencc` and `wetext`, store `norm_version` in every result file, and ship a rescoring script. Precedent: leaderboard rescoring from stored raw text. [V][S2] Report an ablation table (raw, minus punctuation, minus script fold, full) once, as ESB did. [V][S4]

### 2.4 Contested choices

1. **Fold to Simplified, or score in Traditional?**
   - Fold (`t2s`, recommended for the headline): two published Chinese leaderboards do it; it is deterministic; it lets number TN run in the script it was built for; it removes most 異體字 differences. [V][S2][S11][S45]
   - Against: the benchmark is about 繁體中文 output, and folding forgives a model that emits Simplified, and hides `發/髮`-type confusions. [I]
   - Middle path: headline on folded text, plus a **script-fidelity diagnostic** computed before normalisation, the share of hypothesis Han characters that are Simplified-only. If a strict Traditional column is ever added, use `t2tw` plus a project table containing `臺→台`, never `s2twp`. [I], dictionary facts [V][S45]
2. **Fillers and particles.** Minimal list (recommended) or SpeechIO-style `啊` removal or none. No source settles this for Taiwan Mandarin, and 台語/客語 particles (`啦`, `喔`, `欸`, `hông`) differ again. [I] Decide on a development split and publish the count of affected tokens.
3. **Numeral edge cases.** `兩/二`, digit-by-digit years, phone numbers. A fold of `两→二` on both sides would forgive reading variants at the cost of forgiving a real error class. [G] Measure on the development split before adding it.
4. **MER or pure CER.** The leaderboard and Whisper split Latin words into letters, so one wrong English word costs several errors. [V][S2][S5] MER is the convention of every Mandarin-English code-switching benchmark and of Breeze ASR 25. [V][S10][S12][S13][S14] Latin text is rare in the candidate Chinese subtitles (0–6 cues per video, one outlier) `[S51]`, so the two numbers will be close; MER is the more defensible definition. [I]

## 3. 台語 and 客語: speech in one language, references in another

### 3.1 What is known about the subtitles

- The candidate 台語 videos (公視台語台《台灣記事簿》) and 客語 videos (客家新聞雜誌, 誰來作客) carry Mandarin renderings, not 台文漢字 or 客語漢字. The same channel writes 台文 in its video descriptions and titles. `[S51]`, high confidence there.
- 公視台語台 as a channel does use 台文 on screen for much content: titles and drama subtitles in 台文 (sometimes 台文 above, 華語 below), while interview sound-bites in news and some variety, animation and documentary programmes keep 書面語 (Mandarin) subtitles. [V, secondary: Chinese Wikipedia and news reports][S50] 《搬戲．人生》 advertised all-Han 台文 subtitles chosen from the MOE dictionary, falling back to "the most common character" when the dictionary has none. [V, news report][S50]
- I found no official PTS or Hakka TV subtitle policy document. Whether 台文 text exists as a YouTube closed-caption track, or only burnt into the picture, is not established. [I]
- 台語 has several competing written forms: 漢字 (MOE recommended characters), Tâi-lô, POJ and mixed 漢羅; informal writers substitute Mandarin characters by sound. [V][S20][S22][S23] Meta's Hokkien work treats it as lacking "a widely adopted standard text writing system". [V][S22]

### 3.2 How papers have evaluated this

| Work | Audio | Reference | Framing and metric | Label |
|---|---|---|---|---|
| FSR-2020 Track 1 | 台語 | 繁體中文字 | described by participants as "即翻譯任務" (a translation task) | [V][S17] |
| FSR-2020 Tracks 2, 3 | 台語 | 台文漢字; 台羅 | ASR; CER; syllable error rate | [V][S17] |
| FSR-2023 | 客語 | 客語漢字 (MOE recommended); 客語拼音 | ASR; CER; SER; synonymous characters handled first | [V][S18] |
| Breeze Taigi | 台語 PSAs with a parallel Mandarin version | Mandarin text, human-verified | CER only; "a perfect Taigi ASR system would not necessarily achieve 0% CER"; systems that output 台文 were first translated to Mandarin | [V][S15] |
| CLiFT-ASR (TAT-MOE) | 台語 | 台文漢字 | CER; notes Mandarin-character annotation is "one-to-many or partially aligned" | [V][S19] |
| TG-ASR (YT-THDC) | 台語 drama | manually verified 台語 transcripts; Mandarin subtitles kept as "loosely aligned references rather than exact transcriptions" | CER against the verified transcripts, not the subtitles | [V][S21] |
| Chou et al. 2023 | 台語 soap opera | own Tâi-lô annotation; official Mandarin subtitles shown only for comparison | error rate on Tâi-lô | [V][S20] |
| Meta Hokkien S2ST | 台語 drama | Mandarin subtitles used as weak supervision | translation; ASR-BLEU | [V][S22] |
| Lu et al. 2024 | text only | 台文漢字 ↔ 華語 | translation; BLEU, chrF++, GPT-4 with back-translation | [V][S23] |
| HK-LegiCoST | Cantonese | "non-verbatim" Standard Chinese transcript with lexical replacement and reordering | CER for ASR, BLEU for translation | [V][S24] |
| SDS-200, STT4SG-350 | Swiss German | Standard German text | called speech-to-text translation; WER and BLEU | [V][S25] |
| Swiss subtitle preprint (2026) | Swiss German TV | Standard German broadcast subtitles | splits WER into content WER and style WER: 25.6% measured, 13.8% from real errors; argues the benchmark "primarily measures convention matching" | [V, single preprint][S26] |

Reading of the table [I]:

- When the reference is in the spoken language's own script, everyone uses CER or SER and calls it ASR.
- When the reference is Mandarin (or Standard German, or Standard Chinese for Cantonese), the careful works call it translation and add BLEU. The works that report only an edit-distance metric attach a warning about the floor.
- Nobody has scored 台語 or 客語 speech against Mandarin TV subtitles at benchmark scale with a meaning-level metric. This benchmark would be the first.

### 3.3 Is CER alone enough?

Evidence that edit distance misleads on non-verbatim references:

- Breeze Taigi's best system scores 30.13% CER on clean 30-second government announcements. [V][S15] A large share of that is the reference mismatch. [I]
- The probe measured Whisper large-v3 at CER 0.39 against the 台語 subtitles on one slice `[S51]`.
- The Swiss preprint attributes almost half of its measured WER to style. [V][S26]
- For ASR generally, embedding metrics (SemDist, BERTScore) and LLM judges agree with human preference far better than WER on the HATS data: 92–94% for the best LLMs against 63% for WER. [V, abstract level][S42] These results are for French and English verbatim references, not for cross-lingual references. [I]

Options for a meaning-level companion:

| Metric | For | Against |
|---|---|---|
| chrF (character n-gram F-score) [S43] | no tokeniser needed for Chinese; deterministic; cheap; its chrF++ form is used with BLEU for 台文↔華語 MT [S23] | still surface-based |
| BLEU via sacreBLEU [S43] | the standard in speech translation [S24][S25] | Chinese needs a declared tokeniser; unstable on 10-character segments [I] |
| BERTScore / SemDist [S42] | captures paraphrase | depends on model, layer and pooling [S42]; no validation for Taiwan Mandarin [I] |
| LLM judge | highest human agreement in [S42] | not reproducible unless the judge is pinned; cost; the leaderboard's only judge-based score (VoiceCodeBench CTEM) is "reported separately from WER" and never averaged [V][S2] |

### 3.4 Recommendation

1. **Name the task honestly.** Publish the 台語 and 客語 columns as "speech → Mandarin text (translation-style references)". Precedent: FSR-2020 Track 1, SDS-200. [V][S17][S25] This also matches the owner's stated expectation that the output be 中文表述. [I]
2. **Report two numbers side by side: CER (the MER form) and chrF**, on identically normalised text, pooled per language. CER keeps continuity with Breeze Taigi and FSR-2020; chrF is the least-assumption meaning-leaning metric. [I], precedents [V][S15][S23][S24][S25]. [S23] reports chrF++, which adds word n-grams, so its figures are not on chrF's scale. [V]
3. **Print the caveat next to the table**: the CER floor is above zero and absolute values are not comparable with the 繁體中文 column. Wording precedent: Breeze Taigi. [V][S15]
4. **Never pool reference types.** Tag every utterance `reference_type` ∈ {`verbatim`, `mandarin_rendering`}. Mandarin-language interview segments inside 台語/客語 programmes are verbatim Mandarin and belong in a different bucket; the probe flags this mix `[S51]`. [I]
5. **Do not translate hypotheses inside the scorer.** Breeze Taigi translated 台文 outputs with the system's own model. [V][S15] A system that emits 台文 may declare a translation stage as part of the system; the official scorer stays text-in, score-out. [I]
6. **Plan a verbatim track.** A human-transcribed 台文漢字 / 客語漢字 subset, following MOE recommended characters and an explicit equivalence table, is the only way to get a true ASR number. Precedents: FSR-2020 Track 2, FSR-2023 Track 1, TG-ASR's manually verified transcripts. [V][S17][S18][S21] Subtitles cannot supply it `[S51]`.
7. **LLM-judge or embedding scores: exploratory only**, pinned model and prompt, separate column, excluded from any average. Precedent: leaderboard CTEM handling. [V][S2]

## 4. Reference quality from closed captions

### 4.1 Known defects

| Defect | Evidence | Label |
|---|---|---|
| Deletion and condensation | BBC subtitles ≈33% WER against verbatim, 26 points deletions | [V][S27] |
| Fillers, conjunctions, repetitions dropped | GigaSpeech's three "common types of transcriber errors" | [V][S28] |
| Paraphrase and reordering | HK-LegiCoST: lexical replacement and reordering "resulting from formalization"; Swiss subtitles: "condensed phrasing, adapted tense" | [V][S24][S26] |
| Timing | GigaSpeech: "timestamps of closed captions are not reliable for segmentation"; MGB: "varying subtitle time-lags" | [V][S28][S27] |
| Captions that are not speech | YODAS: subtitles that describe the scene, laughter or music; wrong language labels | [V][S29] |
| Translation instead of transcription | TG-ASR; the probe of this project's own sources | [V][S21], `[S51]` |
| This project's data | cues abut (86–94% of gaps under 50 ms) so cue boundaries are display boundaries; editorial parentheses; English captions rewrite L2 speech (auto-caption WER 0.54 against the manual track for one L2 guest) | `[S51]` |

### 4.2 How large corpora validated caption-derived labels

| Corpus | Training labels | Evaluation labels | Label |
|---|---|---|---|
| GigaSpeech | forced alignment, then a validation decoding pass; segments above 4% WER discarded for XL, above 0% for smaller subsets | DEV 12.5 h and TEST 40.3 h "re-processed by professional human transcribers" | [V][S28] |
| WenetSpeech | OCR of burnt-in subtitles plus ASR; label-error detection gives a confidence; ≥0.95 "Strong Label" (10,005 h), 0.60–0.95 weak | "three manually labelled high-quality test sets": Dev 20 h, Test_Net 23 h, Test_Meeting 15 h | [V][S10] |
| WenetSpeech, bias control | "the model used in the transcription system and force alignment system are developed and trained with different model methods and data" | — | [V][S10] |
| MGB | lightly supervised alignment; selection by word or phone "matched error rate" thresholds | dev and eval "manually transcribed by two people", subtitles "corrected to be verbatim", about 8 hours of work per audio hour | [V][S27] |
| YODAS | CTC alignment score from a pre-trained acoustic model; keep high-scoring pairs | 1,000 randomly selected utterances per language; no human verification described | [V][S29] |
| TED-LIUM 3 | closed captions aligned by decoding with a biased language model; unaligned speech dropped (about 83% of audio kept) | legacy manual dev and test | [V][S32], test detail [V][S5] |
| SPGISpeech | professional transcripts segmented with the Gentle forced aligner; slices filtered by character set | same professional transcripts | [V][S31] |
| Earnings-22 | — | human verbatim transcripts from Rev.com | [V][S30] |
| Method reference | CTC segmentation for aligning long audio to text | — | [V][S33] |

### 4.3 Human verification rate

- GigaSpeech, WenetSpeech, MGB, Earnings-22, SPGISpeech, AISHELL-1 and FSR test sets are **entirely** human-made or human-corrected. [V][S28][S10][S27][S30][S31][S9] Common Voice admits a clip only after two up-votes. [V][S8] YODAS is the exception and presents its test split as a baseline, not a benchmark. [V][S29]
- The norm for a scored test set is therefore 100% human verification. [I]
- Cost anchor: 8 working hours per audio hour for two-pass verbatim correction of broadcast subtitles. [V][S27] Correcting 10 h would take about 80 hours. [I]
- If launch cannot afford 100%: release two tiers, `verified` (the only tier in the headline) and `caption_only` (flagged), and publish the audited error rate of the unverified tier from a random sample. A sample of 5–10% is a starting value. [G]

### 4.4 The bias of filtering with one model

- No corpus above filters its *test* set by ASR agreement; all filter training data and hand-check the test data. [V][S28][S10][S27]
- If test utterances are kept only when model X agrees with the caption, the surviving set is the part X finds easy, and X and its fine-tunes gain an advantage the benchmark cannot see. [I] WenetSpeech's separation of the transcription and alignment models is the closest stated safeguard. [V][S10] Whisper's check of its own normaliser against an independent one is the same concern at the scoring stage. [V][S5]
- Rule [I]: use ASR for timing, alignment and ordering the human review queue. Never use it as the discard criterion for the test set. If a discard filter is unavoidable, use at least two unrelated architectures, publish the discard rate per language, and name the filter models on the dataset card so their descendants can be flagged in the results.
- Six of the draft's ten comparison models are Whisper or Whisper fine-tunes (three Whisper checkpoints, Breeze ASR 25 and 26, Taiwan Tongues), so a Whisper-based filter would bias the main table. [I], base models [V][S14][S15][S16], model list from the owner's brief, surveyed in `docs/research/04-models.md`

## 5. Dataset format on Hugging Face

### 5.1 Audio encoding

| Dataset | Distributed audio | Label |
|---|---|---|
| Open ASR Leaderboard sets (`hf-audio/open-asr-leaderboard`, multilingual) | Parquet shards, `Audio` feature at 16,000 Hz, one config per dataset with a single `test` split; columns `audio`, `text`, `id`, `audio_length_s`, `dataset` (multilingual: `file_name`, `audio`, `duration`, `source_lang`, `target_lang`, `text`) | [V][S2, Hub metadata] |
| Leaderboard loader | casts every dataset to 16 kHz before inference | [V][S2] |
| Leaderboard long-form (`hf-audio/asr-leaderboard-longform`) | Parquet, `Audio` with no fixed rate, 44 and 125 whole recordings | [V][S2, Hub metadata] |
| FLEURS | 16 kHz; `train`/`validation`/`test`; fields `id`, `num_samples`, `path`, `audio`, `transcription`, `raw_transcription`, `gender`, `lang_id`, `language`, `lang_group_id` | [V][S6] |
| AISHELL-1 | recorded at 44.1 kHz, released as 16 kHz 16-bit WAV | [V][S9] |
| SPGISpeech | 5–15 s slices, 16-bit 16 kHz mono WAV | [V][S31] |
| GigaSpeech, WenetSpeech | 16 kHz mono 16-bit, then Opus at 32 kbps | [V][S28][S10] |
| GigaSpeech, cost of lossy coding | Opus adds 0.1–0.2% absolute WER on DEV/TEST | [V][S28] |
| Common Voice | MP3 at 48 kHz | [V][S8] |
| YODAS | mono 24 kHz | [V][S29] |

The stored codec inside the leaderboard Parquet files was not inspected; the viewer serves `audio/wav`. [V for the viewer], codec [I] unknown.

Recommendation [I]:

- **16 kHz, mono, 16-bit, FLAC, embedded in Parquet through the `Audio` feature.** 16 kHz is what the reference benchmarks ship and what the leaderboard loader enforces. FLAC is lossless and roughly half the size of WAV.
- The YouTube source is already lossy (Opus 48 kHz at ~100–135 kbps is the best offered) `[S51]`. Decode once, resample once, and never re-encode with a lossy codec; GigaSpeech measured a small but non-zero cost for doing so. [V][S28]
- Keep `source_video_id`, `start`, `end` so anyone can rebuild segments from the source.
- Hub guidance: Parquet is "recommended for small audio files (<1MB per audio file)" with 100 rows per row group; for larger files use WebDataset or the original files. [V][S48] A 30 s clip at 16 kHz mono is 0.96 MB as WAV and about half that as FLAC, so short-form fits. [I] Put long-form episodes in a separate config.

### 5.2 Splits, configs and fields

- One config per language, `test` as the scored split. Precedent: leaderboard datasets. [V][S2]
- Add a small `validation` split from different episodes for tuning prompts and normalisation. Precedents: GigaSpeech DEV, WenetSpeech Dev, FLEURS validation. [V][S28][S10][S6]
- Keep speakers and programmes disjoint across splits. Common Voice: "any given speaker may appear in only one". [V][S8] For TV data the practical unit is the episode. [I]
- Store raw and normalised text. FLEURS ships `raw_transcription` and `transcription`; GigaSpeech ships original and normalised pairs; the leaderboard stores raw and normalises when scoring. [V][S6][S28][S2]

Proposed schema (section 8) is [I] built from those precedents plus the needs in sections 3, 4 and 6.

### 5.3 Segment length, short-form and long-form

- Whisper is trained on, and transcribes in, 30-second windows; long audio needs a buffered strategy that the paper treats as a separate source of errors. [V][S5]
- The leaderboard defines short-form as under 30 s and segments its sources "into chunks of at most 30 s"; long-form is a separate track. [V][S1]
- Its scorer concatenates chunk predictions and scores against the recording-level reference for chunked long recordings. [V][S2]
- Breeze ASR 25 evaluates long audio as 3-minute clips, 5–10 h per subset. [V][S14]
- Caption cues here have a median of 1.5–2.6 s and about 10 characters `[S51]`. Scoring single cues would make every boundary error a deletion or insertion. [I] Merge consecutive cues into segments of roughly 5–30 s cut at real pauses found by forced alignment or VAD. Precedents: GigaSpeech splices captions and re-segments at silences; WenetSpeech merges consecutive subtitle phrases. [V][S28][S10]
- Recommendation [I]: a **short-form track** (segments ≤30 s, the headline) and a **long-form track** (whole episodes or 3–10 minute excerpts, reference concatenated, hypothesis concatenated before scoring).

### 5.4 Dataset card

- The Hub card is `README.md` with a YAML header: `license`, `language`, `pretty_name`, `task_categories`, `tags`, plus `configs` and `dataset_info.features` (declare `dtype: audio`). [V][S48]
- Fill the body following Datasheets for Datasets: motivation, composition, collection process, preprocessing, uses, distribution, maintenance. [V][S49]
- Items specific to this benchmark [I]: reference type per language and the section 3 caveat; normaliser version; verification procedure and rate; filter models used, if any; per-language hours, segments, programmes and date range; take-down contact.

## 6. Statistical practice

### 6.1 Confidence intervals

- **Bootstrap over segments.** Bisani and Ney, ICASSP 2004, is the standard reference: resample segments with replacement, recompute WER on pooled counts, read the interval off the replicates; for two systems on the same data, bootstrap the paired difference to get a "probability of improvement". For speaker-independent recognition they make all of one speaker's utterances a segment, and call sentence-level intervals "too optimistic". [V][S34][S35]
- **Blocks, not utterances, when errors are correlated.** Liu et al. show errors are correlated for utterances "from the same speaker" or similar content, which makes plain bootstrap intervals "much narrower than what they should be"; they resample non-overlapping blocks such as speakers. [V][S35]
- For this benchmark the block is the **episode** (or programme where there are enough). [I]
- **MAPSSWE** (Gillick and Cox 1989) is the classic paired test; NIST's `sc_stats` implements it alongside McNemar, sign and Wilcoxon tests. [V, secondary descriptions][S36] The paired block bootstrap answers the same question without sclite's segment format, so make it the default and offer MAPSSWE as an option. [I]

### 6.2 How much data

Reference points [V]:

| Test set | Size | Source |
|---|---|---|
| LibriSpeech test-clean / test-other | 5.4 h / 5.1 h | [S1] |
| TED-LIUM 3 test | 3 h | [S1] |
| VoxPopuli (en) test | 5 h | [S1] |
| AMI test | 9 h | [S1] |
| FLEURS per language (de/fr/it/es/pt test sets) | 2.0–3.5 h | [S1] |
| AISHELL-1 test | 7,176 utterances, 20 speakers | [S9] |
| GigaSpeech DEV / TEST | 12.5 h / 40.3 h | [S28] |
| WenetSpeech Dev / Test_Net / Test_Meeting | 20 / 23 / 15 h | [S10] |
| Open ASR Leaderboard private sets | 11 splits, about 29.7 h in total | [S3] |
| Breeze Taigi | 30 clips of about 30 s | [S15] |
| This project's candidates (subtitled hours) | 台語 1.85, 客語 2.53, 繁中 3.25, 英文 2.94 | [S51] |

Rule of thumb: Guyon et al. (1998) derive that for an error rate near 1% about 10,000 independent test characters give a 95% bound of 1.25× the measured rate, and suggest spreading them over many writers. [V, abstract level][S37] Common Voice sizes its test sets for 99% confidence with a 1% margin. [V][S8]

Approximate 95% half-widths for a pooled CER, in absolute points. Assumptions: 15,000 Han characters per hour (the probe measured a median of about 4 characters per second `[S51]`); first number is the independent-token binomial bound; second number applies a design effect of 5 for clustered errors.

| True CER | 1 h | 2 h | 5 h | 10 h | 20 h |
|---|---|---|---|---|---|
| 5% | ±0.35 / ±0.78 | ±0.25 / ±0.55 | ±0.16 / ±0.35 | ±0.11 / ±0.25 | ±0.08 / ±0.17 |
| 10% | ±0.48 / ±1.07 | ±0.34 / ±0.76 | ±0.21 / ±0.48 | ±0.15 / ±0.34 | ±0.11 / ±0.24 |
| 20% | ±0.64 / ±1.43 | ±0.45 / ±1.01 | ±0.29 / ±0.64 | ±0.20 / ±0.45 | ±0.14 / ±0.32 |
| 30% | ±0.73 / ±1.64 | ±0.52 / ±1.16 | ±0.33 / ±0.73 | ±0.23 / ±0.52 | ±0.16 / ±0.37 |

The binomial figures are arithmetic [I]. The design effect of 5 is a placeholder [G]; replace it with the measured ratio between block-bootstrap and binomial widths once data exists.

What the table means [I]:

- 2 h per language already separates systems that differ by 1–2 CER points. 5 h resolves about half a point. Past 10 h the gain is small.
- These widths describe sampling of tokens. With one programme per language, as in the current 台語 and 繁中 candidates `[S51]`, the result is an estimate for that programme, however many hours it has. Ten episodes are ten blocks.
- So spend effort on **more programmes, genres and speakers** before more hours.

### 6.3 Diversity

- Guyon et al.: spread test tokens over many writers. [V][S37] Earnings-22 was built by sampling 5 calls from as many countries as possible to cover accents. [V][S30] The leaderboard reports subgroup averages (scripted, conversational, US, non-US). [V][S3]
- TV-specific [I]: anchors and narrators repeat across episodes, so episode-disjoint is not speaker-disjoint. Record `programme` and, where knowable, a `speaker_role` (anchor, narrator, interviewee) and report anchors/narration separately from field interviews.
- 客語 has several 腔調 (四縣, 海陸, 大埔, 饒平, 詔安). [V, from a search summary of the 客委會 open-data corpus listing, https://data.gov.tw/dataset/176307] Record the accent where the programme states it. [I]

### 6.4 Contamination

- The leaderboard authors: "it is not possible to fully guarantee the absence of test-set contamination". Their mitigations are several datasets per track and at least one non-commercially licensed set per track. [V][S1]
- In May 2026 they added **private** test sets from two vendors, kept them out of the default average, and withhold per-split scores "to avoid model developers from boosting their score". [V][S3]
- LibriSpeech and Common Voice test sentences appear in public LLM pre-training corpora, which matters for LLM-based recognisers. [V][S38]
- YouTube is a known training source: YODAS is "over 500k hours" of YouTube audio with manual or automatic subtitles. [V][S29] YODAS collects only videos under a Creative Commons licence [V][S29]; the candidate videos here carry the standard YouTube licence `[S51]`, so they are unlikely to be in YODAS itself. [I] Proprietary web-scale training sets cannot be checked. [I]
- **Convention contamination** is the subtler risk: a model fine-tuned on PTS or Hakka TV subtitles learns the captioners' style and scores well without overlapping a single test utterance. The Swiss preprint documents exactly this. [V][S26]

Mitigations [I unless marked]:

1. **Recency.** Keep `publish_date` on every item and show, per model, whether its release or stated training cut-off precedes the test data. The owner's choice of 2026 videos already helps.
2. **Private held-out split.** Same programmes, later episodes, scored by the maintainers only, reported as a separate column. Precedent: [V][S3].
3. **Periodic refresh with versioned releases.** New episodes become the next private split; the old private split is published. The benchmark name can stay year-free while dataset versions carry dates.
4. **Training-data disclosure column** in the results table. The leaderboard's result sheets already carry a "Training data disclosure" field. [V][S2]
5. **Flag suspicious gaps** between public and private scores instead of silently averaging them.

## 7. Secondary measurements

**RTFx.**
- Definition: total audio duration divided by total transcription time, higher is faster; pooled over all runs, not averaged per file. [V][S1][S2]
- The paper measured on one A100 with batch size 64; the current repo runs every model in a Docker image on the same Hugging Face Jobs hardware; commercial APIs get no RTFx. [V][S1][S2]
- For a community benchmark where people score their own engines [I]: accept self-reported RTFx only with hardware, batch size and precision stated, and mark it self-reported. A maintainer-run column on fixed hardware is the only comparable one.

**Hallucination and insertions.**
- Whisper produced fully invented phrases in roughly 1% of transcriptions (1.4% of segments in the studied set), more often around long non-vocal stretches. [V][S39]
- Non-speech audio alone induces a recurring set of hallucinated strings. [V][S40]
- Frieske and Shi separate hallucinations, fluent output unrelated to the audio, from ordinary errors. [V][S41]
- The candidate programmes have uncaptioned music and b-roll (subtitle coverage is 79–94% of duration) `[S51]`.
- Recommendation [I]: (a) always publish the substitution, deletion and insertion split, which the leaderboard scorer already stores [V][S2]; (b) add a small **non-speech probe set** cut from the uncaptioned stretches of the same programmes after a human confirms there is no speech, and report the share of clips with any output and output characters per minute. CER is undefined with an empty reference, so do not fold this into CER.

**Breakdowns.** [I], precedents [V][S3][S30]
- By genre (news, documentary, talk, drama), by speaking style (narration versus field interview), by segment length bucket, by presence of code-switching, by 客語 accent, by reference type for 台語/客語.
- Report the per-utterance distribution too (median, share of utterances above 50% CER); a few runaway segments can dominate a pooled rate.

## 8. Recommended spec

### 8.1 Metric per language

| Language | Task label | Headline | Companion | Aggregation |
|---|---|---|---|---|
| 繁體中文 (`zh-TW`) | ASR | CER in the MER form: Han character or Latin/digit word as one token [S10][S12][S14] | S/D/I split; script-fidelity diagnostic | pooled counts [S2][S35] |
| 英文 (`en`) | ASR | WER with the leaderboard's English normaliser [S1][S2][S5] | S/D/I split | pooled counts |
| 台語 (`nan-TW`), 客語 (`hak-TW`), Mandarin-rendering references | speech → Mandarin text | CER (MER form) **and** chrF, shown together [S15][S17][S23][S24][S25][S43] | caveat that the floor is above zero [S15] | pooled counts; never mixed with verbatim segments |
| 台語, 客語, verbatim 漢字 references (later phase) | ASR | CER with an equivalence table [S17][S18] | — | pooled counts |

- 95% confidence intervals by episode-block bootstrap; paired block bootstrap for system comparisons. [S34][S35]
- No cross-language headline number. If shown, macro-average over languages [S4] and label it.
- RTFx as total audio over total time, with hardware stated. [S1]

### 8.2 Normalisation, in order

Han text (繁中, 台語, 客語), `twasr-norm` v1:

0. Reference building: drop editorial parentheses, speaker dashes, line-break slashes; keep `text_raw`.
1. Split vulgar fractions; NFKC.
2. Remove `[...]` and `<...>`; parentheses to spaces.
3. OpenCC `t2s` (pinned).
4. Lowercase.
5. Remove whitespace next to Han characters.
6. Digits to Chinese numerals with `wetext` (pinned); `〇→零`.
7. Remove fillers `呃 嗯 唔` and `uh um hmm mm mhm mmm`.
8. Punctuation and symbols to spaces; collapse whitespace.
9. Tokenise: Han character = token, Latin/digit run = token.

English: Open ASR Leaderboard `EnglishTextNormalizer` at a pinned commit, whitespace tokens.

Store raw text, normalise at scoring time, record `norm_version`, ship a rescoring script. [S2]

### 8.3 Dataset schema

Audio: 16 kHz mono 16-bit FLAC in Parquet with the `Audio` feature. Configs: `zh-TW`, `nan-TW`, `hak-TW`, `en`, each with `test` and a small `validation`; separate `*-longform` configs.

| Field | Type | Note |
|---|---|---|
| `id` | string | stable, e.g. `{video_id}_{start_ms}_{end_ms}` |
| `audio` | Audio(16000) | |
| `text` | string | reference after step 0, otherwise as captioned |
| `text_raw` | string | caption exactly as published |
| `language` | string | language spoken in this segment, not the programme's language |
| `reference_type` | string | `verbatim` or `mandarin_rendering` |
| `duration` | float | seconds |
| `source_video_id`, `start`, `end` | string, float, float | to rebuild from source |
| `channel`, `programme`, `episode` | string | block for the bootstrap |
| `publish_date` | date | for recency analysis |
| `genre`, `speaking_style` | string | news / documentary / talk; narration / interview |
| `speaker_role`, `accent` | string, nullable | anchor / narrator / interviewee; 客語腔調 where known |
| `has_code_switch` | bool | Latin tokens present in the reference |
| `verification` | string | `human_verified` or `caption_only` |
| `num_verifiers`, `reference_edited` | int, bool | audit trail |
| `license`, `norm_version` | string | |

### 8.4 Target size

| Phase | Per language | Diversity | Verification |
|---|---|---|---|
| Launch | ≥2 h, ≥1,000 segments of 5–30 s | ≥3 programmes, ≥15 episodes | 100% human-verified for the scored tier |
| Target | ≥5 h, ≥2,500 segments | ≥10 programmes, ≥30 episodes, at least two genres | 100% |
| Private split | 1–2 h | later episodes of the same programmes | 100% |
| Long-form | ≥10 whole episodes | | reference concatenated from verified segments |
| Non-speech probe | ≥15 min | from uncaptioned stretches | human-confirmed silence of speech |

Sizes are [G] anchored on the table in 6.2 and on existing test sets (2–9 h is the common range for a single language [V][S1]).

### 8.5 Open items I could not verify

- The primary FSR-2020 paper (Liao et al.) was not opened; track definitions come from two participant papers. [S17]
- No official subtitle policy for 公視台語台 or 客家電視 was found; channel-level statements rest on Wikipedia and news reports. [S50]
- Gillick and Cox, and Guyon et al. were confirmed at bibliographic and abstract level, and through papers that describe them, not from full text. [S36][S37] The Bisani and Ney full text was read in December 2026. [S34]
- Whether `wetext` number normalisation behaves well on 台文 or 客語 text is untested. Not relevant while references are Mandarin renderings.
- The codec stored inside the leaderboard's Parquet files was not inspected.

## Sources

- **[S1]** Srivastav et al., "Open ASR Leaderboard: Towards Reproducible and Transparent Multilingual and Long-Form Speech Recognition Evaluation", arXiv:2510.06961 (v4, 2026-03). https://arxiv.org/abs/2510.06961
- **[S2]** Open ASR Leaderboard repository, commit `8a1fd3247e` (2026-12-23): `README.md`, `normalizer/chinese_normalizer.py`, `normalizer/eval_utils.py`, `normalizer/data_utils.py`. https://github.com/huggingface/open_asr_leaderboard — datasets: https://huggingface.co/datasets/hf-audio/open-asr-leaderboard , https://huggingface.co/datasets/hf-audio/open-asr-leaderboard-multilingual-datasets , https://huggingface.co/datasets/hf-audio/asr-leaderboard-longform
- **[S3]** "Private data on the Open ASR Leaderboard", Hugging Face blog, 2026-05-06. https://huggingface.co/blog/open-asr-leaderboard-private-data
- **[S4]** Gandhi, von Platen, Rush, "ESB: A Benchmark For Multi-Domain End-to-End Speech Recognition", arXiv:2210.13352. https://arxiv.org/abs/2210.13352
- **[S5]** Radford et al., "Robust Speech Recognition via Large-Scale Weak Supervision", arXiv:2212.04356 (Appendix C, sections 3.8, 4.4, 4.5). https://arxiv.org/abs/2212.04356 — code: https://github.com/openai/whisper/tree/main/whisper/normalizers
- **[S6]** Conneau et al., "FLEURS", arXiv:2205.12446. https://arxiv.org/abs/2205.12446 — https://huggingface.co/datasets/google/fleurs
- **[S7]** Shi et al., "ML-SUPERB", arXiv:2305.10615. https://arxiv.org/abs/2305.10615
- **[S8]** Ardila et al., "Common Voice: A Massively-Multilingual Speech Corpus", arXiv:1912.06670. https://arxiv.org/abs/1912.06670
- **[S9]** Bu et al., "AISHELL-1", arXiv:1709.05522. https://arxiv.org/abs/1709.05522
- **[S10]** Zhang et al., "WenetSpeech", arXiv:2110.03370. https://arxiv.org/abs/2110.03370
- **[S11]** SpeechColab / SpeechIO Leaderboard, commit `678f55a708`: `utils/benchmark.sh`, `utils/textnorm_zh.py`, `utils/error_rate_zh`. https://github.com/SpeechColab/Leaderboard
- **[S12]** Shi et al., "The ASRU 2019 Mandarin-English Code-Switching Speech Recognition Challenge", arXiv:2007.05916. https://arxiv.org/abs/2007.05916
- **[S13]** Lovenia et al., "ASCEND", arXiv:2112.06223. https://arxiv.org/abs/2112.06223
- **[S14]** Chou et al., "A Self-Refining Framework for Enhancing ASR Using TTS-Synthesized Data" (Breeze ASR 25), arXiv:2506.11130. https://arxiv.org/abs/2506.11130
- **[S15]** Lan et al., "Breeze Taigi: Benchmarks and Models for Taiwanese Hokkien Speech Recognition and Synthesis", arXiv:2603.19259. https://arxiv.org/abs/2603.19259 — model: https://huggingface.co/MediaTek-Research/Breeze-ASR-26
- **[S16]** Taiwan Tongues ASR CE model card. https://huggingface.co/adi-gov-tw/Taiwan-Tongues-ASR-CE-pretrained-v1.0
- **[S17]** FSR-2020: Liao et al., "Formosa Speech Recognition Challenge 2020 and Taiwanese Across Taiwan Corpus", O-COCOSDA 2020, DOI 10.1109/O-COCOSDA50338.2020.9295019 (not opened). Track definitions from Yu et al., IJCLCLP 26(1), https://aclanthology.org/2021.ijclclp-1.3 and Chao et al., arXiv:2104.04221, https://arxiv.org/abs/2104.04221
- **[S18]** FSR-2023 Hakka ASR challenge page. https://sites.google.com/nycu.edu.tw/fsw/home/challenge-2023
- **[S19]** "CLiFT-ASR", arXiv:2511.06860. https://arxiv.org/abs/2511.06860
- **[S20]** Chou et al., "Evaluating Self-Supervised Speech Models on a Taiwanese Hokkien Corpus", arXiv:2312.06668. https://arxiv.org/abs/2312.06668
- **[S21]** "TG-ASR: Translation-Guided Learning with Parallel Gated Cross Attention for Low-Resource ASR", arXiv:2602.22039. https://arxiv.org/abs/2602.22039
- **[S22]** Chen et al., "Speech-to-Speech Translation For A Real-world Unwritten Language", arXiv:2211.06474. https://arxiv.org/abs/2211.06474
- **[S23]** Lu et al., "Enhancing Taiwanese Hokkien Dual Translation by Exploring and Standardizing of Four Writing Systems", arXiv:2403.12024. https://arxiv.org/abs/2403.12024
- **[S24]** Xiao et al., "HK-LegiCoST: Leveraging Non-Verbatim Transcripts for Speech Translation", arXiv:2306.11252. https://arxiv.org/abs/2306.11252
- **[S25]** Plüss et al., "SDS-200", arXiv:2205.09501, https://arxiv.org/abs/2205.09501 ; "STT4SG-350", arXiv:2305.18855, https://arxiv.org/abs/2305.18855
- **[S26]** "Subtitle-Aligned Fine-Tuning of Whisper for Swiss German ASR: Benchmark Contamination, Convention Mismatch, and an Honest Baseline", arXiv:2606.07608 (preprint). https://arxiv.org/abs/2606.07608
- **[S27]** Bell et al., "The MGB Challenge: Evaluating Multi-Genre Broadcast Media Recognition", ASRU 2015. https://www.cstr.ed.ac.uk/downloads/publications/2015/bell15_mgb_challenge.pdf
- **[S28]** Chen et al., "GigaSpeech", arXiv:2106.06909. https://arxiv.org/abs/2106.06909
- **[S29]** Li et al., "YODAS: YouTube-Oriented Dataset for Audio and Speech", arXiv:2406.00899. https://arxiv.org/abs/2406.00899
- **[S30]** Del Rio et al., "Earnings-22", arXiv:2203.15591. https://arxiv.org/abs/2203.15591
- **[S31]** O'Neill et al., "SPGISpeech", arXiv:2104.02014. https://arxiv.org/abs/2104.02014
- **[S32]** Hernandez et al., "TED-LIUM 3", arXiv:1805.04699. https://arxiv.org/abs/1805.04699
- **[S33]** Kürzinger et al., "CTC-Segmentation of Large Corpora for German End-to-end Speech Recognition", arXiv:2007.09127. https://arxiv.org/abs/2007.09127
- **[S34]** Bisani and Ney, "Bootstrap Estimates for Confidence Intervals in ASR Performance Evaluation", ICASSP 2004, vol. 1, pp. 409–412, DOI 10.1109/ICASSP.2004.1326009. https://doi.org/10.1109/ICASSP.2004.1326009
- **[S35]** Liu et al., "Statistical Testing on ASR Performance via Blockwise Bootstrap", arXiv:1912.09508, https://arxiv.org/abs/1912.09508 ; Liu and Peng, "Modeling Dependent Structure for Utterances in ASR Evaluation", arXiv:2209.05281, https://arxiv.org/abs/2209.05281
- **[S36]** Gillick and Cox, "Some statistical issues in the comparison of speech recognition algorithms", ICASSP 1989, pp. 532–535; NIST SCTK `sc_stats`. https://github.com/usnistgov/SCTK
- **[S37]** Guyon, Makhoul, Schwartz, Vapnik, "What Size Test Set Gives Good Error Rate Estimates?", IEEE TPAMI 20(1), 1998, DOI 10.1109/34.655649. https://doi.org/10.1109/34.655649
- **[S38]** "Evaluation of LLMs in Speech is Often Flawed: Test Set Contamination in Large Language Models for Speech Recognition", arXiv:2505.22251. https://arxiv.org/abs/2505.22251
- **[S39]** Koenecke et al., "Careless Whisper: Speech-to-Text Hallucination Harms", arXiv:2402.08021. https://arxiv.org/abs/2402.08021
- **[S40]** Barański et al., "Investigation of Whisper ASR Hallucinations Induced by Non-Speech Audio", arXiv:2501.11378. https://arxiv.org/abs/2501.11378
- **[S41]** Frieske and Shi, "Hallucinations in Neural Automatic Speech Recognition: Identifying Errors and Hallucinatory Models", arXiv:2401.01572. https://arxiv.org/abs/2401.01572
- **[S42]** Kim et al., "Semantic Distance", arXiv:2104.02138, https://arxiv.org/abs/2104.02138 ; Zhang et al., "BERTScore", arXiv:1904.09675, https://arxiv.org/abs/1904.09675 ; Bañeras-Roux et al., "HATS", arXiv:2604.27542, https://arxiv.org/abs/2604.27542 ; "Evaluation of Automatic Speech Recognition Using Generative Large Language Models", arXiv:2604.21928, https://arxiv.org/abs/2604.21928 ; "Rethinking Human-Aligned Evaluation: An Analysis of Semantic Metrics Beyond WER", arXiv:2609.21663, https://arxiv.org/abs/2609.21663
- **[S43]** Popović, "chrF: character n-gram F-score for automatic MT evaluation", WMT 2015, https://aclanthology.org/W15-3049/ ; Post, "A Call for Clarity in Reporting BLEU Scores" (sacreBLEU), arXiv:1804.08771, https://arxiv.org/abs/1804.08771
- **[S44]** Manohar and Pillai, "What is lost in Normalization? Exploring Pitfalls in Multilingual ASR Model Evaluations", arXiv:2409.02449. https://arxiv.org/abs/2409.02449
- **[S45]** OpenCC, commit `553a89715d`: README configuration list; `data/dictionary/TWVariants.txt`, `TWPhrases.txt`, `TSCharacters.txt`. https://github.com/BYVoid/OpenCC — PyPI `opencc` 1.4.2
- **[S46]** WeTextProcessing, `tn/chinese/normalizer.py` and README, https://github.com/wenet-e2e/WeTextProcessing ; `wetext` 0.1.8, https://github.com/pengzhendong/wetext ; NeMo Text Processing, https://github.com/NVIDIA/NeMo-text-processing
- **[S47]** cn2an. https://github.com/Ailln/cn2an
- **[S48]** Hugging Face Hub documentation: "Audio Dataset", https://huggingface.co/docs/hub/en/datasets-audio ; "Dataset Cards", https://huggingface.co/docs/hub/en/datasets-cards
- **[S49]** Gebru et al., "Datasheets for Datasets", arXiv:1803.09010. https://arxiv.org/abs/1803.09010
- **[S50]** Chinese Wikipedia, 公視台語台, https://zh.wikipedia.org/wiki/公視台語台 ; Rti, "公視搬戲人生 首創全漢字台文字幕", https://rti.org.tw/news?pid=206529&typeId=2&uid=3 (both read through search summaries)
- **[S51]** Sibling survey report, `docs/research/01-source-probe.md` (2026-12-25).
