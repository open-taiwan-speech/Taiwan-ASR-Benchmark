# Engine adapter contract

This page is for people who want to score a speech recognition engine on Taiwan ASR Benchmark. Your engine never imports `twasr`. It reads one file and writes two:

1. You get `manifest.jsonl`, one line per clip, with no reference text.
2. You write `predictions.jsonl`, one line per clip, with the raw text your engine produced.
3. You write `run.json`, which says what produced those predictions.

Put `predictions.jsonl` and `run.json` in one directory, the run directory. Then check it:

```bash
twasr validate manifest.jsonl runs/my-engine/
```

An engine in any language meets the contract by writing these files. If you prefer, `twasr run` can call your engine for you and write them. See [Let twasr call your engine](#let-twasr-call-your-engine). To get scores, see [Score a run](#score-a-run).

The JSON Schema for each file is in [`src/twasr/schemas/`](../src/twasr/schemas/). `twasr validate` enforces those schemas plus the rules on this page.

## manifest.jsonl

Each line is a JSON object:

```json
{"id": "hak-000123", "audio": "/home/you/.cache/twasr/v1/audio/hak-000123.flac", "language": "hak-TW", "sampling_rate": 16000, "duration": 4.21}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | string | Clip id, unique across the benchmark |
| `audio` | string | Absolute path to a local audio file that libsndfile can decode |
| `language` | string | `nan-TW` (Taiwanese Hokkien), `hak-TW` (Hakka), `zh-TW` (Taiwan Mandarin) or `en` (English) |
| `sampling_rate` | integer | Sample rate of the file in Hz |
| `duration` | number | Length of the clip in seconds |

Use `id`, `audio` and `language`. Ignore any other field, because later versions may add fields.

`twasr manifest DATA_DIR -o manifest.jsonl` writes the manifest from a dataset folder, such as the Hugging Face download. `--language` keeps one language, and `--per-language N` keeps N clips of each, spread over the clip lengths, for a smoke test. Run `twasr check-data DATA_DIR` first: it says whether the folder holds the benchmark's references and audio.

## predictions.jsonl

Write one JSON object per line, in UTF-8:

```json
{"id": "hak-000123", "text": "今晡日天氣當好"}
```

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `id` | string | yes | The manifest id this line answers |
| `text` | string | yes | The transcript exactly as your engine produced it |
| `error` | string or null | no | Set it when your engine failed on the clip. The clip is then scored as empty. |
| `latency_s` | number or null | no | Seconds your engine spent on the clip. Shown, never ranked. |

Rules:

- Do not normalise `text`. Keep the punctuation, case, numerals and script your engine produced. `twasr score` applies one versioned normaliser to every engine, so a normaliser change means rescoring, not rerunning.
- Lines can be in any order.
- An id from the manifest with no line is scored as an empty hypothesis, so every reference character counts as deleted. `twasr validate` reports how many ids are missing.
- `twasr validate` rejects the whole file if a line is not valid UTF-8 or JSON, an id appears twice, an id is not in the manifest, or a line has a field the table does not list. Each message names the line number.

## run.json

Write one JSON object:

```json
{
  "engine": "my-engine",
  "model_id": "my-org/my-model",
  "model_revision": "v1.2.0",
  "access": "open-weights",
  "uses_language_hint": true,
  "decoding": {"beam_size": 5},
  "dataset_revision": "4f2c9a1",
  "hardware": "1x RTX 3090",
  "date": "2026-12-25",
  "notes": "",
  "timing": {"clips": 3000, "audio_s": 41520.0, "wall_s": 1893.2}
}
```

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `engine` | string | yes | Name of the engine or system |
| `model_id` | string | yes | Model name, such as a Hugging Face repo id or an API model name |
| `model_revision` | string | yes | Commit, tag or dated snapshot of the model |
| `access` | string | yes | `open-weights`, `api` or `private` |
| `uses_language_hint` | boolean | yes | Whether your engine was given each clip's `language` |
| `language_map` | object or null | no | What your engine was given instead of the `language` tag, with one string for each of `nan-TW`, `hak-TW`, `zh-TW` and `en`. `""` means no language. Leave it out when every clip got its own tag. |
| `decoding` | object | no | Decoding settings, such as beam size, temperature or prompt |
| `dataset_revision` | string or null | no | Revision of the dataset the manifest came from |
| `hardware` | string or null | no | What the engine ran on |
| `date` | string or null | no | Date of the run, `YYYY-MM-DD` |
| `notes` | string or null | no | Anything a reader should know |
| `timing` | object or null | no | `clips`, `audio_s` and `wall_s` over the clips that returned text. Shown, never ranked. |

`twasr validate` rejects a `run.json` with a missing required field, a wrong type, or a field the table does not list.

## Example: a Python engine that does not import twasr

Replace the body of `transcribe` with a call to your engine:

```python
import json
from pathlib import Path


def transcribe(audio_path: str, language: str) -> str:
    return "..."  # call your engine here


out = Path("runs/my-engine")
out.mkdir(parents=True, exist_ok=True)
with (
    open("manifest.jsonl", encoding="utf-8") as manifest,
    open(out / "predictions.jsonl", "w", encoding="utf-8") as predictions,
):
    for line in manifest:
        clip = json.loads(line)
        text = transcribe(clip["audio"], clip["language"])
        predictions.write(json.dumps({"id": clip["id"], "text": text}, ensure_ascii=False) + "\n")

run = {
    "engine": "my-engine",
    "model_id": "my-org/my-model",
    "model_revision": "v1.2.0",
    "access": "open-weights",
    "uses_language_hint": True,
}
(out / "run.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
```

## Example: an OpenAI-compatible server and curl

This loop posts each clip to a server that implements `POST /v1/audio/transcriptions`, such as vLLM. It needs `curl` and `jq`. A clip whose request fails gets no line, so it is scored as empty.

```bash
URL=http://localhost:8000/v1
OUT=runs/my-server
mkdir -p "$OUT"
: > "$OUT/predictions.jsonl"
while IFS= read -r line; do
	id=$(jq -r .id <<<"$line")
	audio=$(jq -r .audio <<<"$line")
	language=$(jq -r .language <<<"$line")
	response=$(curl -sf "$URL/audio/transcriptions" \
		--form-string model=my-model \
		--form-string "language=$language" \
		-F "file=@\"$audio\"") || { echo "failed: $id" >&2; continue; }
	jq -c --arg id "$id" '{id: $id, text: .text}' <<<"$response" >> "$OUT/predictions.jsonl"
done < manifest.jsonl
jq -n '{engine: "my-server", model_id: "my-model", model_revision: "2026-12-25",
	access: "api", uses_language_hint: true}' > "$OUT/run.json"
```

Many OpenAI-compatible servers expect an ISO 639-1 code such as `zh` in `language`, and reject `zh-TW`, `nan-TW` or `hak-TW`. Map the tag to a code your server accepts, or leave out the `language` field and set `uses_language_hint` to `false`.

## Let twasr call your engine

`twasr run` writes `predictions.jsonl` and `run.json` for you. Pick one of three drivers:

| Driver | You provide | twasr does, once per clip |
| --- | --- | --- |
| `--python MODULE:FUNCTION` | `def FUNCTION(audio_path: str, language: str) -> str` | Imports `MODULE` from the current directory or the active environment and calls `FUNCTION` |
| `--openai-url URL` | A server with `POST URL/audio/transcriptions` | Sends the multipart fields `file`, `model` (the `--model-id` value), `language` as an ISO 639-1 code and `response_format=json`, then reads `text` from the JSON reply |
| `--cmd TEMPLATE` | A command that prints the transcript on stdout | Replaces `{audio}` and `{language}` with shell-quoted values, runs the command, and drops the trailing newline |

```bash
twasr run manifest.jsonl -o runs/my-engine \
	--python my_engine:transcribe \
	--model-id my-org/my-model --model-revision v1.2.0 --access open-weights

twasr run manifest.jsonl -o runs/my-server \
	--openai-url http://localhost:8000/v1 \
	--model-id my-model --model-revision 2026-12-25 --access api \
	--decoding '{"temperature": 0}'

twasr run manifest.jsonl -o runs/my-cli \
	--cmd 'my-asr --lang {language} {audio}' \
	--model-id my-asr --model-revision 0.9.1 --access private
```

Do not put quotes around `{audio}` or `{language}` in a `--cmd` template. twasr quotes the values itself.

Options for every driver:

- `--model-id`, `--model-revision` and `--access` are required. They go into `run.json`. `--engine` sets the engine name and defaults to `--model-id`.
- `--no-language-hint` gives the engine an empty language. The Python function gets `""`, `{language}` becomes `''`, and the HTTP request has no `language` field. `run.json` then records `"uses_language_hint": false`.
- `--language-map JSON` says what to give the engine for each benchmark language, for example `--language-map '{"nan-TW": "zh", "hak-TW": ""}'`. `""` gives no language, as `--no-language-hint` does for every clip. A language you leave out gets the default: its own tag with `--python` and `--cmd`, and with `--openai-url` the ISO 639-1 code that the OpenAI API takes, `zh` for `zh-TW`, `nan-TW` and `hak-TW` and `en` for `en`. The `nan-TW` and `hak-TW` references are Mandarin renderings, which is why their default asks for Mandarin. Whenever the engine gets something other than the tags, `run.json` records the whole map in `language_map`, because it changes the results.
- `--decoding JSON` records decoding settings in `run.json`. With `--openai-url`, twasr also sends each key as a form field, so the record matches the request. With the other drivers, your engine applies the settings.
- `--api-key-env VAR` sends the value of the environment variable `VAR` as a bearer token to the `--openai-url` server. twasr sends no key unless you name the variable.
- `--limit N` stops after N clips, for a smoke test.
- `--dataset-revision` records the dataset revision in `run.json`.
- `--hardware TEXT` and `--notes TEXT` record what the engine ran on and anything a reader should know, such as the hashes of the data you ran on. Given again on a resume, each replaces the recorded value.

If your engine raises an error, exits with a non-zero status, or the server returns an HTTP error, twasr writes the clip with `"text": ""` and an `error` message, continues, and exits with status 1.

twasr writes each answered clip's `latency_s`, the seconds the engine took on it. `timing` in `run.json` is the sum over every answered clip, so it covers all the invocations of a resumed run.

### Resuming

Run the same command again to resume. twasr skips clips that already have text, retries clips that failed, and finishes the file in manifest order. An interrupted run that you resume ends with the same id and text on every line as a run that was never interrupted, if your engine is deterministic. Only `latency_s` differs.

twasr refuses to resume when `--engine`, `--model-id`, `--model-revision`, `--access`, `--decoding`, `--dataset-revision`, the language hint or the language map differ from the `run.json` in the run directory. Use a new run directory for a new configuration.

## Score a run

Score a run directory against the dataset:

```bash
twasr score runs/my-engine --dataset data -o scores/my-engine
```

`--dataset` is a directory with one `<language>/metadata.jsonl` per language, as the Hugging Face dataset and `dataset.build` lay it out. `RUN` can also be a `predictions.jsonl` file. A `run.json` beside it is then optional, and without one the results carry no run identity.

`twasr score` prints a summary per language: the metric and rate, the 95% interval with its episode count, S, D and I, the utterances scored and left out, missing and failed predictions, chrF and script fidelity where they apply, and the normaliser version. It then writes two files to `--out`:

| File | Contents | Where it may go |
| --- | --- | --- |
| `summary.public.json` | Scores, counts, the `run.json` record, hashes of the predictions file and of the scored references, the normaliser version, and the rebuild manifest revision the references match (`dataset.rebuild_manifest`). No reference text, no hypothesis text, no alignments. | Anywhere. The leaderboard and `twasr compare` read it. [`summary.schema.json`](../src/twasr/schemas/summary.schema.json) defines it. |
| `private/utterances.private.jsonl` | One line per scored utterance: normalised reference and hypothesis, alignment, S, D, I and N. | Your machine only. A good engine's output is close to a copy of the broadcast, so never commit it, publish it, or attach it to an issue. |

The `private/` folder holds a `.gitignore` that ignores everything in it, so `git add` skips the file even inside a repository. When you share results, copy `summary.public.json` alone.

The exit status is 0 when the results were written. Warnings go to standard error. The exit status is 1 when `twasr score` refused, and then it writes nothing.

### How predictions are joined to references

| Case | What `twasr score` does |
| --- | --- |
| A prediction id is not in the dataset, or not in `--manifest` | Refuses. The run most likely used another dataset revision, and the message prints both revision labels. |
| A duplicate id, an invalid line, or an empty predictions file | Refuses and names the line. |
| A dataset id has no prediction | Scores it as an empty hypothesis, so every reference token is a deletion. Counts it in `missing_predictions`, warns, and sets `complete` to false. |
| A prediction has an `error` | Scores it as an empty hypothesis, whatever its `text`. Counts it in `failed_predictions`, warns, and sets `complete` to false. |
| A language has no prediction line at all | Reports the language in `not_run` with no score, warns, and sets `complete` to false. |
| A segment has `"scored": false` in the metadata | Leaves it out and counts it in `excluded` by its `flag`. `--include-excluded` scores it too, to show what the exclusions change. Metadata with no `scored` field is scored in full. |
| The run covered part of the dataset, such as a 20-clip smoke test | Pass the manifest the run used with `--manifest`. Only its clips are in scope, and the summary records `"scope": "manifest"` and the manifest's hash. Without `--manifest`, the clips the run skipped count as missing. |
| A clip in scope differs from the rebuild manifest twasr ships: another reference, reference type or scoring status, or an id the manifest lacks | Scores anyway, records `dataset.rebuild_manifest.matches` false and the count in `differing`, and prints "NOT the benchmark's data" with a warning. A private subset may be scored on purpose; its numbers are not benchmark scores. |
| `dataset_revision` in `run.json` names neither the dataset's version (`build_report.json`, or `dataset.json` in a download), written `0.3.0` or as the tag `v0.3.0`, nor the revision the references match | Warns. The labels are free text, so the id check in the first row is the check that refuses. |

Each language row has `references_sha256`, a hash over the scored ids and their reference texts. Two results with the same value were scored on the same utterances with the same references. The interval block is the source video, which is one episode.

## Compare two runs

Compare two directories that `twasr score` wrote:

```bash
twasr compare scores/engine-a scores/engine-b
```

For each language both runs scored, `twasr compare` prints the two rates, the difference A minus B in percentage points, its paired 95% interval, and the sign-flip p-value over episodes. [`docs/scoring.md`](scoring.md#intervals) describes the method. A claim that one engine is better needs the p-value, not two overlapping intervals.

`twasr compare` reads the private file in each directory and checks it against the hash in the summary. It refuses in these cases:

- The normaliser versions differ. Score both runs again with the same twasr.
- A language has a different `references_sha256` in the two runs. The runs scored different ids or references, for example a different dataset, a different `--manifest`, or `--include-excluded` in one run only.

A language that only one run scored is listed and not compared. The exit status is 1 when a language was refused or when no language could be compared.

## View runs in a report

Write one HTML file that compares any number of scored runs and shows each clip's output:

```bash
twasr report scores/engine-a scores/engine-b --dataset data --raw runs/engine-a runs/engine-b
```

The file opens from disk in Chrome or Firefox. It needs no server and makes no network request. It has four views:

| View | Shows |
| --- | --- |
| Overview | Each run's rate per language with its 95% interval and episode count, the language support the model registry claims, and the caveats on the references. |
| Pairs | The same difference, interval and p-value as `twasr compare` for any two runs, and the difference for every pair. |
| Error sources | Substitution, deletion and insertion shares, rate per episode, rate by clip length, how few clips hold half the errors, and clips where the output runs on far past the reference. |
| Clips | Every clip, filterable by language, episode, review flag and model, sortable by error rate or by how much the models disagree. Each clip shows the reference and every model's output aligned against it, with the audio. |

Rules the report follows:

- **It is private by default.** The default file, `twasr-report.private.html`, holds every reference and model output. Keep it on your machine like `private/utterances.private.jsonl`. The project's own public results viewer, which shows a sample of clips by owner decision (D11 in `docs/plan.md`), does not change this for your reports and runs. `--shareable` writes `twasr-report.shareable.html` with scores and charts only. It has no reference or output text, no clip ids, and no audio links, and it has no **Clips** view.
- **Both reports read `--dataset`.** The shareable one takes clip lengths and episode names from it, for the charts of errors by clip length and by episode, and checks that it holds the references the runs were scored on. It copies no text from it.
- **Audio is linked, not copied.** Each clip's audio is a path relative to the report, so the report works only while the dataset stays where it was. Move both together, or write the report again.
- **Runs scored on different data are marked.** A language whose `references_sha256` or normaliser version differs from the other runs is labelled, and the report does not compare it.
- **Clips show the text that was scored.** That text is normalised, and the Han normaliser converts to Simplified characters. Pass `--raw` with each run directory to show the raw output too. The report checks each predictions file against the hash in the summary and ignores a file that does not match.
- **Flagged segments need a second scoring.** Pass a run's default results and its `--include-excluded` results together. The scores come from the default results, and the **Clips** view also lists the segments that dataset review flags.

`--registry` names the folder of model files that says which languages each model claims to support. The default is `adapters/models/`, which an installed twasr carries too. Without one, the report warns and shows no claims. `--label` adds a label such as `preview 2026-12-26` to the report.
