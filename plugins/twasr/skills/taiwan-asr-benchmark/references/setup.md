# Set up the toolkit and the data

## The toolkit

twasr ships in the benchmark repository, together with the dataset pipeline and the reference models. Clone it outside the user's engine repository, so that benchmark data can never enter the engine's git history. A folder beside the engine repository works. Use another place if the user has one, on a disk with a few GB free.

```bash
git clone https://github.com/open-taiwan-speech/Taiwan-ASR-Benchmark "$TWASR_HOME"
cd "$TWASR_HOME" && uv sync
uv run --project "$TWASR_HOME" twasr --version
```

You need git, [uv](https://docs.astral.sh/uv/) and Python 3.11 or later. If the checkout exists already, update it with `git -C "$TWASR_HOME" pull` and run `uv sync` again. Note the commit (`git -C "$TWASR_HOME" rev-parse --short HEAD`) for the summary at the end.

The checkout's environment scores, compares and writes reports. Commands that score are written `uv run --project "$TWASR_HOME" twasr ...` in these files, so they work from any folder. `twasr run` may need the engine's environment instead; [adapter.md](adapter.md) says when.

## The data

The same segments reach users two ways. Ask the user which one to use. The download is quicker; the rebuild needs no access request.

### Download from Hugging Face

> The dataset `open-taiwan-speech/taiwan-asr-benchmark` is gated: the user requests access on its page and approval is automatic. If its page says the repository does not exist, tell the user and offer the rebuild.

1. The user requests access at https://huggingface.co/datasets/open-taiwan-speech/taiwan-asr-benchmark with their name, affiliation and intended use, and accepts the terms: research and evaluation only, no redistribution, no training or tuning of any model. Approval is automatic. Only the user can accept these terms, so never do it for them.
2. The user logs in with `hf auth login`, or sets `HF_TOKEN` in the shell that started you. Never write the token into a file.
3. Download the revision that matches the checkout. Its name is `v<version>-<hash>`, and the checkout prints it:

	```bash
	REVISION=$(uv run --project "$TWASR_HOME" python -c "from twasr.data import REBUILD_MANIFEST, manifest_revision; print(manifest_revision(REBUILD_MANIFEST).name)")
	hf download open-taiwan-speech/taiwan-asr-benchmark --repo-type dataset --revision "$REVISION" --local-dir "$TWASR_HOME/data"
	```

	For one language only, add `--include "nan-TW/*" --include dataset.json` with the language wanted. If the revision does not exist on the Hub, the checkout is newer or older than the published data: update the checkout with `git pull` and try again, or offer the rebuild.

4. Note the revision for the summary. The download's `dataset.json` names it, and `twasr run --dataset-revision "$REVISION"` records it in `run.json`.

The download has the layout twasr reads, the one the rebuild writes: `<language>/metadata.jsonl` and `<language>/audio/<id>.flac` for each of `nan-TW`, `hak-TW`, `zh-TW` and `en`, with `dataset.json` beside them. If a download has another layout, such as Parquet files, stop and tell the user. Do not convert it yourself, because a conversion can change the references.

### Rebuild from the public broadcasts

```bash
cd "$TWASR_HOME" && uv run python -m dataset.build --verify --data-dir data
```

- It needs `ffmpeg` and `ffprobe` on the `PATH`.
- It downloads the audio and captions of 86 videos from YouTube. The user downloads them and is responsible for doing so lawfully. Say this before you start, and point at "Your responsibility when you rebuild" in `$TWASR_HOME/dataset/README.md`.
- If it stops, run the same command again. It resumes and downloads nothing twice.
- Exit 0 means every segment matched the published hashes. Exit 1 means some segments are missing or differ, usually because a video was deleted or re-edited. The rebuild keeps only matching segments, so the copy is still the benchmark's data, only smaller. Quote the matched count from `data/build_report.json` with any score. Exit 2 means the checkout and its manifest disagree. Update the checkout and try again.

### Check the data

```bash
uv run --project "$TWASR_HOME" twasr check-data "$TWASR_HOME/data"
```

It hashes every reference and compares it, with the segment's id, language, reference type and scoring status, against the rebuild manifest committed in the checkout. It also checks that each audio file is there, in the format the manifest names. Then it prints per language how many segments match, are missing or have another problem. It prints ids and counts only, never reference text.

- **Everything matches (exit 0).** This copy holds exactly the published references, however it was obtained. A download and a rebuild that both match fully hold the same references. That is how the two ways are shown to be the same data.
- **Some segments are missing and nothing else is wrong (exit 1).** This is normal for a rebuild after a video went offline, and for a download of some languages only. The scores cover fewer segments; say how many.
- **Any segment differs, is extra, or has no audio or audio in another format (exit 2).** This copy is not the benchmark's data. Stop and tell the user.

The download's FLAC files are the bytes of the build it was uploaded from, encoded with the ffmpeg version its card names. A rebuild with the same ffmpeg version wrote the same bytes for every clip when the maintainers checked; another ffmpeg version may encode the same sound into other bytes, and how much that moves a score has not been measured.

`twasr score` checks the scored references against the same rebuild manifest and records the revision they match in `summary.public.json` (`dataset.rebuild_manifest`). If it prints "NOT the benchmark's data", stop and tell the user: the numbers are not benchmark scores.

## Manifests

A manifest lists each clip's id, absolute audio path, language, sample rate and duration, with no reference text. `twasr manifest` checks every entry against the contract as it writes it. Write the full one and a smoke one from the data:

```bash
uv run --project "$TWASR_HOME" twasr manifest "$TWASR_HOME/data" -o "$TWASR_HOME/runs/manifest.jsonl"
uv run --project "$TWASR_HOME" twasr manifest "$TWASR_HOME/data" -o "$TWASR_HOME/runs/smoke.jsonl" --per-language 5
```

`--per-language 5` takes five clips per language, spread over the clip lengths, so the smoke set includes the longest clips. `--language` keeps one language, and can be repeated. The full manifest also holds the segments that dataset review leaves out of scoring. Run them anyway: `twasr score` skips them, and deciding what is scored is not the run's job.
