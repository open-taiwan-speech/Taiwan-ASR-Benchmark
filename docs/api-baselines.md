# Commercial API baselines

Three commercial speech-to-text APIs run on the benchmark beside the open models: OpenAI `gpt-transcribe`, Google `gemini-transcribe-1` and ElevenLabs `scribe_v3`. This page says how they are run, what they are sent, how repeatable they are, what they cost, and what each vendor does with the audio. Every vendor fact was read on 2026-12-25 at the URL next to it.

A score for an API is a snapshot. The vendor can change the model behind a name without notice, so every result carries its run date, and the per-call log keeps the request ids the vendor returned.

## Owner decisions

- **All three vendors are run.** On 2026-12-25 the owner accepted the vendors' content-licence terms, knowing that Google and ElevenLabs take a licence to submitted audio.
- **The ElevenLabs smoke run was done without the training opt-out confirmed.** On 2026-12-25, on the owner's instruction, the 20 smoke clips were sent to `scribe_v3` without confirming that the account's training opt-out was on. 20 of 20 calls answered, 19 with text, all Mandarin in Simplified script, for US$0.021.
- **Repeats.** `gpt-transcribe` and `scribe_v3` are run three times over the set, and the median run is published with the lowest and highest score beside it. `gemini-transcribe-1` is run once.

## Files

The three APIs are entries in the same registry as the open models, and run through the same commands. See [adapters/README.md](../adapters/README.md).

| Path | What it holds |
| --- | --- |
| `adapters/models/<name>.toml` | The registry entry, with `access = "api"`: language codes, every request field, and an `[api]` table with the endpoint, the key's environment variable, the price and the vendor's data handling. The vendor terms are in `license` and `license_note`. |
| `adapters/api/openai_transcribe.py`, `gemini_transcribe.py`, `elevenlabs_scribe.py` | The adapters. Each exposes `transcribe(audio_path, language) -> str` for `twasr run --python`. |
| `adapters/api/client.py` | Timeout, retries, cost and the per-call log, shared by the three adapters |

The adapters use the Python standard library only, so they add no dependency to the package and run in the repository's own environment.

## Run an API model

Export the vendor's key in the shell that runs the command. The adapters read it from the environment and never write it anywhere. A missing key stops the command before any clip is sent.

```bash
uv run python -m adapters smoke gpt-transcribe runs/smoke.jsonl -o runs/smoke/gpt-transcribe   # run, validate, summarise
uv run python -m adapters run gemini-transcribe-1 runs/manifest.jsonl -o runs/gemini-transcribe-1  # a full run
for n in 1 2 3; do uv run python -m adapters run scribe-v3 runs/manifest.jsonl -o runs/scribe-v3/run-$n; done
```

`run` calls `twasr run` with `--python <adapter>:transcribe` and takes `--model-id`, `--access api` and `--decoding` from the registry file. The model revision is the date the run started. Running the same command again resumes, and keeps that date.

Each run directory also gets `api_calls.jsonl`, one line per call: the language code sent, the vendor's request id, served model version where the API reports one, detected language, usage, cost, latency and any error. It never holds transcript text. `smoke` writes `smoke.json` with counts and script per language, seconds per clip, and the call log's totals: calls, failures, retries, cost and served model versions.

A clip the API does not transcribe raises an error that `twasr run` records in the clip's `error` field. A timeout, a network failure, or HTTP 408, 429, 500, 502, 503 or 504 is retried up to 5 attempts with exponential backoff, honouring `Retry-After`. A 429 that says the credit or the daily quota is used up is not retried. A Gemini reply that stops for a reason other than `STOP`, such as `RECITATION`, is an error, not empty text.

## The fairness rule

Every API gets the same treatment:

1. One clip per request, the benchmark's 16 kHz mono FLAC as it is. All three APIs accept FLAC.
2. The model name and the clip's language as the vendor's own code for it. When the vendor has no code for Taigi or Hakka, the clip is sent with the vendor's Mandarin code, and the registry marks the language `unsupported`.
3. Every other field that changes the transcript stays at the vendor's default. No prompt, no custom vocabulary or keyterms, no formatting mode, no diarisation.
4. Temperature 0 where the transcription API documents a temperature (OpenAI, ElevenLabs).
5. Non-speech annotations are removed only where the vendor labels them. ElevenLabs marks each audio-event tag, such as `[背景杂音]`, as a word of type `audio_event`, and the adapter drops those words.
6. Data-retention switches that do not touch the transcript are turned on where a request field allows it. Gemini gets `store: false`.

The owner's starting position was vendor defaults, the language hint, no prompt engineering, no custom vocabulary and temperature 0. The evidence supports it, with two refinements.

- **Taigi and Hakka get the Mandarin code, not auto-detection.** The references for `nan-TW` and `hak-TW` are Mandarin renderings, so Mandarin is the output the task asks for. `run.json` has one `uses_language_hint` flag per run, so withholding the hint for two languages only could not be recorded. The open-model adapters make the same choice. On the 5 nan-TW and 5 hak-TW smoke clips, auto-detection changed the error rate by 0.000 and -0.019 for OpenAI and by +0.007 and +0.070 for Gemini (measured, positive means worse). Five clips cannot separate those differences from noise.
- **Temperature is sent only where the transcription API documents it.** Gemini's transcription config has no temperature. Five runs of the 20 smoke clips, three with `generationConfig.temperature = 0` and two without, gave identical text, so sending it would change nothing.

The language code matters more than expected for script. OpenAI with `zh-tw` and Gemini with `cmn-Hant-TW` wrote Traditional Chinese on every zh-TW clip. Without a hint, the Traditional share of script-specific characters fell to 0.84 (OpenAI) and 0.41 (Gemini), and Gemini with its documented `cmn-Hans-CN` wrote Simplified only. ElevenLabs has no Taiwan or Traditional code and returned Simplified for `zho`.

## What each API is sent

| | OpenAI `gpt-transcribe` | Google `gemini-transcribe-1` | ElevenLabs `scribe_v3` |
| --- | --- | --- | --- |
| Endpoint | `POST https://api.openai.com/v1/audio/transcriptions`, multipart | `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-transcribe-1:generateContent`, JSON with the audio inline | `POST https://api.elevenlabs.io/v1/speech-to-text`, multipart |
| Name | Alias with no dated snapshot ([model page](https://developers.openai.com/api/docs/models/gpt-transcribe)) | Stable name, "Stable models usually don't change" ([models](https://aistudio.google.com/docs/models#model-versions)) | Moving name, "every iteration within its version family" is the same model ([terms](https://elevenlabs.io/speech-to-text-terms)) |
| What was served | `x-request-id`, `openai-processing-ms`, detected `languages` | `modelVersion`, `responseId` | `transcription_id`, detected `language_code` |
| zh-TW | `languages[]=zh-tw` | `languageCodes: ["cmn-Hant-TW"]` | `language_code=zho` |
| nan-TW, hak-TW | `zh-tw` (the API rejects `nan` and `hak`) | `cmn-Hant-TW` (none documented) | `zho` (the API rejects `hak`; it accepts an undocumented `nan`, not used) |
| en | `en` | `en-US` | `eng` |
| Other fields | `response_format=json`, `temperature=0` | `store: false` | `temperature=0` |
| Left at default | prompt, keywords, chunking | `mode` VERBATIM, custom vocabulary, timestamps, diarisation | `tag_audio_events` (on, tags removed by type), timestamps, diarisation, `no_verbatim`, `numbers_format`, keyterms |
| Chinese script seen | Traditional | Traditional | Simplified |
| Limits | 25 MB per file ([guide](https://developers.openai.com/api/docs/guides/speech-to-text)) | 100 MB inline, 8 h ([file input](https://aistudio.google.com/docs/file-input-methods), [model](https://aistudio.google.com/docs/models/gemini-transcribe-1)) | 5 GB, 15 h ([capabilities](https://elevenlabs.io/docs/overview/capabilities/speech-to-text)) |
| Batch endpoint | Not supported for this model | Not supported for this model | No batch discount; `webhook=true` is async at the same price |

`gpt-transcribe` replaced the `language` field with a `languages` array: "For `gpt-transcribe`, `languages` replaces the singular `language` field. Don't send both fields." ([guide](https://developers.openai.com/api/docs/guides/speech-to-text)). The adapter sends `languages[]`.

## Repeatability

Each API ran three times over the same clips with the settings above. OpenAI and Gemini used the 20 smoke clips. ElevenLabs used 4 synthetic clips, because the repeat runs came before the owner's instruction to send it benchmark audio; its one run on the 20 smoke clips is under [Owner decisions](#owner-decisions).

| API | Clips with identical text in all 3 runs | Mean character distance between runs | Spread of the error rate |
| --- | --- | --- | --- |
| `gpt-transcribe` | 9 of 20 (11 after normalisation) | zh-TW 0.009, nan-TW 0.039, hak-TW 0.061, en 0 | at most 0.009 per language |
| `gemini-transcribe-1` | 20 of 20 | 0 | 0 |
| `scribe_v3` | 3 of 4 | zh-TW 0.015, en 0 | not measured on benchmark audio |

OpenAI documents that temperature 0 lets "the model … use log probability to automatically increase the temperature until certain thresholds are hit" ([reference](https://developers.openai.com/api/reference/resources/audio/subresources/transcriptions/methods/create)), which would explain the variation (inferred). ElevenLabs says of its `seed` field that "Determinism is not guaranteed" ([reference](https://elevenlabs.io/docs/api-reference/speech-to-text/convert)). That is why the owner decided on three runs for those two and one for Gemini.

## Cost and time

The dataset has 2,183 clips and 10.52 h of audio, which is what `python -m adapters manifest` writes. Of those, 1,887 clips (9.16 h) are marked `scored`. Projected costs scale the smoke run's measured cost per hour of audio to 10.52 h, and times multiply the measured seconds per clip by 2,183.

| API | List price | Smoke run (20 clips, 394.7 s) | Projected per run | Runs | Projected total |
| --- | --- | --- | --- | --- | --- |
| `gpt-transcribe` | US$0.0045 per minute, billed in whole seconds ([pricing](https://developers.openai.com/api/docs/pricing)) | US$0.030, 1.17 s per clip | US$2.9, 43 min, 2,183 requests | 3 | US$8.8, 2.1 h, 6,549 requests |
| `gemini-transcribe-1` | US$1.25 per million audio tokens at 25 tokens per second, US$7.50 per million output tokens ([pricing](https://aistudio.google.com/docs/pricing#gemini-transcribe-1)) | US$0.022, 0.59 s per clip | US$2.1, 21 min, 2,183 requests | 1 | US$2.1, 21 min, 2,183 requests |
| `scribe_v3` | US$0.20 per hour, billed per second ([pricing](https://elevenlabs.io/pricing/api)), at least one credit per request | US$0.021, 1.27 s per clip | US$2.0, 46 min, 2,183 requests | 3 | US$6.1, 2.3 h, 6,549 requests |

All three together come to about US$17. Costs are measured from the usage each reply reports, priced at list rates. ElevenLabs reports its own charge in the `fiat-cost-before-overages` header. One credit was US$0.000364 and covered about 6.5 s: a 31.75 s clip cost 5 credits, and every clip of 4.6 to 8.4 s cost 1.

`twasr run` sends one clip at a time, which is well inside the per-minute limits: OpenAI's Launch tier allows 10,000 requests per minute (from this key's `x-ratelimit-limit-requests` header), and ElevenLabs allows 12 concurrent requests on this key's plan. Gemini's limits are per project and per day: Tier 1 allows 150 requests per minute but only 1,500 per day ([rate limits](https://aistudio.google.com/docs/rate-limits)), fewer than the 2,183 clips, and fewer than the 1,887 scored clips too. On Tier 1 every clip after the first 1,500 fails with a daily-quota error and the command exits 1. Run the same command after midnight Pacific time to send the remaining 683 and finish the run.

## Data handling and terms

The owner approved sending benchmark clips to these three vendors for evaluation and accepted their content-licence terms (see [Owner decisions](#owner-decisions)). Each vendor's terms make the sender warrant that it has the rights to submit the audio, for example OpenAI's "Customer is responsible for all Input and represents and warrants that it has all rights, licenses, and permissions required to provide Input to the Services" ([Services Agreement](https://openai.com/policies/services-agreement/)).

### OpenAI

- Training. "As of March 1, 2023, data sent to the OpenAI API is not used to train or improve OpenAI models (unless you explicitly opt in to share data with us)." ([your data](https://developers.openai.com/api/docs/guides/your-data))
- Retention. The same page's table lists `/v1/audio/transcriptions` with abuse-monitoring retention "None". Its general rule says abuse-monitoring logs are "retained for up to 30 days". Assume up to 30 days.
- Publishing. "You may use OpenAI models for research, software development, model evaluation and benchmarking, and product development, within these boundaries." ([usage policies](https://openai.com/policies/usage-policies/)) The boundary is not using outputs to train competing models. Section 10 of the Services Agreement bars naming the other party in marketing without permission. Read it before launch.

### Google Gemini API

- Tier. "Your access to Gemini API is a 'Paid Service' only when accessing the API through a Cloud Project associated with an active billing account." ([terms](https://aistudio.google.com/docs/terms)) The API has no field that names the tier. This key's project answered a text call to `gemini-4-neon`, which has no free tier ([pricing](https://aistudio.google.com/docs/pricing)), so it is on the paid tier (inferred from those two facts).
- Training. Paid: "Google doesn't use your prompts (including associated system instructions, cached content, and files such as images, videos, or documents) or responses to improve our products". The free tier uses submitted content to improve Google products, and human reviewers may read it. Never run on a free-tier project.
- Retention. "Google retains the following data for fifty-five (55) days for the purposes of detecting and preventing violations of the Prohibited Use Policy" ([usage policies](https://aistudio.google.com/docs/usage-policies)). The adapter sends `store: false`, which turns off AI Studio request logging for the call ([logs](https://aistudio.google.com/docs/logs-datasets)). Zero retention is offered only on Vertex AI ([ZDR](https://aistudio.google.com/docs/zdr)).
- Publishing. No clause restricts benchmarking or publishing results. The nearest is "You may not use the Services to develop models that compete with the Services".

### ElevenLabs

- Training. "By default, we don't train on any data from our Enterprise customers" ([help centre](https://elevenlabs.io/docs/help-center/legal/is-my-data-used-to-improve-eleven-labs-ai-models)). Other accounts are trained on unless the account owner switches off **Terms and privacy > Data use > Improve the models for everyone**. The Terms of Service add that the opt-out does not reach data sent before it ([terms](https://elevenlabs.io/terms-of-use)).
- Retention. "By default, ElevenLabs retains data, in accordance with the Privacy Policy". Zero Retention Mode, `enable_logging=false`, "may only be used by enterprise customers" ([zero retention](https://elevenlabs.io/docs/eleven-api/resources/zero-retention-mode)). This key's account got HTTP 403 for it: "Only users from the enterprise or trial tier can use ZRM mode."
- The key cannot read account settings (it lacks the `user_read` permission), so the opt-out state cannot be checked from here. The 20 smoke clips were sent without it confirmed (see [Owner decisions](#owner-decisions)), so later iterations of the model may have trained on them. The registry entry says so under `contamination`.
- Publishing. No clause restricts benchmarking or publishing results. The Prohibited Use Policy bars "Using our Services or Output to develop, train, fine-tune, or improve any AI model or service, or including Output in a dataset used for any of those purposes" ([use policy](https://elevenlabs.io/use-policy)), so transcripts must not be released as a dataset.

## Limits of the contract

- `predictions.jsonl` has no field for per-request metadata, so the request ids, served versions and costs go to `api_calls.jsonl` beside it.
- `run.json` records the `[decoding]` table, not the code sent for each language. That mapping is in the registry entry, and each call's `sent_language` is in `api_calls.jsonl`.
- `twasr run` does not write `latency_s`, although the schema has it. The per-clip latency is in `api_calls.jsonl`.
- On resume, `run.json` `timing` covers only the last invocation.
- The existing OpenAI-compatible driver can reach `gpt-transcribe` with no code (`twasr run manifest.jsonl -o OUT --openai-url https://api.openai.com/v1 --model-id gpt-transcribe --model-revision 2026-12-25 --access api --api-key-env OPENAI_API_KEY --decoding '{"temperature": 0}'`). It sends the benchmark code as the singular `language` field, so every nan-TW and hak-TW clip fails with HTTP 400 ("Language code 'nan-TW' is not recognized"). It also has no retries and keeps no request ids. The benchmark uses the adapter.
