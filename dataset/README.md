# Dataset sources and rebuild pipeline

This directory holds the source registry and the pipeline that turns 37 public-TV YouTube videos into benchmark segments. The same segments reach users two ways:

- The gated Hugging Face dataset `open-taiwan-speech/taiwan-asr-benchmark` ships the cut audio and the references.
- The public rebuild path below lets you cut the same segments yourself from the original links. The rebuild checks each segment against `rebuild_manifest/` and reports what it could not reproduce.

| Path | Contents |
| --- | --- |
| `sources.yaml` | One record per source video: URL, language config, reference type, caption track, rights holder. The only home of rights information. |
| `registry.py` | Strict parser for `sources.yaml`. A record without a rights holder fails. |
| `captions.py` | WebVTT parsing and reference cleaning. |
| `segments.py` | Merging cues into segments, segment ids, reference hashes. |
| `media.py` | Download with yt-dlp, decode and cut with ffmpeg. |
| `manifest.py` | Reading, writing and checking the rebuild manifest. |
| `build.py` | The command line: build, rebuild and verify. |
| `review.tsv` | One row per doubtful segment: why it is doubtful and whether it is scored. The only file that decides which segments are scored. |
| `review.py` | Parser for `review.tsv`. Copies its statuses into the manifest. |
| `flag.py` | The automatic checks that write the `auto` rows of `review.tsv`. |
| `rebuild_manifest/` | Segment boundaries, reference hashes and review statuses. No caption text. |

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

The exit code is 0 when every segment matched, 1 when any segment is missing or mismatched, and 2 when the manifest does not fit the registry or the code (for example after a change to the cleaning rules without a new manifest). The report lists the ids of mismatched and missing segments, how many videos were retrieved, and the audio format chosen for each video.

To resume after an interruption, run the same command again. Every step checks for its finished output first, so nothing is downloaded or cut twice, and leftover temporary files are discarded. A second build started on the same data directory stops at once, on Linux and macOS.

A video that has been deleted or re-edited since the manifest was made shows up as missing or mismatched segments. Rebuilds made at different times can therefore hold different subsets. Quote the matched count from your report when you publish a score.

To check a copy you already have, downloaded or rebuilt, run `uv run twasr check-data data`. It compares each segment's id, language, reference hash, reference type, scoring status and audio format with `rebuild_manifest/`, and prints ids and counts only. It exits 0 when every segment matches, 1 when some are only missing, and 2 when the copy is not the benchmark's data. An installed twasr carries the rebuild manifest of its own version; `--rebuild-manifest` names another.

## Build a new manifest

Maintainers use the build mode after changing `sources.yaml`, the cleaning rules or the segmentation:

```bash
uv run python -m dataset.build --update-manifest --data-dir data
```

The build mode segments the captions afresh, writes the dataset into `data/`, and rewrites `dataset/rebuild_manifest/`. It refuses to rewrite the manifest if any video failed. Without `--update-manifest`, the new manifest goes to `data/rebuild_manifest/` only.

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

A scan of every reference in version 0.2.0 finds no caption timing, no tags, no HTML entity left encoded, and no control, zero-width or format character. Two references hold a private-use code point, a glyph of the broadcaster's font that no system can output. `flag.py` marks those two `markup`. No caption track repeats roll-up lines, but 16 pairs of consecutive cues repeat word for word. `flag.py` marks the 12 segments that contain one `repeated_cue`.

Segments merge consecutive kept cues into spans of 5 to 30 seconds. A segment never crosses a dropped cue or a gap longer than 1 second. Inside a stretch of speech, each segment ends at the widest pause that keeps it within bounds. A stretch shorter than 5 seconds produces no segment. A segment id is `<video_id>_<start_ms>_<end_ms>` with seven-digit zero-padded milliseconds, so it depends only on the video and the times.

Most cues touch the next one with no gap: 4,104 of 4,836 cue boundaries in 我們的島, and 2,649 of 2,810 in 台灣記事簿. Where cues touch, the caption timing sometimes puts a word on the wrong side of the cut. So among touching boundaries, a segment ends at the one where the audio is quietest at the caption's time, measured as the mean energy of the 100 ms around it. A real caption pause of 100 ms or more still comes first. Cut times stay caption times, so a rebuild needs no audio analysis, and loudness is summed in integers, so every machine plans the same segments. Segments became shorter on average: 2,183 instead of 1,988 for the same hours.

A Whisper large-v3 pass counted the cuts between touching segments where a word lands on the wrong side, against the reference of either neighbour:

| Programme | Version 0.1.0 (caption timing) | Version 0.2.0 (quietest boundary) |
| --- | ---: | ---: |
| 我們的島 | 1 of 75 | 0 of 91 |
| The Chain Maker | 16 of 55 | 17 of 79 |
| T-Flash | 8 of 62 | 7 of 83 |
| Sustainable Footprints | 1 of 46 | 3 of 70 |
| Cover to Cover | 0 of 4 | 0 of 4 |
| All English | 25 of 167 (15%) | 27 of 236 (11%) |

The remaining English errors sit mostly in The Chain Maker, where 12 of 17 cuts come before the speaker's last word: its captions end early, and no choice among caption boundaries fixes that. Moving each boundary into the quietest 100 ms within half a second was tried first and doubled the English errors (52 of 170), because the quietest moment nearby is often a pause between other words.

A segment's reference is the cleaned text of the kept cues whose midpoint lies inside its span. The build and the rebuild both use this rule, which is why a rebuild can recompute the exact text from the manifest's times.

## Which segments are scored

Every segment stays in the dataset. A segment the checks find doubtful keeps its audio and reference, carries its flag, and is left out of scoring by default. `review.tsv` has one row per doubtful segment, sorted by id:

| Column | Meaning |
| --- | --- |
| `id` | Segment id |
| `review` | `auto`: a check raised the flag. `manual`: the owner flagged the segment by hand. `cleared`: the owner overrode the flag. |
| `flag` | Why the segment is doubtful, from the closed list below |
| `spoken_language` | The language heard, where a check names one that differs from the programme's |
| `evidence` | The numbers the check read, as `name=value` pairs. Never caption text or transcripts. |

A segment is scored when it has no row or its row says `cleared`. Metadata and the manifest carry `scored`, `flag`, `review` and `spoken_language` for every segment, null where there is no row.

| Flag | Meaning |
| --- | --- |
| `markup` | The reference holds text nobody said: caption timing, tags, HTML entities, control or private-use characters. |
| `repeated_cue` | A cue repeats the cue before it word for word. The speaker may have said it twice, or the captions may show one utterance twice. |
| `language_mismatch` | The speech is not in the programme's language. `spoken_language` says which it is: `zh-TW` (Mandarin), `nan-TW`, `hak-TW`, `ja`, `ko`, or `und` when the check cannot name it. |
| `reference_mismatch` | The reference does not follow the speech: the models hear almost no speech where it has words, or, in 我們的島 and the English programmes, both models' transcripts are far from it, or the two models agree with each other and reproduce less than 60% of it word for word. |

Nobody listens to the clips, so the flags are final unless the owner edits a row. To change one, edit its line in `review.tsv`: set `review` to `cleared` to score the segment again, or add a line with `review` set to `manual` to exclude one. Then check the file and copy the statuses into the manifest:

```bash
uv run python -m dataset.review
```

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
- Taigi, Hakka or another language in 我們的島: Qwen writes a dialect character, or identifies a language other than Chinese, English, Japanese or Korean. The dialect is named only when Qwen wrote two characters of one kind.
- Japanese, Korean or English in a Han-script programme, and Mandarin in an English one: Qwen identifies that language. Qwen calls Hakka speech Cantonese, Thai or Malay, and Amis speech Malay or Hindi, so only these four language names are trusted.
- `reference_mismatch`, in any programme: Whisper and Qwen both write less than 30% as many tokens as the reference.
- `reference_mismatch`, in 我們的島 and the English programmes, whose captions are meant to be verbatim: the error rate of both Whisper and Qwen against the reference is 0.6 or more, or Whisper and Qwen agree with each other (edit distance at most 0.35 of the longer transcript) and neither reproduces 60% of the reference in runs of matching tokens (four Han characters, or two English words). The second rule separates a rewritten caption from an edited one: a caption that only leaves out fillers and repeats keeps its words in the speech, so its coverage stays high however many words the speaker added. No segment of the three other English programmes falls below 60%.
- The error rules skip Taigi and Hakka references. They are Mandarin renderings, and every one of 8 `nan-TW` segments those rules flagged when they applied there was a faithful rendering in other words or number formats.

Two Hakka models were tried and left out. `NUTN-KWS/Whisper-Taiwanese-Hakka-model-v0.2.6` wrote text unrelated to the audio, and `adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0` did not separate Hakka speech from Mandarin any better than the Mandarin models.

### What the flags cost and what they leave

The owner chose recall: a good segment wrongly excluded only makes the scored set smaller, while a wrong-language segment left in corrupts a language column. The thresholds follow that choice.

Precision was measured by reading model transcripts, not by listening. A segment counts as Mandarin when the Mandarin models and Qwen's dialect-aware output both read as Mandarin, and as dialect when Qwen writes dialect function words or the Mandarin models fail where the Taigi model does not. Most readings were made on the segments of an earlier plan of the same audio and carried over to a segment that shares at least 60% of its time with the one read; the rest were drawn at random from the flags no earlier reading covered.

| Flag | Config | Flagged | Read | Real problem | False alarm | Unclear |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| `language_mismatch`, Mandarin | hak-TW | 160 | 59 (44 carried over, 15 at random) | 49 (43 Mandarin, 6 mixed) | 8 | 2 |
| `language_mismatch`, Mandarin | nan-TW | 62 | 42 (30 carried over, 12 at random) | 21 (14 Mandarin, 7 mixed) | 19 | 2 |
| `language_mismatch`, `reference_mismatch` | zh-TW | 20 | all | 18 (Taigi or Amis speech) | 2 | 0 |
| `language_mismatch`, Japanese or Korean | hak-TW | 5 | all | 5 | 0 | 0 |
| `reference_mismatch` | en | 34 | 17, including the 4 nearest the threshold | 17 (captions rewritten) | 0 | 0 |
| `reference_mismatch` | hak-TW | 1 | all | 0 | 0 | 1 |
| `repeated_cue` | all | 12 | all, Whisper on both cues | 5 (said once) | 4 (said twice) | 3 |
| `markup` | all | 2 | all | 2 | 0 | 0 |

Scaled to all flags, about 55 of the 296 excluded segments (19%) are false alarms. Half of them are Taigi narration in 台灣記事簿 that every model renders close to the Mandarin caption: the `nan-TW` Mandarin rule is right only about half the time. Requiring Whisper to be within 0.1 of Breeze-ASR-26 instead of 0.2 would halve those false alarms and miss about one Mandarin segment in seven; recall won.

To estimate what is left, the 25 unflagged segments read at random per config on the earlier plan were carried over the same way:

| Config | Scored | Problems found |
| --- | ---: | --- |
| hak-TW | 321 | 23 still scored: none all in Mandarin, 1 mixed, 2 unclear. |
| nan-TW | 308 | 20 still scored: none all in Mandarin, 2 mixed. |
| zh-TW | 712 | 25 read: none. A read of every unflagged segment of the three videos with dialect speech, on the earlier plan, leaves one still scored: a mix of Taigi and Mandarin (`9wj_XpKIyV0_1944242_1962927`) that the two models transcribe differently. |
| en | 546 | Outside Sustainable Footprints, no reference reproduced below 60%. Its 51 scored segments are edited (below). |

So 3 of 43 scored Hakka or Taigi segments read (7%) still mix in Mandarin, 5 counting the unclear ones. None of the 43 is all Mandarin, which bounds that share at about 7% at 95% confidence.

## What the references are, and what the checks miss

The references are the broadcasters' own captions. No person has checked them against the audio, and none will. Taigi and Hakka captions are Mandarin renderings, not transcripts. English captions are sometimes edited into fluent English, and 我們的島 captions leave out fillers and false starts.

The checks catch caption-file residue, repeated cues, speech in a language Qwen3-ASR writes or names differently from the programme's, and verbatim references that the speech does not follow. They miss:

- segments that mix languages but are mostly in the programme's one;
- edited captions that keep most of their words in the speech, such as 我們的島 captions without the speaker's fillers;
- single wrong or missing words in a caption;
- any error in a Taigi or Hakka reference that is still in Mandarin, since a rendering can differ from any model's in every word;
- background music, overlapping speakers and on-screen text that no check looks for.

How far each programme's captions sit from the speech, over its scored segments: the median and 90th percentile of the better of Whisper's and Qwen's error rates against the reference (WER for English, CER otherwise; Breeze-ASR-26 CER for 台灣記事簿), and the share of segments above 0.3. Most of a few points of error is the models' own; a median far above that means edited or rendered captions.

| Programme | Config | Segments | Excluded | Median | 90th percentile | Above 0.3 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 我們的島 | zh-TW | 732 | 20 | 0.06 | 0.19 | 2% |
| The Chain Maker | en | 236 | 0 | 0.04 | 0.11 | 0% |
| Cover to Cover | en | 146 | 0 | 0.04 | 0.17 | 3% |
| T-Flash | en | 113 | 0 | 0.02 | 0.07 | 0% |
| Sustainable Footprints | en | 88 | 37 | 0.33 | 0.46 | 61% |
| 台灣記事簿 | nan-TW | 371 | 63 | 0.27 | 0.45 | 40% |
| 客家新聞雜誌 | hak-TW | 357 | 141 | not measurable | | |
| 誰來作客 | hak-TW | 140 | 35 | not measurable | | |

Sustainable Footprints (`E_cGvcUsyaI`, one interview) is the one programme whose English captions are rewritten rather than transcribed. Its 34 segments furthest from the speech are excluded, and 3 more for repeated cues. The other 51 keep at least 60% of their words in the speech and stay scored, so an English score that leans on them will look worse than the engine is. 台灣記事簿 references are Mandarin renderings, so a Taigi engine is scored on translation as much as on recognition.

## What the manifest contains

`rebuild_manifest/params.json` pins what a rebuild needs: the dataset version, the cleaning version, the segmentation limits and the constants of the boundary choice, the yt-dlp format selector, the audio format, and the caption track and segment count for each video.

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

## Your responsibility when you rebuild

The broadcasts and their captions belong to the rights holders named in `sources.yaml`: the Public Television Service Foundation (PTS) for 公視台語台, 我們的島 and TaiwanPlus, and Hakka TV for the Hakka programmes. This project holds no licence for them. The YouTube Terms of Service forbid downloading content unless YouTube shows a download option or the rights holder allows it.

When you run the rebuild, you download the content yourself and you are responsible for doing so lawfully. Use the result only for research and evaluation. Do not redistribute the audio or the references, and do not train models on them. Delete your copy if a rights holder asks, or when a programme is taken down here.

## Takedown procedure

Rights holders can write to miblue119@gmail.com or open an issue on the GitHub repository. Requests are handled within 7 days.

A rights holder's takedown request outranks every other task (`AGENTS.md`). To remove one programme:

1. Acknowledge the request to the sender.
2. Create a branch named `data/takedown-<programme>`.
3. In `sources.yaml`, delete every record of the programme and bump `version`, for example from `0.2.0` to `0.3.0`.
4. Rebuild the manifest from your existing cache. Removed videos are not fetched again.

	```bash
	uv run python -m dataset.build --update-manifest --data-dir data
	```

5. Check that the programme's videos are gone from `dataset/rebuild_manifest/params.json` and `segments.jsonl`.
6. Delete the cached originals: `rm -rf data/cache/<video_id>` for each removed video.
7. Open a pull request and merge it.
8. Push the new version to Hugging Face. Deleting files in a new commit leaves them in the repository history, so squash the history (`HfApi().super_squash_history(repo_id, repo_type="dataset")`) or recreate the repository.
9. Tell the sender what was removed and when.
