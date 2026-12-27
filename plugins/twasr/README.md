# twasr agent plugin

Skills that let a coding agent score a speech recognition engine on Taiwan ASR Benchmark. Open the agent in your engine's repository and say what you want, in English or Chinese:

> Evaluate my ASR engine on the Taiwan ASR Benchmark.
>
> 幫我用 Taiwan ASR Benchmark 評測這個語音辨識引擎。

The agent installs the twasr toolkit, gets the data, writes a thin adapter for your engine, proves it on a few clips, runs the whole dataset, scores it, writes the report, and explains the result with its caveats. You do not need to read the benchmark's documentation first.

One copy of the skills serves Claude Code and Codex. The skills use only the frontmatter fields of the [Agent Skills](https://agentskills.io/specification) open standard.

## Install

Claude Code, in a shell:

```bash
claude plugin install twasr --marketplace open-taiwan-speech/Taiwan-ASR-Benchmark
```

Inside a Claude Code session, the same thing is `/plugin install twasr --marketplace open-taiwan-speech/Taiwan-ASR-Benchmark`. Start a new session afterwards. Update with `claude plugin update twasr@taiwan-asr-benchmark`.

Codex:

```bash
codex plugin marketplace add open-taiwan-speech/Taiwan-ASR-Benchmark && codex plugin add twasr@taiwan-asr-benchmark
```

Start a new Codex session afterwards. Update with `codex plugin marketplace upgrade taiwan-asr-benchmark`.

Any other agent that reads Agent Skills, such as Cursor or Gemini CLI: copy the two folders in `plugins/twasr/skills/` into the agent's skills folder, for example `.agents/skills/`.

To try a local checkout instead of GitHub, give its path as the marketplace: `claude plugin install twasr --marketplace ./Taiwan-ASR-Benchmark`, or `codex plugin marketplace add ./Taiwan-ASR-Benchmark`.

## The skills

| Skill | Use it to |
| --- | --- |
| `taiwan-asr-benchmark` | Evaluate an engine: set up, connect the engine, run, score, report and explain |
| `taiwan-asr-benchmark-submit` | Prepare a leaderboard submission. The leaderboard is not open yet, so this skill stops after checking the run and gathering the model information. |

Evaluation is one skill, not separate setup, adapter and evaluation skills. A request like "evaluate my engine" spans all of those stages, and the benchmark's rules have to hold at every one of them. With one skill, the agent loads the plan and the rules once, and reads the detail for each stage from `references/` only when it reaches that stage. Submission is a separate skill because it happens later, on its own request, and it is the part that will change when the leaderboard ships.

## What the agent will and will not do

- It keeps benchmark audio, reference text and your engine's transcripts on your machine, under `runs/` and `data/` of a toolkit checkout outside your engine repository. It never commits them or puts them in an issue or pull request. Only `summary.public.json` and a report written with `--shareable` are meant to be shared.
- It refuses to train or tune anything on the benchmark clips, including prompts, hotwords and decoding settings, and it says so if your plan would.
- It quotes a score only from a complete run of the whole dataset, and labels smoke tests and partial runs as such.
- It keeps tokens and API keys in your shell's environment or the tool's own login, never in files.
- It asks before downloading the data, before sending benchmark audio to a service you do not run, and before a run that costs money or takes hours.

## Status

- The Hugging Face dataset `open-taiwan-speech/taiwan-asr-benchmark` holds version 0.3.0, gated; version 0.4.0 is uploaded after the owner's review. The download steps have not yet been run by an outside user.
- The leaderboard is not built. The submit skill keeps every undecided detail in one table, and stops there.
- The skills have been run end to end by Claude Code against a synthetic dataset and two fake engines, one Python library and one OpenAI-compatible server. They have not yet been run on the real dataset by an outside user.

## Maintaining the skills

- `tests/test_plugin.py` checks the frontmatter against the open standard, the links inside each skill, the two manifests and two marketplace files, and that every `twasr`, `python -m adapters`, `python -m dataset.build` and skill-script command and flag shown in this folder or the root README exists. A renamed flag fails the test until the skills follow it.
- Change the version in both `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json`. The test checks that they agree.
- Run `claude plugin validate .` at the repository root after editing the manifests.
