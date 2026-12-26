# Independent audit of the twasr scoring pipeline

> **Archived review.** Independent audit of the scorer by Claude Fable 5.2, run on 2026-12-25 against
> `main` at commit `caf3a6b` (normaliser `twasr-norm-1.0`). The auditor was not told about any known
> problem. This file is kept as written, except that pull-request numbers are replaced with what they named;
> it is a record, not current documentation. Current behaviour is in [`docs/scoring.md`](../../scoring.md).
> Fixes: `fix(scorer): align number, compound and variant handling with established practice` and its
> follow-up `fix(scorer): address independent audit findings`, merged together.
>
> The reproduction scripts are in [`scripts/`](scripts/). They point at the auditor's scratch
> directory (`/tmp/claude-1000/.../fable-audit/`), which held model outputs and broadcaster subtitle
> text and is not part of this repository, so paths need adjusting before a rerun. The scores in
> section 6 came from a simplified decoding setup and must not be quoted as benchmark results.


Audited: `origin/main` at `caf3a6b` (feat(scorer): add normalisers and scoring), normaliser `twasr-norm-1.0`.
Date: 2026-12-25. Nothing in the repository was changed. All scratch work is beside this file.

Evidence labels used throughout:

- **[RUN]** I ran it; the script and its log are named.
- **[SOURCE]** I read it in a primary source fetched in this session (path or URL given).
- **[JUDGMENT]** my opinion; not proved.

Real subtitle text is never quoted. Real cases are cited by utterance id and category. Every quoted example pair is synthetic and written by me.

## 1. Verdict

**The arithmetic is correct and reproducible, and the Han path matches the Open ASR Leaderboard's Chinese scorer exactly apart from the three documented departures; I found no error in alignment, pooling, chrF or the bootstrap draw.** **Numbers from this scorer should not be published as a ranked leaderboard today:** the confidence intervals mislead with 8 to 10 episodes and there is no paired test (finding 1), a perfect Simplified-script system is charged 0.13 to 0.46 CER points that `docs/scoring.md` says it is not charged (finding 2), the script-fidelity table marks Taiwan-standard characters as Simplified (finding 5), and on the current data reference quality, not recognition, moves the headline by several points (section 6).

What is safe now [JUDGMENT]: publishing per-model numbers as *preliminary*, with S/D/I shown, after the documentation corrections in finding 8. What is not safe: any claim that model A beats model B by less than about one point on `zh-TW`, or any reading of `ci95` as a significance test.

## 2. Findings, ranked by impact

Severity classes: **W** wrong result, **P** departs from standard practice, **D** documentation mismatch, **T** test gap.

### Finding 1 (W + P). `ci95` is zero-width with one block, too narrow with 8 to 10 blocks, and cannot rank two models

Reproduction [RUN `scripts/03_bootstrap.py`, `out/03_bootstrap.log`]:

```python
score([Utterance("0","zh-TW","今天天氣很好","今天天氣不好","ep1","verbatim"),
       Utterance("1","zh-TW","你好嗎","你好","ep1","verbatim")]).summaries[0].ci95
# (0.2222, 0.2222)   one block -> an interval of width zero, no warning
```

Evidence:

- One block gives `ci95 == (rate, rate)`. `tests/test_score.py::test_results_serialise_to_json` asserts `[1.0, 1.0]` for exactly this case, so the test pins the defect. `docs/scoring.md` says "With few blocks the interval is wide, and it should be".
- Coverage simulation (true rate 12%, between-episode s.d. 3 points, 60 utterances per episode): the nominal 95% interval covers the truth 0.5% of the time with 1 block, 50% with 2, 77% with 3, 84% with 5, 86% with 8, 90% with 10, 94% with 20, 95% with 50. The built dataset has 10, 10, 9 and 8 source videos for `zh-TW`, `nan-TW`, `hak-TW`, `en` [RUN, metadata count].
- The implementation itself is right: it equals an independent reimplementation with `numpy.percentile` to 0.0 on 300 random block sets, is order-invariant, and `random.Random(7).random()` gives the same stream on Python 3.11, 3.12 and 3.13 [RUN].
- No paired comparison exists. On real output the per-model intervals overlap while the paired difference is unambiguous [RUN `scripts/13_paired_bootstrap.py`]:

| Language | whisper-large-v3-turbo | Breeze-ASR-25 | Paired block bootstrap of the difference |
|---|---|---|---|
| zh-TW | 15.37 [10.49, 23.07] | 10.76 [8.26, 14.79] | +4.61 [+2.05, +8.48], turbo worse in 10/10 blocks |
| nan-TW | 51.12 [45.45, 57.06] | 40.46 [35.06, 46.65] | +10.66 [+7.46, +13.42], 10/10 |
| en | 10.31 [4.80, 20.43] | 11.33 [5.79, 22.36] | −1.02 [−2.02, −0.08], turbo better in 7/8 blocks |

- A replicate whose blocks sum to zero reference tokens is dropped silently, and a block with N = 0 but insertions gives an upper bound of 6.0 (600%) in a three-block toy case.
- [SOURCE] Bisani and Ney 2004 resample per-speaker segments and say "sentence-level confidence intervals are too optimistic"; Liu and Peng (arXiv:1912.09508) define the block bootstrap on the *difference* of two systems (their eq. 6). `docs/scoring.md` cites [S34] for "bootstrapping utterances is the standard method" and [S35] for the block, but implements neither paper's paired statistic.

Effect: every interval on the planned leaderboard has 8 to 10 blocks, so each is roughly an 86 to 90% interval labelled 95%. All ten `nan-TW` videos and all ten `zh-TW` videos are one programme each, so the interval describes episodes of one programme, not Taiwan speech [JUDGMENT].

Fix: return `ci95 = None` below a minimum block count (I suggest 5) and record the count beside it; state the nominal-versus-actual coverage in the doc or use a BCa or bootstrap-t interval; add `twasr compare A B` with a paired block bootstrap of the pooled difference, and make the leaderboard use it for any "better than" statement.

### Finding 2 (W + D). The Simplified fold leaks: a correct Simplified-script transcript loses points

Reproduction [RUN `scripts/10_adversarial.py`]:

| Reference | Hypothesis | Normalised | Errors / N |
|---|---|---|---|
| 看著他走過來 | 看着他走过来 | 看著他走过来 / 看着他走过来 | 1 / 6 |
| 牠是一隻狗 | 它是一只狗 | 牠是一只狗 / 它是一只狗 | 1 / 5 |
| 妳好嗎 | 你好吗 | 妳好吗 / 你好吗 | 1 / 3 |
| 甚麼時候 | 什么时候 | 甚么时候 / 什么时候 | 1 / 4 |

OpenCC `t2s` leaves 著, 牠, 妳, 祂 and 甚 unchanged, because each is context-dependent or has no one-to-one Simplified target. A Simplified-writing model writes 着, 它, 你, 他, 什.

Measured on the real references [RUN `scripts/07_perfect_transcript_sim.py`]: take each reference, convert it to Simplified with an independent converter, and score it against itself. A convention-neutral scorer would report 0.

| Hypothesis = reference rewritten as | zh-TW | nan-TW | hak-TW | What is charged |
|---|---|---|---|---|
| identity | 0.00% | 0.00% | 0.00% | — |
| Simplified, OpenCC `tw2s` | 0.13% | 0.10% | 0.15% | 著>着 (55 of 57 errors on zh-TW, all of them on the other two) |
| Simplified, `zhconv` zh-cn | 0.46% | 0.42% | 0.47% | 牠>它 (119 on zh-TW), 著>着, 妳>你 (85 on hak-TW), plus about 40 errors from `zhconv` vocabulary rewrites such as 公尺>米 that a recogniser would not make |

So a flawless Simplified-output system starts 0.13 to about 0.4 CER points (著 alone, to 著 + 牠 + 妳) behind a flawless Traditional-output one. Breeze-ASR-25 scored 10.76% on `zh-TW`; systems near the top of a Mandarin board are typically separated by less than a point [JUDGMENT].

Documentation mismatch: `docs/scoring.md` says "a hypothesis in Simplified scores the same as one in Traditional" and "The fold also merges most variant pairs". `docs/research/03-methodology.md` section 2.2 says 著/着 collapse after `t2s`. Both are false for 著 [RUN].

The fold also forgives wrong Traditional characters, which the doc states for 頭發 only. Twelve more synthetic pairs score 0 errors, among them 皇后/皇後, 公里/公裡, 面對/麵對, 北斗/北鬥, 松樹/鬆樹, 我在後面/我在后面 [RUN]. This direction is disclosed and is the owner's choice; the leak in the other direction is not disclosed and is a defect.

Fix: after `t2s`, apply a small versioned equivalence table on both sides: 著→着 is wrong for 著作/顯著, so fold 着→著 instead (one direction, both sides), and 牠→它, 妳→你, 祂→他, 甚麼→什麼. FSR-2020 and FSR-2023 are the Taiwan precedent: "同義字會由我們轉成統一格式再行評分，像:臺&台" [SOURCE, challenge site]. Add the `tw2s` self-score of the development references as a regression test with expected error 0.

### Finding 3 (W). wetext number rules produce readings nobody in Taiwan says, and garbage on some inputs

Both sides pass through the same rules, so digits against digits still match. The cost appears when one side writes digits and the other writes the spoken form, which is the ordinary difference between a Whisper-family model and a model that verbalises numbers. All rows [RUN `scripts/10_adversarial.py`; 57 of the 72 cases in the year, 2, grouped-number, digit-string and unit categories misbehave]:

| Reference | Correct hypothesis | Reference normalises to | Errors / N |
|---|---|---|---|
| 第2名 | 第二名 | 第两名 | 1 / 3 |
| 2點 | 兩點 | 二点 | 1 / 2 |
| 2年, 2次, 2倍, 2成, 2岸 | 兩年 … 兩岸 | 二年 … 二岸 | 1 / 2 each |
| 2手 | 二手 | 两手 | 1 / 2 |
| 民國114年 | 民國一百一十四年 | 民国幺幺四年 | 4 / 6 |
| 2026世足賽 | 二零二六世足賽 | 两千零二十六世足赛 | 3 / 9 |
| 2000年 | 兩千年 | 二零零零年 | 4 / 5 |
| 2,300公尺 | 兩千三百公尺 | 二三百公尺 | 2 / 5 |
| 1,234,567 | 一百二十三萬四千五百六十七 | 一两百三十四五百六十七 | 5 / 11 |
| 打110 | 打一一零 | 打幺幺零 | 2 / 4 |
| 0912345678 | 零九一二三四五六七八 | 零九亿一千二百三十四万五千六百七十八 | 8 / 18 |
| 台北101 | 台北一零一 | 台北一百零一 | 1 / 6 |
| 228事件, 921地震 | 二二八事件, 九二一地震 | 两百二十八事件, 九百二十一地震 | 3 / 7, 2 / 7 |
| 10kg, 50cm, 1.5m | 十公斤, 五十公分, 一點五公尺 | 十千克, 五十厘米, 一点五米 | 2 / 3, 2 / 4, 2 / 4 |
| 25°C | 攝氏二十五度 | 二十五摄氏度 | 4 / 6 |
| NT$100 | 一百元 | nt一百美元 | 2 / 5 |
| COVID-19 | COVID 19 | covid负十九 | 1 / 4 |
| 7-11 | seven eleven | 七减十一 | 4 / 4 |
| 3M口罩 | 三M口罩 | 三米口罩 | 1 / 4 |
| M3 Max | M3 Max | m三米ax on both sides | 0, but the text is garbage |
| iPhone 5s | iPhone五s | iphone五秒 | 1 / 3 |
| `li2 ho2` (tone-number romanisation) | same | li两小时o二 on both sides | 0, but the text is garbage |

The same rules make twelve wrong hypotheses score as right, for example `1,000` against 一零零零, `打110` against 打幺幺零, `COVID-19` against covid負十九 and `NT$100` against nt一百美元 [RUN, category "wrong hypothesis that scores as right: number expansion", 12 of 12].

`docs/scoring.md` lists five of these (114年, 110, 1,000). It says `1,000元` is fine, which is true, but `2,300公尺` with a unit is not. It does not list 第2名, the 2 + measure-word reversals, hyphen as 负/减, `$` as 美元, PRC unit names, or the digit + Latin unit misfires.

Measured effect on real data:

- Digits are 0.4% of `zh-TW` reference tokens (166 digit runs in 44,540 Han characters) and both tested models write digits where the captions do. Upper bound of numeral-involved errors on `zh-TW`: 0.14 points (turbo), 0.19 (Breeze) [RUN `scripts/05_artefacts.py`].
- A perfect system that verbalises numerals (references rewritten with `cn2an` an2cn) is charged 0.11% on `zh-TW`, 0.12% on `nan-TW`, 0.19% on `hak-TW`; one that writes digits (cn2an) is charged 0.13%, 0.07%, 0.10% [RUN `scripts/07_perfect_transcript_sim.py`].
- wetext 0.1.8 and 0.2.1 give identical output on 4,579 texts (the adversarial set plus all real references and hypotheses), so the pin is not the cause [RUN `scripts/12_wetext_versions.py`].

Effect: about 0.1 to 0.2 CER points today, systematically against whichever system does not copy caption digit style. Larger on any future set with phone numbers, ROC years or prices.

Fix: keep wetext, but add Taiwan pre-rules before it and a post-fold after it, both versioned: (a) strip thousands separators inside `\d{1,3}(,\d{3})+`; (b) read 3-digit numbers before 年 as cardinals; (c) fold 两→二 and 幺→一 on both sides, which removes the largest class at the price of forgiving 二/兩 confusions; (d) protect hyphens between a Latin token and digits; (e) do not expand a Latin letter after a digit into a unit unless followed by a non-Latin character. Then rerun `scripts/10_adversarial.py` and put the fixed cases into `tests/test_normalize.py`.

### Finding 4 (P). English WER is 0.46 to 1.08 points above what the Open ASR Leaderboard's own scorer gives, and the gap is model-dependent

[RUN `scripts/04_realdata.py`, `scripts/check_english_wer.py` on the Taiwan English set]

| Model | twasr | leaderboard normaliser + jiwer | leaderboard scorer (`kaldialign`, `merge_compounds=True`) |
|---|---|---|---|
| whisper-large-v3-turbo | 10.31% | 10.31% (S/D/I identical) | 9.85% |
| Breeze-ASR-25 | 11.33% | 11.33% | 10.25% |

`docs/scoring.md` discloses the missing compound merging and quotes 0.38 points on LibriSpeech. On this data it is 0.46 and 1.08, and it changes the gap between the two models from 0.40 to 1.02. The forgiven regions are brand and name compounds and Wade-Giles names: synthetic `Lai Ching-te` against `Lai Chingte` costs 2 / 3 in twasr and 0 in the leaderboard scorer. The Breeze figure is inflated by 49 hypotheses in which my harness or the model joined words across a sentence break; the leaderboard scorer forgives those too.

[SOURCE `refs/open_asr_leaderboard/normalizer/eval_utils.py` `_align_pair`]: `edit_distance(tuple(ref.split()), tuple(pred.split()), merge_compounds=True)`.

[JUDGMENT] This is defensible as a choice but it defeats the stated purpose of adopting the leaderboard normaliser, which is comparability. By the doc's own 0.38-point figure, step 2's acceptance test in `docs/plan.md` (within 0.1 point of the leaderboard's Whisper large-v3 number) would not pass without it.

Fix: add `kaldialign` with `merge_compounds=True` for `en`, or publish both columns. Either is a version bump.

### Finding 5 (W + D). Script fidelity marks Taiwan-standard characters as Simplified

Reproduction [RUN `scripts/11_script_fidelity.py`]:

```python
score([Utterance("a","zh-TW","一群人躺在床上","一群人躺在床上","b","verbatim")]).summaries[0].script_fidelity
# 0.0   (traditional_chars 0, simplified_chars 2)
```

`scripts/build_script_tables.py` treats a character as Simplified-only when OpenCC's `STCharacters` maps it to something else. OpenCC's base Traditional standard prefers 羣, 牀, 峯, 竈, 癡, 祕, 糉 (`s2t` output, [RUN]); Taiwan's standard forms are 群, 床, 峰, 灶, 痴, 秘, 粽. Seven characters in `simplified_only` are unchanged by OpenCC `s2tw`, which is the test for "this is the Taiwan form": **峰 床 灶 痴 秘 粽 群**. 庄, 晒, 霉 and 祢 also occur in the broadcaster subtitles and are counted as Simplified.

Measured: the real Taiwan references themselves score 0.9944 (`zh-TW`, 75 "Simplified" characters, 60 of them 群), 0.9975 (`nan-TW`) and 0.9961 (`hak-TW`). `docs/scoring.md` says "A hypothesis in Taiwan Traditional scores 1.0".

Effect: a 0.3 to 0.6% floor error on the diagnostic, larger on text about groups or beds. Small, but it is a published number with a wrong table behind it.

Fix: in `build_script_tables.py`, drop from `simplified_only` every character that `s2tw` leaves unchanged (and review 庄 晒 霉 祢); add a test that Taiwan-standard text containing 群 and 床 scores 1.0.

### Finding 6 (W, small today). The normaliser deletes real content, so some wrong hypotheses score as right

[RUN `scripts/10_adversarial.py`, 8 of 9 cases in "deleted content"; one of the eight, a lone 嗯 against an empty hypothesis, is the intended behaviour]

| Reference | Wrong hypothesis | Errors | Why |
|---|---|---|---|
| 唔好 | 好 | 0 / 1 | 唔 is deleted as a filler; in written Hakka and Cantonese 唔 is the negation |
| 打呃 | 打 | 0 / 1 | 呃 deleted |
| MM巧克力 | 巧克力 | 0 / 3 | Latin filler `mm` |
| UM | (empty) | 0 / 0 | Latin filler `um` |
| 你好 | 你好<這裡可以寫任何字> | 0 / 2 | `<…>` and `[…]` content removed from hypotheses too |
| 溫度<30度而且>20度 | 溫度20度 | 0 / 5 | `<…>` spans a comparison |

Measured effect on real data: the filler step removed 0 reference tokens and 0 to 2 hypothesis tokens per language for both models [RUN `out/04_realdata_*.log`, "filler tokens removed"]. So step 7 currently does nothing measurable in either direction, while the caption-dropped words that do cost points are 那, 然後, 就是, 這個, 那個 (section 6).

[JUDGMENT] Harmless for `mandarin_rendering` references today. It becomes a real defect the day a `verbatim` `hak-TW` track with 客語漢字 exists, which `AGENTS.md` anticipates.

Fix: apply the Han filler list only to `zh-TW`, or only at utterance edges; restrict the Latin list to tokens not adjacent to Han or digits; strip `<…>` only when it matches a tag pattern such as `<|…|>` or `<unk>`.

### Finding 7 (P). No equivalence mechanism for spellings that cannot be heard

sclite's GLM and alternation syntax exist for this, and FSR normalises synonymous characters before scoring [SOURCE]. twasr has neither. Measured on real output [RUN `scripts/05_artefacts.py`, `scripts/06_error_composition.py`]:

| Class | zh-TW, turbo | zh-TW, Breeze-ASR-25 |
|---|---|---|
| 牠/它/他/她 substitutions (top substitution of both models is 牠>他) | 157 errors, 0.36 pts if folded | 113 errors, 0.26 pts |
| 的/得/地 | 0.04 pts | 0.04 pts |
| 做/作 | 0.06 pts | 0.05 pts |
| 身份/身分, 部份/部分, 其它/其他, 紀錄/記錄 … | 0.01 pts | 0.01 pts |
| All interjections and particles removed from both sides (upper bound) | 0.29 pts | 0.43 pts |

Charging 他 for 她 is normal in Chinese CER (AISHELL, WenetSpeech). 牠 is different: it is a Taiwan-only written form that Mainland-trained systems never emit, and it is the single most frequent substitution in a nature documentary set. [JUDGMENT] Fold 牠→它 with finding 2; leave the rest and disclose it.

### Finding 8 (D). `docs/scoring.md` statements that a run or a source contradicts

| Statement in `docs/scoring.md` | What I found |
|---|---|
| "All rates are fractions in [0, 1]." | `hak-TW` turbo: 0.930 with `ci95` upper bound 1.098; synthetic case 1.5. Error rates are unbounded above [RUN]. |
| "a hypothesis in Simplified scores the same as one in Traditional" | False by 0.13 to 0.46 points (finding 2) [RUN]. |
| "A hypothesis in Taiwan Traditional scores 1.0" (script fidelity) | False: 0.994 to 0.997 on real Taiwan subtitles; 0.0 on `一群人躺在床上` (finding 5) [RUN]. |
| "With few blocks the interval is wide, and it should be." | Zero width with one block; under-covers with 8 to 10 (finding 1) [RUN]. |
| "Bootstrapping utterances is the standard method [S34]." | [S34] itself resamples per-speaker segments and calls sentence-level intervals "too optimistic" [SOURCE]. |
| "Translation-style evaluations of 台語 to 華語 report chrF [S23]." | Lu et al. report "BLEU score, chrF++ … and two additional GPT-based metrics" [SOURCE arXiv:2403.12024]. twasr computes chrF (`nw:0`), not chrF++. |
| Filler step: "a faithful recogniser that writes 嗯 would otherwise be charged an insertion" | True in principle; measured tokens removed: 0 to 2 per language (finding 6) [RUN]. |
| Mixed tokens: 3.94% against 4.23% on FLEURS | Not reproduced (no FLEURS run). On Taiwan data the per-letter CER is higher by 0.28 (turbo) and 0.55 (Breeze) on `zh-TW` [RUN]. |
| Compound merging: 0.38 points on LibriSpeech | Not reproduced. 0.46 and 1.08 on Taiwan English (finding 4) [RUN]. |
| 兩/二 table and "`1,000元` → 一千元" | Correct as far as it goes; incomplete (finding 3) [RUN]. |
| "The order makes no difference" (step 7 after step 8) | Confirmed: identical output in both orders on 4,898 texts (adversarial set, all real references and hypotheses, 15 punctuation-adjacent filler probes) [RUN]. |
| wetext 0.1.8 equals 0.2.1 | Confirmed on 4,579 other texts [RUN]. `docs/research/03-methodology.md` still says the leaderboard uses 0.2.1; its `requirements_jobs.txt` pins 0.1.8 [SOURCE]. |
| Vendored files are a verbatim copy of commit `8a1fd3247e` | Confirmed: `diff` reports all three files identical [RUN]. |
| Pins: opencc 1.4.2, wetext 0.1.8 are the leaderboard's | Confirmed [SOURCE `requirements/requirements_jobs.txt`]. |
| "sacreBLEU … `uv.lock`" | `pyproject.toml` allows `sacrebleu>=2.4,<3` and `rapidfuzz>=3.9`; only `uv.lock` pins 2.6.0. A `pip install` user is not pinned. chrF is stable across 2.x as far as I know [JUDGMENT]. |

The contested-choices list is incomplete. Missing: the fold leak (finding 2); no equivalence table (finding 7); interval validity and the absence of a paired test (finding 1); chrF order 6 on Han text and Latin over-weighting (finding 10); unbounded insertions from repetition loops (section 6); missing predictions scored as deletions where Kaldi and SpeechIO skip them (conformance table); parentheses kept where Whisper deletes them (finding 9); PRC unit names and sign words from wetext (finding 3); Latin diacritics kept in Han text but stripped in English.

### Finding 9 (P, no effect measured). Non-speech tags in a hypothesis are treated three ways

Synthetic [RUN]: against reference 你好, the hypothesis `[音樂]你好` costs 0, `♪你好♪` costs 0, `(音樂)你好` costs 2, `（笑）你好` costs 1, `【音樂】你好` costs 2. Whisper's own normaliser removes both bracket kinds [SOURCE Whisper appendix C]; the leaderboard's Chinese normaliser keeps parenthesised content [SOURCE]. Neither tested model emitted any bracket in its 1,475 Han hypotheses, so the measured effect is zero. Worth a line in the doc because some engines emit `(音樂)`.

### Finding 10 (P, judgment). chrF is sacreBLEU's default, correctly called, but three properties deserve disclosure

- Verified [RUN `scripts/02_chrf.py`]: twasr equals `sacrebleu.CHRF().corpus_score` exactly on 300 random corpora, and equals a chrF I wrote from the definition to 5.6e-17 once sacreBLEU's conventions are matched. Signature `nrefs:1|case:mixed|eff:yes|nc:6|nw:0|space:no|version:2.6.0`; β = 2; whitespace stripped, so spaces between Han characters cost nothing; pooled over the corpus, not averaged over sentences (a long perfect line plus a short wrong line gives 0.992 pooled against 0.500 averaged).
- Order 6 on Han characters is strict: one wrong character in an eight-character line gives 0.457. Popović chose 6 on European text [SOURCE W15-3049]; nobody has tuned it for Chinese as far as I found [JUDGMENT].
- Latin words are scored per letter in chrF and per word in CER: `iPhone` against `Android` inside a short Han line gives chrF 0.233, where one wrong Han character in an eight-character line gives 0.457.
- sacreBLEU does not count a segment's hypothesis n-grams at an order the segment's reference is too short to have [SOURCE `sacrebleu/metrics/chrf.py::_get_match_statistics`]. Five one-character references with 40-character hallucinated hypotheses plus five perfect lines score 0.973 where counting every n-gram gives 0.586 [RUN]. Segments here are 5 to 30 s, so the effect is small.
- There is no interval on chrF.

### Finding 11 (T). The tests would not catch a third of plausible regressions

[RUN `scripts/09_mutation.py`, `out/09_mutation.log`] 45 mutants, each breaking one behaviour in a scratch copy; 16 survive `tests/test_score.py` and `tests/test_normalize.py`.

Killed, as they should be: pooled versus per-utterance mean; denominator; insertions; D/I labels; block versus utterance resampling; 95% versus 90%; seed; block order; interpolation; reference types pooled; script fidelity read from the reference or after the fold; no fold; no number step; no lowercasing; per-letter Latin; bracket handling.

Survived:

| Mutant | Why it matters |
|---|---|
| chrF++ (`word_order=2`), β = 1, `char_order=2`, whitespace kept, chrF on raw text, hypothesis and reference swapped, mean of sentence scores (7 of 7 chrF mutants) | The only chrF assertions are `== 1.0` for identical text and `< 0.2` for disjoint text. chrF is half of the `nan-TW` and `hak-TW` result. |
| Utterances with an empty reference dropped | The doc promises they are scored; no test. |
| Empty group returns 0.0 instead of `None` | A 0% score for a language with no data. |
| English scored per character | The only English score test has zero errors. |
| Fold with `tw2sp` | The doc says vocabulary-rewriting configs must never be used; no test. |
| 两 folded to 二 | The doc says it is not folded; no test. |
| 唔 dropped from the filler list | Untested list member. |
| Digit runs and Latin runs split apart | Token definition of `3c`, `q3`. |
| No NFKC; redundant punctuation regex removed | wetext and `remove_symbols_keep_marks` mask these; low value. |

Also missing: a test with more than one optimal alignment; a test of `ci95` with one block that expects *no* interval; any test that feeds `contract.hypotheses()` output into `score()`; the defects in findings 2, 3 and 5.

The existing tests do assert user-visible behaviour (scores, counts, JSON shape) rather than internals, which is right. `scripts/check_english_wer.py` compares against jiwer, which uses the same rapidfuzz backend as twasr, so it is not an independent check of the alignment; my `scripts/01_arith_diff.py` is.

### Finding 12 (T, integration). Missing and failed predictions reach the scorer only by convention

`contract.hypotheses()` turns a missing id or a prediction with `error` into `""` [SOURCE `src/twasr/contract.py`], and `score()` then counts every reference token as deleted [RUN]. But `main` has no `twasr score` command and no code that joins `Hypotheses` to `Utterance`; `ManifestEntry` carries no reference, block or reference type. `score()` cannot know that an utterance was left out, and `Results` records no missing, failed or empty-hypothesis counts. A caller that builds utterances only from the predictions it has will silently score a subset.

Fix: when `twasr score` lands, build utterances from the reference metadata, never from predictions; add `missing`, `failed` and `empty_hypotheses` to `LanguageSummary`; test it end to end with a predictions file that lacks ids.

## 3. Correctness of the arithmetic (task 1)

All [RUN]; scripts in `scripts/`, logs in `out/`.

| Check | Result |
|---|---|
| Total errors against a Wagner-Fischer DP I wrote, `editdistance`, `kaldialign`, jiwer and meeteval, 20,000 random Han / mixed / English pairs | Equal on every pair (`01_arith_diff.py`) |
| N, hits + S + D = N, hits + S + I = len(hyp), alignment replays to both token sequences | Hold on every pair |
| S/D/I split | Always one of the optimal splits (brute-force enumeration). 994 of 20,000 pairs have more than one optimal split; twasr differs from kaldialign and meeteval on 638. Totals are unaffected. |
| Pooled rate = Σ errors / Σ N | Exact |
| NIST sclite (SCTK built from source) on twasr tokens | N equal. Totals: synthetic +1 of 9,903; real turbo zh-TW +0, en +2, nan-TW +14, hak-TW +34 (0.10 points). sclite aligns with weights 4/3/3, not unit costs, so it can exceed the Levenshtein minimum (`08_sclite.py`). |
| Open ASR Leaderboard Chinese scorer on real data, via the repo's `scripts/check_chinese_cer.py` | "unexplained differences: 0" on 1,475 utterances × 2 sides; every difference attributed to Latin-run tokens (0 to filler removal) |
| Leaderboard English normaliser + jiwer, via `scripts/check_english_wer.py` | Identical S, D, I, N and WER |
| Empty hypothesis | All deletions. Empty reference: insertions counted, N = 0. Group with N = 0: `error_rate` and `ci95` are `None`. |
| Duplicate ids | Rejected with `ValueError` |
| Mixed Han / Latin tokens | One token per Han character, one per run of anything else; Bopomofo runs are one token; digits are verbalised first, so `iPhone 15` is three tokens |
| chrF | See finding 10 |
| Bootstrap | See finding 1 |

## 4. Conformance with established practice (task 2)

"Δ" is twasr minus the alternative on the same hypotheses, in points, for whisper-large-v3-turbo / Breeze-ASR-25 on `zh-TW` unless stated [RUN `scripts/04_realdata.py`]. twasr itself: 15.37 / 10.76.

| Reference practice | What it does | twasr | Verdict | Measured Δ |
|---|---|---|---|---|
| Open ASR Leaderboard, Chinese [SOURCE repo at `8a1fd3247e`] | `ChineseTextNormalizer`, all whitespace dropped, one token per grapheme, `kaldialign` without compound merging, counts pooled per dataset, empty references filtered in data prep | Same normaliser; mixed tokens; three fillers; empty references scored | Defensible, disclosed | −0.28 / −0.55 |
| Open ASR Leaderboard, English | `EnglishTextNormalizer`, `kaldialign` with `merge_compounds=True` | Same normaliser, plain Levenshtein | Departs; disclosed; effect under-stated (finding 4) | en: +0.46 / +1.08 |
| Whisper paper [SOURCE appendix C] | NFKC, remove `[…]` and `(…)`, punctuation to space, lowercase, a space between every CJK letter; no script fold, no numbers | Folds script, verbalises numbers, keeps `(…)` content | Defensible | −3.36 / −1.09; with `t2s` added to Whisper's: −0.59 / −1.00 |
| ESB [SOURCE arXiv:2210.13352] | Orthographic WER, punctuation and case kept, macro-average over datasets | Normalised; no cross-language total | Defensible | en raw orthographic: 18.26 / 27.19 |
| SpeechIO / SpeechColab [SOURCE `utils/benchmark.sh`, `textnorm_zh.py`, `error_rate_zh`] | `t2s` on Traditional hypotheses, upper-case, banjiao, fillers 呃 and 啊, erhua removal, own NSW number rules, char tokens (Latin per letter); empty hypotheses removed before scoring | Fillers 呃 嗯 唔; keeps 啊; mixed tokens | Defensible | −0.15 / −0.29 |
| Kaldi AISHELL [SOURCE `egs/aishell/s5/local/score.sh`, `score_kaldi_cer.sh`] | `compute-wer --mode=present` on character-split text, unit costs; utterances absent from the hypothesis are skipped; `compute-wer-bootci` for intervals | Unit costs; missing utterances are deletions | Stricter on missing output; defensible | not run |
| WenetSpeech [SOURCE paper; `toolkits/kaldi/local/character_tokenizer.py`] and WeNet / FunASR `compute-wer.py` [SOURCE] | MER: Han characters split, English words kept; references already verbalised at corpus build | Same token definition | Conforms | — |
| ESPnet [SOURCE `egs2/TEMPLATE/asr1/asr.sh`, `egs2/seame/asr1/local/score.sh`] | sclite on `trn` files; SEAME recipe scores Mandarin CER and English WER separately with `-c NOASCII` | Unit-cost Levenshtein | Harmless | sclite: 0 to +0.10 |
| NIST sclite conventions | Weighted alignment 4/3/3; GLM rewrite rules; alternations in references | No GLM, no alternations | Departs (finding 7) | see finding 7 |
| ASRU 2019, ASCEND, SEAME mixed error rate [SOURCE papers] | "Mandarin characters and English words as the tokens". ASCEND transcribes numbers as words and abbreviations "as capital letters or separated by a space". | Same definition. `KTV` against `K T V` costs 3 / 1 [RUN]. | Conforms; abbreviation spelling unhandled | — |
| Breeze ASR 25 [SOURCE arXiv:2506.11130, model card] | MER; normalisation and scoring code not published | — | Cannot compare | — |
| Breeze Taigi / ASR 26 [SOURCE arXiv:2603.19259] | CER against Mandarin; normalises numbers, breaks and case, method unstated; "Average … across 30 test samples" | Pooled | Not comparable; per-utterance mean differs | mean of utterance rates: 16.85 / 11.76 |
| FSR-2020 [SOURCE challenge site] | CER; synonymous characters unified first; files with digits or English excluded from the score | Scores them | Departs from the Taiwan precedent | not measurable here |
| FSR-2023 [SOURCE `yfliao/FSR-2023-Hakka-ASR-Scoring`] | `nltk.edit_distance` on raw characters, pooled, missing hypothesis scored as empty | Normalised | Conforms on pooling and missing ids | raw: −3.96 / −1.17 |
| Taiwan Tongues [SOURCE repo README, `cer.py`] | `s2tw` to Traditional, Chinese numerals to Arabic, NFKC, punctuation removed, lowercase | Opposite direction on script and on numbers | Owner's choice | Traditional-strict variant: −0.89 / −1.23 |
| TAT | No scoring rule found beyond FSR-2020 | — | Not verified | — |

Additional points:

- The leaderboard's Chinese normaliser entered its repository on 2026-11-13 [SOURCE `git log`], six weeks before this audit, and the vendored commit is two days old. It is citable but not yet a settled standard [JUDGMENT].
- Pooling inside a test set is the mainstream (leaderboard, SpeechIO, Kaldi, FSR-2023) [SOURCE]. Verified in twasr.

## 5. Fitness for Taiwan content (task 3)

[RUN `scripts/10_adversarial.py`; every case with normalised text and counts is in `out/adversarial_results.tsv`] 273 synthetic pairs, 188 depart from what a careful human would decide. Some departures are standard CER behaviour, marked "conventional".

| Category | Misbehave / cases | Reading |
|---|---|---|
| ROC years and year readings | 7 / 11 | finding 3 |
| Numbers containing 2 | 16 / 21 | finding 3 |
| Grouped and large numbers | 5 / 10 | finding 3 |
| Phone, ID and code digit strings | 15 / 16 | finding 3 |
| Percent, decimal, fraction, date, time | 0 / 13 | works |
| Units and money as said in Taiwan | 14 / 14 | 公斤, 公分, 公尺, 元 against wetext's 千克, 厘米, 米, 美元 |
| Digit + Latin brands and models | 11 / 13 | finding 3 |
| Latin spacing, hyphen, abbreviation | 18 / 18 | `Wi-Fi`/`WiFi` 2 / 2, `YouTube`/`You Tube` 2 / 1, `卡拉OK`/`卡拉 O K` 2 / 3, `café`/`cafe` 1 / 1 |
| Latin case and width | 0 / 6 | works |
| Traditional reference, Simplified hypothesis | 5 / 12 | finding 2 |
| Taiwan variant spellings | 10 / 19 | folded: 台/臺, 裡/裏, 為/爲, 群/羣, 計畫/計劃, 週/周, 佔/占, 抽菸/抽煙. Not folded: 規劃/規畫, 身分/身份, 部分/部份, 紀錄/記錄, 聯絡/連絡, 其他/其它, 姊姊/姐姐, 砲/炮, 的/得, 做/作 (conventional) |
| Inaudible pronoun spellings | 5 / 5 | conventional except 牠 (finding 7) |
| Particle spellings | 8 / 11 | 喔/哦/噢, 欸/誒/ㄟ, 啊/阿, 囉/咯, 唷/喲, 嗯/恩 all charged (conventional) |
| Punctuation, 「」, 《》, emoji | 0 / 8 | works |
| Non-speech tags from the model | 3 / 6 | finding 9 |
| Wrong hypothesis scores as right: script fold | 12 / 12 | disclosed for one example only |
| Wrong hypothesis scores as right: deleted content | 8 / 9 | finding 6 |
| Wrong hypothesis scores as right: number expansion | 12 / 12 | finding 3 |
| Controls that must be charged | 0 / 6 | works |
| Romanisation and Bopomofo | 5 / 7 | `tsia̍h-pn̄g` against `tsiah8-png7` 4 / 2; tone digits trigger unit rules (`ngai2 oi4` → ngai二oi四纳克…); Bopomofo run is one token |
| English numbers and money | 10 / 14 | `a hundred`/`100` 1 / 2, `ten thirty`/`10:30` 2 / 1, `NT$100` stays one token, `3 km`/`3 kilometers` 1 / 2 |
| English contractions, compounds, names | 16 / 20 | `can't`/`cannot` 2 / 2, `o'clock` → `0 clock`, hyphenated Taiwan names (finding 4) |
| English wrong hypothesis scores as right | 8 / 8 | `he's done`/`he is done` and `he has gone`/`he's gone` both 0, `007`/`7` 0, parenthesised words kept |

The English behaviours are inherited unchanged from the leaderboard normaliser, so they match the mainstream by construction; only compound merging differs.

## 6. Effect on real data (task 4)

Setup [RUN]: all built segments (715 `zh-TW`, 513 `en`, 300 `nan-TW`, 460 `hak-TW`; 10.5 h) transcribed with `openai/whisper-large-v3-turbo` and `MediaTek-Research/Breeze-ASR-25` on the RTX 3090 from a scratch venv. `transformers` greedy decoding, fp16, language hint `zh` or `en`, no temperature fallback, `scripts/transcribe.py`. The numbers below are audit measurements under that harness, not leaderboard results.

| | zh-TW | en | nan-TW | hak-TW |
|---|---|---|---|---|
| turbo, twasr | 15.37% [10.49, 23.07] | 10.31% [4.80, 20.43] | 51.12% [45.45, 57.06], chrF 0.323 | 93.00% [72.69, 109.76], chrF 0.263 |
| Breeze-ASR-25, twasr | 10.76% [8.26, 14.79] | 11.33% [5.79, 22.36] | 40.46% [35.06, 46.65], chrF 0.412 | 55.40% [52.07, 60.09], chrF 0.358 |
| Script fidelity, turbo / Breeze | 0.904 / 0.995 | — | 0.972 / 0.998 | 0.818 / 0.997 |

Where the `zh-TW` error comes from [RUN `05_artefacts.py`, `06_error_composition.py`, `07_perfect_transcript_sim.py`; hand inspection of the 42 highest-error turbo utterances and 5 from the worst English block]:

| Source | turbo | Breeze-ASR-25 | Kind |
|---|---|---|---|
| Repetition-loop hypotheses | 4 utterances, 1,481 of 6,935 errors (21.4%); CER without them 12.17% | 2 utterances, 224 of 4,855 (4.6%); 10.29% | Recognition (harness has no fallback) |
| Discourse words the captions drop and the model writes (那, 然後, 就是, 這個, 那個, 這樣, sentence particles), inserted | about 600 errors, 1.3 pts | about 700 errors, 1.5 pts | Reference convention |
| Segments flagged `has_code_switch` (43 of 715; the flag equals "reference contains Latin text", much of it romanised Indigenous-language words) | 41.8% CER against 13.6% for the rest | not split | Dataset content |
| Hokkien or Indigenous-language speech captioned in Mandarin inside `zh-TW` (found by hand, not flagged; at least 6 of the 42 inspected) | not sized | not sized | Dataset labelling: these are `mandarin_rendering`, filed as `verbatim` |
| 牠/它/他/她 | 0.36 pts | 0.26 pts | Scorer convention (finding 7) |
| Particles and interjections, upper bound | 0.29 pts | 0.43 pts | Mostly reference convention |
| Numerals, upper bound | 0.14 pts | 0.19 pts | Scorer artefact (finding 3) |
| 的/得/地, 做/作, homophone spellings | 0.11 pts | 0.10 pts | Convention |
| Script-fold leak | 6 errors (0.01 pts) | 0 | Scorer artefact; would be 0.13 to 0.4 pts for a Simplified-output model (finding 2) |
| Filler step | 0 tokens | 1 token | No effect |
| Latin tokens | 74 errors involve one | 105 | Mostly real: Indigenous-language words in the captions |

So scorer artefacts account for well under one CER point for these two Traditional-output, digit-writing models. They would be larger, and one-sided, for a model that writes Simplified or verbalises numbers. The headline is dominated by things the scorer cannot fix.

Hand-inspected cases, by id and category:

- Repetition loops: `6FuNkDAf5mo_0572238_0588020` (393 insertions), `CyDnQAoT1vc_1104970_1134833`, `CyDnQAoT1vc_1170969_1190556`, `CyDnQAoT1vc_1034800_1062694`, `LHg1No31S8Y_0757857_0777143`.
- Non-Mandarin speech with Mandarin captions inside `zh-TW` "verbatim": `6FuNkDAf5mo_0526893_0544644`, `6FuNkDAf5mo_0107040_0126493`, `6FuNkDAf5mo_0635401_0653786`, `6FuNkDAf5mo_0757189_0769268`, `9wj_XpKIyV0_1435600_1444609`, `CyDnQAoT1vc_0895027_0900165`.
- Caption condensation (insertions of discourse words and repeated phrases, few substitutions): `gsHb2m1Zll4_1059024_1088120` (0 S, 0 D, 22 I), `LHg1No31S8Y_1966331_1992590`, `gsHb2m1Zll4_0683416_0710476`, `gsHb2m1Zll4_2077341_2106204`.
- Reference contamination: `KdyS5_POtCA_0035568_0044444` ends with a stray SRT cue number and timestamp line from the source caption file, which the normaliser turns into 21 numeral tokens, all counted as deletions.
- Reference text with no matching audio at the segment start: `CyDnQAoT1vc_1062694_1074039` (14 leading deletions).
- English captions rewritten into fluent English over a non-native speaker: block `E_cGvcUsyaI`, 64 segments, 43.9% (turbo) and 47.3% (Breeze) WER against 3 to 11% for the other seven blocks; for example `E_cGvcUsyaI_0305972_0334167`.
- Genuine recognition errors on species and place names: `KdyS5_POtCA_0584884_0600232`, `LHg1No31S8Y_1200632_1223755`.

For `nan-TW` and `hak-TW` I inspected aggregates only. The top substitutions are sound-alike characters and Mandarin synonyms (講>說, 無>沒, 與>和), which is the expected signature of scoring Hokkien and Hakka speech against a Mandarin rendering. Loops are 13.8% of turbo's `nan-TW` errors and 39.4% of its `hak-TW` errors.

One utterance in a hundred holds 28.8% of turbo's `zh-TW` errors. Insertions are unbounded in WER, which is standard, but it means decoding settings (temperature fallback, repetition penalties) will move this board more than any normaliser choice [JUDGMENT]. The adapter contract should record them.

## 7. Decisions that are the owner's preference, not right or wrong

1. Fold to Simplified for the headline, or score strictly in Traditional. Measured cost of strict Traditional via `s2tw`: +0.9 to +1.2 points on `zh-TW`, some of it converter error.
2. Mixed tokens against per-letter CER. 0.28 to 0.55 points on `zh-TW`.
3. Compound merging for English. I recommend matching the leaderboard, but a plain alignment is a legitimate, stricter definition.
4. The filler list, and whether to keep the step at all given it removes nothing on this data.
5. Folding 兩/二 and 幺/一. It removes the largest numeral artefact and forgives a real confusion.
6. Folding inaudible spellings beyond 牠: 她/他/它, 的/得/地, 做/作, 身份/身分. Mainstream Chinese CER charges all of them.
7. chrF against chrF++, and character order 6 for Han text.
8. Pooled counts against the mean of per-utterance rates. Pooled is the mainstream; Breeze Taigi appears to average per clip.
9. Missing or failed predictions scored as all deletions. Stricter than Kaldi and SpeechIO; equal to FSR-2023.
10. Bootstrap block = episode. Programme would be more honest and is impossible with one programme per language.
11. Keeping parenthesised text in hypotheses (leaderboard) or deleting it (Whisper).
12. Keeping Latin diacritics in Han text. Right for Tâi-lô, wrong for `café`.
13. No cap on insertions per utterance. Standard; the alternative is to report the loop count beside the score.
14. Scoring utterances whose reference normalises to nothing.

## 8. What I could not verify

- The three measurements quoted in `docs/scoring.md` from FLEURS and LibriSpeech (3.94% against 4.23%; 200 errors over 53,000 words; 1,890 FLEURS texts). I did not download those sets. My Taiwan-data equivalents are in finding 8.
- The FSR-2020 organisers' overview paper and any FSR-2023 overview paper were not reached; FSR rules come from the challenge sites and the official FSR-2023 scoring repository.
- A Kaldi `egs/seame` recipe does not exist on Kaldi master; the ESPnet SEAME recipe was read instead. The original SEAME paper defines no error rate.
- Breeze ASR 25 and 26 publish no normalisation details or scoring code, so numeric conformance is unknown.
- sclite GLM filtering and alternations were not exercised; only plain `trn` scoring was run.
- No Simplified-output or numeral-verbalising model was run. Findings 2 and 3 are measured on perfect simulated hypotheses built from the references with `opencc`, `zhconv` and `cn2an`, which bounds the effect but is not a real system.
- My harness decodes without temperature fallback, which inflates repetition loops, and 49 Breeze English hypotheses have words joined across sentence breaks. Section 6 numbers are for sizing artefacts, not for ranking these models.
- Hand inspection covered 47 utterances, almost all `zh-TW`. `nan-TW` and `hak-TW` were examined through aggregate statistics only; I do not read Hakka well enough to judge renderings.
- The coverage simulation assumes a between-episode standard deviation of 3 points. Real `zh-TW` block rates span 5.7% to 53.8%, so true coverage is probably worse than simulated.
- The dataset was being rebuilt while I worked; I used a snapshot of `metadata.jsonl` taken at 21:55 CST.
- Python's guarantee that `Random.random()` is stable across versions was checked by run on 3.11, 3.12 and 3.13 only.

## 9. Reproduction

Environment: `venv-score/.venv` (twasr installed editable from the worktree, plus jiwer, meeteval, kaldialign, editdistance, sacrebleu, zhconv, cn2an, openai-whisper, nltk, datasets); `venv-asr/.venv` (torch, transformers); `venv-wetext-new/.venv` (wetext 0.2.1). Reference clones in `refs/`: `open_asr_leaderboard` (HEAD = `8a1fd3247e`), `speechio-leaderboard`, `whisper`, `wenet`, `SCTK` (built), `recipes/` (Kaldi, ESPnet, WenetSpeech, FunASR files), `papers/` (fetched sources).

Run each as `venv-score/.venv/bin/python scripts/<name>` from this folder.

| Script | Purpose | Log |
|---|---|---|
| `01_arith_diff.py 20000` | Differential test of alignment against five implementations | `out/01_arith_diff.log` |
| `02_chrf.py` | chrF configuration, brute-force chrF, behaviour cases | `out/02_chrf.log` |
| `03_bootstrap.py` | Bootstrap reimplementation, edge cases, coverage | `out/03_bootstrap.log` |
| `transcribe.py MODEL OUT` | GPU transcription (run with `venv-asr`) | `out/transcribe-*.log` |
| `04_realdata.py MODEL` | twasr and every alternative pipeline on real hypotheses | `out/04_realdata_*.log`, `out/real_*.json` |
| `05_artefacts.py MODEL` | Counterfactual folds | `out/05_artefacts_*.log` |
| `06_error_composition.py MODEL` | Loops, inserted runs, substitutions | `out/06_error_composition_*.log` |
| `07_perfect_transcript_sim.py` | Perfect transcript in another convention. Ignore its "punctuation added every 8 chars" row: my insertion splits digit strings and Latin words, so that row measures my simulation, not the scorer | `out/07_perfect_transcript_sim.log` |
| `08_sclite.py synthetic\|MODEL` | NIST sclite cross-check | `out/08_sclite_*.log` |
| `09_mutation.py REPO PYTHON` | 45 mutants against the tests, in a scratch copy | `out/09_mutation.log` |
| `10_adversarial.py -v` | 273 synthetic pairs | `out/10_adversarial.log`, `out/adversarial_results.tsv` |
| `11_script_fidelity.py` | Script-fidelity table check | `out/11_script_fidelity.log` |
| `12_wetext_versions.py OUT` | wetext 0.1.8 against 0.2.1 | `out/wetext_018.json`, `out/wetext_021.json` |
| `13_paired_bootstrap.py` | Paired block bootstrap of two models | `out/13_paired_bootstrap.log` |
| `explore.py`, `inspect_private.py` | Ad-hoc probes; `inspect_private.py` prints reference text and must stay in scratch | — |

`realdata/` and several files in `out/` (`real_*_twasr_results.json`, `manifest_*`, `wetext_*.json`) contain broadcaster subtitle text. They are outside the repository and must not be copied into it.
