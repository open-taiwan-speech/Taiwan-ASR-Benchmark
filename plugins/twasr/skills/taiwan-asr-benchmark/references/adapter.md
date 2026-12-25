# Connect the user's engine

The engine only has to turn one clip into text. `twasr run` does the rest: it reads the manifest, calls the engine once per clip, records failures, resumes after an interruption, and writes `predictions.jsonl` and `run.json`.

## Learn the engine first

Read the engine's README, its entry points and its examples before you write anything. Find out:

- how to call it on one audio file, and what it returns: plain text, segments or JSON;
- which language codes it takes, whether it has a Taigi or Hakka mode, and what that mode writes;
- which audio it expects: file format, sample rate, channels, and the longest audio it handles in one call;
- whether it streams or batches, and how it reports a failure;
- its version: a git commit, a tag, or a model revision. This becomes `--model-revision`. If the working tree has uncommitted changes, say so in the revision, for example `3f2a9c1-dirty`.

Ask the user only what the code and documentation do not answer.

## Pick the driver

| The engine is | Driver | What you write |
| --- | --- | --- |
| A Python library | `--python MODULE:FUNCTION` | `twasr_adapter.py` in the engine repository, with `transcribe(audio_path: str, language: str) -> str` |
| A server with an OpenAI-compatible `POST /v1/audio/transcriptions` | `--openai-url URL` | Nothing, if the server accepts the benchmark's language tags. Otherwise a Python adapter that maps them and posts the clip itself. |
| A command-line program | `--cmd 'PROGRAM --lang {language} {audio}'` | A wrapper script when the program needs other flags, a language map or output cleanup |
| Batch-only, or none of these fit | None | A script that writes `predictions.jsonl` and `run.json` as `$TWASR_HOME/docs/adapter-contract.md` describes, then `twasr validate` |

`twasr run` passes each clip's manifest tag as the language: `zh-TW`, `en`, `nan-TW` or `hak-TW`. Few engines accept these tags. Many OpenAI-compatible servers want ISO 639-1 codes such as `zh` and reject `nan-TW` with HTTP 400. That is why most engines need an adapter.

## Where twasr run runs

- `--python` imports the adapter into twasr's own process, so twasr must be installed in the engine's Python environment. Install it there without its dependencies, so that it cannot change the engine's packages: `<engine's python> -m pip install --no-deps "$TWASR_HOME"`, or `uv pip install --python <engine's python> --no-deps "$TWASR_HOME"`. `twasr run` and `twasr validate` need nothing else. Score from the checkout. Run `twasr run` from the engine repository, so that `--python` finds the adapter module.
- `--openai-url` and `--cmd` need nothing in the engine's environment. Run `uv run --project "$TWASR_HOME" twasr run ...`.

## The adapter

Keep it thin. It maps the language, gives the engine the audio it expects, and returns the engine's text.

```python
"""Taiwan ASR Benchmark adapter. Run with: twasr run MANIFEST -o OUT --python twasr_adapter:transcribe ..."""

import functools

# The engine's code for each benchmark language. See "Language codes" below for nan-TW and hak-TW.
LANGUAGES = {"zh-TW": "zh", "en": "en", "nan-TW": "zh", "hak-TW": "zh"}


@functools.cache
def _engine():
    from my_engine import Recognizer  # loaded once, on the first clip

    return Recognizer()


def transcribe(audio_path: str, language: str) -> str:
    # language is "" when the run uses --no-language-hint
    result = _engine().transcribe(audio_path, language=LANGUAGES.get(language, "auto"))
    if result.error:
        raise RuntimeError(result.error)  # twasr records it, and a rerun retries the clip
    return result.text
```

## What silently ruins a score

Each of these gives a valid file and a wrong number. Check each one against the engine's code and documentation, then look for it in the smoke run.

**Language codes.** Map `zh-TW` to the engine's Taiwan Mandarin or Traditional Chinese setting if it has one, otherwise to Mandarin. Map `en` to English. For `nan-TW` and `hak-TW`, the references are Mandarin text, so the engine should write Mandarin text. Use the engine's Taigi or Hakka mode only if that mode writes Mandarin. A mode that writes Taigi characters, Hakka characters or romanisation scores as nearly all errors against Mandarin references. Without such a mode, pass the Mandarin code, as the benchmark's reference models do. Put the map in the adapter, and record it in `--decoding`, for example `--decoding '{"language_map": {"nan-TW": "zh", "hak-TW": "zh"}}'`, so that `run.json` says what the engine was told. `--no-language-hint` gives every clip an empty language. Use it only when the engine should detect the language on every clip, because `run.json` has one flag for the whole run.

**Audio format.** Clips are 16 kHz, mono, 16-bit FLAC, 5 to 30 seconds long. If the engine wants another format or rate, decode and resample in the adapter, with soundfile, librosa or ffmpeg. Never hand FLAC to an engine that reads WAV or raw samples. Some engines read the bytes anyway and return confident nonsense. Check what sample range and channel layout the engine expects, too.

**Long clips.** Some engines stop at a fixed window, such as 30 seconds for Whisper-style models, or at a configured maximum, and drop the rest with no error. The smoke manifest includes the longest clips. Compare the end of each long output with the end of its reference.

**Streaming and batching.** Take the final result, not a partial one, and close or flush the stream so that the last words arrive. If the engine batches, match results to clips by id, never by position after a sort.

**Markup in the output.** Remove what the engine adds that nobody said: timestamps, speaker labels, special tokens such as `<|zh|>`, event tags such as `[music]`, a "Transcription:" preamble, JSON wrapping. Prefer the engine's structured fields, such as the text of each segment, to a regular expression over a formatted string. Keep everything else exactly as the engine wrote it: punctuation, case, numerals and script. `twasr score` normalises every engine the same way.

**Simplified script.** Leave it. The scorer folds both sides to Simplified before it compares them, so a Simplified transcript loses nothing, and the share of Traditional characters is reported beside the score. Converting script in the adapter is normalisation, and it can add errors.

**Failures returned as empty text.** Many wrappers catch an exception and return `""`, or return a result whose error field is set and whose text is empty. twasr then scores the clip as an attempt that heard nothing, and nothing counts it as a failure. Raise instead. The clip then gets an `error`, a rerun retries it, and the summary counts it.

**Decoding settings.** Use the engine's documented defaults, deterministic where it allows: temperature 0, greedy or its default beam. A prompt, hotword list or custom vocabulary is a decoding setting. Use one only if the engine ships with it as standard and it was chosen before anyone saw a benchmark score, and record it in `--decoding`. Never adjust one because of benchmark results (rule 2 in SKILL.md).

## Prove it on a handful of clips

Smoke-test on the smoke manifest. The flags are the same as the full run will use:

```bash
twasr run "$TWASR_HOME/runs/smoke.jsonl" -o "$TWASR_HOME/runs/<engine>-smoke-1" \
	--python twasr_adapter:transcribe \
	--model-id <model> --model-revision <revision> --access <open-weights|api|private> \
	--decoding '<settings as JSON>' --dataset-revision <dataset version>
twasr validate "$TWASR_HOME/runs/smoke.jsonl" "$TWASR_HOME/runs/<engine>-smoke-1"
uv run --project "$TWASR_HOME" twasr score "$TWASR_HOME/runs/<engine>-smoke-1" --dataset "$TWASR_HOME/data" \
	--manifest "$TWASR_HOME/runs/smoke.jsonl" -o "$TWASR_HOME/runs/<engine>-smoke-1/scores"
python3 <this skill's folder>/scripts/clips.py "$TWASR_HOME/runs/<engine>-smoke-1" --dataset "$TWASR_HOME/data" \
	--scores "$TWASR_HOME/runs/<engine>-smoke-1/scores"
```

- `--dataset-revision` is the dataset version that `check_data.py` prints, the `dataset_version` of the checkout's rebuild manifest. `twasr score` warns when it differs from the version in `data/build_report.json`.
- `clips.py` prints each clip's reference beside the engine's raw output, with its error rate and warnings for empty, failed, cut-off, runaway or marked-up output. It shows text on this machine only. Never paste its output anywhere public.

Read every clip. Look for failed or empty clips, the wrong language, markup, endings missing from long clips, repetition loops, and output unrelated to the reference. Fix the adapter, never the output, and smoke-test again in a new directory such as `<engine>-smoke-2`. **A rerun into the same directory skips every clip that has text**, so it would keep the outputs of the old adapter.

The smoke test is done when no clip failed or came back empty, no output holds markup, long clips end where their references end, and every output is recognisably this engine's attempt at its clip. Then save the exact `twasr run` command that passed, with the interpreter it ran under and every flag, in a short script beside the adapter, such as `run_twasr.sh` taking the manifest and the output directory. The full run and any later session reuse it. Without it, a later session may run `twasr run` from the checkout's environment, where the engine cannot load, and every clip fails. Do not judge the smoke test by the score. Five clips per language say nothing about accuracy, and `nan-TW` and `hak-TW` sit well above zero even for good engines. Tell the user what you checked, and that this was a test of the plumbing, not a benchmark score.
