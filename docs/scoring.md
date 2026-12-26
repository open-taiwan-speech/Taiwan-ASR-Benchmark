# How twasr scores a recognition engine

The scoring protocol is **`twasr-norm-1.1`**. Both reference and hypothesis are
normalised at scoring time; raw text must remain available for rescoring. Version
1.0 results cannot be mixed with 1.1 results. Existing leaderboard submissions
must be rescored by CI; generated `leaderboard/results/` files are never edited
by hand. This change does not run a model or download a dataset.

## Owner decisions

The owner decided four questions on 2026-12-25. The others stay open. Each row
gives what the scorer does now, the alternative, and the effect where one was
measured. "Audit" means the independent audit of `twasr-norm-1.0`, which scored
whisper-large-v3-turbo and Breeze-ASR-25 output on the built Taiwan segments.
Those runs used the audit's own decoding settings, so they size effects. They
are not leaderboard results. The audit ran on the dataset of 2026-12-25, version
0.1.0 and its 1,988 segments, before 0.2.0 re-cut the same audio into 2,183 and
0.3.0 into 2,179. Every rate labelled "audit" on this page belongs to that state
and is not a score on dataset 0.3.0. Its references are broadcaster
captions that no person has checked, and the Taigi and Hakka references are
Mandarin renderings, so those rates are not plain transcription accuracy.

### Decided

| Question | Decision and behaviour | Not chosen | Measured effect |
| --- | --- | --- | --- |
| Script | A Simplified transcript is not penalised. Both sides fold to Simplified with OpenCC `t2s`, which is many-to-one and deterministic, plus the spelling table under "Script, variants, fillers and editorial material". The fold exists only inside the scorer. Stored references and everything shown to users keep the original Traditional text. Script fidelity is an informational diagnostic and does not change the headline. | Strict Traditional scoring | Strict Traditional through `s2tw` adds 0.9 to 1.2 points on `zh-TW` (audit, 1.0). The fold forgives a wrong Traditional character that folds to the right one, such as 頭發 for 頭髮 or 着作 for 著作. |
| English compounds | Match the Open ASR Leaderboard scorer: `kaldialign` with `merge_compounds=True`. | Plain word alignment | −0.38 points on LibriSpeech test-clean (below). On the Taiwan English set, 0.46 points for turbo and 1.08 for Breeze (audit). It also forgives real word boundaries such as `a part` and `apart`. |
| English words inside Han text | One token per Latin word, the mixed error rate (MER) of Breeze ASR 25 [R7]. The ASRU 2019 code-switching challenge counts the same units and calls it mixture error rate. | One token per letter | Per-letter counting adds 0.28 points for turbo and 0.55 for Breeze on `zh-TW` (audit). |
| Spellings that sound alike | Fold only one word written two ways. 他/她/它, 的/得/地 and 做/作 are different words and count as errors, as in AISHELL, WenetSpeech and the leaderboard. Taiwan Tongues' `cer.py` does the opposite and folds 她 and 它 to 他 and 得 to 的 [R10]. | Fold them too | With this version on `zh-TW`, 他/她/它 costs 0.26 points for turbo and 0.19 for Breeze, 的/得/地 0.04 and 0.04, 做/作 0.06 and 0.05. |

### Open

| Question | Now | Alternative | Measured effect |
| --- | --- | --- | --- |
| Han fillers and particles | Kept, including 呃, 嗯, 唔 and Latin hesitations in Han text | A caption-style score with a reviewed hesitation list | Version 1.0's list removed 0 reference tokens and 0 to 2 hypothesis tokens per language. Removing every interjection and particle from both sides changes `zh-TW` by at most 0.29 points for turbo and 0.43 for Breeze (audit). |
| Numeric spelling equivalences | Bounded rules for years, approximate counts, operators, 二/兩 and 幺/一, described below | No equivalences, or general inverse text normalisation | Errors that involve a numeral cost at most 0.14 points for turbo and 0.19 for Breeze on `zh-TW` (audit, 1.0). |
| Hokkien and Hakka task | Speech to Mandarin text, scored with CER and chrF | Human-verified verbatim tracks | The scorer cannot measure it. |
| Word variants such as 身分/身份, 部分/部份, 規劃/規畫, 紀錄/記錄, 聯絡/連絡, 其他/其它 and 姊姊/姐姐 | Counted as errors | Fold as one word | About 0.01 points on `zh-TW` (audit). |
| chrF settings | sacreBLEU chrF with character 6-grams, no word n-grams and β = 2 | chrF++, or a shorter order for Han text | Not measured on real output. One wrong character in an eight-character line scores 0.797 at either end, 0.615 one place in, 0.457 two places in and 0.382 in the middle two places. |
| Pooling | Counts pooled per group | Mean of per-utterance rates | On `zh-TW`, 16.85% and 11.76% against pooled 15.37% and 10.76% (audit, 1.0). |
| Missing and failed predictions | Scored as empty hypotheses and counted in each summary | Skip them. SpeechIO scores only ids in the hypothesis file and drops empty hypotheses. Kaldi's `compute-wer --mode=present` skips absent ids only and scores an empty hypothesis as deletions [R2]. | None in the audit runs. |
| Interval block | Episode | Programme | Too few to use: in 0.4.0 each language has two to four programmes. |
| Interval method | Approximate t interval over blocks on the log scale; for two systems, a t interval on the difference and an exact sign-flip test. Withheld below 6 blocks. | Bootstrap-t, which covers best when one episode is far worse than the rest but has unstable width | See "Intervals" under "Metrics and result fields". The percentile bootstrap it replaces covered 82% to 89% at 8 to 10 blocks. |
| 二 / 兩 | Folded everywhere, so 兩岸 equals 二岸 and 兩手 equals 二手 | Fold only before a listed classifier, as `fix(scorer): align number, compound and variant handling with established practice` first proposed, or not at all | On the re-audit's 889 synthetic pairs, the global fold misses 84 must-equal pairs and wrongly equates 28 must-differ pairs. The classifier-only fold misses 149 and wrongly equates 20, and no fold misses 240 and 17. On the audit's runs the global fold removes 1 to 7 errors per group, at most 0.02 points. |
| Parenthesised text in Han | Kept without the parentheses, as the leaderboard's Chinese normaliser does | Deleted, as Whisper's normaliser does | None. Neither audited model wrote brackets. The English path deletes only one-word tags such as `(laughs)` and keeps `(the big)` as words. |
| Square-bracket text in Han | Deleted, as the leaderboard's Chinese normaliser does | Delete only one-word tags, as the English path and the angle-bracket rule do | None in the audit runs. |
| Latin diacritics in Han text | Kept | Stripped | Not measured. Keeping them is right for Tâi-lô and wrong for `café`. |
| Repetition loops | No cap on insertions | Report the loop count beside the score | Four looping utterances hold 21.4% of turbo's `zh-TW` errors. Without them the rate is 12.17% instead of 15.37% (audit). |
| References that normalise to nothing | Scored. Their insertions count and they add 0 to N. | Drop them | Not measured. |
| Hyphen between digits, as in `7-11` or `2-0` | WeText reads it as 减 | Read it by context as 到, 比 or a digit string | Not measured. |
| `-5度` against `零下五度` | Different | Equal | Not measured. |
| Units after digits, as in `10kg` or `1.5m` | WeText's mainland names (千克, 米) on both sides | Taiwan unit names (公斤, 公尺) | Inside the numeral bound above. |
| English normaliser | The leaderboard's, with typographic apostrophes repaired before contractions expand | The leaderboard's unchanged | Equal S/D/I/N on LibriSpeech. On the Taiwan English set twasr is 0.14 points lower for turbo (9.705% against 9.848%) and 0.13 for Breeze (10.119% against 10.250%). The 48 typographic apostrophes in its references become stray `s`, `re` and `ll` tokens in the leaderboard's path. |

## Metrics and result fields

| Language | Reference/task | Headline | Companion |
| --- | --- | --- | --- |
| `zh-TW` | Verbatim Mandarin ASR | Mixed-token CER (MER) | Script fidelity |
| `en` | Verbatim English ASR | Compound-aware WER | S/D/I counts |
| `nan-TW` | Mandarin rendering of Hokkien speech | Mixed-token CER | chrF and script fidelity |
| `hak-TW` | Mandarin rendering of Hakka speech | Mixed-token CER | chrF and script fidelity |

A Han character is one token; each maximal non-Han, non-space run is one token.
Thus an English word inside Han text contributes one token, not one per letter.
This follows the MER definition in Breeze ASR 25 §IV-E [R7], not Open ASR's pure
character tokenisation for Chinese. English uses whitespace tokens. All text is
case-insensitive and width-insensitive. Numerals remain Han characters, avoiding
a change to one token per numeric quantity.

Han alignment is unit-cost Levenshtein (`rapidfuzz`). English uses
`kaldialign==0.12.0`, `align(..., merge_compounds=True)`, as described below.
Every utterance records normalised strings, an auditable alignment, S/D/I, its
prediction status and the **original normalised reference token count N**. A
compound match can contain several space-separated words in an alignment cell;
it is not one reference word merely because it is one cell. The normalised
strings and the alignment are in folded Simplified form, for auditing a score.
Show users the stored reference and prediction text instead.

Summaries pool S/D/I/N within each `(language, reference_type)` group. The rate
is `(S+D+I)/N`, not the average utterance rate. Error rates **can exceed 1** with
insertions, and so can the bounds of `ci95`. When N is zero the rate is `null`;
insertions are still retained. Empty hypotheses incur deletions; references
normalising to empty are not silently dropped. No cross-language score is
computed. Summaries also record utterance and block counts and the normaliser
version.

A caller marks an utterance whose prediction is missing or failed with
`Utterance(prediction="missing")` or `"failed"`. Its hypothesis must be empty,
and every reference token counts as a deletion. Each summary counts
`missing_predictions` and `failed_predictions`, so a partial run shows non-zero
counts instead of passing for a full one.

`twasr score` builds these utterances from a run and the dataset. It joins by
id, takes the block from each segment's `source_video_id`, and leaves out the
segments that dataset review marks `"scored": false`. The join rules and the
two result files are in [the adapter contract](adapter-contract.md#score-a-run).

### Intervals

`ci95` is an **approximate** 95% interval for the pooled rate. It treats the
blocks (episodes) as the sample. With K blocks, block i having eᵢ errors and nᵢ
reference tokens, and pooled rate r = Σeᵢ / Σnᵢ, the standard error is the
linearised one for a ratio of sums:
se² = K/(K−1) · Σ(eᵢ − r·nᵢ)² / (Σnᵢ)². The interval is r·exp(±t·se/r), where t
is the 0.975 point of Student's t with K−1 degrees of freedom. On this log scale
it stays above zero, and its geometric centre is the pooled rate. It uses the
same block error counts as the headline rate, insertions included, and needs
no seed. `blocks` gives K beside every interval. `ci95` is `null` below
`MIN_CI_BLOCKS` = 6 blocks.

`scripts/simulate_ci_coverage.py` measures it. Synthetic episodes have 1,500 to
8,000 tokens and a rate that varies lognormally around 12% between episodes,
with coefficient of variation CV. In the "one bad episode" column each episode
is five times worse with probability 1/8. The paired columns draw a second
system whose rate in each episode is the first's times a lognormal ratio with
mean 0.75. The table gives the share of 4,000 trials in which the interval
contains the true rate. Run `uv run python scripts/simulate_ci_coverage.py` for
every row.

| Blocks | CV 0.25 | CV 0.5 | CV 1.0 | CV 0.25, one bad episode | Paired, CV 0.5 | Paired, CV 1.0 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 0.94 | 0.93 | 0.91 | 0.72 | 0.93 | 0.90 |
| 5 | 0.93 | 0.92 | 0.90 | 0.60 | 0.92 | 0.88 |
| 6 | 0.93 | 0.93 | 0.90 | 0.61 | 0.91 | 0.89 |
| 8 | 0.93 | 0.92 | 0.90 | 0.65 | 0.91 | 0.90 |
| 10 | 0.93 | 0.93 | 0.89 | 0.72 | 0.92 | 0.89 |
| 15 | 0.95 | 0.93 | 0.89 | 0.81 | 0.92 | 0.91 |
| 30 | 0.94 | 0.94 | 0.92 | 0.90 | 0.93 | 0.93 |

With two systems of equal rate, the paired interval excludes zero in 4% to 6%
of trials at every block count, and the sign-flip test below gives p ≤ 0.05 in
4% to 6% from 6 blocks. These match the re-audit's own simulation within 0.02.

The threshold follows a rule set before the run. It is the smallest block count
at which single and paired coverage reach 0.90 at CV 0.5, two equal systems are
told apart at most 7% of the time, and the sign-flip test can reach p ≤ 0.05.
Coverage meets the first two from 3 blocks. The sign-flip test cannot reach
0.05 below 6 blocks, because its smallest p-value at K blocks is 2/2^K, which is
0.0625 at 5. The threshold is therefore 6.

**Known failure.** No interval method covers when one episode is several times
worse than the rest. With one episode in eight five times worse, coverage is
0.60 to 0.72 at 3 to 10 blocks and about 0.90 only at 30. The Taiwan English
set was this case when the audit ran on dataset 0.1.0. One of its 8 episodes had
a rate of 43% for turbo and 45% for Breeze, against medians of 4.6% and 5.3%. The re-audit
traced this to captions that rewrite what was said. The audit does not name the
episode; it is inferred to be Sustainable Footprints, the one English programme
whose captions `dataset/README.md` ("What the references are") describes as
rewritten. Dataset 0.3.0 leaves that episode out of scoring whole, so English is
scored on 476 clips over 7 episodes; dataset 0.4.0 keeps it out and scores
English on 952 clips over 20 videos. Whether the known failure still bites has
not been measured on 0.3.0 or 0.4.0. Read the English interval as weaker than
95% until it is.

The audit's runs give real-shaped coverage. Each of 4,000 trials draws as many
episodes as the group has, with replacement, and the truth is the pooled rate
of all of them. For the equal-systems columns each episode's difference between
the two systems gets a random sign. The block counts are dataset 0.1.0's; on
dataset 0.3.0 `en` has 7 blocks, not 8, and the other three are unchanged. On
dataset 0.4.0, counting videos with scored clips, `zh-TW` has 21 blocks,
`nan-TW` 20, `hak-TW` 24 and `en` 20.

| Group (blocks) | turbo | Breeze | Paired | Equal systems, interval excludes 0 | Equal systems, sign-flip p ≤ 0.05 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `zh-TW` (10) | 0.85 | 0.82 | 0.88 | 0.04 | 0.05 |
| `nan-TW` (10) | 0.94 | 0.94 | 0.93 | 0.06 | 0.04 |
| `hak-TW` (9) | 0.83 | 0.95 | 0.75 | 0.11 | 0.05 |
| `en` (8) | 0.65 | 0.66 | 0.93 | 0.06 | 0.04 |

At 6 or 7 blocks drawn from the same episodes, coverage is within 0.02 of these
figures or higher. On these runs turbo's `zh-TW` rate is 15.27% [9.44, 24.70]
and its `en` rate is 9.70% [3.23, 29.12].

`compare(a, b)` compares two systems scored on the same utterances. For each
group it returns `difference`, which is A's pooled rate minus B's. Its `ci95` is
the same approximate interval on the linear scale, computed from each block's
difference in errors. Its `p_value` comes from an exact sign-flip test. Under
the null hypothesis that neither system is better, each block's difference is
as likely to be positive as negative. The test counts the 2^K ways to flip the
signs and reports the share whose sum is at least as far from zero as the one
observed. Both are `null` below 6 blocks.

Use `p_value` for a claim that one system is better, not two overlapping `ci95`
intervals. Prefer it to the paired interval too, which told equal systems apart
11% of the time on `hak-TW` above. On the audit's runs, turbo minus Breeze is
+4.59 points [+0.86, +8.31] with p = 0.002 on `zh-TW`, where turbo is worse in
all 10 episodes. It is +10.79 [+7.15, +14.43] with p = 0.002 on `nan-TW`,
+37.68 [+10.19, +65.17] with p = 0.008 on `hak-TW`, and −0.41 [−1.51, +0.68]
with p = 0.39 on `en`. With 8 to 10 episodes, the re-audit found that a
difference under about one point is not detectable.

### Script fidelity

`script_fidelity = traditional_chars / (traditional_chars + simplified_chars)`
uses raw hypotheses after width and tag cleanup, before script folding. It is
informational and does not change the headline. Shared characters provide no
evidence; zero evidence yields `null`. The character sets come from pinned
OpenCC 1.4.2 tables in `normalize/script_chars.json`, regenerated by
`scripts/build_script_tables.py`. OpenCC's base Traditional is not Taiwan's. It
prefers 羣 and 牀 where Taiwan writes 群 and 床. The Simplified-only characters
that `s2tw` leaves unchanged (峰 床 灶 痴 秘 粽 群) and 庄, 晒, 霉 and 祢, which
Taiwan broadcast subtitles use, are listed as `written_in_taiwan` and count for
neither script. Taiwan-Traditional text therefore scores 1.0 whenever it has a
Traditional-only character. On the audit's runs, Breeze-ASR-25 moves from 0.9952
to 0.9999 on `zh-TW`.

## English compounds and normalisation damage

**Decision:** match the leaderboard's scorer, not only its normaliser. The
verified pinned `normalizer/eval_utils.py::_align_pair` calls
`kaldialign.edit_distance(..., merge_compounds=True)` [R1]. Its job requirements
pin 0.12.0. We call the same package's alignment API so displayed edits and
summary counts agree. It merges adjacent tokens that concatenate exactly to
one token on the other side, in either direction. It is not dictionary lookup,
concatenating the entire sentence, or character error rate: `ab c` / `a bc`
remains an error. Tested matches include `to morrow` / `tomorrow`, `any one` /
`anyone`, and a three-word-to-one match. Reference word counts are not reduced.

The package's installed Python wrapper and behaviour were verified. The re-audit
read its C++ source, `extensions/kaldi_align.cpp` lines 227 to 252 at v0.12.0,
which merges as described. No independent reimplementation is claimed. The
unchanged vendored English normaliser remains at the Open ASR commit in [R1].

**Decision:** repair `5 o'clock` becoming `50 clock`. Applying a lossy rule to
both sides does not make it sound: the old normaliser also gives a *wrong*
`fifty clock` hypothesis zero errors. A wrapper canonicalises `o'clock`, curly
apostrophes, and spaced `o clock` to `oclock` before number parsing. It also
normalises typographic apostrophes before contraction expansion (`can’t` /
`can't`). Numeric minus signs are expanded before punctuation removal, so
`-3.5` and `−3.5` match `minus three point five` while remaining different from
`3.5`. NFKC handles full-width forms. Spoken zero in `five o one` remains
numeric; arbitrary `o` words are not rewritten. English retains the upstream
hesitation/contraction/number/spelling rules, with one repair: `mm` straight
after a number is millimetres, so `5 mm` keeps its unit while `um`, `hmm` and
`mm hmm` are still dropped. Model markup such as `<|en|>` is deleted, as the
upstream list already deletes `<|endoftext|>`. Other unknown upstream damage is
not presumed harmless.

Equality with the leaderboard holds on LibriSpeech, where S/D/I/N match
exactly. It does not hold on the Taiwan English set, where twasr is 0.13 to
0.14 points lower (see "Owner decisions"). The cause is the apostrophe repair.
Other small differences, each absent from the Taiwan references, are these.
`five mm` becomes `5`, while `5 mm` keeps its unit. A dialogue dash before a
number, as in `-10 years ago`, reads as a minus sign. A trailing `...` leaves a
`.` token, as on the leaderboard. Compound merging also forgives `the rapist`
against `therapist` and `to get her` against `together`.

## Han normalisation and number policy

The same policy applies to `zh-TW`, `nan-TW`, and `hak-TW` because the present
references in all three are Mandarin text. It is **not** a normaliser validated
for future verbatim Hokkien or Hakka orthography.

The wrapper splits vulgar fractions before NFKC, spells out operators between
digits, removes whitespace adjacent to Han, applies OpenCC `tw2t` for Taiwan
orthographic variants, resolves the bounded numeric cases below, then calls the
unchanged Open ASR `ChineseTextNormalizer`. That upstream pipeline applies
`t2s`, lowercasing, tag removal, number TN via **wetext 0.1.8**, and
punctuation/symbol removal. A final numeric-context pass folds reading variants
and removes residual whitespace beside Han. No vendored `_openasr/` file is
changed.
Unicode mathematical minus (`−`) is mapped to the numeric hyphen-minus before
TN, so negative quantities cannot silently become positive. A hyphen between a
Latin letter and a digit joins a name to its number, so it becomes a space
instead of WeText's minus sign 负. `COVID-19` and `COVID 19` both give
`covid十九`. Anywhere else before a digit the hyphen stays a minus sign, so
`-5度` and `氣溫-5度` still differ from `5度`.

| Case | Version 1.1 rule and synthetic example | Why / boundary |
| --- | --- | --- |
| Short years / ROC years | `114年`, `一百一十四年`, `一一四年`, `幺幺四年` → `一百一十四年` | Recognise the year suffix; keep 民國/西元 text. Never convert calendars or equate different year values. |
| Approximate counts | `兩三年`, `三四年`, `三五年` stay as written | Two adjacent ascending Han digits before 年, 三五, and any run with 兩 are a rough count, not the year 23, 34 or 35. `兩三年` equals `二三年`. |
| Four-digit years | `2026年`, `二千零二十六年` → `二零二六年` | Explicit, unambiguous forms only; decimal-year boundaries protected. |
| Ordinary integers | `110` → `一百一十`; `24個` → `二十四个` | Do not guess a telephone reading from a short bare quantity. |
| Grouping | `1,000` → `一千`, `12,345元` → `一万二千三百四十五元` | Remove commas only in well-formed three-digit groups. |
| Decimal quantities | `1000.05` → `一千点零五`; `3.5年` → `三点五年` | A bare dotted number is a decimal, not an inferred year/month. Decimal precision is retained. Explicit slash dates remain WeText's responsibility. |
| Percentages | `3.5%` / `百分之三點五` | Preserve 百分之; 3.5%, 35%, and 3.5 stay different. |
| Dates, fractions, times, units, ranges | `2026/12/25`, `1/2`, `2:30`, `50kg`, `2-3個` use WeText's structured rules | Preserve their numeric boundaries before TN. This is not arbitrary unit conversion or fraction reduction. |
| Phone/identifier forms | `0900123456`, `02-23456789`, digits after 電話, 編號, 代碼 or 郵編, and 7 or more digits after 手機 use digitwise Han; leading-zero strings retain zeros | These are identifiers, not quantities. `00114` remains different from `114`. A classifier or unit after the digits makes them a quantity, so `手機20支` and `電話10通` read as numbers. Regional/other phone formats are not universally inferred, and Taiwan's 郵遞區號 is not a keyword. |
| Operators between digits | `3+5=8` → `三加五等于八`; `<`, `>`, `=`, `×`, `÷`, `+`, `≤` and `≥` between digits are spelled out as WeText reads them | Without this the number rules turn `3<5` and `3>5` into `三五`. A hyphen between digits stays WeText's (see "Open"). Operators beside letters are still dropped, so `a<b` equals `a>b`, and `3x5` is not read as 三乘五, because model names use `x`. |
| 二 / 兩 | Fold 兩 to 二 everywhere, so `兩個` / `二個`, `兩千` / `二千` and `2種` / `兩種` match | A rule keyed on the next character fires on one side when the two sides follow 兩 with different characters, so one substitution costs two. The global fold also equates 兩岸 with 二岸 and 兩手 with 二手. See "Open". |
| 幺 / 一 | Fold in numeric digit runs and recognised years | `幺蛾子` stays distinct from `一蛾子`. |
| Ambiguous shorthand | Leave `三百五` distinct from both `三百零五` and `三百五十`; do not read `二三個` or `二三年` as 23 | Audio or annotated alternatives are needed to settle these readings. |

This is a **judgment**, informed by context-sensitive numeric pipelines [R2–R5],
not a published universal Taiwan number standard. We choose deterministic,
symmetric canonical Han forms over unconstrained Chinese ITN or
hypothesis-dependent alternatives. The latter have NIST GLM precedent [R4], but
require a declared alternative grammar and denominator policy. Broad ITN can
reinterpret lexical text and identifiers. The tests include both equivalences
and deliberately different values, signs, percentages, leading zeros and words.

Limits remain: colloquial/financial numerals, unusual phone layouts, malformed
numeric punctuation and ambiguous date notation are not exhaustively covered.
WeText still chooses readings for structured expressions. Some number readings
are wrong and are not fixed in this version. Each costs a correct hypothesis
written in Han numerals one or more errors. The counts are occurrences the
re-audit found in the audit's references and in the two models' hypotheses.
Rows overlap.

| Misreading | Synthetic example | References | Hypotheses (turbo, Breeze) |
| --- | --- | --- | --- |
| Names said digit by digit read as cardinals | `打110` gives 打一百一十, not 打一一零. Also 119, 101, 228, 921 and `A380`. | 2 `hak-TW` | 1 and 2, all `hak-TW` |
| Identifiers without a keyword read as cardinals | ID card, plate, account and extension numbers | Not counted | Not counted |
| Phone layouts | `(02)2345-6789`, `02 2345 6789`, `0912 345 678`, `+886-912-345-678` | 0 | 0 |
| Currency | `NT$100` gives nt一百美元, and `$100` reads as US dollars | 0 | 0 |
| Mainland unit names | `10kg`, `50cm` and `5m` give 千克, 厘米 and 米, not 公斤, 公分 and 公尺 | 0 | 5 and 4 |
| Latin letter after a digit read as a unit | `3M口罩` gives 三米口罩, `iPhone 5s` gives iphone五秒 | 0 | 5 and 3 |
| Times | `2:30` gives 二点三十分, not 兩點半. `11點02分` loses its zero. | 3 `zh-TW` with a leading-zero minute | 1 and 0 |
| Bare years | `2026世足賽` gives 二千零二十六, not 二零二六. `114學年度` is a cardinal. | 7 | 8 and 4 |
| Year ranges and hyphens | `2025到2026年` reads the first year as a cardinal. `100-200年` and `7-11` read the hyphen as 减. `10-20%` gives garbage. | 0 | 4 and 3 |
| `○` (U+25CB) as zero | `二○二六年` drops it | 0 | 0 |
| Simplified 么 | `tw2t` turns a bare 么 into 幺 outside the phrases OpenCC knows, so `干么` does not match `幹麼` | 0 of 364 麼 | 0 |

The re-audit puts the whole class at about 0.02 points at most on the audit's
runs. Do not claim that all numerically equal expressions are the same spoken
words. New rules require counterexamples and a new scoring version if they
change output.

## Script, variants, fillers and editorial material

**The owner decided that the headline folds script.** Open ASR explicitly uses
`t2s` [R1]. SpeechIO exposes that option and recommends it in comments for
Traditional hypotheses; its checked-in command does **not** unconditionally pass
it [R2]. OpenCC's many-to-one fold loses genuine Traditional distinctions. There
is no vocabulary-rewriting `s2twp` or `tw2sp` step, so 軟體 and 软件 stay
different, and so do Mandarin synonyms such as 視頻 and 影片.

**Some Taiwan spellings need more than `t2s`.** `t2s` handles 台/臺 and 裡/裏 but
leaves 牠, 妳, 祂 and 甚麼 alone, so a Simplified transcript that writes 它, 你,
他 and 什么 lost points. OpenCC `tw2t` runs first and maps Taiwan variants such
as 簷 and 藉 to the forms `t2s` knows [R6]. After `t2s`, both sides pass through
`SPELLINGS_AFTER_T2S` in `src/twasr/normalize/han.py`:

| Folded | To | Why |
| --- | --- | --- |
| 牠 妳 祂 祢 | 它 你 他 你 | Taiwan writes these pronouns apart for animals, women and deities. Simplified converters write 牠 and 妳 as 它 and 你. The deity forms fold by the owner's decision, although `zhconv` keeps them. `t2s` writes the rare 禰 as 祢, so 禰 also folds to 你. |
| 甚么 | 什么 | 甚麼 after `t2s` |
| 揹 甦 砲 暱 銲 瞇 | 背 苏 炮 昵 焊 眯 | Taiwan forms of the same words |
| 着 | 著 | Taiwan writes 著 for both. `tw2t` separates them only inside phrases it knows, such as 看著, so 揹著 and 讀著書 still cost a Simplified transcript an error. As a cost, a misspelt 着作 now matches 著作. |

The table is part of `twasr-norm-1.1`. Add a pair only when it is one word
written two ways. On the audit's real references rewritten to Simplified, OpenCC
`tw2s` transcripts now score 0 errors in all three Han languages. `zhconv`
transcripts score 0.07% to 0.09%, from vocabulary rewrites (公尺 to 米, 軟體 to
软件), the open word-variant question (部份, 規畫, 姊姊) and converter mistakes.
Before this table they scored 0.33% to 0.35%, mostly 牠 and 妳.

**Retain fillers and particles in Han text.** Open ASR removes no Han fillers;
SpeechIO removes 呃/啊; WeTextProcessing has configurable interjection removal.
These disagree [R1–R3]. Version 1.0 deleted 呃/嗯/唔 and six Latin hesitations
from Han text. Version 1.1 removes that deletion: in particular 唔 can carry
meaning, and `mm` can denote a unit. All of 啊 喔 欸 吧 啦 囉 耶 remain. Caption
omissions are a reference-quality issue; counts showing no printed filler do
not establish that the audio contains none. English retains its established
upstream hesitation policy, apart from the `mm` repair above.

**Editorial parentheses remain a dataset-building concern.** The Han scorer
keeps parenthesised words while stripping the parentheses, and inherits the
upstream removal of square-bracket spans. Angle brackets are narrower than
upstream. Only model markup (`<|zh|>`) and one-word tags (`<unk>`, `<spk:1>`) are
deleted. Other text inside `<…>` is scored, and a reference such as
`溫度<30度而且>20度` keeps its numbers. A hypothesis can still hide one Latin
word per tag, because `<word>` reads as a tag. `你好<a><b><c>` costs nothing
against `你好`. The scorer
cannot infer which words were spoken. Do not expand blanket deletion to more
bracket forms: legitimate content can be bracketed, and deleting hypothesis
spans can hide hallucinations.
The aggregate audit counts raw cached cues separately from final cleaned
references. No broadcaster text is included in this document or audit output.

## Why CER plus chrF remains, and what it cannot establish

For `nan-TW`/`hak-TW`, retain pooled mixed CER and sacreBLEU `CHRF()` on the same
normalised strings (`nc:6|nw:0|space:no|eff:yes`, beta 2, score divided by 100).
chrF is a character n-gram precision/recall measure, **not semantic scoring**.
It rewards surface overlap, including partial overlap, but cannot validate
paraphrases, negation, mistranslation or factual correctness. The benchmark
does not silently translate model hypotheses.

These settings come from European-language machine translation. Popović (2015)
chose character 6-grams on WMT12 to WMT14 data and compared β = 1 with β = 3 on
WMT14 only [R11]. Popović (2017) found β = 2 and β = 3 comparable, chose 2, and
defined chrF++, which adds word unigrams and bigrams. It left open whether
chrF+ or chrF++ is better [R12]. No study tuning them for Chinese was found. The Hokkien
translation work in `docs/research/03-methodology.md` reports BLEU and chrF++,
not chrF [R13], so its figures are on a different scale. `tests/test_chrf.py`
pins twasr's value to one computed with sacreBLEU directly.

Breeze Taigi uses Mandarin-reference CER and explicitly discusses reference
mismatch [R8]. FSR-2020 distinguishes Mandarin translation from Hokkien-script
transcription; FSR-2023's Hakka CER/SER tracks use actual Hakka references [R9].
These support honest task labels, not claims of verbatim ASR accuracy for TV
Mandarin renderings. Even a good recogniser/translator can disagree with one
subtitle's wording, omission or compression; zero error is not a reliable
expectation for every correct output. Human-verified references, multiple
accepted Mandarin renderings, or separate verbatim tracks require owner work
outside this scoring change. Groups remain separated by `reference_type`.

## Evidence checked for this revision

“Verified” below means source text inspected in this session, locally or through
the web tool. A paper/model name alone is not evidence for a specific rule.
Direct shell networking was unavailable. Live `main`/`master` sources without a
resolved commit are explicitly weaker provenance than the pinned local copies.

| Key | Source and verified behaviour | Provenance |
| --- | --- | --- |
| R1 | [Open ASR `eval_utils.py`](https://github.com/huggingface/open_asr_leaderboard/blob/8a1fd3247ede149d1bfa38a9b03b1e5293c9d34f/normalizer/eval_utils.py), `normalizer/chinese_normalizer.py`, `normalizer/normalizer.py`, `requirements/requirements_jobs.txt`: compound alignment, Chinese TN, English inheritance | Local source at commit `8a1fd3247ede149d1bfa38a9b03b1e5293c9d34f`; vendored normalisers inspected; installed [kaldialign 0.12.0](https://pypi.org/project/kaldialign/0.12.0/) wrapper read and run. The re-audit read the C++ merge in `extensions/kaldi_align.cpp`, lines 227 to 252. |
| R2 | [SpeechIO `utils/textnorm_zh.py`](https://github.com/SpeechColab/Leaderboard/blob/678f55a708bb759ec3d0dacb5eefe4a57b9d05d4/utils/textnorm_zh.py) and [`benchmark.sh`](https://github.com/SpeechColab/Leaderboard/blob/678f55a708bb759ec3d0dacb5eefe4a57b9d05d4/utils/benchmark.sh): separate cardinal/date/telephone/percentage rules, configurable script folding, 呃/啊 deletion | Cached files' Git blob hashes matched cached tree for commit `678f55a708bb759ec3d0dacb5eefe4a57b9d05d4`. Synthetic probes: 114年→一百一十四年, but bare 1,000 loses zeros. It is not a drop-in fix. |
| R3 | [WeTextProcessing Chinese TN](https://github.com/wenet-e2e/WeTextProcessing/blob/master/tn/chinese/normalizer.py) and [ITN cardinal](https://github.com/wenet-e2e/WeTextProcessing/blob/master/itn/chinese/rules/cardinal.py): weighted context rules; TN defaults remove interjections/erhua and fold script; ITN is separate | `master` source read, commit unresolved. Pinned **wetext 0.1.8** Python runtime and outputs inspected locally; its compiled graphs are not equated with current upstream defaults. |
| R4 | [NIST SCTK GLM specification](https://github.com/usnistgov/SCTK/blob/master/doc/GLMRules.txt): declared context-free/context-sensitive substitutions and alternatives, not universal number equality | Document read; commit unresolved. Bundled Mandarin `ma970904.glm` contents inaccessible. |
| R5 | [FunASR `funasr/metrics/wer.py`](https://github.com/modelscope/FunASR/blob/main/funasr/metrics/wer.py): lowercase/plain edit distance, Chinese character splitting, no number normalisation in this metric file | Actual `main` source read; commit unresolved. Separate FunTextProcessing TN/ITN utilities do not prove the metric accepts numeric alternatives. |
| R6 | [OpenCC](https://github.com/BYVoid/OpenCC): `tw2t.json`, `t2s.json`, `TWVariantsRevPhrases`, `TWVariantsRev`, `TSCharacters`, `STCharacters` | Installed opencc **1.4.2** configs inspected and contextual conversions run. Package pin, not a resolved upstream Git commit. |
| R7 | [Breeze ASR 25 §IV-E](https://arxiv.org/html/2506.11130v1#S4.SS5): MER combines Mandarin characters and English words | Paper read; no detailed ROC-year policy specified. |
| R8 | [Breeze Taigi §§3.3–3.5](https://arxiv.org/html/2603.19259v1): Mandarin-reference CER; numbers, punctuation and English case need normalisation | Paper read; complete number algorithm unspecified. Its translation of some systems' outputs is not added to this scorer. |
| R9 | [FSR-2020 participant paper](https://aclanthology.org/2021.ijclclp-1.3/) and [FSR-2023 official rules](https://sites.google.com/nycu.edu.tw/fsw/home/challenge-2023): translation/transcription tracks, Hakka CER/SER and synonymous-character preprocessing | Paper/rules read; FSR-2023 core scoring Python and exact equivalence table inaccessible. |
| R10 | [Taiwan Tongues `evaluate_asr.py`](https://github.com/adi-gov-tw/Taiwan-Tongues-ASR-CE/blob/main/evaluate_asr.py): phrase replacements → `s2tw` → `cn2an` → punctuation/width/case on hypotheses; raw references passed to comparator; mean per-file CER | Source read (cached and web), commit unresolved; comparator internals not inspected. Contrary to the older research note, evaluation code does exist even though the model card omits a benchmark protocol. Its asymmetric preprocessing is not copied. The re-audit found that its `cer.py` normalises both sides and folds 她 and 它 to 他, 得 to 的 and 臺 to 台. |
| R11 | [Popović 2015, chrF](https://aclanthology.org/W15-3049/): character n-gram F-score, 6-grams chosen on WMT12 to WMT14 data, β = 1 and β = 3 compared on WMT14 only | Paper read. The implementation is installed sacreBLEU, pinned to 2.6.0 by `uv.lock`; `pyproject.toml` allows any 2.x from 2.4. |
| R12 | [Popović 2017, chrF++](https://aclanthology.org/W17-4770/): finds β = 2 and β = 3 comparable and chooses 2; adds word unigrams and bigrams; leaves open whether chrF+ or chrF++ is better | Paper read. |
| R13 | [Lu et al. 2024](https://arxiv.org/abs/2403.12024), Taiwanese Hokkien translation across four writing systems: reports BLEU and chrF++ | Paper read. |

## Reproducing the measurements

`tests/test_han_numbers.py` and `tests/test_english_scoring.py` use invented
sentences, including must-match and must-differ pairs. `scripts/check_scoring_rules.py`
compares exact version-1.0 rules and version 1.1, emitting only aggregate counts,
input hashes and provenance. `scripts/check_english_wer.py` additionally checks
S/D/I/N against the pinned Open ASR scorer; `scripts/check_chinese_cer.py` reports
the deliberate differences from its pure Chinese CER without printing text.
`scripts/audit_scoring_patterns.py DATA_DIR` audits completed metadata; explicit
`--cached-cues` audits provisional subtitle caches when metadata is unavailable.
Pattern incidence is **not** a measured model-score change.
`scripts/simulate_ci_coverage.py` reproduces the interval coverage table, and
`tests/test_script_fold.py` holds the Simplified transcripts that must score 0.

### Measured score changes (local stored hypotheses)

| Corpus | Coverage | 1.0 errors/N | 1.1 errors/N | 1.0 → 1.1 | Change |
| --- | --- | --- | --- | --- | --- |
| Whisper-large-v3-labelled LibriSpeech test-clean manifest | 2,620 rows, 53,000 words | 1,048/53,000 | 848/53,000 | 1.977358% → 1.600000% WER | −0.377358 percentage points |
| Whisper-large-v3-labelled FLEURS Mandarin manifest | 945 rows | 1,343/34,116 | 1,333/34,113 | 3.936569% → 3.907601% mixed CER | −0.028968 percentage points |

These are **measured rescoring results**, not newly run recognition or reproduced
published model claims. Model identity comes from the manifest filenames;
model and dataset revisions are unavailable. All rows present were scored,
but expected split IDs cannot be independently checked. Input SHA256 values,
stable-read checks and dependency versions are saved in
[`scripts/scoring-rule-measurements.json`](../scripts/scoring-rule-measurements.json).
The LibriSpeech hash is
`ecfe433bd9ac37dfed92d280edf196aca9ce8a279a2c9ca0e22f5f9971038e39`;
FLEURS is `d41844c07b515f887ffb230d34f98ed2cc45e799bc760d759a50bb509643128a`.

The English reduction is exactly the 200 compound errors, matching the pinned
leaderboard scorer's S/D/I/N. Wrapper corrections change six reference strings
and six hypotheses but have zero net WER effect here. The FLEURS reduction is
from the Han number/variant changes; retaining fillers contributes zero net
change on this manifest. Normalisation changes the reference denominator too,
so an error-count reduction alone is not the rate delta. This does **not**
verify the published 1.56% figure or a score on the Taiwan benchmark.

Measured synthetic examples isolate behaviours without copying broadcaster text:

| Example | 1.0 errors/N → 1.1 errors/N |
| --- | --- |
| `come tomorrow` / `come to morrow` | 2/2 → 0/2 |
| Correct `meet at 5 o'clock` / `meet at five oclock` | 2/4 → 0/4 |
| Wrong `5 o'clock` / `50 clock` | 0/2 → 2/2 |
| `民國114年` / `民國一百一十四年` | 4/6 → 0/8 |
| `1,000` / `一千` | 3/4 → 0/2 |
| `兩個` / `二個` | 1/2 → 0/2 |
| Omitted `唔`: `我唔去` / `我去` | 0/2 → 1/3 |

### Pattern incidence in actual Taiwan references

All four metadata files became available during this run. The final audit at
**2026-12-25 13:53:43 UTC** read each file once, verified that it did not change
during the read, and recorded its byte size and SHA256. These are the available
built references, not a claim of human verification or a frozen dataset release.
There are 715 Mandarin and 513 English `verbatim` rows, and 300 Hokkien plus
460 Hakka `mandarin_rendering` rows. Those 1,988 rows are dataset 0.1.0, the
state of 2026-12-25. Version 0.2.0 re-cut the same audio into 2,183 segments and
0.3.0 holds 2,179, so the incidence counts below are not per-segment counts of
dataset 0.3.0 (see `dataset/README.md`).

Counts below are occurrences, not errors; categories overlap. The artifact also
contains affected-utterance counts and provenance:
[`scripts/scoring-pattern-counts.json`](../scripts/scoring-pattern-counts.json).
No subtitle text is stored in it. The earlier
[`cached-cue snapshot`](../scripts/scoring-cue-pattern-counts.json) is explicitly
labelled as provisional source material and is not substituted for these counts.

| Pattern occurrences | zh-TW | nan-TW | hak-TW | en |
| --- | ---: | ---: | ---: | ---: |
| Utterances | 715 | 300 | 460 | 513 |
| Explicit ROC years | 0 | 0 | 3 | 0 |
| Two/three-digit years | 2 | 18 | 17 | 0 |
| Western-year candidates | 32 | 42 | 33 | 70 |
| Digit runs | 191 | 193 | 271 | 239 |
| Digit runs ≥3 digits | 62 | 75 | 99 | 100 |
| Percentages | 11 | 12 | 16 | 16 |
| Decimals | 20 | 5 | 7 | 11 |
| Thousands separators | 2 | 0 | 9 | 11 |
| Date candidates | 5 | 6 | 17 | 2 |
| Ordinals | 63 | 36 | 46 | 0 |
| Digit + measure/classifier | 15 | 21 | 48 | 0 |
| Latin words in Han text | 73 | 18 | 18 | 0 |
| Full-width characters | 11 | 0 | 0 | 0 |
| Editorial bracket spans | 0 | 0 | 0 | 0 |
| `o'clock` | 0 | 0 | 0 | 0 |
| 兩 / 二 | 53 / 39 | 21 / 22 | 47 / 25 | 0 / 0 |
| 幺 / 一 | 0 / 757 | 0 / 413 | 0 / 475 | 0 / 0 |
| 台 / 臺 | 56 / 0 | 89 / 0 | 19 / 152 | 0 / 0 |
| 裡 / 裏 | 160 / 0 | 141 / 1 | 89 / 0 | 0 / 0 |
| 著 / 着 | 56 / 0 | 26 / 0 | 52 / 0 | 0 / 0 |
| 呃 / 嗯 / 唔 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 啊 / 喔 / 欸 | 12 / 9 / 0 | 16 / 9 / 0 | 12 / 2 / 0 | 0 / 0 / 0 |
| 吧 / 啦 / 囉 / 耶 | 8 / 1 / 8 / 0 | 4 / 27 / 1 / 0 | 5 / 5 / 0 / 0 | 0 / 0 / 0 / 0 |

**Judgment from measured incidence:** numeric forms and script/variant choices
have the broadest exposure. Digit patterns occur in 86 Mandarin, 91 Hokkien,
105 Hakka and 123 English utterances (see the artifact for exact categories).
Latin-token policy matters more than width in the Han tracks. No minimal-list
fillers appear in the references, while meaningful particles do. Editorial
brackets occurred in the cached source cues but are absent from built references,
consistent with the builder's cleanup policy.

These counts rank investigation priority, **not maximum score movement**.
When this table was written no Taiwan predictions were available. The audit's
two runs are the first. The effects measured on them are in "Owner decisions"
and below. Missing printed fillers do not establish that the audio contains no
hesitations.

### Changes from the audit fixes

The audit fixes leave both stored-hypothesis measurements unchanged.
LibriSpeech test-clean stays at 1.600000% WER, with S/D/I/N of 612/163/73/53,000
equal to the pinned leaderboard scorer's. FLEURS Mandarin stays at 3.907601%
mixed CER (1,333/34,113). On FLEURS, the count of Simplified-only characters
falls from 9,325 to 9,261 because 群, 床 and their like now count for neither
script. `scripts/check_chinese_cer.py` also attributes 40 more hypotheses and 37
more references to "numeric or Taiwan-variant normalisation". The added rows
contain 着, which both sides now fold to 著. 40 FLEURS utterances contain it.

On the audit's runs, the fixes lower turbo's rate by 0.09 points on `zh-TW`,
0.12 on `nan-TW` and 0.07 on `hak-TW`, and Breeze-ASR-25's by 0.07, 0.16 and
0.13. English is unchanged for both. With the spelling table switched off, the
change disappears except for one insertion on Breeze-ASR-25's `nan-TW`.

### Changes from the re-audit fixes

The re-audit fixes leave LibriSpeech test-clean at 612/163/73/53,000 and FLEURS
Mandarin at 1,333/34,113. On FLEURS the 兩 fold now changes 105 normalised
references and 105 hypotheses instead of 78 each, with no change in errors.

On the audit's runs, rates in percent:

| Group | Before | After | Errors | N | Cause |
| --- | ---: | ---: | ---: | ---: | --- |
| turbo `zh-TW` | 15.273 | 15.269 | −2 | −1 | 兩 fold in 2 utterances; one approximate count kept as written |
| turbo `nan-TW` | 51.034 | 51.019 | −4 | 0 | 兩 fold in 4 utterances |
| turbo `hak-TW` | 92.949 | 92.940 | −4 | −1 | 兩 fold −5 in 5 utterances; approximate counts +1 in 2 |
| turbo `en` | 9.705 | 9.705 | 0 | 0 | |
| Breeze `zh-TW` | 10.684 | 10.682 | −1 | −1 | 兩 fold in 1 utterance; one approximate count kept as written |
| Breeze `nan-TW` | 40.245 | 40.230 | −4 | 0 | 兩 fold in 4 utterances |
| Breeze `hak-TW` | 55.279 | 55.260 | −7 | −1 | 兩 fold in 6 utterances; one approximate count kept as written |
| Breeze `en` | 10.119 | 10.119 | 0 | 0 | |

The operator rule and the 手機 and 電話 quantity rule change nothing on these
runs. Each cause was measured by adding the changes one at a time. The intervals
widen by 18% to 72%, for example turbo's `zh-TW` from [10.40, 22.91] to
[9.44, 24.70] and its `en` from [4.22, 19.58] to [3.23, 29.12].
