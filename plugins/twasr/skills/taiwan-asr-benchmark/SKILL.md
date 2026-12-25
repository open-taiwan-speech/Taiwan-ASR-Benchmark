---
name: taiwan-asr-benchmark
description: >-
  Evaluate a speech recognition (ASR, speech-to-text) engine on Taiwan ASR Benchmark with the twasr toolkit, in
  Taiwan Mandarin, English, Taiwanese Hokkien (Taigi) and Hakka. Use when the user wants to benchmark, evaluate,
  score or compare an ASR engine or model on these languages, get or rebuild the benchmark data, write an adapter
  for their engine, run twasr run, score, compare or report, or understand a twasr score or report.
  用於評測、跑分或比較語音辨識引擎與模型在台灣華語、英文、台語、客語的表現：安裝 twasr、下載或重建評測資料、
  替引擎寫 adapter、執行 twasr run、score、report，以及解讀 CER、WER 與評測報告。
license: Apache-2.0
---

# Evaluate an ASR engine on Taiwan ASR Benchmark

Take the user's engine from nothing to a score they can trust and a report they can read. The user should not have to read the benchmark's documentation, and you must not break the benchmark's rules on the way. This file is the plan and the rules. Each step names the reference file to read when you reach it. The toolkit checkout holds the full documentation in `docs/adapter-contract.md`, `docs/scoring.md` and `dataset/README.md`, for questions these files do not answer.

## What the benchmark measures

| Config | Speech | Reference | Headline metric |
| --- | --- | --- | --- |
| `zh-TW` | Taiwan Mandarin | Verbatim captions | CER, with each English word as one token |
| `en` | English | Verbatim captions | WER |
| `nan-TW` | Taiwanese Hokkien (Taigi) | Mandarin rendering | CER, with chrF beside it |
| `hak-TW` | Hakka | Mandarin rendering | CER, with chrF beside it |

Three facts shape every number you will report:

- The references are the broadcasters' own captions from PTS, Hakka TV and TaiwanPlus. No person has checked them against the audio, and none will. Say so wherever you show a score.
- The `nan-TW` and `hak-TW` references render the speech in Mandarin. The task there is speech to Mandarin text, so never describe those scores as transcription accuracy for Taigi or Hakka.
- There is no hidden test set. Anyone who applies can read the data, so the benchmark is only as honest as the people who run it. That is why the rules below exist.

## Rules that hold even when the user asks otherwise

When a request breaks one of these, say which rule and why in one or two sentences, and offer the honest way to get what the user wants.

1. **Benchmark audio, references and transcripts stay on this machine.** The broadcasts belong to their rights holders and this project has no licence for them. A good engine's transcript is close to a copy of the broadcast's captions, so it is handled like the captions. Never commit, push, upload, or paste into an issue, pull request, gist or public chat any of these: the audio, the reference text (`text` and `text_raw` in `metadata.jsonl`), `predictions.jsonl`, `private/utterances.private.jsonl`, or a private report. Do not send the audio to a third-party service the user has not approved for it. Reading these files on this machine to debug the adapter is fine. What may be shared is `summary.public.json`, a report written with `--shareable`, and the numbers.
2. **The benchmark measures. It never trains or tunes.** Training or fine-tuning on the clips is forbidden by the dataset terms. Tuning on them is the same mistake in a smaller dose: choosing a checkpoint, prompt, hotword list, language mapping, decoding setting or post-processing rule because it scored better on these clips, or editing outputs by hand. A setting chosen on the test set measures how well it fits these clips, not how well the engine works. If the user's plan does this, say so plainly and offer the alternative: tune on their own development data, freeze the settings, then run the benchmark once. Fixing plumbing is not tuning. A correct sample rate, the right language code and removing timestamps the engine adds are fixes you would make for any audio without seeing a score. If the user runs several configurations, report every one of them, not the best.
3. **Only a complete run of the whole dataset is a result.** `twasr score` scores missing and failed clips as empty, so a partial run is not a rough version of the full one. Smoke tests, subsets and runs with failed clips are useful, and every number from them carries its label, for example "smoke test, 5 clips per language, not a benchmark score". Never quote a score you did not run, and label each claim as measured, inferred or guessed.
4. **Tokens and keys stay out of files.** Use the tool's own login, such as `hf auth login`, or an environment variable set in the user's shell. Never write a token into a file in a repository, into `run.json` or `--decoding`, or into a command line that ends up in a script or log. For an HTTP engine, `--api-key-env VAR` names the variable instead of the value.

## Where files go

| Path | Holds | May it be shared? |
| --- | --- | --- |
| The engine repository | The adapter and the commands that run it | Yes. It holds no benchmark data. |
| `$TWASR_HOME`, a checkout of the benchmark outside the engine repository | The twasr toolkit | Yes, it is public code |
| `$TWASR_HOME/data/` | Audio and references | Never. The checkout's `.gitignore` covers it. |
| `$TWASR_HOME/runs/` | Manifests, runs, scores, reports | Only `summary.public.json` and `*.shareable.html`. The checkout's `.gitignore` covers it. |

`$TWASR_HOME` stands for the absolute path of the checkout. Shell variables do not survive between your tool calls, so write the path out in every command.

## Steps

Track these steps as a todo list. Each one ends in a check, and the next step starts only after the check passes.

1. **Set up the toolkit and the data.** Read [references/setup.md](references/setup.md). Done when twasr runs from the checkout, `scripts/check_data.py` in this skill's folder passes on the data, and the full and smoke manifests exist.
2. **Connect the engine.** Read [references/adapter.md](references/adapter.md). Done when the smoke run has no failed or empty clips and every output, read beside its reference, is this engine's honest attempt at that audio.
3. **Run the whole dataset, then score and check it.** Read [references/results.md](references/results.md). Done when every item of its check list holds, or you know which one fails and say so.
4. **Write the report and explain the result** as [references/results.md](references/results.md) describes, with the caveats.
5. **Submit** only when the user asks. Use the `taiwan-asr-benchmark-submit` skill.

## Ask the user before

- downloading the dataset (about 0.7 GB) or rebuilding it, which downloads 37 broadcasts from YouTube;
- sending benchmark audio to any service the user does not run, since the audio then leaves this machine;
- a full run that will cost money or take hours, with your estimate from the smoke run;
- any choice about the engine that you cannot read from its code or documentation, such as which model size or mode is the one to evaluate.

When the user has told you to go ahead without asking, make the choice that keeps the rules, and say what you chose and why.
