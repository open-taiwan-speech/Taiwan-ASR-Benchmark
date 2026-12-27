# Run, score and read the result

## Run the whole dataset

Use the command of the smoke run that passed, saved beside the adapter, with the full manifest and a new run directory, such as `$TWASR_HOME/runs/<engine>`. Change nothing else, not even the interpreter. If the adapter changes after the full run starts, start again in a new directory: a rerun skips every clip that has text, so it would keep outputs of the old code.

- **Estimate first.** The smoke run's `run.json` has `timing` with `clips` and `wall_s`. Multiply the seconds per clip by the clips in the full manifest. For a paid API, estimate the cost the same way. Tell the user, and ask before a run that costs money or takes hours.
- **Run long jobs in the background** with a log, for example `nohup <command> > "$TWASR_HOME/runs/<engine>.log" 2>&1 &`, and follow it with `tail`. The log holds clip ids and statuses, no text.
- **Resume by running the identical command again.** It skips answered clips and retries failed ones. `twasr run` exits with status 1 while any clip has failed. If the same clips keep failing, read their `error` in `predictions.jsonl` and fix the cause before you retry.
- **A refusal to resume protects the run.** twasr refuses when the model, revision, access, decoding, dataset revision, language hint or language map differs from the `run.json` in the directory. A new configuration needs a new directory.

The run is done when `twasr validate "$TWASR_HOME/runs/manifest.jsonl" "$TWASR_HOME/runs/<engine>"` reports every clip answered, 0 failed and 0 missing.

## Score it

```bash
uv run --project "$TWASR_HOME" twasr score "$TWASR_HOME/runs/<engine>" --dataset "$TWASR_HOME/data" \
	-o "$TWASR_HOME/runs/scores/<engine>"
```

Score the whole dataset: no `--manifest` and no `--include-excluded`. `twasr score` prints a summary per language, then writes `summary.public.json` and `private/utterances.private.jsonl` to the output folder. Read its warnings: each one names something the check list below needs.

## Check it before you quote a number

Read `summary.public.json`. Every row must hold, or the number gets a label that says which row fails. Put that label in `run.json` too, so it travels with the scores: run the saved command again with `--notes '<label>'`, which records the notes and runs no clip that already has text, then score again.

| Check | Where | Why |
| --- | --- | --- |
| The scope is the whole dataset | `dataset.scope` is `dataset`, `dataset.include_excluded` is false | A subset, or the segments review excludes, is a different test |
| Nothing is missing or failed | `complete` is true, and every row of `languages` has `missing_predictions` 0 and `failed_predictions` 0 | Both are scored as empty text, and either one sets `complete` to false. |
| Every language was run | `not_run` is empty | A language with no run has no score. Say "not run". Never estimate one. |
| The data is the benchmark's | `dataset.rebuild_manifest.matches` is true, and `dataset.rebuild_manifest.revision` is the revision `twasr check-data` printed and `run.dataset_revision` names | Another copy of the data has other references |
| The normaliser matches | `normaliser_version` equals that of every score you compare with | Scores under different normaliser versions are not comparable, and `twasr compare` refuses them |
| The run is what you meant | `run.model_id`, `run.model_revision`, `run.uses_language_hint`, `run.language_map` and `run.decoding` | The result describes this configuration and no other |
| The numbers are plausible | Error rates and script fidelity resemble the smoke run's | A rate near or above 100% usually means broken plumbing, not a bad engine |

## Write the report

```bash
uv run --project "$TWASR_HOME" twasr report "$TWASR_HOME/runs/scores/<engine>" --dataset "$TWASR_HOME/data" \
	--raw "$TWASR_HOME/runs/<engine>" -o "$TWASR_HOME/runs/<engine>.report.private.html" --label "<engine> <date>"
uv run --project "$TWASR_HOME" twasr report "$TWASR_HOME/runs/scores/<engine>" --dataset "$TWASR_HOME/data" \
	--shareable -o "$TWASR_HOME/runs/<engine>.report.shareable.html" --label "<engine> <date>"
```

The first report holds every reference and output, so it stays on this machine. The second has scores and charts only, and may be shared. Both need `--dataset`: the shareable one takes clip lengths and episode names from it, and checks that it holds the references the runs were scored on, but copies no text. Pass more scored folders to compare runs in one page, with each run's directory after `--raw` in any order. The private report links the audio by relative path, so keep it and the data where they are.

Where to look when you explain errors:

- **Overview**: each run's rate per language with its interval, and the language support each model claims.
- **Error sources**: the shares of substitutions, deletions and insertions. Mostly deletions points at output that is cut short or empty. Mostly insertions points at loops, markup or added words. The rate by clip length rising with length points at truncation. One episode far worse than the others often means that episode's captions, not the engine. The list of clips where the output runs far past the reference shows repetition loops.
- **Clips**: every clip with its audio, sortable by error rate. Filter by language, episode and review flag. Listen to the worst clips before you blame the engine or the reference.

You cannot open the page yourself, so read the same evidence as text: `python3 <this skill's folder>/scripts/clips.py "$TWASR_HOME/runs/<engine>" --dataset "$TWASR_HOME/data" --scores "$TWASR_HOME/runs/scores/<engine>" --worst 5` prints the five worst clips per language.

## Read the numbers honestly

- **zh-TW**: CER over Han characters, with each English word in the text as one token. Before comparing, twasr removes punctuation, folds case and width, reads numbers one way, and folds both sides to Simplified. Lower is better.
- **en**: WER with the Open ASR Leaderboard's English normaliser, counting a compound written as one word or two as a match.
- **nan-TW and hak-TW**: CER and chrF against Mandarin renderings. They measure how close the engine's Mandarin text comes to the broadcaster's Mandarin subtitles of Taigi or Hakka speech: recognition and translation together. chrF runs from 0 to 1, higher is better, and gives credit for partly right wording.
- **Rates above 100%** are possible: insertions count as errors.
- **The 95% interval** is approximate and treats each episode, one source video, as a sample. It is withheld below 6 episodes. It is too narrow when one episode is far worse than the rest. In dataset 0.4.0 one English episode has two to three times the median episode's WER, so read the English interval as weaker than 95%.
- **Two engines** are compared with `uv run --project "$TWASR_HOME" twasr compare A B`, which gives the difference, a paired interval and a sign-flip p-value per language. Overlapping intervals do not show that two engines are equal. Use the p-value. Differences under about one point cannot be detected on this data.
- **Script fidelity** is the share of Traditional characters among characters that differ between the scripts. It is shown beside the score and does not change it.
- **The references are unverified captions.** Some English captions are rewritten rather than transcribed, and 我們的島 captions leave out fillers. Review excludes the segments its checks doubt, but the checks miss single wrong words. An engine can be right and still be scored wrong.

### Compared with the reference models

> Pending: the leaderboard that will publish the reference models' scores is not built yet.

Until it is, the only fair comparison is a reference model scored on the same data. `cd "$TWASR_HOME" && uv run python -m adapters list` shows the reference models, with the languages each claims to support. Running one needs its environment and weights, or an API key, as `$TWASR_HOME/adapters/README.md` explains, so ask the user first. Then compare with `twasr compare`, which refuses data or normaliser versions that differ. The `[smoke]` numbers in the model registry come from five clips and only show that the setup works. Never compare a score with them.

Every engine is run on all four languages. Where a model, or the user's engine, does not claim a language, such as Hakka for an engine with no Hakka mode that was given Mandarin, keep its measured rate and mark it "not claimed", with what the engine was told. The report draws these cells hollow. Never present such a rate as the engine's accuracy in that language, and never drop it.

## Tell the user

Give, per language: the metric, the rate, the interval with its episode count, chrF where it exists, and how many utterances were scored and excluded. Then the coverage (complete, 0 missing, 0 failed), the dataset version and how the data was obtained, the normaliser version, the model id and revision, the language hint and map, the decoding settings, and the twasr commit. Then what the errors look like, from the report. Then the caveats: references are unverified broadcaster captions, `nan-TW` and `hak-TW` are scored against Mandarin renderings, languages the engine does not claim are marked "not claimed", and the English interval is weaker than it looks. Label each claim as measured, inferred or guessed.

End with the paths. The private report and `private/` stay on this machine. `summary.public.json` is the file that may be shared.
