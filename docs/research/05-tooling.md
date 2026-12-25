# 05 – Developer tooling and distribution

Survey slice: agent plugin and skill packaging, prior art, the skill set, the adapter contract, the report viewer, the Python toolkit, the leaderboard, and repo maintenance for coding agents. Source data, licensing, metric definitions and the model list are covered by other workers and are only touched here where tooling depends on them.

Research date: 2026-12-25. Every claim carries a label:

- **[V]**: verified against the cited live URL or local path on this machine (`tesla`) today.
- **[I]**: inferred from verified facts. The reasoning is stated.
- **[G]**: guess or judgement call. Check it before you rely on it.

---

## 0. Summary of recommendations

1. **Put one copy of the skills in `plugins/twasr/skills/` and give it two manifests**: `.claude-plugin/plugin.json` for Claude Code and `.codex-plugin/plugin.json` for Codex. Two root catalogs point at that folder: `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`. This is the layout AWS (`agent-toolkit-for-aws`) and Every (`compound-engineering-plugin`) ship today (see §1.7).
2. **Keep the skills thin and put all logic in a `twasr` CLI** published on PyPI. The skills orchestrate `uvx --from taiwan-asr-benchmark twasr …`. Ship 4 user skills: `twasr-setup`, `twasr-adapter`, `twasr-eval` and `twasr-submit`. Report is part of eval, not a separate skill.
3. **The adapter contract is files, not imports.** `twasr` writes a `manifest.jsonl` (id, audio path, language, no reference). The engine writes `predictions.jsonl` (`{"id", "text"}`, raw output) plus `run.json` metadata. Three drivers in `twasr run` (Python callable, OpenAI-compatible HTTP, shell command) only make filling in that file easier.
4. **The viewer is one generated, self-contained `report.html`**, with vanilla JS, data inlined and no CDN. It uses character alignment from `jiwer.process_characters` and `<audio>` tags pointing at the local clip files. `twasr report --serve` is an optional fallback for browsers that block `file://` media.
5. **The leaderboard is a plain Gradio Space reading pinned CSV/JSON from a results dataset repo.** Submissions arrive as GitHub PRs carrying **predictions, not scores**. CI rescores them with the canonical scorer, and rows are tiered "maintainer-run" vs "community predictions". Do not use `gradio_leaderboard`: it pins `gradio<6`.
6. **For repo maintenance, `AGENTS.md` is canonical and `CLAUDE.md` is the single line `@AGENTS.md`.**
7. **Cut from v1**: the Dockerfile, the backend eval Space, HF Jobs, Gemini/Cursor packaging, an automated submit bot, a hidden test split, HF `.eval_results` benchmark registration, MCP servers and hooks.

---

## 1. Agent plugin and skill packaging (current formats)

### 1.1 Agent Skills open standard (agentskills.io)

- A skill is a directory with a `SKILL.md` (YAML frontmatter plus Markdown). The optional subfolders are `scripts/`, `references/` and `assets/`. [V] https://agentskills.io/specification
- The required frontmatter is `name` and `description`. `name` is 1–64 characters of `a-z0-9-`, with no leading, trailing or double hyphen, and **must match the parent directory name**. `description` is 1–1024 characters and says what the skill does and when to use it. The optional fields are `license`, `compatibility` (max 500 characters), `metadata` (a string map) and `allowed-tools` (experimental). [V] https://agentskills.io/specification
- Progressive disclosure: about 100 tokens of metadata are loaded at startup. The body is loaded on activation, with a recommended size under 5000 tokens and under 500 lines. References are loaded on demand. Keep file references one level deep. [V] https://agentskills.io/specification
- The validator is `skills-ref validate ./my-skill`, from https://github.com/agentskills/agentskills/tree/main/skills-ref. The folder holds a Python package with `pyproject.toml` and `uv.lock`. [V] spec page plus `gh api repos/agentskills/agentskills/contents/skills-ref`
- Anthropic created the format and released it as an open standard. Development happens at github.com/agentskills/agentskills. [V] https://agentskills.io/
- The Client Showcase page (https://agentskills.io/clients) rendered no list through the fetcher. The readers below were each verified from the vendor's own docs instead.

**Which agents read Agent Skills, and from where**

| Agent | Skill locations | Source |
|---|---|---|
| Claude Code | `~/.claude/skills/`, `.claude/skills/` (nested too), plugin `skills/`. **Not `.agents/skills/`.** | [V] https://code.claude.com/docs/en/skills ; open feature requests: [V] https://github.com/anthropics/claude-code/issues/31005, https://github.com/anthropics/claude-code/issues/53950 |
| OpenAI Codex | `.agents/skills` in each dir from CWD up to the repo root, `$HOME/.agents/skills`, `/etc/codex/skills`, plus bundled skills. Install with `$skill-installer`. Codex "builds on the open agent skills standard". | [V] https://learn.chatgpt.com/docs/build-skills (redirect from developers.openai.com/codex/skills) |
| Cursor | `.agents/skills/`, `.cursor/skills/`, `~/.agents/skills/`, `~/.cursor/skills/`, and for compatibility `.claude/skills/` and `.codex/skills/` | [V] search summary of https://cursor.com/docs/skills (page not fetched directly. Treat as [I] until you open it) |
| Gemini CLI | `.gemini/skills/` or the `.agents/skills/` alias (workspace), `~/.gemini/skills/` or `~/.agents/skills/` (user). Install with `gemini skills install <git-url> --path <subdir>`. The page notes that Gemini CLI was replaced by Antigravity CLI on 2026-06-18 for unpaid and Google One users. | [V] https://geminicli.com/docs/cli/skills/ |

Claude Code also accepts fields beyond the standard, such as `when_to_use`, `argument-hint`, `disable-model-invocation`, `context: fork` and `agent`. However, "outside Claude Code, such as claude.ai uploads or the Skills API, packaging fails if a Claude Code-only field is present". [V] https://code.claude.com/docs/en/skills → **Use only the open-standard fields in shipped skills.** [I]

### 1.2 Claude Code plugins

- Layout: the optional manifest is `.claude-plugin/plugin.json`. Everything else sits at the plugin root: `skills/<name>/SKILL.md`, `commands/` (legacy flat `.md`; "Prefer `skills/` for new plugins"), `agents/`, `hooks/hooks.json`, `.mcp.json`, `bin/` and so on. [V] https://code.claude.com/docs/en/plugins-reference
- `name` is the only required manifest field. It must be kebab-case and must not start with `claude-`, `anthropic-` or `cc-plugin-` (validator error). Every component is namespaced, so a skill `x` in plugin `p` runs as `/p:x`. [V] same page
- "Custom commands have been merged into skills." [V] https://code.claude.com/docs/en/skills
- `${CLAUDE_PLUGIN_ROOT}` points at the installed copy, which changes on update. `${CLAUDE_PLUGIN_DATA}` (`~/.claude/plugins/data/<id>/`) survives updates. Neither is exported to the Bash tool, so write `${…}` in the skill body and Claude Code substitutes it. [V] plugins-reference
- A `bin/` directory blocks install on claude.ai and Cowork. A `CLAUDE.md` at the plugin root is not loaded and triggers a validate warning. [V] plugins-reference
- `claude plugin validate ./dir` (use `--strict` in CI) and `claude plugin eval` (eval suites in `evals/`) exist. [V] plugins-reference ("experimental.evals" row)

### 1.3 Claude Code marketplaces and install

- The catalog is `.claude-plugin/marketplace.json` at the repo root. It requires `name`, `owner` and `plugins[]`, and each entry needs `name` and `source`. A relative `source` (`"./plugins/x"`) is resolved from the marketplace root and must not contain `..`. Other source types are `github`, `git-subdir`, `url`, `archive`, `npm` and `command`. [V] https://code.claude.com/docs/en/plugin-marketplaces
- Keep the entry name equal to the `plugin.json` name. A mismatch is the most common failure. [V] same page
- User install from GitHub:
  - in a session: `/plugin marketplace add owner/repo` then `/plugin install twasr@<marketplace-name>`
  - in a shell: `claude plugin marketplace add owner/repo` then `claude plugin install twasr@<mkt>`
  - in one step: `claude plugin install twasr --marketplace owner/repo` (v2.1.292+)
  - pin a tag with `owner/repo#v1.0.0`
  [V] https://code.claude.com/docs/en/plugins/install
- Third-party marketplaces have auto-update off by default. Users run `claude plugin update twasr@<mkt>`. [V] same page
- A plugin at the marketplace root makes Claude Code fetch submodules eagerly. A plugin in a subdirectory avoids that. [V] plugin-marketplaces. Putting the plugin in a subdirectory also keeps `src/`, tests and dataset scripts out of the user's plugin cache. [I]
- Local examples on this machine all use a root `.claude-plugin/marketplace.json`: `~/.claude/plugins/marketplaces/{cloudflare,anthropic-agent-skills,openai-codex,superpowers-marketplace,cursor-plugins,agent-toolkit-for-aws,compound-engineering-plugin}/.claude-plugin/marketplace.json`. Cloudflare uses `"source": "./"` (plugin = repo root). [V] local

### 1.4 OpenAI Codex: plugins, marketplaces, AGENTS.md

- In Codex, skills are the authoring format and plugins are the distribution format (skills plus optional MCP/apps/hooks). [V] https://learn.chatgpt.com/docs/build-skills
- Plugin layouts: the portable "Agent Plugins" format is a root `plugin.json` plus `skills/` plus `mcp.json`. The "Codex compatibility layout" is `.codex-plugin/plugin.json`, a fallback used when the root manifest has no `extensions.com.openai`. [V] https://developers.openai.com/plugins/build/plugins
- The marketplace file is `$REPO_ROOT/.agents/plugins/marketplace.json`, with `name`, `interface.displayName` and `plugins[]` entries of `{name, source:{source:"local", path:"./plugins/x"}, policy:{installation, authentication}, category}`. [V] same page
- Install: `codex plugin marketplace add owner/repo` (also `@ref`, `--ref`, `--sparse .agents/plugins`), then `/plugins` in the TUI. Start a new session after installing. [V] same page and https://learn.chatgpt.com/docs/plugins
- Claude compatibility: the desktop app "can read a legacy-compatible marketplace at `$REPO_ROOT/.claude-plugin/marketplace.json`", it "accepts legacy and Claude-compatible manifests", and it sets `CLAUDE_PLUGIN_ROOT`/`CLAUDE_PLUGIN_DATA` for hooks. [V] same page. Whether the **CLI** reads `.claude-plugin/marketplace.json` is not stated, so ship `.agents/plugins/marketplace.json` too. [I]
- Codex does not yet register plugin-declared commands, only skills. [V] local `~/.claude/plugins/marketplaces/compound-engineering-plugin/plugins/coding-tutor/.codex-plugin/plugin.json` (`longDescription`) → **Ship skills only, no `commands/`.** [I]
- Real `.codex-plugin/plugin.json` example fields: `name`, `version`, `description`, `author`, `license`, `"skills": "./skills/"`, `mcpServers`, and `interface{displayName, shortDescription, longDescription, developerName, category, capabilities, defaultPrompt[]}`. [V] local `agent-toolkit-for-aws/plugins/aws-core/.codex-plugin/plugin.json`
- AGENTS.md discovery: `~/.codex/AGENTS.override.md` or `AGENTS.md`, then one file per directory from the git root down to the CWD (override, then AGENTS.md, then fallback names). Files are concatenated root-first and capped at `project_doc_max_bytes` = **32 KiB** by default. [V] https://learn.chatgpt.com/docs/agent-configuration/agents-md

### 1.5 Agent Plugins (agent-plugins.org)

- This is a vendor-neutral packaging standard: a required root `plugin.json`, plus `skills/`, `mcp.json` and `hooks.json`. The initial TSC has maintainers from Amazon, Cursor, Microsoft, OpenAI and Vercel. Anthropic is not listed. [V] https://agent-plugins.org/
- AWS ships a root `plugin.json` with `"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"` and `extensions["com.anthropic.claude-code"]` **alongside** `.claude-plugin/`, `.codex-plugin/` and `.cursor-plugin/`. [V] local `agent-toolkit-for-aws/plugins/aws-core/plugin.json`
- Recommendation: skip the root `plugin.json` in v1. Claude Code ignores it, and Codex prefers it but falls back to `.codex-plugin/`. Add it once Claude Code documents support for it. [G]

### 1.6 Cursor and Gemini CLI

- **Cursor.** `cursor.com/docs/plugins` now 308-redirects to `docs.grok.com/build/agents-window/plugins` ("Grok Build"). It uses a `.cursor-plugin/plugin.json` manifest and `.cursor-plugin/marketplace.json`, and also accepts the Agent Plugins root `plugin.json`. Skills live at plugin `skills/<name>/SKILL.md`. Teams install by importing a repo in the Dashboard. [V] https://docs.grok.com/build/agents-window/plugins. Cursor also reads `.claude/skills/` and `.agents/skills/` directly (see table). [V/I]
- **Gemini CLI.** An extension is a root `gemini-extension.json` (`name`, `version`, `contextFileName`, `mcpServers`, `excludeTools`) plus `skills/<name>/SKILL.md`, `commands/*.toml` and `GEMINI.md`. Install with `gemini extensions install <github-url>`. [V] https://geminicli.com/docs/extensions/reference/. Gemini extensions expect `skills/` at the extension root, which conflicts with putting the plugin in a subfolder. Users can instead run `gemini skills install https://github.com/<owner>/Taiwan-ASR-Benchmark.git --path plugins/twasr/skills/twasr-eval`. [V command form] / [I applicability]
- HF's skills repo ships all of these at once: `.claude-plugin/`, `.cursor-plugin/`, `gemini-extension.json` (with `contextFileName: agentsmd/AGENTS.md`) and `skills/`. Codex users are told to copy or symlink into `.agents/skills`. [V] https://github.com/huggingface/skills plus `gh api repos/huggingface/skills/contents/gemini-extension.json`

### 1.7 The one layout that serves Claude Code and Codex from the same skill files

Two working examples of the pattern are installed on this machine:

```
compound-engineering-plugin/                 (local, [V])
├── .claude-plugin/marketplace.json   -> "source": "./plugins/coding-tutor"
├── .agents/plugins/marketplace.json  -> {"source":"local","path":"./plugins/coding-tutor"}
├── .cursor-plugin/marketplace.json
└── plugins/coding-tutor/
    ├── .claude-plugin/plugin.json
    ├── .codex-plugin/plugin.json      ("skills": "./skills/")
    ├── .cursor-plugin/plugin.json
    └── skills/coding-tutor/SKILL.md   <- single copy
```

`agent-toolkit-for-aws` has the same shape with 4 plugins. [V] local `~/.claude/plugins/marketplaces/agent-toolkit-for-aws/`

**Recommendation for this repo** [I from the examples above plus the docs in §1.2–1.4]:

```
.claude-plugin/marketplace.json         # Claude Code catalog
.agents/plugins/marketplace.json        # Codex catalog
plugins/twasr/
├── .claude-plugin/plugin.json          # {"name":"twasr", "version", "description", "author", "license"}
├── .codex-plugin/plugin.json           # same + "skills":"./skills/" + "interface":{...}
└── skills/
    ├── twasr-setup/SKILL.md
    ├── twasr-adapter/{SKILL.md, references/*.md, assets/adapter_template.py}
    ├── twasr-eval/SKILL.md
    └── twasr-submit/SKILL.md
```

Rules:

- Use open-standard frontmatter only.
- Skill names carry a `twasr-` prefix, because Codex, Cursor and Gemini load skills into flat namespaces where collisions are not merged. Claude Code will show them as `/twasr:twasr-eval`, which is redundant but harmless. [V for Codex collision behaviour, https://learn.chatgpt.com/docs/build-skills ; G for the naming trade-off]
- Do not use `bin/`, `commands/`, hooks or MCP in v1.

User install lines for the README:

```
# Claude Code
claude plugin install twasr --marketplace <owner>/Taiwan-ASR-Benchmark
# Codex
codex plugin marketplace add <owner>/Taiwan-ASR-Benchmark   # then /plugins -> twasr
# Anything else that reads .agents/skills (Cursor, Gemini CLI): copy plugins/twasr/skills/* into .agents/skills/
# No agent at all
uvx --from taiwan-asr-benchmark twasr --help
```

---

## 2. Prior art: benchmarks and eval projects that ship agent skills

| Project | What ships | Audience | What the skill contains | Source |
|---|---|---|---|---|
| **NVIDIA/skills**: `digital-health-clinical-asr-setup`, `-build`, `-eval`, `-finetune` | Agent Skills with `references/`, `evals/`, `BENCHMARK.md` and a signed `skill.oms.sig` | End users | The eval skill scores a NeMo `manifest.jsonl`, writes `per_sample.json` (`audio_filepath, ref, hyp`), computes WER/CER/KER/SER with pure Python or jiwer, prints a five-section leaderboard, and routes to sibling skills. It includes off-ramp rules, an "audio leaves your environment" disclosure, and a rule to echo the model and endpoint before spending credits. | [V] `gh api repos/NVIDIA/skills/contents/skills/digital-health-clinical-asr-eval/SKILL.md` |
| **UKGovernmentBEIS/inspect_evals** | 18 `.claude/skills` (create-eval, eval-report-workflow, eval-quality-workflow, prepare-submission-workflow, verify-scoring-change, read-eval-logs …) | Contributors | `eval-report-workflow` drives `tools/evaluation_report.py`, runs on the full set or $5 per model, writes `report.md` with a results table, a reference comparison, a reproducibility block (dates, versions, tokens, cost) and header-only logs under `results/` | [V] `gh api repos/UKGovernmentBEIS/inspect_evals/contents/.claude/skills` |
| **UKGovernmentBEIS/inspect_ai** | `.agents/skills/` (ci-perf, slow-tests, release…) with **`.claude/skills` a symlink to `../.agents/skills`**, and `CLAUDE.md` = `@AGENTS.md` | Maintainers | CI and release chores | [V] `gh api repos/UKGovernmentBEIS/inspect_ai/contents/.claude/skills` (type `symlink`, target `../.agents/skills`) |
| **huggingface/community-evals** | `.claude/skills/hugging-face-evaluation` | Anyone adding scores | Writes `.eval_results/*.yaml` into model repos through Hub PRs, with `check_prs.py` and an Artificial Analysis importer | [V] `gh api repos/huggingface/community-evals/...SKILL.md` |
| **huggingface/skills** | 18 skills (hf-cli, datasets, spaces, gradio, trackio…), multi-agent manifests | End users | No eval or leaderboard skill | [V] https://github.com/huggingface/skills |
| **embeddings-benchmark/mteb** | `AGENTS.md` only | Contributors | Working rules, test policy, "Report what you verified and what you only inferred… Never state that scores are reproduced unless you ran them" | [V] `gh api repos/embeddings-benchmark/mteb/contents/AGENTS.md` |
| **huggingface/open_asr_leaderboard** | No skills. Has `.github/workflows/claude.yml` (Claude in PR/issue comments) | – | – | [V] `gh api repos/huggingface/open_asr_leaderboard/contents/.github/workflows` |
| **EleutherAI/lm-evaluation-harness**, **huggingface/lighteval** | No agent files at the repo root | – | – | [V] `gh api repos/.../contents` |

Third-party community skills that wrap lm-eval-harness or MTEB exist (for example `OpenLAIR/dr-claw skills/evaluation/lm-evaluation-harness`), but none come from the upstream projects. [V] `gh search code lm_eval --filename SKILL.md`

**ASR conclusion.** No open ASR **benchmark** project ships an onboarding plugin or skill for scoring your own engine. The closest prior art is NVIDIA's clinical ASR eval skill, which is tied to NVIDIA NIM endpoints and synthetic data. [V for the projects searched above. A GitHub code search for `jiwer`, `"word error rate"` and `open_asr_leaderboard` in `SKILL.md` files found only personal or tool-specific skills.] This would be the first, so borrow from NVIDIA:

- an explicit disclosure when audio is sent to a remote API
- echoing the engine, endpoint and model revision before a paid run
- a per-sample JSON with ref and hyp
- pure-Python scoring with jiwer

Borrow from inspect_evals:

- a reproducibility block in every report

[I]

---

## 3. Which skills to ship, and the adapter contract

### 3.1 Critique of the proposed set

| Proposed | Verdict | Why |
|---|---|---|
| onboard | **Keep, as `twasr-setup`** | It runs `twasr doctor` (Python, uv, disk space, ffmpeg not required, HF reachability) and `twasr download`. Put the environment checks in the CLI, not in prose, so they also work without an agent. [I] |
| write-adapter | **Keep, as `twasr-adapter`. This is the skill with the most value.** | It is the only step that needs judgement about the user's own code. It needs `references/` with three recipes (Python callable, OpenAI-compatible HTTP, shell command) and an `assets/adapter_template.py`. It should finish with a smoke run on 10 clips. [I] |
| run-eval | **Keep, merged with report, as `twasr-eval`** | Running without inspecting the result is the wrong default. `twasr run` → `twasr score` → `twasr report`, then the skill summarises the table and the 10 worst clips per language. [G] |
| report | **Fold into `twasr-eval`** | The report is a CLI artifact (`report.html`). A separate skill adds discovery cost without a separate trigger. Re-opening a report is a one-line instruction in `twasr-eval`. [G] |
| submit-to-leaderboard | **Keep, as `twasr-submit`, but it only prepares** | It validates `predictions.jsonl` and `run.json` against the schemas, copies them into a fork at `leaderboard/submissions/<slug>/`, and prints or opens the PR with `gh`. It never pushes scores. Disclosure: the predictions become public. [I] |
| (new) maintainer skills in `.agents/skills/` | Add later, not in the plugin | `twasr-rescore-all` (after a normaliser change), `twasr-add-baseline`, `twasr-release-dataset`. Same pattern as inspect_ai. [I] |

Skill bodies should stay under 150 lines each. Each body should state its trigger, the CLI steps, what to show the user, and what it must not do (for example "never edit references", "never send audio to a remote API without saying so", "never tune decoding per language subset unless run.json records it"). [G]

### 3.2 Adapter contract (smallest interface that needs no import of our code)

Prior art: Open ASR Leaderboard's `run_eval.py` writes a JSONL of predictions, saves **raw, un-normalised** outputs, and normalises at scoring time so it can rescore without re-running inference. [V] https://github.com/huggingface/open_asr_leaderboard (README "Normalizer changes" plus the PR template). NeMo SDE uses `audio_filepath` / `text` / `pred_text` manifests. [V] https://docs.nvidia.com/nemo/speech/latest/tools/speech_data_explorer.html

**Contract = two files in, two files out. No Python import required.** [I]

1. `manifest.jsonl` (written by `twasr download`, one line per clip, **no reference text**)

   ```json
   {"id": "hak-000123", "audio": "/abs/cache/twasr/v1/audio/hak-000123.flac", "language": "hak", "sampling_rate": 16000, "duration": 4.21}
   ```

2. `predictions.jsonl` (written by the engine, one line per manifest id)

   ```json
   {"id": "hak-000123", "text": "<raw engine output, unnormalised>"}
   ```

   Optional per-line fields are `"error": "<message>"` and `"latency_s": 0.31`.

3. `run.json` (written by the engine or by `twasr run`)

   ```json
   {"benchmark": "taiwan-asr-benchmark", "benchmark_version": "1.0.0", "dataset_revision": "<hf sha>",
    "engine": "my-asr", "model_id": "org/model", "model_revision": "<sha or tag>", "access": "open-weights|api|private",
    "uses_language_hint": true, "decoding": {"beam_size": 5, "prompt": null},
    "hardware": "1x RTX 4090", "date": "2026-12-25", "notes": ""}
   ```

4. `results.json` plus `report.html` (written by `twasr score` and `twasr report`).

Rules:

- `id` is the only join key, and the text must be UTF-8.
- A **missing id is scored as an empty hypothesis**, which counts as all deletions, rather than being skipped. This stops cherry-picking. Duplicate ids are an error.
- The engine must not normalise. All normalisation (OpenCC, numerals, punctuation) is ours and is versioned.
- The engine sees only `audio` and `language`, never the reference.
- The manifest gives a local path to a file that libsndfile can decode, so the engine needs no Hub client.

[I/G. The audio format itself belongs to the source-data slice.]

**Convenience drivers in `twasr run`.** All three only produce `predictions.jsonl` and `run.json`:

| Driver | User supplies | Covers |
|---|---|---|
| `--python mypkg.mod:transcribe` | `def transcribe(audio_path: str, language: str) -> str`, or optionally `transcribe_batch(paths: list[str], languages: list[str]) -> list[str]` | Local models (transformers, NeMo, FunASR, CTranslate2…) in the user's own venv. `twasr` imports the user's module, not the other way round. |
| `--openai-url http://host:8000/v1 --model X` | An OpenAI-compatible `POST /v1/audio/transcriptions` (multipart `file`, `model`, `language`) | OpenAI-style APIs and self-hosted servers. vLLM exposes this endpoint, with a 25 MB default upload cap. [V] https://docs.vllm.ai/en/latest/serving/online_serving/speech_to_text/ |
| `--cmd 'my-asr --lang {language} {audio}'` | Any executable that prints the transcript to stdout | C++/Rust/Go engines, closed SDKs |

Because the drivers are optional, an engine in any language can satisfy the contract by writing the JSONL itself. [I]

---

## 4. Report viewer for per-utterance error inspection with audio

| Option | Audio playback | Aligned S/I/D | Chinese chars | Offline single file | Scale | Fit |
|---|---|---|---|---|---|---|
| MeetEval `meeteval-viz html` | Yes, via a separate `python -m meeteval.viz.file_server` (aiohttp, wav only, slicing) | Yes (tcp/cp/orc alignments), side-by-side systems, session browser | Word-level, meeting-oriented (STM/CTM) | `av.dump('viz.html')` is standalone, but audio needs the server | Per session | Good ideas (side-by-side sync). Wrong unit (meetings, not utterances). [V] https://github.com/fgnt/meeteval README + `meeteval/viz/file_server.py` |
| NVIDIA NeMo Speech Data Explorer | Yes (waveform, spectrogram, play) | Highlights ref/pred differences. A comparison tool for two models exists. | Has CER | No: Dash server, `data_explorer.py --port … manifest`. Docs mention no static export. | Caches metrics to pickle | Heavy (NeMo repo, Dash). Good reference UI. [V] https://docs.nvidia.com/nemo/speech/latest/tools/speech_data_explorer.html , https://docs.nvidia.com/nemo/speech/latest/tools/comparison_tool.html |
| jiwer `visualize_alignment` | No | Text REF/HYP/marker lines, `skip_correct`, `line_width` | `process_characters` gives `AlignmentChunk(type ∈ equal/substitute/delete/insert, ref/hyp start/end idx)` | Text only | Fine | **Use as the alignment engine, not as the UI.** [V] https://github.com/jitsi/jiwer `docs/usage.md`, `src/jiwer/process.py`, `alignment.py` |
| SCTK sclite | No | pralign/dtl/sum text reports. `align2html.pl` only for asclite. | `-c NOASCII DH` chops into characters "to score Mandarin Chinese at the character level" | Text, C toolchain | Fine | Cite for methodology, not for tooling. Last push 2023-11, README v2.4.12 (2021). [V] https://github.com/usnistgov/SCTK `doc/options.htm` |
| texterrors, fstalign | No | Coloured terminal / sbs text | texterrors has character-aware alignment and CER | Text | Fine | Not a viewer. [V] https://github.com/RuABraun/texterrors , https://github.com/revdotcom/fstalign |
| HF Dataset viewer (Data Studio) | Audio columns appear as players [G: the fetched page does not say so] | No alignment, but search, filter and SQL console | – | Online, public | 100 rows/page. Search/filter on the first 5 GB. | Good for browsing the *dataset*, not a user's private run. [V for paging, 5 GB and SQL] https://huggingface.co/docs/hub/datasets-viewer |
| Gradio app (local) | Yes (`gr.Audio`) | Custom HTML | Custom | Needs a server and gradio (Python ≥3.10, gradio 6.34) | OK | Extra heavy dependency for a scorer. [V version] PyPI JSON for gradio |
| Claude artifacts | `<audio>` would need the audio uploaded | Custom HTML | Custom | Hosted, not offline. publish_version caps a page at 16 MiB. publish_files caps one file at 32 MiB and a call at 64 MiB. | Thousands of clips exceed this | Wrong place: it republishes broadcast audio. Fine later for a *summary* page with no audio. [V limits: tool schemas in this session] / [I] |
| **Static HTML generated by `twasr report`** | `<audio preload="none" src="audio/<id>.flac">` relative to the report folder | Spans from `jiwer.process_characters` chunks | Native | One HTML file plus the clip folder that already exists in the cache | Thousands of rows in a paged or virtualised list | **Recommended** [I] |

**Recommended approach** [I unless marked]:

- `twasr report run_dir/` writes `run_dir/report.html`.
  - One file: inline CSS, inline vanilla JS, no CDN, no framework.
  - It embeds `results.json` as a `<script type="application/json">` block holding per-utterance `id`, `language`, `duration`, raw ref, raw hyp, normalised ref, normalised hyp, CER/WER/MER, S/I/D counts, and alignment chunks as index tuples.
  - Rough size: 5,000 clips × about 0.6 KB is about 3 MB. [G]
- UI:
  - a summary table per language (and per source programme)
  - a list sorted by error rate, with filters for language and error type and a text search
  - each row shows the normalised ref and hyp with `<span class="sub|ins|del">`; aligned characters sit in a two-row grid, so Chinese needs no word tokeniser
  - a raw/normalised toggle
  - an `<audio>` element created only when a row is expanded (`preload="none"`), so thousands of rows stay cheap
  - pagination of about 100 rows, which avoids writing a virtual scroller [G]
- Audio stays where `twasr download` put it. The report uses relative paths, or absolute `file://` paths when the cache sits elsewhere. Nothing is copied or uploaded, which also keeps redistribution questions out of the report.
- Browsers generally allow media elements on a `file://` page to load other local files, while `fetch()` is blocked. That is why the data is inlined rather than fetched. [G, test on Chrome, Firefox and Safari]
- Fallback: `twasr report --serve` starts `http.server` on 127.0.0.1 for browsers or sandboxes that block `file://` media. [I]
- Comparing two runs (A/B hyps on the same clip) is the most useful v2 feature (MeetEval and NeMo both have it). It is cheap if the JSON schema allows several hyps per id from the start. [I]

---

## 5. Python toolkit

### 5.1 Packaging

- Run `uv init --package` (or `--lib`), which gives a `src/` layout, the `uv_build` backend (`requires = ["uv_build>=0.14.0,<0.15"]`) and `[project.scripts]` for the CLI. [V] https://docs.astral.sh/uv/concepts/projects/init/
- Name the distribution `taiwan-asr-benchmark`, the import package `twasr` and the command `twasr`. Both PyPI names were unregistered on 2026-12-25. [V] `curl https://pypi.org/pypi/{twasr,taiwan-asr-benchmark}/json` → 404
- Skills invoke `uvx --from taiwan-asr-benchmark twasr …`, or before the first PyPI release `uvx --from git+https://github.com/<owner>/Taiwan-ASR-Benchmark twasr …`. Pin a version with `uvx --from 'taiwan-asr-benchmark==1.0.0' twasr`. [V syntax] https://docs.astral.sh/uv/guides/tools/
- Publish to PyPI with Trusted Publishing and `uv publish`. [V] https://docs.astral.sh/uv/guides/integration/github/

### 5.2 Python version floor

- 3.10 reached end-of-life on 2026-10-01. 3.11 is in security support until 2027-10, 3.12 until 2028-10, 3.14 is in bugfix, and 3.15 was released 2026-10-09. [V] https://devguide.python.org/versions/
- torch 2.16 and transformers 5.27 require ≥3.11. nemo_toolkit 3.1 requires ≥3.12. librosa 1.1 requires ≥3.13. [V] PyPI JSON
- opencc 1.4.2 has wheels for cp310–cp314 only (no cp315). [V] PyPI JSON
- **Recommendation**: set `requires-python = ">=3.11"`, use `.python-version` = `3.12` for development (the owner's draft suggests 3.12), and run CI on **3.11 and 3.14**. The floor matters little, because the engine runs in the user's own environment under the adapter contract. [I]

### 5.3 CLI

```
twasr doctor                      # env + cache + HF reachability, prints fix-it lines
twasr download [--langs nan,hak,cmn,en] [--revision SHA]   # -> cache/manifest.jsonl + audio/
twasr run  (--python mod:fn | --openai-url URL --model M | --cmd TEMPLATE) [--limit 10] -o runs/<name>/
twasr score runs/<name>/          # -> results.json + stdout table (per language, overall)
twasr report runs/<name>/ [--serve]   # -> report.html
twasr validate runs/<name>/       # schema check for predictions.jsonl + run.json (used by CI and twasr-submit)
twasr submit runs/<name>/         # pack submission dir, print/open the PR (never uploads scores)
```

Use `--limit N` on `run` for the smoke test. Use `--json` on every command so agents can parse the output. [I]

### 5.4 Dependencies

Core (CPU only, no torch):

- `jiwer>=4`: rapidfuzz-backed. `process_characters` gives the alignments. [V] PyPI 4.0.0, 2025-06-19
- `opencc` (official binding, 2026-08 release, wheels up to cp314) for Traditional/Simplified conversion. Do not use `opencc-python-reimplemented`, last released 2023-02. [V] PyPI JSON
- A Chinese number normaliser. Open ASR Leaderboard's `ChineseTextNormalizer` does NFKC, then OpenCC t2s, then lower-case, then drops `[..]`/`<..>`, then converts Arabic to Chinese numerals with **wetext**, then strips punctuation. Its docs note that opencc and wetext are imported lazily because not every image has them. [V] `gh api repos/huggingface/open_asr_leaderboard/contents/normalizer/chinese_normalizer.py`. wetext 0.2.1 is a pure wheel but depends on `kaldifst`, which has broad wheels. `cn2an` 0.5.24 is the pure-Python alternative. [V] PyPI JSON. The metrics worker owns which one and in which direction (Arabic↔Chinese). Taigi/Hakka numerals need their own rules. [G]
- `huggingface_hub` for downloads (2.8.0, Python ≥3.10). [V] PyPI
- `soundfile` only if `doctor` or `report` must read durations. [I]

Avoid in core:

- `datasets` audio decoding. In datasets 5.2 `Audio` decoding goes through **torchcodec plus FFmpeg**, which pulls in torch. [V] https://huggingface.co/docs/datasets/audio_load
- Download parquet or audio with `huggingface_hub` and write the clips to files, or use `decode(False)`. [I]

Optional extras:

- `[hf]` for the transformers reference adapter (torch, transformers)
- `[dev]` for pytest, ruff and a type checker

### 5.5 Dockerfile?

- Open ASR Leaderboard runs on HF Jobs with **one Docker image per model family** (`cr.hf.co/hf-audio/open-asr-leaderboard-<family>:<tag>`), H200 hardware and pinned dataset revisions. The `requirements/` folder holds per-family files. [V] https://github.com/huggingface/open_asr_leaderboard README
- That design exists because the *maintainers* run inference for every model and also report speed (RTFx). [I]
- **v1: no Dockerfile.**
  - The scorer is pure-Python CPU and installs with `uvx`.
  - Inference happens in the user's environment under the adapter contract.
  - A GPU image only pays off once you run baselines on rented hardware or publish speed numbers. Add `docker/baselines.Dockerfile` then.
  [I]

### 5.6 How the reference projects structure their repos

- **open_asr_leaderboard.**
  - One folder per model family (`transformers/`, `nemo_asr/`, `api/`, `ctranslate2/`…), each holding `run_eval.py` plus `submit_jobs_*.sh`.
  - A shared `normalizer/` (`normalizer.py`, `chinese_normalizer.py`, `eval_utils.py`, `data_utils.py`).
  - `scripts/` for `score_bucket_results.py`, `open_results_pr.py` and `rescore_all.py`.
  - `benchmark_fitting/` checks whether models overfit the references.
  - Results flow: an HF bucket → scored → a PR on the dataset repo `hf-audio/open-asr-leaderboard-results`.
  [V] `gh api repos/huggingface/open_asr_leaderboard/contents/...`
- **ESB** is now a test-only HF dataset (`hf-audio/esb-datasets-test-only`, later a parquet "sorted" version). The paper says systems must use the same pre- and post-processing for every dataset. I found no maintained standalone code repo; the evaluation code lives on in open_asr_leaderboard. [V] https://arxiv.org/abs/2210.13352 , https://huggingface.co/datasets/hf-audio/esb-datasets-test-only ; [I] for "lives on"
- Lesson: keep inference code per engine *outside* the scorer, and keep one shared normaliser and scorer that can rescore stored raw predictions. [I]

### 5.7 CI for a dataset-plus-code repo

Use `.github/workflows/ci.yml` on every PR:

1. `astral-sh/setup-uv` with `enable-cache: true`, then `uv sync --locked`, then `uv run pytest` on 3.11 and 3.14. [V pattern] https://docs.astral.sh/uv/guides/integration/github/
2. `ruff check` and `ruff format --check`.
3. Scorer golden tests on `tests/fixtures/mini/`: 10 tiny clips with hand-checked CER per language, plus normaliser unit tables (numerals, OpenCC, punctuation, mixed Latin and Han). These guard the benchmark's numbers. [I]
4. `uvx skills-ref validate plugins/twasr/skills/*` and `claude plugin validate plugins/twasr --strict` plus `claude plugin validate .` (the marketplace). [V commands] agentskills.io/specification, code.claude.com plugins-reference. Installing the Claude Code CLI in CI is an extra step. [G]
5. A JSON-schema check of both marketplace files and of every `leaderboard/submissions/*/run.json`. [I]

Add `score-submission.yml` on PRs that touch `leaderboard/submissions/**`. It runs `twasr validate` and `twasr score`, then posts the table as a PR comment. The private reference file is not needed if references are public. [I]

`publish.yml` runs on a tag: it calls `uv build` and `uv publish` with trusted publishing, then pushes `leaderboard/space/` and `leaderboard/results/` to HF. [I]

Never run model inference or download the full dataset in CI. [I. MTEB's AGENTS.md has the same rule for agents: "Ask before downloading large model weights or datasets" [V]]

### 5.8 Cut from v1

- Dockerfile and HF Jobs
- Our own model-family runners beyond one `transformers` reference adapter
- RTFx/speed metrics (not comparable across user hardware)
- Gradio-based local viewer
- MCP server
- Plugin hooks and `bin/`
- Gemini/Cursor manifests
- An automated `twasr submit` that pushes
- Multi-run A/B viewer (design the schema for it, build it later)
- Windows-specific testing beyond "pure Python should work"

[G]

---

## 6. Leaderboard

### 6.1 How HF leaderboard Spaces are built today

- **HF's template** is 2 Spaces plus 2 datasets: a frontend Space, a *requests* dataset, a *results* dataset, and an optional backend Space that runs lm_eval or lighteval. The setup can be fully automatic, semi-automatic or fully manual. The docs say the backend is optional "if you run evaluations manually or on your own compute". [V] https://huggingface.co/docs/leaderboards/leaderboards/building_page
- The template Space `demo-leaderboard-backend/leaderboard` is on gradio 5.43.1, last modified 2025-08-21, and pins `gradio_leaderboard==0.0.13`. [V] `curl https://huggingface.co/api/spaces/demo-leaderboard-backend/leaderboard` and its `requirements.txt`
- **`gradio_leaderboard`** 0.0.14 (2025-07-06) requires `gradio<6.0,>=4.0`, while gradio is at 6.34.0 (2026-12-17). [V] PyPI JSON. That is a dead end for a new Space. [I]
- **Open ASR Leaderboard Space** (gradio 6.26.0, modified 2026-12-23):
  - It does *not* use `gradio_leaderboard`; it uses `gr.HTML`, `gr.Plot`, `gr.CheckboxGroup` and so on.
  - It loads CSVs with `snapshot_download` from the dataset repo `hf-audio/open-asr-leaderboard-results`, pinned per version to a commit `revision`.
  - It keeps a `VERSIONS` registry with semver rules (MINOR for dataset or normaliser changes, PATCH for model additions).
  [V] https://huggingface.co/spaces/hf-audio/open_asr_leaderboard `init.py`, `app.py`
- **Hub "Evaluation Results"** (work in progress):
  - A dataset becomes a *Benchmark* through a root `eval.yaml`, but registration is **beta and needs an allow-list**.
  - Models report scores in `.eval_results/*.yaml`.
  - Badges: "verified" only when `verifyToken` proves an inspect-ai run in HF Jobs, and "community" for open PRs.
  - Maintainers can hide disputed models.
  [V] https://huggingface.co/docs/hub/eval-results. Interesting later, but the verified path assumes inspect-ai, and allow-listing is outside our control. Not v1. [I]

### 6.2 How Open ASR Leaderboard accepts models

- Contributors send a GitHub PR following `.github/PULL_REQUEST_TEMPLATE.md`. [V] https://github.com/huggingface/open_asr_leaderboard
- Quality gate: the model must beat Parakeet TDT 0.6B v3 (6.51% avg WER), be on the Pareto front, or qualify through the multilingual track. Open weights on the Hub, or a self-serve API.
- Reproducibility requirements:
  - pin the model `revision`
  - the same decoding hyperparameters across datasets
  - prompts identical across datasets with no domain hints
  - no warm-up using test data
  - disclose ensembles
  - save raw outputs so the maintainers' normaliser scores them
- Open models run through HF Jobs images. API models run through `api/run_api.sh` in local Docker.
- Maintainers sync results from HF buckets and open a PR on the results CSV (`scripts/open_results_pr.py`).
- Since **2026-05-06**, maintainers also evaluate every submission on **private** Appen and DataoceanAI sets, shown in a separate tab with per-split scores withheld, citing Goodhart's law and "benchmaxxing". [V] https://huggingface.co/blog/open-asr-leaderboard-private-data
- `benchmark_fitting/` measures overfitting to the references. [V] README

### 6.3 The trust problem with a public test set

- Public references can be trained on, deliberately or through scraped data. [V for the general point] https://huggingface.co/blog/open-asr-leaderboard-private-data
- Our audio and CC captions come from public YouTube channels (PTS, Hakka TV). Taiwanese ASR models are likely to have seen that broadcast material during training. Contamination can therefore be **accidental** and cannot be fixed by hiding our test file. [G. Raise this with the source-data and model workers.]
- Self-reported numbers add two more failure modes:
  - a different normaliser or metric, which is fixed by scoring predictions ourselves
  - per-subset tuning or cherry-picking, which is limited by the "missing id = empty hyp" rule and by declaring the decoding settings in `run.json`
  [I]

### 6.4 Recommended v1 (sustainable by one maintainer)

1. **Single source of truth in the GitHub repo**:
   - `leaderboard/submissions/<slug>/{predictions.jsonl, run.json}` (a few hundred KB each)
   - `leaderboard/results/<slug>.json`, generated by CI and never hand-edited
   [I]
2. **Two provenance tiers**, shown as a column and a filter:
   - **maintainer-run**: the baselines in `docs/draft.md`, run by the maintainer with the reference adapters, model revision pinned
   - **community**: predictions submitted by PR and scored by our CI; inference is self-run
   No tier ever accepts a typed-in number. [I]
3. **Submission = GitHub PR via `twasr-submit`.** CI validates and scores, then comments the table. The maintainer reviews `run.json` (pinned revision, access, decoding) and merges. For open-weights models the maintainer may spot-rerun a random 5% of clips and compare. [G]
4. **The Space** is plain Gradio 6 with `gr.Dataframe`/`gr.HTML`, about 150 lines. It reads `results.csv` from an HF dataset repo `<owner>/taiwan-asr-benchmark-results`, which a GitHub Action pushes on merge, pinned by revision as Open ASR does. It has an About tab covering metric, normaliser version, tiers and the contamination caveat. A static GitHub Pages table is an acceptable even smaller alternative. [I]
5. **Version the benchmark** (dataset revision plus normaliser version) on every row. A normaliser change bumps MINOR and triggers `rescore-all` from the stored raw predictions, the same practice as Open ASR's `rescore_all.py`. [V practice] / [I]
6. **Later, not v1**:
   - a hidden held-out split, maintainer-run only
   - HF `eval.yaml` benchmark registration
   - a backend eval Space
   - speed metrics
   [G]

---

## 7. Repo maintenance for coding agents: AGENTS.md and CLAUDE.md

### 7.1 Facts

- AGENTS.md is plain Markdown with no required fields. Suggested sections are overview, build/test commands, code style, testing, security, and PR/commit rules. The nearest file in the tree wins. It is stewarded by the Agentic AI Foundation (Linux Foundation). Readers include Codex, Cursor, Gemini CLI, Copilot coding agent, Jules, Aider, goose, opencode, Zed, Warp, VS Code, Devin, Junie, Amp, Windsurf and others. [V] https://agents.md/
- Codex caps the combined AGENTS.md text at 32 KiB by default. [V] https://learn.chatgpt.com/docs/agent-configuration/agents-md
- Claude Code (v2.1.277+) reads `AGENTS.md` **only if there is no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md`** in the CWD or above. Otherwise import it with `@AGENTS.md` in `CLAUDE.md`. A symlink also works but breaks on Windows clones and Claude's Edit tool refuses to write through it. Target is under 200 lines per file. [V] https://code.claude.com/docs/en/memory
- Practice in the wild:
  - inspect_ai, agentskills/agentskills and compound-engineering use `CLAUDE.md` = `@AGENTS.md`
  - compound-engineering's AGENTS.md says "`AGENTS.md` is the canonical repo instruction file. Root `CLAUDE.md` exists only as a compatibility shim"
  [V] `gh api repos/UKGovernmentBEIS/inspect_ai/contents/CLAUDE.md` ; local `~/.claude/plugins/marketplaces/compound-engineering-plugin/{AGENTS.md,CLAUDE.md}` ; `gh api repos/agentskills/agentskills/contents`

### 7.2 Recommendation

- `AGENTS.md` is canonical, under 200 lines and well under 32 KiB. `CLAUDE.md` contains the single line `@AGENTS.md`, plus Claude-only notes below it if ever needed. Do not use a symlink. [I]
- Do not put `CLAUDE.md` or `AGENTS.md` inside `plugins/twasr/`: Claude Code ignores a plugin-root `CLAUDE.md` and warns. [V] plugins-reference
- A nested `dataset/AGENTS.md` is worth having once the data build scripts grow. [I]
- Proposed AGENTS.md sections [I, modelled on MTEB and compound-engineering]:
  1. **What this repo is**, in 5 lines, with links to the HF dataset, the Space and `docs/`.
  2. **Layout map** (the tree below, one line per top-level dir).
  3. **Commands**: `uv sync`, `uv run pytest`, `uv run ruff check`, `uvx skills-ref validate plugins/twasr/skills/*`, `claude plugin validate plugins/twasr --strict`, `twasr --help`.
  4. **Invariants**:
     - never change normalisation or metrics without bumping `benchmark_version`, updating the golden tests and running `rescore-all`
     - never edit `leaderboard/results/*` by hand
     - never commit audio or HF tokens
     - the dataset revision is pinned in code
     - skills live only in `plugins/twasr/skills/` and use open-standard frontmatter
     - keep `.claude-plugin` and `.codex-plugin` versions in sync
  5. **Data and licence rules**: what may be redistributed, with a pointer to the licensing doc.
  6. **Working rules**:
     - ask before downloading the full dataset or model weights
     - report what was verified versus inferred
     - never claim reproduced scores without running them (taken from MTEB [V])
  7. **PR conventions**: title prefixes such as `feat(scorer):`, `data:`, `submission:`, `skills:`, and that submissions use the template.

---

## 8. Proposed repository tree

```
Taiwan-ASR-Benchmark/
├── AGENTS.md                         # canonical agent instructions (see §7)
├── CLAUDE.md                         # "@AGENTS.md"
├── README.md                         # quickstart: Claude Code / Codex / plain uvx; leaderboard link
├── LICENSE                           # code licence (data licence lives on the HF dataset card)
├── pyproject.toml                    # name=taiwan-asr-benchmark, scripts: twasr=twasr.cli:main, requires-python>=3.11
├── uv.lock
├── .python-version                   # 3.12
├── src/twasr/
│   ├── cli.py                        # doctor | download | run | score | report | validate | submit
│   ├── data.py                       # HF download -> cache/audio/* + manifest.jsonl (no torch)
│   ├── contract.py                   # read/write/validate manifest, predictions, run.json
│   ├── drivers/{python.py,openai_http.py,command.py}
│   ├── normalize/{zh_tw.py,nan.py,hak.py,en.py}   # owned by the metrics work
│   ├── score.py                      # jiwer-based CER/WER/MER, per-utt + per-language
│   ├── report/{build.py,template.html}
│   └── schemas/{manifest,predictions,run,results}.schema.json
├── adapters/                         # reference adapters, also used for maintainer-run baselines
│   └── transformers_whisper.py       # def transcribe(audio_path, language) -> str
├── tests/
│   ├── fixtures/mini/                # ~10 tiny clips + refs + golden scores
│   └── test_{normalize,score,contract,report}.py
├── plugins/twasr/                    # the agent plugin; single copy of skills
│   ├── .claude-plugin/plugin.json
│   ├── .codex-plugin/plugin.json
│   └── skills/
│       ├── twasr-setup/SKILL.md
│       ├── twasr-adapter/
│       │   ├── SKILL.md
│       │   ├── references/{python-callable.md,openai-http.md,command.md}
│       │   └── assets/adapter_template.py
│       ├── twasr-eval/SKILL.md
│       └── twasr-submit/SKILL.md
├── .claude-plugin/marketplace.json   # -> ./plugins/twasr  (Claude Code)
├── .agents/
│   ├── plugins/marketplace.json      # -> ./plugins/twasr  (Codex)
│   └── skills/                       # maintainer-only skills, added later (rescore-all, add-baseline)
├── dataset/                          # reproducible build of the HF dataset (source-data slice)
│   └── ...
├── leaderboard/
│   ├── submissions/<slug>/{predictions.jsonl,run.json}
│   ├── results/<slug>.json           # CI-generated
│   └── space/{app.py,requirements.txt,README.md}   # pushed to the HF Space
├── docs/
│   ├── draft.md
│   ├── research/
│   ├── adapter-contract.md
│   └── scoring.md
└── .github/
    ├── PULL_REQUEST_TEMPLATE/submission.md
    └── workflows/{ci.yml,score-submission.yml,publish.yml}
```

---

## 9. Adapter contract (normative draft)

**Inputs given to the engine.** `twasr download` writes `manifest.jsonl`:

| field | type | meaning |
|---|---|---|
| `id` | str | stable clip id, unique across the benchmark |
| `audio` | str | absolute path to a local audio file that libsndfile can decode |
| `language` | str | language tag of the clip (code set decided by the metrics/data work) |
| `sampling_rate` | int | sample rate of the file |
| `duration` | float | seconds |

The reference text is **never** in this file.

**Outputs from the engine:**

`predictions.jsonl`: exactly one line per manifest `id`.

| field | type | req | meaning |
|---|---|---|---|
| `id` | str | yes | manifest id |
| `text` | str | yes | raw transcript as the engine produced it, UTF-8, **not normalised** |
| `error` | str | no | set if the engine failed on this clip (scored as empty) |
| `latency_s` | float | no | informational only, not ranked |

`run.json`: one object with these fields:

- `benchmark_version`, `dataset_revision` (required)
- `engine`, `model_id`, `model_revision`, `access` (open-weights/api/private) (required)
- `uses_language_hint`, `decoding` (object), `hardware`, `date`, `notes`

**Scoring rules:**

- The join is on `id`.
- A missing id counts as an empty hypothesis. A duplicate id is a validation error.
- All normalisation and the metric are applied by `twasr score` at a versioned `benchmark_version`.
- Predictions are stored raw, so any later normaliser change is a rescore, not a re-run.

**Convenience drivers** (optional; each only writes the two files above):

- Python: `transcribe(audio_path: str, language: str) -> str`, or `transcribe_batch(paths: list[str], languages: list[str]) -> list[str]`, run with `twasr run --python module:function`.
- HTTP: an OpenAI-compatible `POST {base}/audio/transcriptions` (multipart `file`, `model`, `language`), run with `twasr run --openai-url … --model …`.
- Command: a template with `{audio}` and `{language}` placeholders that prints the transcript on stdout, run with `twasr run --cmd '…'`.

An engine written in any language meets the contract by reading `manifest.jsonl` and writing `predictions.jsonl` and `run.json`. It never imports `twasr`.
