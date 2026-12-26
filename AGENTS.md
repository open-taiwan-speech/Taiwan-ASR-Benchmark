# AGENTS.md

Canonical instructions for coding agents and contributors. `CLAUDE.md` only imports this file.

## What this repo is

Taiwan ASR Benchmark scores speech recognition engines on four languages spoken in Taiwan: Taiwanese Hokkien (`nan-TW`), Hakka (`hak-TW`), Taiwan Mandarin (`zh-TW`) and English (`en`). It ships a scoring toolkit (`twasr`), the scripts that build the dataset, reference results for public models, an agent plugin, and a leaderboard.

- Plan and current status: `docs/plan.md`. Read it before starting a new piece of work.
- Evidence behind the design: `docs/research/`.
- Dataset (gated): `open-taiwan-speech/taiwan-asr-benchmark` on Hugging Face.

## Layout

| Path | Purpose |
| --- | --- |
| `src/twasr/` | CLI, normalisation, scoring, report viewer |
| `dataset/` | Source registry and the pipeline that builds or rebuilds the dataset |
| `adapters/` | How each reference model is run |
| `plugins/twasr/` | Agent skills, one copy shared by Claude Code and Codex |
| `leaderboard/` | Submissions, CI-generated results, the Space app |
| `hosted/` | Build, deploy and take down the hosted full report (access-controlled) and the public results viewer; `docs/findings.toml` holds the report's findings |
| `assets/icon/` | Icon and the script that generates it |
| `docs/` | Plan, research, scoring and adapter-contract docs |

Paths not yet present are planned; see `docs/plan.md`.

## Commands

```bash
uv sync                 # install
uv run pytest -q        # tests
uv run ruff check       # lint
uv run ruff format      # format
uv run twasr --help     # CLI
uv run twasr announce scores/* --dataset data   # readable results page; see docs/announce.md
uv run python -m adapters list   # reference models; see adapters/README.md
```

## Invariants

- **Never commit model transcripts of the benchmark audio.** A good engine's output is close to a verbatim copy of the broadcast, so predictions and per-utterance alignments are handled like the references: kept in the git-ignored `runs/` folder, in the `private/` folder that `twasr score` writes, and in the gated results dataset, never in git, a PR, an issue or a commit message. Only `summary.public.json` may be shared. Scores and aggregate counts are public.
- **The public results viewer is the one place they are published** (owner decision of 2026-12-26, D11 in `docs/plan.md`). It is a static site, built outside the repository and uploaded straight to Cloudflare Pages, that shows a seeded random sample of 100 scored clips per language: each clip's reference caption and the outputs of the project's own runs, aligned against it. It serves no audio; each clip plays from the broadcaster's own YouTube video. Nothing on it enters git, and a rights holder's request removes it under the takedown procedure in `dataset/README.md`. Publishing more clips, audio, or another run's outputs is a new owner decision.
- **Never commit audio, subtitle text or tokens.** The source broadcasts belong to PTS, Hakka TV and TaiwanPlus. Git holds only video IDs, timestamps and hashes of reference text. Audio and references live in the gated Hugging Face dataset; the sampled clips' references are also on the public results viewer.
- **Rights information has one home:** `dataset/sources.yaml`. Other code reads it from there.
- **A scoring change is a version change.** Changing normalisation or a metric requires bumping the normaliser version, updating the golden tests, and rescoring every leaderboard entry.
- **Never edit `leaderboard/results/` by hand.** CI generates it from submitted predictions.
- **Taigi and Hakka references are Mandarin renderings, not verbatim transcripts.** Keep `reference_type` on every utterance and never describe those scores as plain transcription accuracy.
- Skills live only in `plugins/twasr/skills/` and use open-standard frontmatter fields.

## Working rules

- Ask before downloading the full dataset or model weights.
- References are broadcaster captions with no human verification (owner decision, 2026-12-25). Say so wherever a score is shown.
- Never report a score you did not run. Label claims as measured, inferred or guessed.
- Before trusting a number, check it measured what you think: coverage, normaliser version, model revision.
- A rights holder's takedown request outranks every other task. The procedure is in `dataset/README.md`.

## Git and pull requests

- GitHub flow: branch from `main`, one change per branch, merge through a pull request. No direct commits to `main`.
- Branch names: `feat/…`, `fix/…`, `docs/…`, `chore/…`, `data/…`, `submission/…`.
- Commit and PR titles: `type(scope): subject`.
- PR body headings, in order, empty ones dropped: `Why`, `What changed`, `Scope`, `Tradeoffs`, `Verification`.
- Dataset, leaderboard and launch PRs wait for the owner's review. See `docs/plan.md` for which.
