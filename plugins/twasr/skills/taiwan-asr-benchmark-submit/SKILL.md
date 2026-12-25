---
name: taiwan-asr-benchmark-submit
description: >-
  Prepare a Taiwan ASR Benchmark (twasr) leaderboard submission for an engine that already has a complete,
  checked twasr score. The leaderboard is not open yet, so this skill checks the run, gathers the model
  information and says what is still undecided. It never puts transcripts in git, a pull request or an issue.
  Use when the user wants to submit, publish or share benchmark results, or get an engine onto the leaderboard.
  用於投稿 Taiwan ASR Benchmark 排行榜、上傳或公開評測結果、分享 twasr 分數、提交模型成績。
license: Apache-2.0
---

# Submit to the Taiwan ASR Benchmark leaderboard

> **Pending.** The leaderboard is not built yet. Every detail that is still open sits in [Not decided yet](#not-decided-yet) and nowhere else. When a step needs one of those details, stop at that step and tell the user that the leaderboard is not open.

A submission puts an engine's score on a public table. The table is only as honest as its submissions, so this skill checks the run first and keeps the transcripts out of public places.

## What is decided

- **Predictions never go into git, a GitHub pull request, an issue or any public place.** A good engine's transcripts are close to a copy of the broadcasts, which belong to PTS, Hakka TV and TaiwanPlus. They go to a gated Hugging Face results dataset with the same terms as the benchmark dataset: research and evaluation only, no redistribution, no training.
- **The pull request carries the model information and a pointer to the uploaded predictions.** It holds no transcript, no reference text, no excerpt of either, and no private report. `summary.public.json` holds scores and hashes only, so it may go in.
- **The maintainers rescore every submission** from its predictions with the scorer at the current normaliser version. A score the submitter computed is never taken as it is, and nobody edits `leaderboard/results/` by hand.
- **Training data is disclosed.** v1 has no hidden test set, so the table shows what each model was trained on, as far as the submitter knows.

## Steps

1. **Check the result.** Use the check list in the `taiwan-asr-benchmark` skill, in its `references/results.md`. Only a complete run of the whole dataset can be submitted: `dataset.scope` is `dataset`, `complete` is true, no clip failed, and no excluded segment was scored. A smoke test or a partial run is not a submission.
2. **Gather the model information**, from `run.json` and from the user:
	- `engine`, `model_id`, `model_revision`, `access`, `uses_language_hint`, `language_map`, `decoding`, `hardware` and `notes`, as `run.json` records them;
	- the licence, and where others can get the model, or that it is private;
	- the training data, and above all whether it includes broadcasts or captions from PTS, 公視台語台, Hakka TV or TaiwanPlus, including their YouTube channels. Ask the user. Write "unknown" rather than guess;
	- the languages the engine claims to support;
	- the hardware, if the user wants it shown and `run.json` lacks it.

	Keep this record beside the run in `$TWASR_HOME/runs/`, not in a repository, until the format below is decided.
3. **Upload the predictions** to the results dataset: `predictions.jsonl` and `run.json`, nothing else. Never upload `private/utterances.private.jsonl`, a private report or any audio. The user logs in with `hf auth login`; never write a token into a file.
4. **Open the pull request** to the benchmark repository with the model information, `summary.public.json` and the pointer to the upload. Before any commit or push, run `git status` and `git diff --cached --stat`, and make sure no predictions, private files, data or reports are staged.
5. **Tell the user** what was submitted, that the maintainers will rescore it, and that their own score may differ if the normaliser version has changed since.

## Not decided yet

| Detail | State |
| --- | --- |
| Name and folder layout of the gated results dataset | Not created |
| Who uploads: the submitter directly, or the maintainers on the submitter's behalf | Open |
| Where the model information goes in the repository, and its fields | `leaderboard/submissions/` is planned. The format is open. |
| The pull request template and the CI workflow that rescores | Planned, not built |
| How the pointer names the upload | Open. `predictions_sha256` in `summary.public.json` will identify the file. |

Until each of these exists, do steps 1 and 2, tell the user the leaderboard is not open, and stop. Never invent a dataset name, create a repository, or upload predictions anywhere to make progress. When the leaderboard ships, this table is the only part of this skill that needs to change.

## Rules

- The user decides to submit. Never submit, upload or open a pull request on your own initiative.
- Predictions, references and audio never go anywhere public, even when the user asks. Say why, and offer what may be shared: `summary.public.json`, the report written with `--shareable`, and the numbers.
- Tokens stay in the tool's own login or in environment variables, never in files.
