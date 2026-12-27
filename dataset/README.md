# Dataset sources and rebuild pipeline

This directory holds the source registry and the pipeline that turns 86 public-TV YouTube videos into benchmark segments. The same segments reach users two ways:

- The Hugging Face dataset `open-taiwan-speech/taiwan-asr-benchmark` ships the cut audio and the references. It is gated: access is by request with automatic approval, for research use ([Publish to Hugging Face](#publish-to-hugging-face)).
- The public rebuild path below lets you cut the same segments yourself from the original links. The rebuild checks each segment against `rebuild_manifest/` and reports what it could not reproduce.

A random sample of 100 scored clips per language is also shown, with its references and the project's runs' outputs but no audio, on the project's public results viewer (owner decision of 2026-12-26, D11 in `docs/plan.md`).

| Path | Contents |
| --- | --- |
| `sources.yaml` | One record per source video: URL, language config, reference type, caption track, rights holder, and the date of a takedown. The only home of rights information. |
| `registry.py` | Strict parser for `sources.yaml`. A record without a rights holder fails. |
| `captions.py` | WebVTT parsing and reference cleaning. |
| `segments.py` | Merging cues into segments, segment ids, reference hashes. |
| `media.py` | Download with yt-dlp, decode and cut with ffmpeg. |
| `manifest.py` | Reading, writing and checking the rebuild manifest. |
| `build.py` | The command line: build, rebuild and verify. |
| `review.tsv` | One row per doubtful segment: why it is doubtful and whether it is scored. The only file that decides which segments are scored. |
| `review.py` | Parser for `review.tsv`. Copies its statuses into the manifest, and into a data directory's metadata. |
| `flag.py` | The automatic checks that write the `auto` rows of `review.tsv`. |
| `timing.py` | Measures how far each caption track runs ahead of or behind its audio, and plans what correcting it would change. |
| `timing_trial.py` | Cuts a trial of timing corrections beside the published dataset, pairs old and new segments that carry the same cues, and compares engine runs on the two cuts. |
| `rebuild_manifest/` | Segment boundaries, reference hashes and review statuses. No caption text. |
| `push.py` | Uploads the data and its card to Hugging Face, and the card of the results repository. |
| `card/` | The two cards as templates, the gating form they share, and the measured precision of the flags. Numbers are filled from the data at upload time. |

## Rebuild the dataset from the original videos

You need [uv](https://docs.astral.sh/uv/), and `ffmpeg` and `ffprobe` on your `PATH`. `uv sync` installs yt-dlp and the deno JavaScript runtime that yt-dlp needs for YouTube. A system node older than 22 is not enough: yt-dlp ignores it, and downloads then fail with intermittent HTTP 403 errors.

1. Install the dependencies:

	```bash
	uv sync
	```

2. Rebuild and verify into an empty directory:

	```bash
	uv run python -m dataset.build --verify --data-dir data
	```

3. Read the summary on the terminal, or `data/build_report.json` for the full report.

The command downloads each video's original audio track and its manual caption track, cuts the segments listed in `rebuild_manifest/segments.jsonl`, rebuilds each reference, and compares its SHA-256 with the manifest. A segment whose hash differs is left out of your copy, so what you keep agrees with the Hugging Face dataset segment for segment.

The audio matches byte for byte when ffmpeg is the same version. The Hugging Face copy was encoded with ffmpeg 4.4.2, which its card names. Rebuilding every segment from the cached originals with that version wrote the same bytes for all 2,183 FLAC files and the same four metadata files (measured 2026-12-26). Another ffmpeg version may encode the same sound into other bytes, and the YouTube originals themselves may change; neither was measured.

The exit code is 0 when every segment matched, 1 when any segment is missing or mismatched, and 2 when the manifest does not fit the registry or the code (for example after a change to the cleaning rules without a new manifest). The report lists the ids of mismatched and missing segments, how many videos were retrieved, and the audio format chosen for each video.

To resume after an interruption, run the same command again. Every step checks for its finished output first, so nothing is downloaded or cut twice, and leftover temporary files are discarded. A second build started on the same data directory stops at once, on Linux and macOS.

A video that has been deleted or re-edited since the manifest was made shows up as missing or mismatched segments. Rebuilds made at different times can therefore hold different subsets. Quote the matched count from your report when you publish a score.

To check a copy you already have, downloaded or rebuilt, run `uv run twasr check-data data`. It compares each segment's id, language, reference hash, reference type, scoring status and audio format with `rebuild_manifest/`, and prints ids and counts only. It exits 0 when every segment matches, 1 when some are only missing, and 2 when the copy is not the benchmark's data. An installed twasr carries the rebuild manifest of its own version; `--rebuild-manifest` names another.

The manifest's revision names the data: `v<dataset version>-<first 8 hex digits of a SHA-256 over params.json and segments.jsonl>`, such as `v0.2.0-a1f2a846`. `twasr check-data` prints it. The Hugging Face copy carries it in `dataset.json` and as a tag. `twasr score` compares every clip it scores with the manifest and records the revision and whether they match in `summary.public.json`, so a score names the data it was computed on; it warns, and does not refuse, when they differ.

## Build a new manifest

Maintainers use the build mode after changing `sources.yaml`, the cleaning rules or the segmentation:

```bash
uv run python -m dataset.build --update-manifest --data-dir data
```

The build mode segments the captions afresh, writes the dataset into `data/`, and rewrites `dataset/rebuild_manifest/`. It refuses to rewrite the manifest if any video failed. Without `--update-manifest`, the new manifest goes to `data/rebuild_manifest/` only.

Before it cuts anything, the build checks that no two videos carry the same broadcast. Two videos repeat each other when they name the same programme and episode, or when they share 5% or more of their caption text, counted as runs of 8 Han characters or 6 English words over the smaller video's captions. On a repeat the build lists the pairs, writes nothing and exits with code 2. The 0.3.0 videos that are stories cut from one episode are listed in `overlap.py` as allowed. `uv run python -m dataset.overlap --data-dir data` runs the same check on the captions already fetched. Among the 37 videos of version 0.3.0 the largest share is 0.65%, and among the 86 of version 0.4.0 it is 1.43% (measured 2026-12-27).

New videos are drawn with `dataset/select.py` from a survey of the broadcasters' channels and the programme list in `selection/`. The draw is seeded, reads no model output, and prefers uploads from 2026 onward. After the build, a drawn video is replaced by the next one in draw order when its caption timing needs a correction or is off in every measured window, or when `dataset.flag` finds fewer than half of its clips in the programme's language. A new English video is also replaced when its manual captions depart from YouTube's automatic English track by more than 0.15 WER inside its window. `selection/0.4.0/replacements.tsv` lists each replaced video and why. The docstring lists the rules.

Bump `version` in `sources.yaml` whenever the set of segments changes. Bump `CLEANING_VERSION` in `captions.py` whenever a cleaning rule changes. The build copies the statuses in `review.tsv` into the metadata and the manifest. When the segments change, transcribe the new ones and run `dataset.flag` (see [Which segments are scored](#which-segments-are-scored)), then build again.

## Data directory layout

```text
data/
	cache/<video_id>/
		audio.webm                 original audio track as YouTube serves it
		audio.json                 format chosen for it (id, note, language, codec)
		subtitles.<track>.vtt      manual caption track
		audio_16k.flac             whole video, 16 kHz mono 16-bit
	<language>/                    nan-TW, hak-TW, zh-TW, en
		metadata.jsonl             one record per segment
		audio/<id>.flac            one file per segment, 16 kHz mono 16-bit
	rebuild_manifest/              the manifest this run produced (build mode)
	build_report.json
	.lock                          held while a build runs
```

A copy downloaded from Hugging Face has the same `<language>/` folders, and `dataset.json` with the revision in place of `cache/`, `rebuild_manifest/` and `build_report.json`.

Each `<language>/` directory loads with `datasets.load_dataset("audiofolder", data_dir="data/nan-TW")`, which needs `datasets` with `torchcodec` installed. The records follow the schema in `docs/research/03-methodology.md` section 8.3 as far as captions allow. `text` is the cleaned reference and `text_raw` the caption text as published. `verification` is `caption_only`: no person has checked these references, and none will (see [What the references are](#what-the-references-are-and-what-the-checks-miss)). `language` is the programme's language config and never changes. `scored`, `flag`, `review` and `spoken_language` give the segment's review status (see [Which segments are scored](#which-segments-are-scored)).

## How segments and references are made

Cleaning version 2 implements step 0 of `docs/research/03-methodology.md` section 8.2. For each cue it applies these rules:

| Rule | Effect |
| --- | --- |
| `music` | A cue with a music note (♪ ♫ ♬) is dropped. |
| `excluded_span` | A cue inside an `exclude` span of `sources.yaml` is dropped. Use it for singing that no caption marks. |
| `sound_tag` | `[...]` and parenthesised sound words such as `(laughter)` or `(掌聲)` are removed. A cue left empty is dropped as `sound_tag_only`. |
| `parenthetical` | Editorial parentheses are removed with their content: inserted words, glosses, and off-screen questions. A cue left empty is dropped as `parenthetical_only`. |
| `speaker_dash` | A dash that opens a caption line is removed. |
| `slash_line_break` | A slash between spaces is read as a line break. |
| `beyond_media` | A cue that ends after the audio ends is dropped. |

Line breaks become spaces and runs of whitespace collapse to one space. Punctuation, numbers and script stay as captioned. The scorer normalises them.

Version 2 changed how a caption file is parsed. A timing line inside a cue's text starts a new cue, as the WebVTT parser does, and a bare number just before it is that cue's SRT index, not caption text. One 我們的島 caption file has an SRT cue pasted inside another cue. Version 1 put its index and timing line into the reference of `KdyS5_POtCA_0035568_0044444`.

A scan of every reference in version 0.2.0 finds no caption timing, no tags, no HTML entity left encoded, and no control, zero-width or format character. Two references hold a private-use code point, a glyph of the broadcaster's font that no system can output. `flag.py` marks those two `markup`. No caption track repeats roll-up lines, but 16 pairs of consecutive cues repeat word for word. `flag.py` marks the 12 segments that contain one `repeated_cue`. Version 0.3.0 keeps 9 of those rows: the other 3 are in the episode the owner excluded whole, and carry its `manual` row instead (below).

Segments merge consecutive kept cues into spans of 5 to 30 seconds. A segment never crosses a dropped cue or a gap longer than 1 second. Inside a stretch of speech, each segment ends at the widest pause that keeps it within bounds. A stretch shorter than 5 seconds produces no segment. A segment id is `<video_id>_<start_ms>_<end_ms>` with seven-digit zero-padded milliseconds, so it depends only on the video and the times.

Most cues touch the next one with no gap: 4,104 of 4,836 cue boundaries in 我們的島, and 2,649 of 2,810 in 台灣記事簿. Where cues touch, the caption timing sometimes puts a word on the wrong side of the cut. So among touching boundaries, a segment ends at the one where the audio is quietest at the caption's time, measured as the mean energy of the 100 ms around it. A real caption pause of 100 ms or more still comes first. Cut times stay caption times, shifted only by a correction written in `sources.yaml` (see [Caption timing](#caption-timing)), so a rebuild needs no audio analysis, and loudness is summed in integers, so every machine plans the same segments. Segments became shorter on average: version 0.2.0 cut 2,183 of them where version 0.1.0 cut 1,988, for the same hours.

A Whisper large-v3 pass counted the cuts between touching segments where a word lands on the wrong side, against the reference of either neighbour:

| Programme | Version 0.1.0 (caption timing) | Version 0.2.0 (quietest boundary) |
| --- | ---: | ---: |
| 我們的島 | 1 of 75 | 0 of 91 |
| The Chain Maker | 16 of 55 | 17 of 79 |
| T-Flash | 8 of 62 | 7 of 83 |
| Sustainable Footprints | 1 of 46 | 3 of 70 |
| Cover to Cover | 0 of 4 | 0 of 4 |
| All English | 25 of 167 (15%) | 27 of 236 (11%) |

The remaining English errors sit mostly in The Chain Maker, where 12 of 17 cuts come before the speaker's last word: its captions end early, and no choice among caption boundaries fixes that. Moving each boundary into the quietest 100 ms within half a second was tried first and doubled the English errors (52 of 170), because the quietest moment nearby is often a pause between other words. The cuts where two unrelated models both hear words cross the boundary are now flagged `boundary_mismatch` instead (see [Which segments are scored](#which-segments-are-scored)).

### Caption timing

Some caption tracks are offset from their speech as a whole. Where a track is shifted, the pauses that touching cue boundaries usually fall in sit a fixed distance from those boundaries. `timing.py` averages the loudness around every touching boundary at each lag from -2 s to +2 s, in up to ten stretches along the video, and takes the quietest lag in each. The evidence is loudness and cue times only, with no model and no caption text, so it works the same for Taigi and Hakka, whose captions are Mandarin renderings. A correction is proposed when at least three stretches agree within 100 ms (rms, around a straight line, so a track that drifts is measured too), no stretch sits at the edge of the lag range, and the shift reaches 250 ms somewhere in the video:

```bash
uv run python -m dataset.timing --data-dir data --report data/timing_report.json
```

On version 0.2.0 it proposed four corrections. The other 33 tracks measure within 210 ms of their speech, or have too few touching boundaries or too wide a spread to measure; that includes every English track except Sustainable Footprints, which sits at 0 ms.

| Video | Programme | Config | Captions vs speech | In version 0.3.0 | Scored segments, 0.2.0 → 0.3.0 |
| --- | --- | --- | --- | --- | ---: |
| `F8QY8oPtM-Y` | 客家新聞雜誌 | hak-TW | 910 ms early, constant | corrected | 23 of 43 → 23 of 43 |
| `nn7WZCnIeNg` | 客家新聞雜誌 | hak-TW | 590 ms early, constant | **not corrected**, timing suspect | 31 of 56, unchanged |
| `pX48VUVOTD4` | 誰來作客 | hak-TW | 280 ms late, constant | **not corrected**, timing suspect | 105 of 140, unchanged |
| `CS9gbgFOjDI` | 台灣記事簿 | nan-TW | 70 ms late at the start, then 64 ms later each minute (0.8 s by the end), as a 30 fps track on 29.97 fps video drifts | corrected | 32 of 43 → 32 of 39 |

Cutting with a correction moves the audio, not the references. Against the same references, models leave out fewer words at the end and add fewer at the start; the evidence is in [`docs/reviews/2026-12-26-caption-timing/`](../docs/reviews/2026-12-26-caption-timing/report.md). Two tracks served as controls: shifting `qn6eBu5p8zk` (measured 20 ms) by 600 ms made it worse, and shifting `KRKnBpB00UU` (measured 210 ms) by 200 ms changed nothing measurable, which is why shifts under 250 ms are left alone.

Three engines found those effects, so before any correction was applied, `timing_trial.py` cut the four videos with their corrections, and three well-timed videos without one, beside the current dataset, and the other engines ran on both cuts: 26 runs in all, of 16 open models (the three checking engines among them), three more Taiwan Tongues ASR-CE entries run other ways, Gemini once, and OpenAI and ElevenLabs three passes each. A rule fixed before the runs decided, counting only the engines that had not found the offsets: the median change in error rate below zero, edge errors falling for at least 80% of them, and no family worse throughout. The rule does not say whether three passes of one API are one engine or three, nor whether the other Taiwan Tongues entries count with the checking engine, so every reading was computed and a video is corrected only if all of them pass. It also counts against a correction when the median changes sign between all clips and the scored clips, re-flagged by the three flag models, because then the gain sits in clips that are not scored. `F8QY8oPtM-Y` and `CS9gbgFOjDI` pass every reading on both. `nn7WZCnIeNg` passes on all clips, but on its scored clips the median change is +0.00 to +0.69 points: its gain lies in the clips the flags leave out of scoring, most of them flagged as Mandarin speech. `pX48VUVOTD4` fails one reading (edge errors fall for 76% of the engines with the API passes pooled and the other Taiwan Tongues entries counted with the checking engine) and fails all four on scored clips. Both keep their cut, and their records in `sources.yaml` note the measured offset and the trial result. The design, the verdict and every engine's change are in [`docs/research/06-caption-timing-trial.md`](../docs/research/06-caption-timing-trial.md).

Version 0.3.0 applies the two corrections that passed. To apply another, copy its proposal into the video's `caption_timing` in `sources.yaml`, bump `version`, and build a new manifest. Every segment of the video then gets new times and a new id, so transcribe the new segments, run `dataset.flag`, and build again. The build shifts each cue by the correction before cleaning, so `exclude` spans and the end of the media are compared in audio time. `rebuild_manifest/params.json` records each video's correction, and a rebuild whose `sources.yaml` disagrees with the manifest stops with exit code 2.

A segment's reference is the cleaned text of the kept cues whose midpoint lies inside its span. The build and the rebuild both use this rule, which is why a rebuild can recompute the exact text from the manifest's times.

## Which segments are scored

Every segment stays in the dataset. A segment the checks find doubtful keeps its audio and reference, carries its flag, and is left out of scoring by default. `review.tsv` has one row per doubtful segment, sorted by id:

| Column | Meaning |
| --- | --- |
| `id` | Segment id, or the 11-character id of a video for a `manual` row that covers the whole video |
| `review` | `auto`: a check raised the flag. `manual`: the owner flagged the segment by hand. `cleared`: the owner overrode the flag. |
| `flag` | Why the segment is doubtful, from the closed list below |
| `spoken_language` | The language heard, where a check names one that differs from the programme's |
| `evidence` | The numbers the check read, as `name=value` pairs. Never caption text or transcripts. |

A segment is scored when it has no row or its row says `cleared`. A video row applies to every segment of that video with no row of its own; a segment's own row always wins, so one segment can still be cleared. Metadata and the manifest carry `scored`, `flag`, `review` and `spoken_language` for every segment, null where there is no row.

| Flag | Meaning |
| --- | --- |
| `markup` | The reference holds text nobody said: caption timing, tags, HTML entities, control or private-use characters. |
| `repeated_cue` | A cue repeats the cue before it word for word. The speaker may have said it twice, or the captions may show one utterance twice. |
| `language_mismatch` | The speech is not in the programme's language. `spoken_language` says which it is: `zh-TW` (Mandarin), `nan-TW`, `hak-TW`, `ja`, `ko`, or `und` when the check cannot name it. |
| `reference_mismatch` | The reference does not follow the speech: the models hear almost no speech where it has words, or, in the Mandarin and English programmes, both models' transcripts are far from it, or the two models agree with each other and reproduce less than 60% of it word for word. |
| `boundary_mismatch` | Words cross the cut: the clip holds words of the next or previous caption, or loses words of its own, at a cut where two cues touch. Mandarin and English programmes only. |

Nobody listens to the clips, so the flags are final unless the owner edits a row. To change one, edit its line in `review.tsv`: set `review` to `cleared` to score the segment again, or add a line with `review` set to `manual` to exclude one. To leave a whole episode out, give each of its segments a `manual` row with the date of the decision as evidence (`decided=20261226`), and add the video to `OWNER_EXCLUDED` in `tests/test_manifest.py`, which fails if any of its segments lacks that row. Then check the file and copy the statuses into the manifest and into your data directory's metadata. Audio is not touched:

```bash
uv run python -m dataset.review --data-dir data
uv run twasr check-data data
```

Commit `review.tsv` and `rebuild_manifest/` together. Once a version is on Hugging Face, a status change is a new version: bump `version` in `sources.yaml` and `dataset_version` in `rebuild_manifest/params.json`, then update the Hugging Face copy as [Publish to Hugging Face](#publish-to-hugging-face) describes. It uploads the changed `metadata.jsonl` files, the card and `dataset.json`, and no audio, and tags the new version.

`dataset.flag` rewrites the `auto` rows from new transcripts and keeps every row the owner wrote:

```bash
uv run python -m dataset.flag --data-dir data --transcripts <directory of whisper.jsonl, qwen.jsonl, taigi.jsonl>
```

### How the flags were produced

`markup` and `repeated_cue` come from the captions alone. The other two compare each reference with transcripts by three unrelated models:

| Role | Model and revision | Settings |
| --- | --- | --- |
| `whisper` | `openai/whisper-large-v3`, run as `Systran/faster-whisper-large-v3` `edaa852` | Language forced to Mandarin, or English for `en`. Beam 5, no conditioning on earlier text, no timestamps. |
| `qwen` | `Qwen/Qwen3-ASR-1.7B` `7278e1e` | Language identified by the model. Greedy, batches of 16. |
| `taigi` | `MediaTek-Research/Breeze-ASR-26` `7b99268` | Writes Mandarin text for Taigi speech. Greedy. Read for `nan-TW` only. |

Qwen3-ASR writes the function words of Taigi speech in Taigi characters (伊 咱 拢 伫) and Hakka speech in Cantonese script (係 佢 冇 嘅). It never wrote any of these dialect characters, listed in `flag.py`, in 483 segments of Mandarin speech in 我們的島. The rules, with thresholds in `flag.py`:

- Mandarin in a Taigi or Hakka programme: Qwen identifies Chinese and writes at most one dialect character, and Whisper or Qwen matches at least 30% of the reference in runs of four or more characters. In `nan-TW`, Whisper's error rate must also be within 0.2 of Breeze-ASR-26's. Whisper follows Taigi speech far worse than a Taigi model does, and Mandarin speech about as well.
- Taigi, Hakka or another language in the Mandarin programmes: Qwen writes a dialect character, or identifies a language other than Chinese, English, Japanese or Korean. The dialect is named only when Qwen wrote two characters of one kind.
- Japanese, Korean or English in a Han-script programme, and Mandarin in an English one: Qwen identifies that language. Qwen calls Hakka speech Cantonese, Thai or Malay, and Amis speech Malay or Hindi, so only these four language names are trusted.
- `reference_mismatch`, in any programme: Whisper and Qwen both write less than 30% as many tokens as the reference.
- `reference_mismatch`, in the Mandarin and English programmes, whose captions are meant to be verbatim: the error rate of both Whisper and Qwen against the reference is 0.6 or more, or Whisper and Qwen agree with each other (edit distance at most 0.35 of the longer transcript) and neither reproduces 60% of the reference in runs of matching tokens (four Han characters, or two English words). The second rule separates a rewritten caption from an edited one: a caption that only leaves out fillers and repeats keeps its words in the speech, so its coverage stays high however many words the speaker added. No segment of the three other English programmes falls below 60%.
- `boundary_mismatch`, in the Mandarin and English programmes, on a segment no other rule flags: at a cut where another cue starts or ends within 100 ms, Whisper and Qwen both leave out, or both add, at least two English words or three Han characters at that end of the reference, before any word of it matches. Only the ends of the alignment count, never the error rate, so an engine that is merely worse elsewhere cannot raise it.
- The error rules skip Taigi and Hakka references. They are Mandarin renderings, and every one of 8 `nan-TW` segments those rules flagged when they applied there was a faithful rendering in other words or number formats.

Two Hakka models were tried and left out. `NUTN-KWS/Whisper-Taiwanese-Hakka-model-v0.2.6` wrote text unrelated to the audio, and `adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0` did not separate Hakka speech from Mandarin any better than the Mandarin models.

### What the flags cost and what they leave

The owner chose recall: a good segment wrongly excluded only makes the scored set smaller, while a wrong-language segment left in corrupts a language column. The thresholds follow that choice.

Precision was measured by reading model transcripts, not by listening. A segment counts as Mandarin when the Mandarin models and Qwen's dialect-aware output both read as Mandarin, and as dialect when Qwen writes dialect function words or the Mandarin models fail where the Taigi model does not. Most readings were made on the segments of an earlier plan of the same audio and carried over to a segment that shares at least 60% of its time with the one read; the rest were drawn at random from the flags no earlier reading covered.

| Flag | Config | Flagged | Read | Real problem | False alarm | Unclear |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| `language_mismatch`, Mandarin | hak-TW | 160 | 59 (44 carried over, 15 at random) | 49 (43 Mandarin, 6 mixed) | 8 | 2 |
| `language_mismatch`, Mandarin | nan-TW | 62 | 42 (30 carried over, 12 at random) | 21 (14 Mandarin, 7 mixed) | 19 | 2 |
| `language_mismatch`, Mandarin | en | 35 | all | 35 (28 Mandarin under translated captions, 7 mixed) | 0 | 0 |
| `language_mismatch`, `reference_mismatch` | zh-TW | 20 | all | 18 (Taigi or Amis speech) | 2 | 0 |
| `language_mismatch`, Japanese or Korean | hak-TW | 5 | all | 5 | 0 | 0 |
| `reference_mismatch` | en | 34 | 17, including the 4 nearest the threshold | 17 (captions rewritten) | 0 | 0 |
| `reference_mismatch` | hak-TW | 1 | all | 0 | 0 | 1 |
| `repeated_cue` | all | 12 | all, Whisper on both cues | 5 (said once) | 4 (said twice) | 3 |
| `markup` | all | 2 | all | 2 | 0 | 0 |
| `boundary_mismatch` | en | 22 | all, by word timestamps | 19 (all The Chain Maker) | 3 (all Sustainable Footprints, since excluded whole) | 0 |

The dataset card takes these readings from `card/flag_precision.tsv`, which a test keeps equal to this table. The card shows each row beside the number of automatic flags of that kind the published data has now, which differs where the owner has since taken flags over by hand or a re-cut video was flagged again, and scales each row's false-alarm rate to that number. `dataset.push` refuses to render the card when an automatic flag of the data falls in no row, because nobody has read a flag of that kind. Rows the owner writes by hand are not counted there.

`boundary_mismatch` was checked without reading: Whisper large-v3-turbo timed each word of the segment cut with up to 1.5 s of extra audio on each side, and a segment counts as a real problem when a reference word is spoken outside the clip, or speech of a neighbouring caption is inside it. The same check on 58 English and 39 我們的島 segments drawn at random from the unflagged ones found none. Its three false alarms are rewritten captions in Sustainable Footprints, where the models' last words differ from the caption's without crossing the cut. They no longer matter: the owner has since excluded that episode whole (below).

Scaled to all flags, about 58 of the 318 segments the checks flag (18%) are false alarms, 3 of them in the episode the owner has since excluded whole. Half of them are Taigi narration in 台灣記事簿 that every model renders close to the Mandarin caption: the `nan-TW` Mandarin rule is right only about half the time. Requiring Whisper to be within 0.1 of Breeze-ASR-26 instead of 0.2 would halve those false alarms and miss about one Mandarin segment in seven; recall won.

To estimate what is left, the 25 unflagged segments read at random per config on the earlier plan were carried over the same way. The readings and the scored counts are version 0.3.0's; none was read in the videos that version 0.4.0 adds:

| Config | Scored | Problems found |
| --- | ---: | --- |
| hak-TW | 321 | 23 still scored: none all in Mandarin, 1 mixed, 2 unclear. |
| nan-TW | 308 | 20 still scored: none all in Mandarin, 2 mixed. |
| zh-TW | 712 | 25 read: none. A read of every unflagged segment of the three videos with dialect speech, on the earlier plan, leaves one still scored: a mix of Taigi and Mandarin (`9wj_XpKIyV0_1944242_1962927`) that the two models transcribe differently. |
| en | 476 | No reference reproduced below 60%. Sustainable Footprints, whose captions are rewritten, is excluded whole (below). |

So 3 of 43 scored Hakka or Taigi segments read (7%) still mix in Mandarin, 5 counting the unclear ones. None of the 43 is all Mandarin, which bounds that share at about 7% at 95% confidence.

Cuts with a word on the wrong side are left too. Word timestamps on the scored segments that most of eight engines from unrelated families thought cut wrong, but that `boundary_mismatch` leaves, found 7 of 26 English and 4 of 7 我們的島 segments cut wrong: about 7 and 4 still scored, plus any that the random samples of 58 and 39 missed.

## What the references are, and what the checks miss

The references are the broadcasters' own captions. No person has checked them against the audio, and none will. Taigi and Hakka captions are Mandarin renderings, not transcripts. English captions are sometimes edited into fluent English, and 我們的島 captions leave out fillers and false starts.

The checks catch caption-file residue, repeated cues, speech in a language Qwen3-ASR writes or names differently from the programme's, and verbatim references that the speech does not follow. They miss:

- segments that mix languages but are mostly in the programme's one;
- edited captions that keep most of their words in the speech, such as 我們的島 captions without the speaker's fillers;
- single wrong or missing words in a caption;
- a word across a cut that only one of the two models hears, and every such cut in a Taigi or Hakka programme, where only the caption timing check above applies;
- the two mistimed tracks that versions 0.3.0 and 0.4.0 leave uncorrected, `nn7WZCnIeNg` and `pX48VUVOTD4`;
- any error in a Taigi or Hakka reference that is still in Mandarin, since a rendering can differ from any model's in every word;
- background music, overlapping speakers and on-screen text that no check looks for.

How far each programme's captions sit from the speech, over its scored segments: the median and 90th percentile of the better of Whisper's and Qwen's error rates against the reference (WER for English, CER otherwise; Breeze-ASR-26 CER for 台灣記事簿), and the share of segments above 0.3. Most of a few points of error is the models' own; a median far above that means edited or rendered captions. The table measured version 0.3.0, with its segment and excluded counts, and does not cover the programmes that version 0.4.0 adds.

| Programme | Config | Segments | Excluded | Median | 90th percentile | Above 0.3 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 我們的島 | zh-TW | 732 | 20 | 0.06 | 0.19 | 2% |
| The Chain Maker | en | 236 | 19 | 0.03 | 0.10 | 0% |
| Cover to Cover | en | 146 | 0 | 0.04 | 0.17 | 3% |
| T-Flash | en | 113 | 0 | 0.02 | 0.07 | 0% |
| Sustainable Footprints | en | 88 | 88 | 0.43 | 0.71 | 77% (all segments) |
| 台灣記事簿 | nan-TW | 367 | 59 | 0.27 | 0.43 | 41% |
| 客家新聞雜誌 | hak-TW | 357 | 141 | not measurable | | |
| 誰來作客 | hak-TW | 140 | 35 | not measurable | | |

Sustainable Footprints (`E_cGvcUsyaI`, one interview) is the one programme whose English captions are rewritten rather than transcribed. The checks excluded 34 of its segments as furthest from the speech, 3 for repeated cues and 3 for words across the cut; the other 48 kept at least 60% of their words in the speech. On 2026-12-26 the owner excluded the whole episode from scoring, because rewritten captions are not verbatim references: `review.tsv` holds a `manual` `reference_mismatch` row with `decided=20261226` for each of its 88 segments, in place of the 40 automatic rows. The segments stay in the dataset with their audio and references. In version 0.3.0 English is scored on 476 segments from the 7 other episodes, one more than the 6 an interval needs; in version 0.4.0, on 952 segments from 20 videos. 台灣記事簿 references are Mandarin renderings, so a Taigi engine is scored on translation as much as on recognition.

## What the manifest contains

`rebuild_manifest/params.json` pins what a rebuild needs: the dataset version, the cleaning version, the segmentation limits and the constants of the boundary choice, the yt-dlp format selector, the audio format, and the caption track, segment count and any caption timing correction for each video.

`rebuild_manifest/segments.jsonl` has one row per segment, sorted by id:

| Field | Meaning |
| --- | --- |
| `id` | Segment id |
| `video_id` | YouTube video id |
| `start`, `end` | Seconds from the start of the video, millisecond precision |
| `language` | `nan-TW`, `hak-TW`, `zh-TW` or `en` |
| `spoken_language` | The language heard, where a check found one that differs from `language`; otherwise null |
| `reference_type` | `mandarin_rendering` or `verbatim` |
| `scored` | Whether the segment counts towards a score |
| `flag`, `review` | The segment's row in `review.tsv`; null when it has none |
| `text_sha256` | SHA-256 of the UTF-8 cleaned reference (`text`) |

The manifest holds no caption text. A test in `tests/test_manifest.py` fails if any Han character or any field other than these appears in it.

## Publish to Hugging Face

Two private repositories under the `open-taiwan-speech` organisation hold what git must not:

| Repository | Holds |
| --- | --- |
| [`taiwan-asr-benchmark`](https://huggingface.co/datasets/open-taiwan-speech/taiwan-asr-benchmark) | The card, `dataset.json`, and `<config>/metadata.jsonl` with `<config>/audio/<id>.flac`: the layout the rebuild writes and twasr reads. |
| [`taiwan-asr-benchmark-results`](https://huggingface.co/datasets/open-taiwan-speech/taiwan-asr-benchmark-results) | Per-utterance predictions and scored files, one folder per model and dataset revision. Its card describes the layout. |

The dataset keeps the rebuild's folder layout rather than Parquet shards. `twasr check-data`, `twasr manifest` and `twasr run` then work on a download as they do on a rebuild, the FLAC files can be hashed against a rebuild's, and the card's `configs` let `datasets.load_dataset(repo, "<config>", split="test")` load each language as an audio folder. The dataset viewer converts the files to Parquet itself once the repository is public.

A maintainer with write access to the organisation uploads with the token in `HF_TOKEN` or from `hf auth login`, never written to a file:

```bash
uv run python -m dataset.push dataset --data-dir data --dry-run   # what would change
uv run python -m dataset.push dataset --data-dir data
uv run python -m dataset.push results                             # the results repository's card
```

Before an upload, and before a pull request or comment about one, check that nothing public-facing quotes a reference or a transcript, or holds a key. The scan compares every line of the given files with the references of the given dataset folders and the transcripts of the given run folders, 6 Han characters or 7 English words at a time, and exits 1 on a hit outside a programme or channel name:

```bash
uv run python scripts/scan_public_text.py --protected data runs --check <rendered card> <PR diff> --secrets-env .env
```

`dataset.push` refuses a data directory that `twasr check-data` does not pass completely, creates a repository only as private, and refuses to upload to one that is public without gating. It compares every file with the repository by hash, uploads only those that differ in one commit, and deletes files in the language folders that the data no longer has. Running it twice changes nothing. It refuses to replace or delete audio, unless `--allow-audio-changes` for a new dataset version or `--withdraw` for a takedown. With `--manifest-dir` and an earlier version's rebuild manifest, it publishes that version's data under the superseded card: today's sources, rights, terms and version history, below a notice naming the current version. After the commit it lists the repository again and fails unless every file holds the content it uploaded.

Each data commit gets two tags: the dataset version, such as `v0.3.0`, which a score cites, and the manifest's revision, such as `v0.3.0-69c5a33c`, which `twasr score` records. One version names one set of data: `dataset.push` refuses to upload data whose version tag exists while its revision tag does not, so new statuses, references or audio need a new version. The tags stay on the first commit of those data; a later card-only commit does not move them. While the repository is still private, a corrected card can be brought under the tags by deleting both (`HfApi().delete_tag(repo_id, tag=..., repo_type="dataset")`) and running `dataset.push dataset` again, which tags the new head; once people have downloaded a tag, leave it where it is. The earlier commit stays in the history, and anyone can read the card of any commit once the repository is public.

Before the dataset repository went public, its history was rewritten so that no commit carries an earlier wording of the card. An earlier version's manifest is in git history (0.2.0's at commit `2db9755`), and these runs leave one commit per version, each tagged twice:

```bash
git archive 2db9755 dataset/rebuild_manifest | tar -x -C <dir>    # the 0.2.0 manifest
uv run python -m dataset.push dataset --data-dir <0.2.0 data> --manifest-dir <dir>/dataset/rebuild_manifest --withdraw
uv run python -m dataset.push dataset --data-dir <0.3.0 data> --allow-audio-changes
uv run python -m dataset.push dataset --data-dir <0.4.0 data> --dry-run
uv run python -m dataset.push dataset --data-dir <0.4.0 data>
```

The first publishes 0.2.0 under the superseded card, squashes the history into that one commit, deletes every tag and tags it `v0.2.0` and `v0.2.0-a1f2a846`. The second publishes 0.3.0 on top and tags it. The last two show, then publish, 0.4.0 on top. Version 0.4.0 only adds audio files: the 2,179 segments of 0.3.0 keep their ids and audio, and `dataset.push` counts as an audio change only a file it would replace or delete, so it needs no `--allow-audio-changes`. If the dry run reports audio it would replace or delete, stop and find out why.

The cards are rendered from `card/dataset.md` and `card/results.md`, which share the access form in `card/gating.yaml`. Counts, hours, programmes, rights holders, exclusions and the revision are computed at upload time from the data, `sources.yaml` and the manifest; the precision of the flags comes from `card/flag_precision.tsv`. Git holds the templates only. They name programmes and hold no reference text, and their only numbers are fixed facts such as the changelog; the card of each version is rendered from them at upload time.

### Going live

The dataset repository is public and gated with automatic approval; the results repository stays private until the owner reviews it. On 2026-12-26 the dataset repository was set to gated with automatic approval while still private (`HfApi().update_repo_settings(repo_id, repo_type="dataset", gated="auto")`, read back as `gated: auto`), so it was never public without the form. The results repository is not gated. Settings of the dataset repository that the API cannot read back:

1. If wanted, in Settings, Access Requests: whether members of the organisation must apply too (off by default), and what Hugging Face shares about each applicant (username and email by default, which the card tells applicants). The settings endpoint (`PUT /api/datasets/<repo>/settings`, fields `orgMembersGated` and `gatedProfileSharing`) can set both but not read them back, so check them in the web UI.
2. Make it public: Settings, Change visibility, Public. Or `HfApi().update_repo_settings(repo_id, repo_type="dataset", private=False)`.
3. From a browser that is not logged in as an organisation member, check that the page shows the form with name, affiliation, intended use and the four terms, and that the files cannot be downloaded without access.

Once it is public and gated, a visitor who has not accepted the terms, signed in or not, sees the card, the access form, and the names and sizes of the files, including the tree of the `refs/convert/parquet` branch the dataset viewer writes. They cannot read any other file, the viewer's rows, or the dataset viewer API, which answers only a token whose owner has access (measured on two public gated datasets of other owners, 2026-12-26; the viewer API's [quick start](https://huggingface.co/docs/dataset-viewer/quick_start) says the same). File names are clip ids, that is video ids and times, which git holds too. Anyone can read `README.md` (measured on the main branch; inferred for earlier commits), so a card must never quote a reference or a transcript.

The form comes from the `extra_gated_*` fields of the card, which `dataset.push` writes. Changing the terms later changes the form for new requests. People already accepted keep their access; to make them agree again, reset their requests (Settings, Review access requests, or the `user-access-request/handle` API with status `reset`), which removes their access until they apply again. Turning gating off on a public repository opens it to everyone, and `dataset.push` then refuses to upload to it.

## Your responsibility when you rebuild

The broadcasts and their captions belong to the rights holders named in `sources.yaml`: the Public Television Service Foundation (PTS) for 公視台語台, 少年！恁的夢, 我們的島, 獨立特派員, 公視P#新聞實驗室 and TaiwanPlus, and Hakka TV for the Hakka programmes. This project holds no licence for them. The YouTube Terms of Service forbid downloading content unless YouTube shows a download option or the rights holder allows it.

When you run the rebuild, you download the content yourself and you are responsible for doing so lawfully. Use the result only for research and evaluation. Do not redistribute the audio or the references, and do not train models on them. Delete your copy if a rights holder asks, or when a programme is taken down here.

## Takedown procedure

Rights holders can write to miblue119@gmail.com or open an issue on the GitHub repository. Requests are handled within 7 days.

A rights holder's takedown request outranks every other task (`AGENTS.md`). When a programme is withdrawn, its clips and every result on them are removed, and the removal is recorded. To remove one programme, or one video:

1. Acknowledge the request to the sender.
2. Create a branch named `data/takedown-<programme>`.
3. In `sources.yaml`, add `withdrawn: <date of the takedown>` to every record of the programme, and bump `version`, for example from `0.3.0` to `0.4.0`. The records stay: they are the record of the takedown, with the rights holder. Build, verify and flag skip them. Delete the programme's rows from `review.tsv`. The command below does the `sources.yaml` part and also takes the programme off both sites: it rebuilds and redeploys each without the videos, checks by request that no file of theirs is served, and deletes the older deployments. Run it for the hosted full report (`hosted/preview.toml`, the default) and the public results viewer (`hosted/public.toml`). The second run finds the records already withdrawn and only rebuilds its site. See `hosted/README.md`.

	```bash
	uv run python -m hosted takedown <video_id> [<video_id> ...]
	uv run python -m hosted takedown --config hosted/public.toml <video_id> [<video_id> ...]
	```

4. Rebuild the manifest and the data from your existing cache. Withdrawn videos are not fetched, and their audio and metadata leave `data/`.

	```bash
	uv run python -m dataset.build --update-manifest --data-dir data
	uv run twasr check-data data
	```

5. Check that the programme's videos are gone from `dataset/rebuild_manifest/params.json` and `segments.jsonl`, then delete the cached originals: `rm -rf data/cache/<video_id>` for each withdrawn video.
6. Remove it from both Hugging Face repositories, history included:

	```bash
	uv run python -m dataset.push dataset --data-dir data --withdraw
	uv run python -m dataset.push results --withdraw
	```

	The first deletes the programme's clips, uploads the new metadata, card and `dataset.json`, squashes the history, deletes every tag (each points into the squashed history, and the older ones hold the withdrawn audio) and tags the new revision. The second deletes every line on a withdrawn video from every `predictions.jsonl` and per-utterance file of the results repository, deletes the `summary.public.json` files of the runs that changed until they are scored again on the new revision, and squashes its history. Both cards list the withdrawn programmes. Both commands print any other branch or pull request that may still hold old files; delete those, or recreate the repository and push again.

7. Open a pull request and merge it. Rescore the affected runs on the new revision.
8. Tell the sender what was removed and when.
