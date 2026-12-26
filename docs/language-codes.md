# Language codes: what each model is sent and what it changes

The benchmark has four languages (`zh-TW`, `nan-TW`, `hak-TW`, `en`). Most models have no code for Taigi or Hakka, and a wrong or missing code can change a score by tens of points or by nothing at all. This page records what every reference model is sent, what we measured when we varied it, and the rules that follow.

Figures here come from two dataset states, and every one of them says which. **Dataset 0.2.0** is the preview dataset of 2026-12-26: 2,183 clips, 712 / 308 / 321 / 546 scored clips for zh-TW / nan-TW / hak-TW / en. **Dataset 0.3.0**, built later the same day, has 2,179 clips and 712 / 308 / 321 / 476 scored. A rate on one state is not comparable with a rate on the other, so never read a 0.2.0 figure here as a 0.3.0 result. Normaliser `twasr-norm-1.1` throughout, unless a line says inferred. References are broadcaster captions that no person has checked. Taigi and Hakka references are Mandarin renderings, so those scores are not plain transcription accuracy. These are preview runs. Intervals are paired 95% intervals over episodes from `twasr compare`. The evidence tables are in two pull requests, `fix(baselines): run Taiwan Tongues as its vendor intends` and `fix(baselines): record how Breeze-ASR-26 handles English`. They are kept in a private archive with the rest of the work done before the public repository. The per-model facts are in `adapters/models/*.toml`, which stays the source of truth for what is sent.

## Summary

| Finding | Size of the effect | Dataset |
| --- | --- | --- |
| Taiwan Tongues has no `nan` or `hak` code. Sending `zh` or nothing gives the same text. | 0.00 points on Taigi and Hakka; the outputs were identical on 2,182 of 2,183 clips of 0.2.0 | 0.3.0 for the points, 0.2.0 for the clip count |
| Taiwan Tongues on English, `zh` (vendor) against `en` (ours) | 0.59 points, interval −0.47 to +1.65: no measurable difference | 0.2.0 |
| Breeze-ASR-26 on English: `en`, `zh` or nothing | 97.2%, 100.6%, 102.4% WER: no setting makes it write English | 0.3.0 |
| Breeze-ASR-25 on English: `en` or `zh` | 6.75% against 6.79% (60 clips): the code does not matter | 0.2.0 |
| Whisper large-v2 on English sent `zh` | 8.96% becomes 97.59% (60 clips): it translates into Mandarin | 0.2.0 |
| Leaving the language open on a Whisper fine-tune | Detection can pick unrelated languages (Breeze-ASR-26: `zh` on only 31 of 60 Mandarin clips) | 0.2.0 |
| Commercial APIs: the code decides the script | Without a Taiwan code, Traditional share falls to 0.84 (OpenAI) and 0.41 (Gemini) on a 20-clip smoke set | 0.2.0 smoke set |

The language code is therefore part of the system under test. It is recorded per run in `run.json` (`language_map`, `uses_language_hint`), and `twasr compare` refuses to pair runs silently when it differs.

## What each model is sent

`support` is what the model's own documentation claims, not what we measured.

| Model | zh-TW | nan-TW | hak-TW | en |
| --- | --- | --- | --- | --- |
| blackbear-asr | `zh` | `nan` | `hak` (experimental) | `en` (unsupported) |
| taiwan-tongues-asr-ce | `zh` | `zh` | `zh` | `en` |
| breeze-asr-25 | `zh` | `zh` (unsupported) | `zh` (unsupported) | `en` |
| breeze-asr-26 | `zh` | `zh` | `zh` (unsupported) | `en` (unsupported) |
| whisper-large-v2, -v3, -v3-turbo | `zh` | `zh` (unsupported) | `zh` (unsupported) | `en` |
| nutn-taiwanese-v0-5 | `zh` (unsupported) | `zh` | `zh` (unsupported) | `en` (unsupported) |
| nutn-hakka-v0-2-6 | `zh` (unsupported) | `zh` (unsupported) | `zh` | `en` (unsupported) |
| qwen3-asr-1-7b, -0-6b | `Chinese` | `Chinese` | `Chinese` (unsupported) | `English` |
| firered-asr2-aed, -llm | none (the model takes no language) | none | none (unsupported) | none |
| fun-asr-nano-2512 | `zh` | `zh` | `zh` | `en` |
| mimo-v2-5-asr | `<chinese>` | `<chinese>` | `<chinese>` (unsupported) | `<english>` |
| cohere-transcribe-2-0 | `zh` | `zh` (unsupported) | `zh` (unsupported) | `en` |
| nemotron-3-5-asr-streaming-0-6b | `zh-CN` | `zh-CN` (unsupported) | `zh-CN` (unsupported) | `en-US` |
| gpt-transcribe (API) | `zh-tw` | `zh-tw` (unsupported) | `zh-tw` (unsupported) | `en` |
| gemini-transcribe-1 (API) | `cmn-Hant-TW` | `cmn-Hant-TW` (unsupported) | `cmn-Hant-TW` (unsupported) | `en-US` |
| scribe-v3 (API) | `zho` | `zho` (unsupported) | `zho` (unsupported) | `eng` |

BlackBear is the only reference model with its own Taigi and Hakka settings. Every other model gets its Mandarin setting for Taigi and Hakka, because the references for those languages are Mandarin renderings and Mandarin text is the output the task asks for.

A consequence for reading the board: Qwen3-ASR, FireRedASR2 and MiMo, given Taigi audio, tend to write Taigi itself in Simplified characters, not a Mandarin rendering (observed on smoke clips). They lose points for wording as well as for recognition errors, so a high Taigi error rate for them does not mean they cannot follow the speech.

## Taiwan Tongues ASR CE

**Question.** The vendor README lists `--language` codes `zh`, `en`, `nan`, `hak`. Our adapter sends `zh` for Taigi and Hakka. Did we withhold the model's language?

**Answer.** No.

- The `--language` line is in the README's training section and is an option of the training script `train_asr.py`.
- The released vocabulary holds only Whisper's 99 stock language tokens. faster-whisper and transformers both raise `ValueError` for `nan` and `hak`.
- Every vendor inference path (`evaluate_asr.py`, the file API, the streaming API) sends `zh`. In the vendor's [issue 8](https://github.com/adi-gov-tw/Taiwan-Tongues-ASR-CE/issues/8) the maintainers say Taigi has no code and to send no language.
- With no language sent, the model detects `zh` on 732 of 732 Mandarin, 371 of 371 Taigi, 496 of 497 Hakka and 579 of 583 English clips of dataset 0.2.0. That training used the `zh` prefix for all data is inferred from this, not confirmed by the vendor.

**Full passes on dataset 0.3.0** (error rate %, and reference minus experiment in points with its interval; positive means fewer errors). Rates from each run's `summary.public.json`, differences and intervals from `twasr compare` over the 0.3.0 scored runs:

| Run | zh-TW CER | nan-TW CER | hak-TW CER | en WER |
| --- | --- | --- | --- | --- |
| `taiwan-tongues-asr-ce` (reference) | 20.60 | 59.39 | 65.23 | 9.03 |
| `-autodetect-nan-hak` (no language for Taigi, Hakka) | 20.60 (0.00) | 59.39 (0.00) | 65.23 (0.00) | 9.03 (0.00) |
| `-api` (vendor file API: `zh` for all, no previous-text conditioning, loop cleanup) | 20.36 (+0.24; −0.06 to +0.54) | 58.57 (+0.82; −0.15 to +1.79) | 63.37 (+1.86; +0.81 to +2.92) | 7.99 (+1.04; −0.47 to +2.55) |
| `-notimestamps` (settings from the vendor's [issue 25](https://github.com/adi-gov-tw/Taiwan-Tongues-ASR-CE/issues/25)) | 19.95 (+0.65; −0.24 to +1.54) | 58.19 (+1.20; −0.54 to +2.95) | 62.20 (+3.03; +0.32 to +5.75) | 7.42 (+1.61; −0.10 to +3.31) |

Sending `zh` for English instead of `en` was run on dataset 0.2.0 only: 10.98 WER against the reference's 11.57 over that state's 546 scored English clips (+0.59; −0.47 to +1.65). No 0.3.0 run of that variant exists, so it is not in the table.

- The language setting itself changes nothing. On dataset 0.3.0 the autodetect run's rate equals the reference's in all four languages; on 0.2.0 the two outputs were identical on 2,182 of 2,183 clips. The one exception is a Hakka clip the dataset review flags, where detection chose `ja`.
- The gains of the API and no-timestamp runs are not a language effect. They are mostly insertions removed from the few clips where the output runs away into repeated text. On dataset 0.2.0, the 2% of clips with the most insertions in the reference run account for 1.3 (zh-TW), 2.4 (nan-TW), 3.1 (hak-TW) and 1.4 (en) points.
- On English, `zh` in place of `en` moves individual clips both ways (97 improve, 87 get worse in the API run on dataset 0.2.0) and the total stays within noise.
- No setting closes the gap to Whisper large-v3 on Mandarin, Taigi or English: on dataset 0.3.0 it scores zh-TW 9.21, nan-TW 49.30 and en 5.31. On Hakka it is the other way round, 83.28 against Taiwan Tongues' 65.23.
- Applying the vendor's `evaluate_asr.py` post-processing would raise every error rate, English by 3.30 points on dataset 0.2.0, because it deletes apostrophes. We do not apply it.

**Decision.** The reference entry keeps its recipe. The three variants are registry entries marked as experiments and are shown in their own columns, never as the model's leaderboard result. At the next full rerun English switches to `zh` to match the vendor. The dataset 0.4.0 run is not that rerun: it keeps the 0.3.0 outputs and sent its added clips with the same codes as 0.3.0, `en` for English. A question to the vendor is drafted and not sent.

## Breeze-ASR-26

**Question.** Its English WER is 97.2% on dataset 0.3.0 (97.6% on 0.2.0). Is that a language-code problem?

**Answer.** No. The code changes what it writes, not how well it scores.

The three WERs are given for both dataset versions. The 583 English clips are the same audio in both, since 0.3.0 re-cut no English clip, so the 0.3.0 rates come from scoring the same outputs against dataset 0.3.0, which scores 476 of them where 0.2.0 scored 546. No model was run again. Everything else in this section, the output classes, the detection counts and the 60-clip figures, was measured on **dataset 0.2.0** only.

| Sent for English | WER (476 scored, dataset 0.3.0) | WER (546 scored, dataset 0.2.0) | Outputs of 583 (dataset 0.2.0): English / Mandarin / mixed / loop |
| --- | --- | --- | --- |
| `en` (reference) | 97.21% (80.06 to 118.03) | 97.62% (82.68 to 115.25) | 110 / 181 / 201 / 91 |
| `zh` (`breeze-asr-26-en-as-zh`) | 100.59% (99.66 to 101.52) | 100.52% (99.71 to 101.33) | 0 / 568 / 2 / 13 |
| nothing (`breeze-asr-26-autodetect`) | 102.38% (88.02 to 119.08) | 102.09% (89.74 to 116.14) | 61 / 328 / 120 / 74 |

Paired against the reference, experiment minus reference: on dataset 0.3.0 `zh` +3.38 (−15.13 to +21.89), nothing +5.18 (−0.51 to +10.86); on dataset 0.2.0 `zh` +2.90 (−13.00 to +18.80), nothing +4.47 (−0.91 to +9.85). Neither interval excludes zero on either version. Classes are by script: at least 90% of units in one script; a loop is a unit of up to 20 characters repeated five or more times.

- **Cause.** After the start token the model predicts a second start token (mean probability 0.988 to 0.9996), then `<|zh|>` with probability 1.00 among language tokens on English clips too, then `<|transcribe|>`. Every training example was tagged `zh` and `transcribe`. Unforced, the model asks for `zh` on 579 of 583 English clips. The card and the paper name no English data and no English setting.
- **What it writes.** The Mandarin outputs are translations of the English speech. This is inferred: output length tracks the English reference (Spearman 0.91 over 534 clips) and a few clips were read.
- **Where the errors are** (reference run): loops 34.0%, Mandarin translation 30.6%, mixed 25.0%, English 10.4%.
- **Automatic detection is broken for this model.** Transformers reads the language from the step after the start token, where this model puts a second start token. Detection therefore picked `en` on 297 English clips and 28 unrelated languages on the rest; on 60 Mandarin clips it picked `zh` only 31 times, on Taigi 10 of 60, on Hakka 7 of 60.
- **Other languages with nothing sent** (60 clips each): zh-TW +0.48 (−0.34 to +1.29), nan-TW +0.41 (−0.55 to +1.37), hak-TW +8.78 (−44.47 to +62.03). All outputs stayed Mandarin.
- **Not a broken file.** Both weight shards match the Hub's hashes at the pinned revision; 0 of 1,259 tensors are all zero; every layer differs from whisper-large-v2 by 4.2 to 7.0%.
- **A warning about small samples.** On a 60-clip sample `zh` looked 21 points worse than `en` (+2.78 to +39.59). The full run did not reproduce it.

**Controls** (60 English clips of dataset 0.2.0):

| Model | `en` | `zh` | nothing |
| --- | --- | --- | --- |
| Breeze-ASR-25 | 6.75% | 6.79% | 6.79% (detects `zh` on 60 of 60) |
| whisper-large-v2 | 8.96% | 97.59%, Mandarin on 56 clips | 8.96% (detects `en` on 60 of 60) |
| Breeze-ASR-26 | 79.14% | 100.33% | 86.95% |

The base model, whisper-large-v2, already translates English into Mandarin when told `zh`. Breeze-ASR-25 was trained with English under the `zh` tag and transcribes English under either code. Breeze-ASR-26 was trained without English and mostly fails to write English even when told `en`.

**Decision.** The reference recipe keeps `en` for English, the language's own token: the makers document no English setting, choosing by score on our own clips would be tuning on the test set, and no setting scores better. The English cell is shown as not claimed, with the score secondary and a note that the model translates English into Mandarin or loops. The two variants are experiment entries.

## Commercial APIs

Every figure in this section was measured on **dataset 0.2.0** or on the 20-clip smoke set drawn from it, and none of it was measured again.

- Codes sent, confirmed from the call logs of the full runs: OpenAI `zh-tw` / `en`, Gemini `cmn-Hant-TW` / `en-US`, ElevenLabs `zho` / `eng`. Taigi and Hakka get the Mandarin code.
- The code decides the script. On the 20-clip smoke set, OpenAI with `zh-tw` and Gemini with `cmn-Hant-TW` wrote Traditional on every Mandarin clip; without a hint the Traditional share fell to 0.84 and 0.41; Gemini with `cmn-Hans-CN` wrote Simplified only. ElevenLabs has no Taiwan or Traditional code and writes Simplified. In the full runs: OpenAI 95% Traditional, Gemini 100%, ElevenLabs Simplified. The scorer folds script, so this does not move the error rate; it is reported as script fidelity.
- Auto-detection for Taigi and Hakka on 5 clips each changed the error rate by 0.000 and −0.019 (OpenAI) and +0.007 and +0.070 (Gemini), which five clips cannot separate from noise.
- Wrong-language answers in the full runs, on scored clips: Gemini answered 1 Hakka clip in Korean, ElevenLabs 6 to 8 clips in another language. No API answered an English clip in Chinese.

## Rules that follow

1. **Check the tokenizer and the vendor's inference code, not the model card.** A code on a card may belong to the training script.
2. **Send the vendor's documented setting.** Where a model has no Taigi or Hakka setting, send its Mandarin setting and mark the language `unsupported` in the registry.
3. **Do not leave the language open on a Whisper fine-tune without probing it.** Run `scripts/probe_whisper_language.py` on a few clips per language first.
4. **Do not pick a code by its score on benchmark clips.** That is tuning on the test set. A variant worth knowing about is a separate registry entry marked as an experiment, with its own run and its own column.
5. **A language-code effect measured on 60 clips is a hint, not a result.** Run the full set before stating it.
6. **Show unsupported as unsupported.** A model that was never built for a language gets a "not claimed" cell, with the score secondary.
7. **State the code with the score.** `run.json` records it; reports and the leaderboard show it.

## Not verified

- What the Breeze-ASR-26 makers intend for English, and which prefix Taiwan Tongues used in training: neither vendor has said.
- No-language runs of Breeze-ASR-26 on the full Mandarin, Taigi and Hakka sets (60 clips each were run).
- The effect of the punctuation step in Taiwan Tongues' deployed API.
- Language-code variants for the other open models (Qwen, FireRed, Fun-ASR, MiMo, Cohere, Nemotron, NUTN): each runs with its documented setting only.
- Taigi and Hakka auto-detection for the APIs beyond the 5-clip smoke check.
