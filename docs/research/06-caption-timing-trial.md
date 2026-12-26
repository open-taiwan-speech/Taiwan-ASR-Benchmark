# 06 – Caption timing trial

Whether correcting the caption timing of four videos helps every engine, not just the three used to find the
corrections. Run 2026-12-26 on dataset 0.2.0, normaliser `twasr-norm-1.1`. Scores and counts only: no audio,
caption text or transcripts. References are broadcaster captions that no person has checked, and Taigi and Hakka
references are Mandarin renderings, so these error rates measure rendering as much as recognition.

Labels: **measured** (run and counted), **inferred** (follows from measured numbers). Nobody listened to a clip
except where the owner's listening is reported, and that is supporting evidence, not part of the rule.

## What was proposed

`dataset/timing.py` measured, from loudness around touching cue boundaries and with no model, four tracks off
their speech (measured; method in `dataset/README.md`, "Caption timing"):

| Video | Programme | Config | Proposed `caption_timing` |
| --- | --- | --- | --- |
| `F8QY8oPtM-Y` | 客家新聞雜誌 | hak-TW | +910 ms |
| `nn7WZCnIeNg` | 客家新聞雜誌 | hak-TW | +590 ms |
| `pX48VUVOTD4` | 誰來作客 | hak-TW | -280 ms |
| `CS9gbgFOjDI` | 台灣記事簿 | nan-TW | -70 ms, -64 ms per minute |

Three engines checked the proposals on re-cut audio before the trial (BlackBear-ASR, Taiwan Tongues ASR-CE,
Qwen3-ASR-0.6B; `docs/reviews/2026-12-26-caption-timing/report.md`). The trial asks whether the others agree.

## Design, fixed before any engine ran

The design was written to the trial folder, beside the runs, before the first engine started. In short:

`dataset/timing_trial.py prepare` cut the four videos with their corrections, and three videos measured in time
(`qn6eBu5p8zk` +20 ms, `vGs003-AZZ0` -20 ms, `E5UG2XFAvDw` +20 ms) with none, through the build's own code path,
into a folder beside the 0.2.0 dataset: 425 clips (measured). The 137 control clips are byte-identical to the
0.2.0 snapshot, metadata included (measured, SHA-256 per clip).

- **Unit.** Per engine and video, a group is the smallest set of old and new segments that carry the same caption
  cues. Both sides of a group score the same reference text; all 282 groups had equal reference hashes (145 in
  the corrected videos, 137 in the controls). The old side is the engine's preview run on 0.2.0; the new side is
  its run on the trial clips.
- **Measures.** Primary: the change in pooled error rate (new minus old, over the same reference tokens), with a
  95% interval over groups (the benchmark's interval method, groups as blocks) and an exact sign-flip p-value.
  Secondary: edge errors, the insertions and deletions at the two ends of each segment's alignment before the
  first match or substitution.
- **Clips.** *All clips* is primary. *Scored clips* keeps groups whose old segments are scored in 0.2.0 and whose
  new segments the same three flag models leave unflagged. If the two disagree in sign, flag changes drive the
  result.
- **Rule, per corrected video.** The three checking engines do not count. Among the others: the median change is
  below zero, edge errors fall for at least 80% of them, and no family is worse with every member. For engines that
  are not deterministic (the APIs), the change on the controls is their run-to-run noise, and a change no larger
  than it is no change.
- **Against.** Any condition failing; gains only in the checking engines; a sign flip between all and scored clips;
  any change on the controls for a deterministic engine.

## What ran

27 run folders (measured): 17 open models, three more Taiwan Tongues ASR-CE entries run other ways (vendor API,
language auto-detect, no timestamps), Gemini once, and three passes each of OpenAI and ElevenLabs.
`firered-asr2-llm`'s preview pass was still running when the trial finished, and the comparison first counted that
partial run as an engine scored at 100% error. It now refuses any run that lacks a trial segment on either side
and names it as left out. The preview pass completed later the same day, so the tables below include it; without
it every outcome is the same (`pX48VUVOTD4`'s edge shares were then 83, 80, 79 and 75%).

Every open model and Gemini reproduced its preview output exactly on all 137 control clips; OpenAI's
three passes on 28 to 32, ElevenLabs' on 24 to 30 (measured). For those two the control change is their noise:

| API pass | Control change in error (points) | In edge errors (per 100 tokens) |
| --- | ---: | ---: |
| gpt-transcribe run 1 / 2 / 3 | 0.18 / 0.10 / 0.54 | 0.23 / 0.55 / 0.32 |
| scribe-v3 run 1 / 2 / 3 | 0.89 / 0.26 / 0.36 | 0.29 / 1.52 / 1.40 |

## Verdict

The design says "engines" without saying whether three passes of one API are one engine or three, or whether the
three Taiwan Tongues entries run another way count with the checking engine. All four readings were computed,
with the noise clause applied per API engine, and a video is corrected only if every reading supports it and the
median keeps its sign from all clips to scored clips (measured):

| Video | Clips | Passes apart, TT entries fresh | Passes apart, TT entries checking | Passes pooled, TT entries fresh | Passes pooled, TT entries checking |
| --- | --- | --- | --- | --- | --- |
| `F8QY8oPtM-Y` | all | -4.59, 100%: yes | -4.43, 100%: yes | -4.71, 100%: yes | -4.65, 100%: yes |
| | scored | -3.23, 96%: yes | -2.73, 95%: yes | -3.23, 100%: yes | -2.73, 100%: yes |
| `nn7WZCnIeNg` | all | -1.00, 88%: yes | -1.27, 90%: yes | -1.06, 90%: yes | -1.27, 94%: yes |
| | scored | **+0.00**, 92%: no | **+0.06**, 90%: no | **+0.03**, 90%: no | **+0.69**, 88%: no |
| `pX48VUVOTD4` | all | -2.02, 83%: yes | -1.78, 81%: yes | -2.02, 80%: yes | -1.43, **76%: no** |
| | scored | -1.59, 71%: no | -1.32, 67%: no | -2.97, 70%: no | -1.78, 65%: no |
| `CS9gbgFOjDI` | all | -4.26, 96%: yes | -4.26, 95%: yes | -4.22, 95%: yes | -4.15, 94%: yes |
| | scored | -3.90, 92%: yes | -3.73, 90%: yes | -4.08, 90%: yes | -4.06, 88%: yes |

Each cell: median change in points among the fresh engines (24, 21, 20 and 17 of them), share whose edge errors
fall by more than their control noise, and whether the rule holds. No family was worse with every member in any
cell. Scored clips keep 17 of 37 groups in `F8QY8oPtM-Y`, 22 of 48 in `nn7WZCnIeNg`, 18 of 40 in `pX48VUVOTD4` and
12 of 20 in `CS9gbgFOjDI`.

Outcome:

- **`F8QY8oPtM-Y` and `CS9gbgFOjDI`: corrected.** Every reading supports them on all clips and on scored clips.
- **`nn7WZCnIeNg`: not corrected.** It passes on all clips, but on scored clips the median change is zero or above
  in every reading: the sign flip the design counts against a correction. Its gain lies in the groups the flags
  leave out of scoring (20 of its 25 flags are Mandarin speech), and 12 of 27 run folders change sign between all
  and scored clips. Without the noise clause one reading's scored median would be -0.03; the other three stay at or
  above zero either way.
- **`pX48VUVOTD4`: not corrected.** It fails the strictest reading on all clips (76% against 80%), and no reading
  on scored clips. It passes only when the six API passes are counted apart or the other Taiwan Tongues entries
  count as fresh engines. Counting only the engines that reproduced their controls exactly (18 fresh, or 15
  without the other Taiwan Tongues entries), its edge errors fall for 78% or 73% on all clips.

The noise clause changes no cell on all clips; on scored clips it lowers the edge shares of `pX48VUVOTD4` and
`nn7WZCnIeNg` by up to nine points and decides the one `nn7WZCnIeNg` median above. The scored half used a re-flag of
the 425 trial clips by the same three flag models and settings as 0.2.0: on the 137 controls, whose audio is
identical, Whisper reproduced 135 transcripts, Qwen3-ASR 97 (its batches hold other clips now) and Breeze-ASR-26
41 of 41, and 136 of 137 controls kept their 0.2.0 flag; one gained a `language_mismatch` flag.

## Every engine

Change in error rate on all clips, in points, with edge errors old → new. `*` marks a 95% interval below zero;
no interval lay above zero. Controls: change pooled over the three control videos.

| Engine | `F8QY8oPtM-Y` | `nn7WZCnIeNg` | `pX48VUVOTD4` | `CS9gbgFOjDI` | Controls |
| --- | ---: | ---: | ---: | ---: | ---: |
| blackbear-asr (checking) | -4.92* (244→24) | -1.12 (125→184) | -2.02 (432→306) | -2.11 (84→15) | +0.00 |
| breeze-asr-25 | -3.04* (164→20) | -1.27 (108→29) | +1.75 (246→116) | -2.62* (65→21) | +0.00 |
| breeze-asr-26 | -4.65* (265→18) | -0.44 (83→46) | -2.78 (190→149) | -4.59* (106→16) | +0.00 |
| cohere-transcribe-2-0 | -2.86* (212→43) | -2.27 (131→73) | +0.36 (241→239) | -1.09 (395→205) | +0.00 |
| firered-asr2-aed | -4.65* (338→21) | -2.05* (294→187) | -2.61* (285→182) | -4.84* (180→117) | +0.00 |
| firered-asr2-llm | -5.13* (462→116) | -2.64* (561→479) | -2.20* (497→379) | -3.31 (89→195) | +0.00 |
| fun-asr-nano-2512 | +1.70 (478→152) | -6.95 (441→206) | -1.43 (1105→462) | -5.71 (187→50) | +0.00 |
| gemini-transcribe-1 | -4.22* (885→698) | -0.51 (973→860) | -3.11* (3549→2239) | -8.30* (404→114) | +0.00 |
| gpt-transcribe run 1 | -4.53* (271→90) | -0.86 (162→109) | -1.78* (497→401) | -4.37* (90→20) | +0.18 |
| gpt-transcribe run 2 | -4.43* (274→67) | -1.66* (162→110) | -1.30* (515→321) | -4.26* (88→20) | -0.10 |
| gpt-transcribe run 3 | -5.50* (276→35) | -1.10 (157→108) | -1.13 (464→342) | -4.26* (90→19) | +0.54 |
| mimo-v2-5-asr | -3.49* (203→33) | -2.27* (198→87) | -2.36* (218→108) | -4.15* (75→24) | +0.00 |
| nemotron-3-5-asr-streaming-0-6b | -3.80* (252→86) | +0.34 (174→129) | -0.75* (258→282) | -0.87 (79→69) | +0.00 |
| nutn-hakka-v0-2-6 | -51.09 (1908→832) | -0.32 (1295→627) | +9.73 (2224→2414) | +14.74 (1799→989) | +0.00 |
| nutn-taiwanese-v0-5 | -10.94 (1480→1364) | -0.90 (1665→1399) | +0.01 (3609→3914) | -0.11 (901→712) | +0.00 |
| qwen3-asr-0-6b (checking) | -3.19* (256→69) | -0.51 (152→104) | -1.27* (234→144) | -3.31* (76→56) | +0.00 |
| qwen3-asr-1-7b | -4.22* (196→24) | -0.27 (103→36) | -1.38* (252→122) | -3.31* (89→23) | +0.00 |
| scribe-v3 run 1 | -21.60 (322→214) | -1.66 (445→215) | -2.77 (1395→1066) | -1.86 (108→87) | +0.89 |
| scribe-v3 run 2 | +0.12 (333→221) | -0.22 (253→307) | -6.58 (1787→1134) | -5.17 (321→82) | -0.26 |
| scribe-v3 run 3 | -4.19* (405→149) | -3.18* (335→228) | -6.05 (2086→1162) | -7.21* (329→170) | -0.36 |
| taiwan-tongues-asr-ce (checking) | -9.51* (129→13) | -0.76 (141→131) | -3.93 (494→250) | -10.70* (114→30) | +0.00 |
| taiwan-tongues-asr-ce, vendor API | -9.33* (129→13) | -0.10 (141→153) | -2.90 (507→292) | -9.13* (114→30) | +0.00 |
| taiwan-tongues-asr-ce, auto-detect | -9.51* (129→13) | -0.76 (141→131) | -3.93 (494→250) | -10.70* (114→30) | +0.00 |
| taiwan-tongues-asr-ce, no timestamps | -4.77* (138→13) | -0.42 (145→139) | -1.84 (408→227) | -2.58 (70→35) | +0.00 |
| whisper-large-v2 | -6.65* (232→42) | -3.67* (287→67) | -3.12* (620→198) | -6.66* (217→15) | +0.00 |
| whisper-large-v3 | +5.47 (200→46) | -7.92* (418→96) | -3.34 (462→196) | -5.35* (192→61) | +0.00 |
| whisper-large-v3-turbo | -8.08 (591→62) | +23.11 (584→622) | +5.81 (1104→1860) | +5.90 (172→20) | +0.00 |

Groups and reference tokens per video: `F8QY8oPtM-Y` 37 and 3,292; `nn7WZCnIeNg` 48 and 4,089; `pX48VUVOTD4` 40
and 10,593; `CS9gbgFOjDI` 20 and 2,748. The large swings (NUTN, Whisper large-v3-turbo, Scribe run 1) come from a
few groups whose error count changes by more than their whole reference: runaway insertions that appear or vanish
with any change to the audio (measured: Whisper large-v3-turbo on `nn7WZCnIeNg` changes by +945 tokens in all and
+1,014 in its three worst groups; NUTN Hakka on `F8QY8oPtM-Y` by -1,682 and -1,269). Edge errors are less exposed
to them, which is why the rule reads them alongside the median.

## The owner's listening

The owner heard 15 blind pairs, three per video, picked evenly through each video without model output. The
corrected cut was preferred in 6 (two each in `CS9gbgFOjDI`, `pX48VUVOTD4`, `F8QY8oPtM-Y`), no difference was
heard in 4 (the first `CS9gbgFOjDI` clip, shifted only 200 ms, and all three `nn7WZCnIeNg` clips), and the current
cut was preferred in one, `F8QY8oPtM-Y_0744273_0749912`.

That segment (5.6 s, three cues) has a caption pause of 1.9 s before it and 2.5 s after, so neither cut sits at a
touching boundary. From half a second before each old edge to 1.5 s after it, which covers both new edges, the
loudness stays between 57 and 71 dB, against 49 and 69 dB at the video's 10th and 90th percentiles (measured):
there is no pause for either cut to land in. Its old
and new segments carry the same three cues. Across the 27 run folders its edge errors fall in 25 and rise in none,
and total errors fall in 15 and rise in 6 (measured). Nothing points to a fault in the correction there; it reads as
an ordinary single disagreement, perhaps a cut that ends inside steady sound and so sounds abrupt (inferred).

## Applied in 0.3.0

`caption_timing` in `dataset/sources.yaml` for `F8QY8oPtM-Y` (+910 ms) and `CS9gbgFOjDI` (-70 ms, -64 ms per
minute). `nn7WZCnIeNg` and `pX48VUVOTD4` keep their cut, each with a note in `sources.yaml` giving the measured
offset and the trial result. Their 82 new clips were flagged from the trial's re-flag, every other clip keeps its
0.2.0 flag transcripts, and `dataset.flag` reproduces every automatic row of the 35 untouched videos (measured).

A local rebuild (measured, SHA-256 per file):

- the 2,097 clips of the 35 untouched videos, the 137 controls among them, have byte-identical audio; their
  metadata differs from 0.2.0 only in the statuses this change set before the trial (19 `boundary_mismatch` in
  The Chain Maker, and the 88 segments of Sustainable Footprints excluded by the owner);
- the 82 clips of the two corrected videos are byte-identical, audio and reference, to the trial clips the
  engines ran on, so the trial runs are their predictions.

| Config | Clips, 0.2.0 → 0.3.0 | Scored, 0.2.0 → 0.3.0 |
| --- | ---: | ---: |
| nan-TW | 371 → 367 | 308 → 308 |
| hak-TW | 497 → 497 | 321 → 321 |
| zh-TW | 732 → 732 | 712 → 712 |
| en | 583 → 583 | 546 → 476 |
| All | 2,183 → 2,179 | 1,887 → 1,817 |

`CS9gbgFOjDI` goes from 43 segments to 39 with 32 scored in both; `F8QY8oPtM-Y` keeps 43 with 23 scored. The
English change is the `boundary_mismatch` flag and the Sustainable Footprints exclusion, not timing.
