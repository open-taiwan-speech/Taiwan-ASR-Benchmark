# Reference model adapters

This directory holds how each reference model is run through the [engine contract](../docs/adapter-contract.md): one registry file per model, one adapter module per model family, and one build script per Python environment. Open-weight models and commercial APIs share the registry and the commands; [docs/api-baselines.md](../docs/api-baselines.md) covers what is particular to the APIs. Nothing here is imported by `twasr`, and `twasr` gains no model dependency.

```
adapters/
  models/<name>.toml   the registry: what the model is and how it is run
  <family>.py          an adapter: transcribe(audio_path, language) -> str
  envs/<env>.sh        builds one environment; <env>.in and <env>.txt pin its packages
  api/                 the commercial API adapters and their HTTP client, standard library only
  registry.py          reads and validates the registry
  __main__.py          python -m adapters list | run | smoke | record-result
```

## Quick start

Model environments are large and conflict with each other, so they live outside the repository, under `$TWASR_ENVS` (default `~/.local/share/twasr/envs`). Weights are read from the Hugging Face cache (`HF_HUB_CACHE`) and are never downloaded by an adapter.

```bash
export TWASR_ENVS=/data/twasr-envs HF_HUB_CACHE=/data/hf-cache/hub   # disks with room

uv run python -m adapters list                      # the registry as a table
bash adapters/envs/hf.sh                            # build one environment
hf download MediaTek-Research/Breeze-ASR-26 --revision 7b992682e7f5ceedd0a41ebec240f01ba469d19e

# A manifest from a dataset directory (it carries no reference text).
uv run twasr manifest data -o runs/manifest.jsonl
uv run twasr manifest data -o runs/smoke.jsonl --per-language 5

# Smoke-test one model: twasr run, twasr validate, then a summary.
uv run python -m adapters smoke breeze-asr-26 runs/smoke.jsonl -o runs/smoke/breeze-asr-26

# Run one model over a manifest. Running the same command again resumes.
uv run python -m adapters run breeze-asr-26 runs/manifest.jsonl -o runs/breeze-asr-26
uv run twasr validate runs/manifest.jsonl runs/breeze-asr-26
```

An API model runs the same way. It needs no environment or weights, only its key in the variable its `[api]` table names, for example `OPENAI_API_KEY=... uv run python -m adapters smoke gpt-transcribe runs/smoke.jsonl -o runs/smoke/gpt-transcribe`.

`run` starts `twasr run` inside the model's environment with the Python-callable driver:

```bash
TWASR_MODEL=adapters/models/<name>.toml $TWASR_ENVS/<env>/bin/twasr run MANIFEST -o OUT \
	--python <adapter module>:transcribe --engine <name> \
	--model-id <repo id> --model-revision <pinned commit> --access open-weights \
	--decoding '<the [decoding] table as JSON>'
```

Everything on that command line comes from the registry file, so `run.json` records the pinned revision and the decoding settings that the adapter actually used. An API model runs in this repository's environment, and its revision is the date its run started, kept when the run resumes. Any option `run` does not know is passed on to `twasr run`, for example `--limit 5` or `--no-language-hint`.

`smoke` writes `smoke.json` next to the predictions: per language the number of clips, non-empty answers, errors and repetition loops, the script the text came out in, and overall the peak GPU memory of the run, the load time, the seconds per clip, and the time a full run would take: the load time plus that rate times the clips in the rebuild manifest. For an API model it adds the totals of the run's per-call log, `api_calls.jsonl`: calls, failures, retries, cost and the model versions the vendor reported. It holds counts only, never transcript text. On a shared GPU, wrap the command in `flock <lock file>`.

## The registry

`uv run python -m adapters list` prints every model with its pinned revision, environment, licence, per-language support and smoke-run measurements. The fields of a registry file:

| Field | Meaning |
| --- | --- |
| `name` | The file name. Used as `engine` in `run.json`. |
| `model_id`, `revision` | Hugging Face repo id and the full commit hash of the snapshot that is run. An `api` or `private` entry may leave `revision`, `env` and `params_b` out; an `api` entry without a `revision` is dated by its run. |
| `adapter`, `env` | The adapter module and the environment it runs in. |
| `access`, `license`, `license_note`, `gated` | `open-weights` or `api`; the licence as the pinned snapshot states it, or for an API the vendor terms that govern it and what they say about benchmarking. |
| `params_b` | Parameters, in billions. |
| `output_script` | Script of Mandarin output with these settings: `Hant`, `Hans`, `mixed` or `Latn`. Observed, not claimed. |
| `max_audio_s`, `long_form` | Longest audio decoded in one pass, and what the adapter does beyond it. Benchmark clips are 5 to 30 s. |
| `[languages.<code>]` | For each of `zh-TW`, `nan-TW`, `hak-TW`, `en`: `support` (`supported`, `experimental` or `unsupported`, as the model's own documentation claims) and `model_language` (what the adapter passes to the model). |
| `no_hint_language` | What the adapter passes when the run withholds the language hint. |
| `[decoding]` | Every setting that affects the output. Copied into `run.json`. |
| `[contamination]` | `flag` (`clean`, `low`, `possible`, `unknown`, `high`) and `basis`: how likely the training data overlaps the benchmark's broadcast sources. |
| `[provenance]` | Where the model comes from and when it was released, each date beside the URL it was read from. `source_url`: the page a reader opens, the Hub page of the repo that was run or the vendor's page for an API. `released`: the earliest date the maker stated that the weights, or the API model, were available (`YYYY-MM-DD`, `YYYY-MM` when the maker gives only a month, or `unknown` with a `note` saying what was checked), and `released_source`. Open weights only: `revision_date`, when the files `weight_files` names (the ones the adapter loads) were last changed at the pinned revision, in UTC, with `revision_source`, the Hub commit that changed them; `hub_created` and `hub_created_source`, the repo's creation. Optional: `paper_url`, `code_url`, `note`. |
| `caveats` | What a leaderboard reader needs to know. |
| `[domain_mismatch]` | Optional. `basis`: what the model was trained on and how that differs from broadcast speech. Its presence lists the model apart from the comparison on results pages: in the table only, in its own group. |
| `[[components]]` | Anything else the model needs, pinned: another Hub repo or a vendor code repository. |
| `[api]` | For an `api` entry only: `vendor`, `endpoint`, `key_env` (the environment variable holding the key), `[api.price]` (`usd_per_audio_hour`, token prices where the vendor bills tokens, `basis`, `source`), `[api.data]` (`training`, `retention`, `opt_out`, quoted from the vendor, and their `sources`), and one `[[api.runs]]` per full run over the benchmark, because an API result is a dated snapshot: `date`, `dataset`, `clips`, `passes`, `served_model` (what the vendor said it served), `failed_clips`, `s_per_clip`, `cost_usd` (all passes), `usd_per_audio_hour`, and, for more than one pass, `identical_share` (clips with the same text in every pass) and `max_range_points` (the largest spread of a language's error rate across passes). |
| `[smoke]` | Measurements from a smoke run on one machine. Not a benchmark result. An API entry has no `hardware`, `peak_gpu_mem_mib` or `load_s`, and may give `cost_usd`. |
| `[[results]]` | One record per scored run over the benchmark, oldest first, written by `record-result`: `date`, `dataset`, `normaliser`, `model_revision` (the entry's pinned revision, or for a hosted model with none the date of the run), `status` (`preview` or `official`), `clips` (the clips the run was scored over), `complete` (every one of them answered), `passes` and, beyond one pass, `recorded_pass`, the `summary_sha256` and `predictions_sha256` that tie the record to the file it was made from, a `note`, and `not_run` naming the benchmark languages the run did not score. Per language a `[results.languages.<code>]` table: `sent` (the code the adapter passed, `""` where the model chose), `reference_type`, `metric`, `error_rate` and `ci95` as percentages, `utterances`, `chrf` and `script_fidelity` as shares where the summary has them, `error_rate_range` across the passes, and `missing_predictions` or `failed_predictions` where a clip went unanswered. |

**Release dates.** `released` is what a reader means by released, and it can trail the weights by months: a repo is often created private and opened later. Where the maker states no date, `released` stays `unknown` and `released_about` may give an estimated month (`YYYY-MM`) with `released_about_basis` saying what public record it rests on; the results page prints it marked as an estimate (約 / about). `revision_date` is what bounds the training data. A clip uploaded after it cannot be in those weights' training data, so the report counts, per language, the episodes uploaded after it. The count uses YouTube upload dates, and a programme can air on television first, so it is an upper bound. An experiment carries its reference entry's `[provenance]` unchanged, and a test fails if the two differ. `uv run python scripts/check_provenance.py` reads the Hub dates of every open-weight entry again and fails on any difference (a gated repo needs `HF_TOKEN`).

**Unsupported is not the same as bad.** Every model is run on all four languages. Where a model has no Taigi or Hakka mode, the adapter passes the most sensible setting (usually Mandarin) and the registry says `support = "unsupported"`. A leaderboard must show that cell as unsupported, not as a high error rate.

What every model is sent, and what changed when we varied it, is recorded in [`docs/language-codes.md`](../docs/language-codes.md).

**Leaving the language open is not neutral for a Whisper fine-tune.** Transformers picks the language from the step after `<|startoftranscript|>`, and a fine-tune trained with one fixed language token may no longer use that step. Breeze-ASR-26 puts on average more than 98% of its probability there on a second `<|startoftranscript|>`, and less than 1% on all 99 language tokens together, so detection picks from the remainder: on 60 Mandarin clips of dataset 0.2.0 it chose `zh` 31 times and an unrelated language for the rest. Before an entry sends `""`, run `scripts/probe_whisper_language.py` on a few clips of each language: it prints the token detection picks, the probability language tokens hold at that step, the prefix the model chooses unforced, and the prompt the adapter actually sends.

**Decoding policy.** Each model runs with its vendor's documented default recipe, the same for all four languages, with no prompt unless the vendor's recipe has one, one clip per call, deterministic where the model allows it. Adapters return the model's raw text: no script conversion and no normalisation, which belong to `twasr score`.

**A language code on a model card is not proof the model accepts it.** Taiwan Tongues' card and README list `nan` and `hak`, but only as example values of the training script's `--language` option. The released vocabulary holds the 99 stock Whisper language tokens, and faster-whisper and transformers both reject `nan` and `hak` with an error. Check the tokenizer and the vendor's own inference code before you map a language, and say in the entry's `note` what is sent instead and why.

**Experiments.** An entry whose name extends another's, such as `taiwan-tongues-asr-ce-api`, runs the same weights another way, to answer a question about the reference entry's recipe. Its first caveat starts with "Experiment, not the reference recipe" and says why it exists, and its runs say so in their notes.

**Smoke verdicts** say whether the setup works, not how accurate the model is. Each comes from five clips, compared with broadcaster captions that no human has verified: `sensible` when the median clip's error rate is at most 0.6, `poor` up to 0.9, `garbage` beyond that (unrelated text, repetition loops or the wrong language), and `empty` when nothing came out. For Taigi and Hakka the references are Mandarin renderings, so even a good model sits well above zero. A smoke run is not a benchmark result.

## Recording a result

A score says nothing without the dataset version, the normaliser version and the model revision it was measured with, so each scored run over the benchmark goes into the entry as a dated `[[results]]` record that carries all three, beside the language codes and the revision it belongs to. `record-result` writes the record from the run's `summary.public.json`, which holds scores and counts and no text:

```bash
uv run python -m adapters record-result breeze-asr-26 runs-scored/breeze-asr-26 --note "..."
uv run python -m adapters record-result gpt-transcribe runs-scored/gpt-transcribe-run2 \
	--range-from runs-scored/gpt-transcribe-run1 --range-from runs-scored/gpt-transcribe-run3 \
	--pass 2 --note "..."
```

No record is typed by hand. The command reads the summary and the entry and nothing else: no predictions, no alignments, no reference text. It refuses a summary of another model, another revision or other decoding settings, one scored over a manifest rather than the whole dataset, and one scored with the clips dataset review leaves out. It restores the file if the record it built would not pass validation. Running it again over the same summary changes nothing, because each record names the sha256 of the summary it came from. The other passes of a repeated run go in with `--range-from`, one each, which gives every language the lowest and highest rate across the passes. [docs/api-baselines.md](../docs/api-baselines.md) decides which pass an API publishes.

An experiment that answers a question about one language is scored over a manifest of that language's clips, and its record covers that language and names the other three under `not_run`. A run of all four languages over a manifest is a partial run, not a result of the benchmark, and `record-result` refuses it.

**Every record is a preview** until the dataset is final. `status = "preview"` says so, the official reruns follow then and `--official` marks them, and the `note` says what a reader of that run needs to know. The references behind every rate are broadcaster captions that no person has checked, and the Taigi and Hakka references are Mandarin renderings, so those rates are not plain transcription accuracy. These records are the registry's own copy of what was measured. Results are published on the leaderboard, in `leaderboard/results/`, once that branch merges. CI generates that folder from submitted predictions and nobody edits it by hand.

## Environments

Each script builds its environment from nothing with uv: a virtual environment at `$TWASR_ENVS/<env>`, the packages pinned in `<env>.txt` (compiled from `<env>.in`; `bash adapters/envs/<env>.sh --compile` re-resolves it), any vendor code checked out at a pinned commit under `$TWASR_ENVS/<env>/src/`, and this repository's `twasr` without its dependencies. uv's cache and the Pythons it downloads are kept under `$TWASR_ENVS` too.

| Environment | Models | What pins it |
| --- | --- | --- |
| `hf` | Whisper family, Cohere Transcribe and Fun-ASR-Nano on Transformers; Taiwan Tongues on faster-whisper | torch 2.16.0 (CUDA 13.2 wheels), transformers 5.27.1, faster-whisper 1.2.1 |
| `blackbear` | BlackBear-ASR | The vendor package's own pins: torch 2.11.0, transformers 5.14.1, plus `einops`, which its Triton kernels need but its metadata omits |
| `qwen` | Qwen3-ASR 1.7B and 0.6B | `qwen-asr` 0.0.6, which pins transformers 4.57.6 |
| `firered` | FireRedASR2-AED and FireRedASR2-LLM | The vendor repository's pins (torch 2.10.0, transformers 5.1.0) plus `kaldi-native-fbank` and `peft`, which its code imports but its metadata omits; vendor code at a pinned commit |
| `mimo` | MiMo-V2.5-ASR | The vendor's pins exactly: torch 2.6.0 (CUDA 12.4 wheels), transformers 4.49.0 and a prebuilt flash-attn 2.7.4 wheel; vendor code at a pinned commit |

Things the scripts do not install:

- An NVIDIA driver new enough for the CUDA build of each environment's torch (the reference machine has driver 580.126.09).
- For Taiwan Tongues, CUDA 12 cuBLAS (`libcublas.so.12`) on the system library path. CTranslate2 4.9.5 loads it, and `hf`'s torch ships CUDA 13 libraries only. The reference machine has the CUDA 12.8 toolkit installed.
- Model weights. Fetch each pinned snapshot with `hf download <repo id> --revision <revision>`; BlackBear-ASR is gated and needs an accepted access form.

A run is started offline (`HF_HUB_OFFLINE=1`, `USE_HUB_KERNELS=NO`), so a missing file fails at once instead of being downloaded.

## Adding a model

1. Write `adapters/models/<name>.toml`, `[provenance]` included. `tests/test_adapters.py` validates every file in that directory, and `scripts/check_provenance.py` prints the Hub dates to record.
2. Reuse an adapter module if the model's family has one. Otherwise write `adapters/<family>.py`:

	```python
	import functools

	from adapters import registry


	@functools.cache
	def _engine():
	    import torch  # heavy imports stay inside the loader

	    model = registry.selected()
	    return load_somehow(model.snapshot(), **model.decoding)


	def transcribe(audio_path: str, language: str) -> str:
	    return _engine().transcribe(audio_path, registry.selected().model_language(language))


	registry.preload(_engine)
	```

	`registry.preload` loads the model while `twasr run` imports the module, so a broken setup fails before the first clip and the load time stays out of the per-clip timing.
3. Reuse an environment if the pins allow it. Otherwise add `adapters/envs/<env>.sh`, `<env>.in` and the compiled `<env>.txt`.
4. Run the smoke command, compare the output with the references, and record the result under `[smoke]`.
