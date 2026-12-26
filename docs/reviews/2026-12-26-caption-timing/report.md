# Where captions and audio do not line up

> **Archived review.** Investigation run on 2026-12-26 against `main` at `c901deb`, dataset version 0.2.0,
> normaliser `twasr-norm-1.1`. It holds counts, clip ids and scores only: no audio, caption text or transcripts.
> Current behaviour is in [`dataset/README.md`](../../../dataset/README.md). References are broadcaster
> captions that no person has checked; Taigi and Hakka references are Mandarin renderings.

Follow-up, same day: the owner excluded `E_cGvcUsyaI` (Sustainable Footprints) from scoring whole, because its captions are rewritten. English is then scored on 476 segments from 7 episodes; the 3 `boundary_mismatch` false alarms in that episode no longer matter. Section 6 shows both steps.

Second follow-up, same day: before any correction was applied, a trial ran every other engine on the four videos re-cut with their corrections. Two corrections passed its pre-registered rule under every reading, on all clips and on scored clips, and are applied in dataset version 0.3.0 (`F8QY8oPtM-Y`, `CS9gbgFOjDI`). `nn7WZCnIeNg` helped on all clips but not on scored clips, and `pX48VUVOTD4` failed one reading; both keep their cut. Design, verdict and every engine's change: [`docs/research/06-caption-timing-trial.md`](../../research/06-caption-timing-trial.md).

Labels: **measured** (run and counted here), **inferred** (follows from measured numbers), **guessed**.
Nobody listened to a clip.

## 1. What is misaligned

A panel of the best engine of each unrelated family that ran on a language (8 for zh-TW and en, 3 for nan-TW, 7 for hak-TW) was aligned with each reference. A clip counts when most of the panel insert or delete at least 3 Han characters (2 English words) at one end of the reference before any token matches. Measured, all 2,183 clips:

| Config | Clips | Panel flags | Of them scored | Videos with the most |
| --- | ---: | ---: | ---: | --- |
| zh-TW | 732 | 9 | 7 | no video above 3 |
| en | 583 | 65 | 48 | `E_cGvcUsyaI` 33, `tbV6UGvVApQ` 20 |
| nan-TW | 371 | 27 | 22 | `CS9gbgFOjDI` 18 |
| hak-TW | 497 | 138 | 88 | `pX48VUVOTD4` 44, `F8QY8oPtM-Y` 34, `nn7WZCnIeNg` 15 |

Four kinds, measured by the timing estimator below and word timestamps:

- **Whole-track offset** (3 Hakka videos): the captions run a constant 910 ms or 590 ms early, or 280 ms late. The panel's errors point the same way: early captions lose words at the end and gain the previous caption's at the start.
- **Drift** (`CS9gbgFOjDI`): 70 ms late at the start, then 64 ms later each minute, 0.8 s by the end; 64 ms a minute is a 30 fps track on 29.97 fps video (inferred).
- **Cues that end early, unevenly** (`tbV6UGvVApQ`, The Chain Maker): no single offset fits (spread 287 ms). Word timestamps on 26 of its clips: 15 cut while the speaker is still on the clip's caption or already on the next one's words, 5 the other way.
- **Rewritten captions** (`E_cGvcUsyaI`, Sustainable Footprints): timing is fine (offset 0 ms, spread 10 ms); the models' edge errors there come from edited words, not from the cut. Most of those clips were already excluded as `reference_mismatch`.

Outside these videos the panel flags are scattered single clips at quiet or gapped boundaries. The loudness at a cut does not predict them, so no signal-only per-clip detector was built.

## 2. Caption timing, measured from the audio

`python -m dataset.timing` (method in the dataset README). Measured on all 37 tracks; offset is caption time to speech time, positive when the captions are early.

| Config | Tracks | Measurable (3+ windows, spread ≤ 100 ms) | Offsets of the measurable ones | Proposed |
| --- | ---: | ---: | --- | --- |
| nan-TW | 10 | 8 | +20 to +210 ms, and `CS9gbgFOjDI` drifting | `CS9gbgFOjDI` {-70, -64/min} |
| hak-TW | 9 | 9 | -80 to +90 ms, and three outliers | `F8QY8oPtM-Y` +910, `nn7WZCnIeNg` +590, `pX48VUVOTD4` -280 |
| zh-TW | 10 | 8 | -60 to +80 ms | none |
| en | 8 | 1 | `E_cGvcUsyaI` 0 ms; the rest have gaps between cues, or too few or uneven boundaries | none |

## 3. Does correcting the timing help? Same references, audio re-cut

Each clip was cut again at the corrected times with the same id and reference, and scored with `--include-excluded` so flagged clips count too. Error is pooled CER in points; edge D+I counts tokens inserted or deleted at the two ends.

BlackBear-ASR on all 43 `F8QY8oPtM-Y` clips, shifting by: 0 ms 34.3 (as published), +300 31.1, +600 29.2, **+910 28.4**, +1200 33.4. Deletions fell from 347 to 154. The best shift by model equals the shift measured from loudness. Measured.

Taiwan Tongues ASR-CE (CTranslate2 int8, greedy) and Qwen3-ASR-0.6B, original cut against corrected cut:

| Video | Clips | Shift | Taiwan Tongues error | Edge D+I | Clips better / worse | Qwen3-ASR-0.6B error | Edge D+I | Clips better / worse |
| --- | ---: | --- | --- | --- | --- | --- | --- | --- |
| `F8QY8oPtM-Y` | 43 | +910 | 49.4 → 46.1 | 123 → 21 | 29 / 13 | 54.8 → 51.0 | 256 → 67 | 32 / 7 |
| `pX48VUVOTD4` | 60 of 140 | -280 | 58.9 → 51.3 | 236 → 55 | 41 / 12 | 70.5 → 68.7 | 84 → 70 | 38 / 14 |
| `CS9gbgFOjDI` | 43 | -70, -64/min | 62.9 → 56.1 | 70 → 39 | 32 / 6 | 58.2 → 54.7 | 76 → 56 | 28 / 10 |
| `nn7WZCnIeNg` | 56 | +590 | 54.8 → 56.3; 54.3 → 53.4 without 1 looping clip | 60 → 22 | 28 / 22 | 61.1 → 60.1 | 152 → 49 | 27 / 18 |
| control `qn6eBu5p8zk` (measured +20) | 42 | +600 | 58.7 → 62.6 | 54 → 89 | 8 / 28 | 62.6 → 65.4 | 51 → 81 | 11 / 27 |
| control `KRKnBpB00UU` (measured +210) | 40 | +200 | 60.8 → 61.9 | 36 → 40 | 12 / 18 | 60.4 → 60.2 | 44 → 42 | 18 / 16 |

Both models agree: edge errors drop in every corrected video, and they rise when a well-timed track is shifted. In `nn7WZCnIeNg` one corrected clip sent Taiwan Tongues into a repetition loop (87 insertions); its median clip improved by 0.4 points. A 200 ms shift of a track measured at 210 ms gains nothing measurable, which is why the rule leaves shifts under 250 ms alone.

## 4. What a rebuild with the four corrections would change (dry run)

`python -m dataset.timing --report` on the cached sources, measured. Every segment of a corrected video gets new times and a new id. "Mostly flagged" counts new segments that share 60% of their time with a segment flagged now: a rough guide to what `dataset.flag` will exclude again (inferred).

| Video | Config | Segments now → after | Scored now | Flagged now | New segments mostly flagged |
| --- | --- | --- | ---: | --- | ---: |
| `CS9gbgFOjDI` | nan-TW | 43 → 39 | 32 | 11 `language_mismatch` | 5 |
| `nn7WZCnIeNg` | hak-TW | 56 → 57 | 31 | 20 `language_mismatch`, 5 `repeated_cue` | 25 |
| `pX48VUVOTD4` | hak-TW | 140 → 149 | 105 | 35 `language_mismatch` | 30 |
| `F8QY8oPtM-Y` | hak-TW | 43 → 43 | 23 | 20 `language_mismatch` | 18 |
| nan-TW total | | 371 → 367 | 308 now | | |
| hak-TW total | | 497 → 507 | 321 now | | |
| all | | 2,183 → 2,189 | | 91 review rows to recompute | |

## 5. `boundary_mismatch`, the per-clip flag for verbatim programmes

Ground truth: Whisper large-v3-turbo word timestamps on each clip cut with up to 1.5 s more audio on each side (less for clips near 30 s). A clip is cut wrong when a reference word is spoken outside it, or a neighbouring caption's speech is inside it. Reference text was used only to align, locally; none left the machine.

| Candidate rule | Clips it flags | Cut wrong by word timestamps |
| --- | ---: | --- |
| Panel majority (8 families), en | 61 | 29 (48%), 26 of them in two videos |
| Whisper large-v3 and Qwen3-ASR-1.7B agree, en | 44 edges | 28 (64%) |
| **Both agree, at a touching cue, no other flag (implemented)** | 22 (en; 0 zh-TW) | **19 of 22 (86%)**: all 19 in The Chain Maker; the 3 false alarms are rewritten captions in Sustainable Footprints |
| Random unflagged clips | 58 en, 39 zh-TW | 0 |

Misses, measured on scored clips the rule leaves: of 26 English clips the panel majority flags, 7 are cut wrong; of 7 zh-TW, 4. So about 11 wrongly cut clips stay scored, plus any the random samples missed (0 of 58 and 0 of 39, which bounds the rate at about 5% and 8% at 95% confidence).

Caveat: the ground-truth timer is a Whisper model, from the same family as one of the two models in the rule.

## 6. Every engine's score with and without the rule

Pooled error from the preview runs' scored alignments, measured. English scored clips go from 546 to 524; zh-TW, nan-TW and hak-TW do not change.

| Engine | en before | en after | Change |
| --- | ---: | ---: | ---: |
| gpt-transcribe (run 1) | 6.60 | 6.24 | -0.36 |
| whisper-large-v3-turbo | 6.84 | 6.49 | -0.36 |
| whisper-large-v3 (in the rule) | 7.31 | 7.00 | -0.31 |
| breeze-asr-25 | 7.83 | 7.52 | -0.31 |
| qwen3-asr-1.7b (in the rule) | 7.96 | 7.65 | -0.32 |
| scribe-v3 (run 1) | 8.42 | 8.09 | -0.32 |
| gemini-transcribe-1 (run 1) | 8.52 | 8.22 | -0.30 |
| qwen3-asr-0.6b | 8.59 | 8.25 | -0.34 |
| whisper-large-v2 | 9.17 | 8.72 | -0.45 |
| fun-asr-nano-2512 | 9.27 | 8.94 | -0.33 |
| nemotron-3.5-asr-streaming-0.6b | 9.91 | 9.55 | -0.36 |
| firered-asr2-aed | 9.93 | 9.55 | -0.38 |
| taiwan-tongues-asr-ce | 11.57 | 11.24 | -0.33 |
| blackbear-asr | 21.54 | 20.80 | -0.74 |
| breeze-asr-26 | 97.62 | 97.74 | +0.12 |

No rank changes. The two models in the rule gain no more than the engines outside it.

With `E_cGvcUsyaI` also excluded (owner decision, 2026-12-26), 476 segments from 7 episodes, measured: every engine's English error falls 2.0 to 3.3 points from version 0.2.0 (Breeze-ASR-26 0.4). Three pairs of neighbours swap, each by less than 0.3 points: breeze-asr-25 (5.31) passes whisper-large-v3 (5.31) for third, fun-asr-nano-2512 (6.79) passes whisper-large-v2 (7.05) for ninth, and firered-asr2-aed (7.17) passes nemotron-3.5-asr-streaming-0.6b (7.21) for eleventh.

The timing corrections could not be scored for every engine without running each on the re-cut audio. For comparison, simply excluding the four videos (measured): nan-TW 308 → 276 scored, changes from -1.35 to +0.39 points, no rank change; hak-TW 321 → 162, changes from -13.2 to +7.8 points and 12 of 15 engines change rank, because the three Hakka videos are a third of the column.

## 7. Remedies compared

| Remedy | Verdict | Why |
| --- | --- | --- |
| (b) Per-video timing correction, measured from loudness | **Chosen** for the four mistimed tracks | Model-free, works for Taigi and Hakka, keeps every clip, validated by three model families; one number per video in `sources.yaml`, so a rebuild still needs no audio analysis |
| (a) Flag and exclude | **Chosen** for verbatim programmes, per clip (`boundary_mismatch`) | Where no single offset fits (The Chain Maker), excluding 22 clips at 86% precision costs least. Excluding the four mistimed videos instead would drop half the scored Hakka clips and reorder the Hakka column |
| (c) Merge cues into longer clips | Rejected | Does not move a mistimed edge; changes every id in every video |
| (d) Forced alignment | Rejected for now | Valid only for verbatim zh-TW and en; needs an aligner dependency with 100-200 ms timing error; the clips it would fix are mostly one English video that the flag already covers. Not usable on Mandarin renderings |
| (e) Scoring tolerance at clip edges | Rejected | Changes scoring: a normaliser version bump and a rescore of every entry, and it would also forgive engines that drop words |

For Taigi and Hakka only (b) applies: their references are Mandarin renderings, so no text-based edge check or aligner is valid.

## 8. What was not verified

- No clip was listened to. Word timestamps are the ground truth, and they come from a Whisper model.
- Taigi and Hakka corrections are validated by models (three families) and loudness only.
- Qwen3-ASR-0.6B, Taiwan Tongues and BlackBear are the only engines run on corrected audio; the API engines and the larger open models were not, because the GPU was reserved for other jobs.
- After the owner applies the corrections, the new segments need the three flag models (`whisper`, `qwen`, `taigi`) and every leaderboard engine run on about 290 new clips.
