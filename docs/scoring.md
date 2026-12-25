# How twasr scores a recognition engine

This page explains what `twasr.score.score()` computes, why each choice was made, and where it departs from the benchmarks it copies. Source keys such as [S2] resolve in [Sources](#sources). The evidence behind each choice is in `docs/research/03-methodology.md`, sections 2, 3, 6 and 8.

The normaliser version is `twasr-norm-1.0`. Code reads it from `twasr.normalize.__version__`, and every summary records it.

## What one scoring run produces

`score()` takes utterances with raw reference and hypothesis text and returns a `Results` object that serialises to JSON with `Results.to_json()`.

Each utterance row holds the normalised reference and hypothesis, the token alignment, and its substitution (S), deletion (D) and insertion (I) counts with the reference length (N).

Each summary covers one language and one reference type:

| Field | Meaning | Languages |
| --- | --- | --- |
| `error_rate` | Pooled (S + D + I) / N over the group. CER in the mixed-token form for Han text, WER for English. | all |
| `ci95` | 95% block-bootstrap interval of `error_rate` | all |
| `substitutions`, `deletions`, `insertions`, `reference_length` | Pooled counts | all |
| `utterances`, `blocks` | Group size and number of bootstrap blocks | all |
| `chrf` | Pooled chrF | `nan-TW`, `hak-TW` |
| `script_fidelity`, `traditional_chars`, `simplified_chars` | Script-fidelity diagnostic | `zh-TW`, `nan-TW`, `hak-TW` |
| `normaliser_version` | `twasr-norm-1.0` | all |

All rates are fractions in [0, 1]. Multiply by 100 for a percentage.

There is no number across languages. The four columns measure different tasks. `nan-TW` and `hak-TW` references are Mandarin renderings of Hokkien and Hakka speech, so their scores measure speech to Mandarin text, not transcription [S15][S17][S25]. A summary never mixes reference types either. `verbatim` and `mandarin_rendering` utterances of the same language get separate summaries.

## Metrics

### Han text is scored per character, English words per word

Taiwan Mandarin, Hokkien and Hakka are scored with a character error rate in the mixed-token form. Each Han character is one token, and each run of Latin letters or digits is one token. A wrong English word inside Chinese text therefore costs one error, not one error per letter. This token definition is the mixed error rate (MER) of the Mandarin-English code-switching benchmarks: ASRU 2019 [S12], WenetSpeech [S10], ASCEND [S13] and Breeze ASR 25 [S14].

English is scored with word error rate on whitespace tokens, as the Open ASR Leaderboard does [S1][S2].

Alignment is a plain Levenshtein alignment over tokens (`rapidfuzz.distance.Levenshtein.opcodes`). S, D and I come from that alignment. An empty hypothesis counts every reference token as a deletion. A reference that normalises to nothing still counts the hypothesis tokens as insertions.

### Counts are pooled inside a group

The error rate is the sum of errors over the sum of reference tokens in the group. It is not a mean of per-utterance rates, which would give a 2-second clip the weight of a 30-second clip. WER is defined on totals [S35], and the Open ASR Leaderboard pools counts inside each dataset [S2].

### chrF for Hokkien and Hakka

For `nan-TW` and `hak-TW`, the summary also carries chrF [S43] on the same normalised text. chrF is a character n-gram F-score that needs no word segmentation. It rewards a hypothesis that says the same thing with partly different characters, which edit distance punishes in full. Translation-style evaluations of 台語 to 華語 report chrF [S23]. twasr uses sacreBLEU's `CHRF()` with its defaults (signature `nrefs:1|case:mixed|eff:yes|nc:6|nw:0|space:no`), pooled with `corpus_score` and divided by 100.

Edit distance against a Mandarin rendering has a floor above zero. A perfect Hokkien recogniser would not reach 0% CER [S15]. Do not compare `nan-TW` or `hak-TW` error rates with `zh-TW`.

### Script fidelity

The headline score folds Traditional characters to Simplified before comparing (step 3 below), so a hypothesis in Simplified scores the same as one in Traditional. The script-fidelity diagnostic reports what the fold hides. It reads the raw hypothesis after steps 1 and 2 and before the fold, and counts two kinds of Han character:

- A Traditional-only character has no identical Simplified form, such as 國, 臺 and 灣.
- A Simplified-only character has no identical Traditional form, such as 国, 湾 and 们.

`script_fidelity` is `traditional_chars / (traditional_chars + simplified_chars)`. A hypothesis in Taiwan Traditional scores 1.0, and one in Simplified scores 0.0. Characters written the same in both scripts, such as 台, 后 and 我, carry no evidence and are not counted. The value is `null` when no character carries evidence.

The two character sets come from OpenCC 1.4.2's `TSCharacters`, `TSCharactersExt` and `STCharacters` tables [S45]. A character is in a set when OpenCC does not list it among its own conversion candidates. `scripts/build_script_tables.py` regenerates `src/twasr/normalize/script_chars.json` from the installed opencc wheel.

### Confidence intervals resample episodes

`ci95` is a percentile bootstrap interval. Each replicate draws as many blocks as the group has, with replacement, and recomputes the pooled error rate. The 2.5% and 97.5% points of the replicates, with linear interpolation, are the interval. The default is 1,000 replicates and seed 0.

Bootstrapping utterances is the standard method [S34]. Utterances from one speaker or one programme have correlated errors, which makes an utterance bootstrap too narrow, so twasr resamples whole blocks [S35]. The caller sets the block, normally the episode or source video. With few blocks the interval is wide, and it should be. Ten episodes of one programme are ten samples, not thousands.

The interval is the same on every platform for a given seed and block set. The resampler draws only from `random.Random(seed).random()`, whose sequence Python keeps stable across versions, and it orders blocks by name first.

## Normalisation (`twasr-norm-1.0`)

Both reference and hypothesis go through the same normaliser at scoring time. Raw text is stored, so results can be rescored when the normaliser changes, as the leaderboard does [S2].

### Han text, used for `zh-TW`, `nan-TW` and `hak-TW`

Steps 1 to 6 and 8 are the Open ASR Leaderboard's `ChineseTextNormalizer`, vendored unchanged from commit `8a1fd3247e` and run in its own order [S2]. twasr adds step 7 and tokenises with step 9.

| # | Step | Precedent |
| --- | --- | --- |
| 0 | Drop editorial parentheses, speaker dashes and line-break slashes from references. The dataset pipeline does this step, not the scorer. | Whisper [S5] |
| 1 | Split vulgar fractions off the preceding digit, then Unicode NFKC, which also maps full-width to half-width | leaderboard [S2], Whisper [S5] |
| 2 | Remove `[...]` and `<...>` with their content. Replace `(` and `)` with spaces and keep their content. | leaderboard [S2] |
| 3 | OpenCC `t2s`, opencc 1.4.2. 臺 and 台 both become 台. | leaderboard [S2], SpeechIO [S11] |
| 4 | Lowercase | leaderboard [S2], Whisper [S5] |
| 5 | Remove whitespace next to Han characters | leaderboard [S2] |
| 6 | Arabic numerals to Chinese numerals with wetext 0.1.8 `Normalizer(lang="zh", operator="tn")`, then 〇 to 零. `24年` becomes 二十四年. | leaderboard [S2], SpeechIO [S11], AISHELL-1 [S9] |
| 7 | Remove the fillers 呃, 嗯 and 唔 wherever they occur, and the Latin words uh, um, hmm, mm, mhm and mmm | Whisper's English list [S5], SpeechIO [S11] |
| 8 | Replace punctuation and symbols with spaces, collapse whitespace, and drop any whitespace left next to a Han character | leaderboard [S2], Whisper [S5], SpeechIO [S11] |
| 9 | Tokenise. Each Han character is a token, and each maximal run of other non-space characters is a token. | MER [S10][S12][S14] |

Step 7 runs after the leaderboard's step 8 in the code. The order makes no difference to the output, because a filler is a whole Han character or a whole Latin word.

### English, used for `en`

The Open ASR Leaderboard's `EnglishTextNormalizer`, vendored unchanged from commit `8a1fd3247e`, then whitespace tokens [S2]. It descends from Whisper's English normaliser [S1][S5]. It removes non-speech tags and fillers, expands contractions, writes spelled numbers as digits, and maps British to American spelling.

### Pins

| What | Pin |
| --- | --- |
| Open ASR Leaderboard code | commit `8a1fd3247ede149d1bfa38a9b03b1e5293c9d34f` (2026-12-23), files `normalizer/normalizer.py`, `normalizer/english_abbreviations.py` and `normalizer/chinese_normalizer.py` in `src/twasr/normalize/_openasr/` |
| opencc | 1.4.2, the leaderboard's scoring pin in `requirements/requirements_jobs.txt` |
| wetext | 0.1.8, the leaderboard's scoring pin in the same file. Its output matched 0.2.1 byte for byte on 1,890 FLEURS Mandarin texts, and its wheel is 5 MB against 35 MB. |
| sacreBLEU, rapidfuzz, regex | `uv.lock` |

A change to any of these that changes normalised output is a new normaliser version. Bump `twasr.normalize.__version__`, update the golden tests in `tests/`, and rescore every result.

## Contested choices

These choices are open. Each one is stated so a reader can disagree with it.

**Folding to Simplified (step 3).** The headline forgives a model that writes Simplified Chinese on a Traditional benchmark. It also hides Traditional-only errors such as 頭發 for 頭髮, because both fold to 头发. twasr folds anyway, for three reasons. Both published Chinese leaderboards fold to Simplified [S2][S11]. `t2s` is nearly deterministic, while Simplified to Traditional must guess from context [S45]. The fold also merges most variant pairs, such as 臺 and 台, or 裡 and 裏. The script-fidelity diagnostic reports the cost of the fold beside the headline. A strict Traditional column, if one is added, should use `t2tw` plus a project table for 臺 and 台. It should never use `s2twp`, which rewrites vocabulary such as 視頻 to 影片 [S45].

**The filler list (step 7).** twasr removes 呃, 嗯 and 唔, and six Latin hesitations, from both sides. Captions drop hesitations [S27][S28], so a faithful recogniser that writes 嗯 would otherwise be charged an insertion. twasr keeps 啊, 啦, 喔 and 欸, because they are also sentence-final particles. SpeechIO removes 啊 everywhere [S11]. The leaderboard removes no Chinese fillers [S2]. No source settles the list for Taiwan Mandarin, Hokkien or Hakka. Measure the affected token count on the development split before changing it.

**兩 and 二, and other numerals (step 6).** wetext writes `2千` as 两千 and `2個` as 两个, while a reference that spells out 二千 keeps 二. twasr does not fold 两 to 二. That fold would forgive real reading variants and also forgive real errors. Other measured wetext readings to know about:

| Input | wetext 0.1.8 output | Spoken form a Taiwan reference may write |
| --- | --- | --- |
| `114年` (a Republic of China year) | 幺幺四年 | 一百一十四年 |
| `2026年` | 二零二六年 | 二零二六年 |
| `1,000` without a unit | 一,零零零, which step 8 turns into 一零零零 | 一千 |
| `1,000元` | 一千元 | 一千元 |
| `110` | 幺幺零 | 一百一十 |

Both sides go through the same rules, so a hypothesis that writes digits where the reference writes digits still matches. The rules cost errors only when one side writes digits and the other writes a different spoken form. Measure these cases on the development split before adding a Taiwan-specific rule.

**Mixed-token CER, not pure CER (step 9).** The leaderboard and Whisper split Latin words into letters [S2][S5], so one wrong English word costs several errors. twasr counts one error, as every Mandarin-English code-switching benchmark does [S10][S12][S13][S14]. On Whisper large-v3 hypotheses for FLEURS Mandarin, mixed tokens gave 3.94% CER and one token per letter gave 4.23%, on the same normalised text.

**Plain alignment for English, without compound merging.** The leaderboard's own scorer aligns English with `kaldialign` and `merge_compounds=True`, so `to morrow` against `tomorrow`, or `any one` against `anyone`, costs nothing [S2]. twasr uses a plain alignment, so its English WER equals the leaderboard normaliser plus jiwer exactly. On Whisper large-v3 LibriSpeech test-clean hypotheses, compound merging forgave 200 errors over 53,000 reference words, 0.38 WER points. To report English numbers on the leaderboard's own scale, compound merging would have to be added, which is a version change.

## Where twasr departs from the Open ASR Leaderboard

| Departure | Effect |
| --- | --- |
| Han fillers 呃 嗯 唔 and six Latin hesitations removed | Fewer insertions against captions |
| Latin runs inside Han text are one token each | One error per wrong English word, not per letter |
| No whitespace kept next to Han characters after step 8 | None on scores. Normalised strings read cleanly. |
| English aligned without compound merging | Higher English WER than the leaderboard's published figures |
| References that normalise to nothing are scored | The leaderboard drops them before scoring |

## Rerun the checks

`scripts/check_english_wer.py` scores a leaderboard results manifest three ways: with `twasr`, with the leaderboard's normaliser plus jiwer, and with the leaderboard's own scorer. It exits non-zero unless the first two agree exactly. `scripts/check_chinese_cer.py` compares twasr's Han scoring with the leaderboard's Chinese CER and attributes every token difference to a departure above. Both run on a CPU. Producing the manifest needs the leaderboard's GPU runner, `transformers/run_eval.py` or `transformers/run_eval_ml.py`.

## Sources

- **[S1]** Srivastav et al., "Open ASR Leaderboard: Towards Reproducible and Transparent Multilingual and Long-Form Speech Recognition Evaluation", arXiv:2510.06961. https://arxiv.org/abs/2510.06961
- **[S2]** Open ASR Leaderboard repository, commit `8a1fd3247e` (2026-12-23): `normalizer/normalizer.py`, `normalizer/chinese_normalizer.py`, `normalizer/eval_utils.py`, `normalizer/data_utils.py`, `requirements/requirements_jobs.txt`. https://github.com/huggingface/open_asr_leaderboard
- **[S5]** Radford et al., "Robust Speech Recognition via Large-Scale Weak Supervision", arXiv:2212.04356, Appendix C. https://arxiv.org/abs/2212.04356
- **[S9]** Bu et al., "AISHELL-1", arXiv:1709.05522. https://arxiv.org/abs/1709.05522
- **[S10]** Zhang et al., "WenetSpeech", arXiv:2110.03370. https://arxiv.org/abs/2110.03370
- **[S11]** SpeechColab / SpeechIO Leaderboard, commit `678f55a708`: `utils/benchmark.sh`, `utils/textnorm_zh.py`. https://github.com/SpeechColab/Leaderboard
- **[S12]** Shi et al., "The ASRU 2019 Mandarin-English Code-Switching Speech Recognition Challenge", arXiv:2007.05916. https://arxiv.org/abs/2007.05916
- **[S13]** Lovenia et al., "ASCEND", arXiv:2112.06223. https://arxiv.org/abs/2112.06223
- **[S14]** Chou et al., "A Self-Refining Framework for Enhancing ASR Using TTS-Synthesized Data" (Breeze ASR 25), arXiv:2506.11130. https://arxiv.org/abs/2506.11130
- **[S15]** Lan et al., "Breeze Taigi: Benchmarks and Models for Taiwanese Hokkien Speech Recognition and Synthesis", arXiv:2603.19259. https://arxiv.org/abs/2603.19259
- **[S17]** FSR-2020 track definitions: Yu et al., IJCLCLP 26(1), https://aclanthology.org/2021.ijclclp-1.3 ; Chao et al., arXiv:2104.04221, https://arxiv.org/abs/2104.04221
- **[S23]** Lu et al., "Enhancing Taiwanese Hokkien Dual Translation by Exploring and Standardizing of Four Writing Systems", arXiv:2403.12024. https://arxiv.org/abs/2403.12024
- **[S25]** Plüss et al., "SDS-200", arXiv:2205.09501, https://arxiv.org/abs/2205.09501 ; "STT4SG-350", arXiv:2305.18855, https://arxiv.org/abs/2305.18855
- **[S27]** Bell et al., "The MGB Challenge: Evaluating Multi-Genre Broadcast Media Recognition", ASRU 2015. https://www.cstr.ed.ac.uk/downloads/publications/2015/bell15_mgb_challenge.pdf
- **[S28]** Chen et al., "GigaSpeech", arXiv:2106.06909. https://arxiv.org/abs/2106.06909
- **[S34]** Bisani and Ney, "Bootstrap Estimates for Confidence Intervals in ASR Performance Evaluation", ICASSP 2004, DOI 10.1109/ICASSP.2004.1326009. https://doi.org/10.1109/ICASSP.2004.1326009
- **[S35]** Liu et al., "Statistical Testing on ASR Performance via Blockwise Bootstrap", arXiv:1912.09508, https://arxiv.org/abs/1912.09508 ; Liu and Peng, "Modeling Dependent Structure for Utterances in ASR Evaluation", arXiv:2209.05281, https://arxiv.org/abs/2209.05281
- **[S43]** Popović, "chrF: character n-gram F-score for automatic MT evaluation", WMT 2015, https://aclanthology.org/W15-3049/ ; Post, "A Call for Clarity in Reporting BLEU Scores" (sacreBLEU), arXiv:1804.08771, https://arxiv.org/abs/1804.08771
- **[S45]** OpenCC: `TSCharacters.txt`, `STCharacters.txt`, `TWPhrases.txt` and the configuration list. https://github.com/BYVoid/OpenCC , PyPI `opencc` 1.4.2
