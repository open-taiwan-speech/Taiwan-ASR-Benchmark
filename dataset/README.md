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
| `rebuild_manifest/` | Segment boundaries and reference hashes. No caption text. |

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

## Build a new manifest

Maintainers use the build mode after changing `sources.yaml`, the cleaning rules or the segmentation:

```bash
uv run python -m dataset.build --update-manifest --data-dir data
```

The build mode segments the captions afresh, writes the dataset into `data/`, and rewrites `dataset/rebuild_manifest/`. It refuses to rewrite the manifest if any video failed. Without `--update-manifest`, the new manifest goes to `data/rebuild_manifest/` only.

Bump `version` in `sources.yaml` whenever the set of segments changes. Bump `CLEANING_VERSION` in `captions.py` whenever a cleaning rule changes.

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

Each `<language>/` directory loads with `datasets.load_dataset("audiofolder", data_dir="data/nan-TW")`, which needs `datasets` with `torchcodec` installed. The records follow the schema in `docs/research/03-methodology.md` section 8.3 as far as captions allow. `text` is the cleaned reference and `text_raw` the caption text as published. `verification` is `caption_only` because no person has checked these references yet. `language` is the programme's language, and no record says which segments are spoken in another one. A Whisper large-v3 pass over every segment of version 0.1.0 found Mandarin-like speech (character error rate at most 0.2) in 67 of 460 Hakka segments and 14 of 300 Taigi segments. It also found Amis ritual speech and probable Taigi interviews in a few 我們的島 (zh-TW) segments.

## How segments and references are made

Cleaning version 1 implements step 0 of `docs/research/03-methodology.md` section 8.2. For each cue it applies these rules:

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

Segments merge consecutive kept cues into spans of 5 to 30 seconds. A segment never crosses a dropped cue or a gap longer than 1 second. Inside a stretch of speech, each segment ends at the widest pause that keeps it within bounds. A stretch shorter than 5 seconds produces no segment. A segment id is `<video_id>_<start_ms>_<end_ms>` with seven-digit zero-padded milliseconds, so it depends only on the video and the times.

Where two cues touch with no gap, the cut follows the caption timing, and the caption sometimes puts one word on the wrong side of it. The Whisper pass saw this at 12 of 167 such cuts in the English videos and at 1 of 75 in 我們的島.

A segment's reference is the cleaned text of the kept cues whose midpoint lies inside its span. The build and the rebuild both use this rule, which is why a rebuild can recompute the exact text from the manifest's times.

## What the manifest contains

`rebuild_manifest/params.json` pins what a rebuild needs: the dataset version, the cleaning version, the segmentation limits, the yt-dlp format selector, the audio format, and the caption track and segment count for each video.

`rebuild_manifest/segments.jsonl` has one row per segment, sorted by id:

| Field | Meaning |
| --- | --- |
| `id` | Segment id |
| `video_id` | YouTube video id |
| `start`, `end` | Seconds from the start of the video, millisecond precision |
| `language` | `nan-TW`, `hak-TW`, `zh-TW` or `en` |
| `reference_type` | `mandarin_rendering` or `verbatim` |
| `text_sha256` | SHA-256 of the UTF-8 cleaned reference (`text`) |

The manifest holds no caption text. A test in `tests/test_manifest.py` fails if any Han character or any field other than these appears in it.

## Your responsibility when you rebuild

The broadcasts and their captions belong to the rights holders named in `sources.yaml`: the Public Television Service Foundation (PTS) for 公視台語台, 我們的島 and TaiwanPlus, and Hakka TV for the Hakka programmes. This project holds no licence for them. The YouTube Terms of Service forbid downloading content unless YouTube shows a download option or the rights holder allows it.

When you run the rebuild, you download the content yourself and you are responsible for doing so lawfully. Use the result only for research and evaluation. Do not redistribute the audio or the references, and do not train models on them. Delete your copy if a rights holder asks, or when a programme is taken down here.

## Takedown procedure

A rights holder's takedown request outranks every other task (`AGENTS.md`). To remove one programme:

1. Acknowledge the request to the sender.
2. Create a branch named `data/takedown-<programme>`.
3. In `sources.yaml`, delete every record of the programme and bump `version`, for example from `0.1.0` to `0.2.0`.
4. Rebuild the manifest from your existing cache. Removed videos are not fetched again.

	```bash
	uv run python -m dataset.build --update-manifest --data-dir data
	```

5. Check that the programme's videos are gone from `dataset/rebuild_manifest/params.json` and `segments.jsonl`.
6. Delete the cached originals: `rm -rf data/cache/<video_id>` for each removed video.
7. Open a pull request and merge it.
8. Push the new version to Hugging Face. Deleting files in a new commit leaves them in the repository history, so squash the history (`HfApi().super_squash_history(repo_id, repo_type="dataset")`) or recreate the repository.
9. Tell the sender what was removed and when.
