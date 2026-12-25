# Engine adapter contract

This page is for people who want to score a speech recognition engine on Taiwan ASR Benchmark. Your engine never imports `twasr`. It reads one file and writes two:

1. You get `manifest.jsonl`, one line per clip, with no reference text.
2. You write `predictions.jsonl`, one line per clip, with the raw text your engine produced.
3. You write `run.json`, which says what produced those predictions.

Put `predictions.jsonl` and `run.json` in one directory, the run directory. Then check it:

```bash
twasr validate manifest.jsonl runs/my-engine/
```

An engine in any language meets the contract by writing these files. If you prefer, `twasr run` can call your engine for you and write them. See [Let twasr call your engine](#let-twasr-call-your-engine).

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
| `--openai-url URL` | A server with `POST URL/audio/transcriptions` | Sends the multipart fields `file`, `model` (the `--model-id` value), `language` and `response_format=json`, then reads `text` from the JSON reply |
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
- `--decoding JSON` records decoding settings in `run.json`. With `--openai-url`, twasr also sends each key as a form field, so the record matches the request. With the other drivers, your engine applies the settings.
- `--api-key-env VAR` sends the value of the environment variable `VAR` as a bearer token to the `--openai-url` server. twasr sends no key unless you name the variable.
- `--limit N` stops after N clips, for a smoke test.
- `--dataset-revision` records the dataset revision in `run.json`.

If your engine raises an error, exits with a non-zero status, or the server returns an HTTP error, twasr writes the clip with `"text": ""` and an `error` message, continues, and exits with status 1.

### Resuming

Run the same command again to resume. twasr skips clips that already have text, retries clips that failed, and finishes the file in manifest order. An interrupted run that you resume ends with the same `predictions.jsonl` as a run that was never interrupted, if your engine is deterministic.

twasr refuses to resume when `--engine`, `--model-id`, `--model-revision`, `--access`, `--decoding`, `--dataset-revision` or the language hint differ from the `run.json` in the run directory. Use a new run directory for a new configuration.
