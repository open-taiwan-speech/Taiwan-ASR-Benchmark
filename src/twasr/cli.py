import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any

from twasr import __version__
from twasr.contract import (
    ACCESS,
    ContractError,
    Hypotheses,
    RunInfo,
    hypotheses,
    read_manifest,
    read_predictions,
    read_run,
    write_atomic,
)
from twasr.drivers import DriverError, Transcribe, command, openai_http, python
from twasr.drivers.runner import PREDICTIONS, RUN, run_engine

# score, compare and report import the scorer inside their handlers, so an engine's environment can install
# twasr with --no-deps and still use run and validate, which need the standard library only.

MAX_PROBLEMS_SHOWN = 20
CAPTIONS = "References are broadcaster captions that no person has checked."
RENDERING = (
    "Mandarin rendering: the reference renders the speech in Mandarin, so this is not plain transcription accuracy."
)


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        return args.handler(args)
    except ContractError as exc:
        _print_problems(exc.problems)
    except DriverError as exc:
        print(f"twasr: {exc}", file=sys.stderr)
    except ModuleNotFoundError as exc:
        print(
            f"twasr: {args.command} needs {exc.name}, which this environment lacks. twasr was installed without its"
            " dependencies, which is enough for run and validate. Score from an environment with all of them, such"
            " as a checkout of the benchmark after uv sync.",
            file=sys.stderr,
        )
    except KeyboardInterrupt:
        print("twasr: interrupted. Run the same command again to resume.", file=sys.stderr)
        return 130
    return 1


def _validate(args: argparse.Namespace) -> int:
    manifest = read_manifest(args.manifest)
    print(f"{args.manifest}: {len(manifest)} clips")
    if args.run_dir is None:
        return 0
    problems: list[str] = []
    outcome = None
    try:
        outcome = hypotheses(manifest, read_predictions(args.run_dir / PREDICTIONS, manifest))
    except ContractError as exc:
        problems += exc.problems
    try:
        read_run(args.run_dir / RUN)
    except ContractError as exc:
        problems += exc.problems
    if problems:
        raise ContractError(problems)
    print(f"{args.run_dir / PREDICTIONS}: {_describe(outcome, len(manifest))}")
    print(f"{args.run_dir / RUN}: valid")
    return 0


def _run(args: argparse.Namespace) -> int:
    manifest = read_manifest(args.manifest)
    info = RunInfo(
        engine=args.engine or args.model_id,
        model_id=args.model_id,
        model_revision=args.model_revision,
        access=args.access,
        uses_language_hint=not args.no_language_hint,
        decoding=args.decoding,
        dataset_revision=args.dataset_revision,
        date=date.today().isoformat(),
    )
    report = run_engine(manifest, _transcriber(args), args.out, info, args.limit)
    outcome = report.outcome
    print(f"{args.out / PREDICTIONS}: {_describe(outcome, len(manifest))} This run processed {report.processed}.")
    if outcome.failed or outcome.missing:
        print("Run the same command again to retry failed clips and continue.")
    return 1 if outcome.failed else 0


def _score(args: argparse.Namespace) -> int:
    from twasr.results import score_run, write_scored

    scored = score_run(args.run, args.dataset, args.manifest, include_excluded=args.include_excluded)
    public, private = write_scored(scored, args.out)
    summary = scored.summary
    print(_run_label(summary["run"]))
    print(_scope(summary["dataset"]))
    print(f"Normaliser {summary['normaliser_version']}. {CAPTIONS}")
    for row in summary["languages"]:
        print()
        print("\n".join(_language(row, summary["dataset"]["include_excluded"])))
    for entry in summary["not_run"]:
        print(f"\n{entry['language']}: not run. No prediction line for any of its {entry['clips']} clips, so no score.")
    print(f"\nPublic summary, safe to share: {public}")
    print(f"Private per-utterance file, never commit or publish: {private}")
    _warn(_score_warnings(summary))
    return 0


def _compare(args: argparse.Namespace) -> int:
    from twasr.results import compare_runs, read_scored
    from twasr.score import MIN_CI_BLOCKS

    a, b = read_scored(args.a), read_scored(args.b)
    outcome = compare_runs(a, b)
    print(f"A: {_run_label(a.summary['run'])}")
    print(f"B: {_run_label(b.summary['run'])}")
    print(f"Difference is A minus B in percentage points; below zero, A makes fewer errors. {CAPTIONS}")
    compared = {(c.language, c.reference_type) for c in outcome.comparisons}
    for c in outcome.comparisons:
        metric = c.metric.upper()
        print(f"\n{c.language} ({c.reference_type}), {c.utterances} utterances over {c.blocks} episodes")
        print(
            f"  {metric} A {_percent(c.error_rate_a)}, B {_percent(c.error_rate_b)}, difference {_points(c.difference)}"
        )
        if c.ci95 is None:
            print(f"  Paired interval and p-value not reported: {c.blocks} episodes, at least {MIN_CI_BLOCKS} needed")
        else:
            print(f"  95% CI {_points(c.ci95[0])} to {_points(c.ci95[1])}, sign-flip p = {c.p_value:.3g}")
        if c.reference_type == "mandarin_rendering":
            print(f"  {RENDERING}")
    for reason in outcome.one_sided:
        print(f"\nNot compared: {reason}")
    warnings = [f"not compared, {reason}" for reason in outcome.refused]
    for label, run in (("A", a), ("B", b)):
        warnings += [
            f"{label} has {row['missing_predictions']} missing predictions in {row['language']}, scored as empty"
            for row in run.summary["languages"]
            if row["missing_predictions"] and (row["language"], row["reference_type"]) in compared
        ]
    if not outcome.comparisons:
        warnings.append("no language was scored on the same utterances in both runs")
    _warn(warnings)
    return 1 if outcome.refused or not outcome.comparisons else 0


def _report(args: argparse.Namespace) -> int:
    from twasr.report import REGISTRY, build_report

    out = args.out or Path("twasr-report.shareable.html" if args.shareable else "twasr-report.private.html")
    report = build_report(
        args.results,
        args.dataset,
        out,
        raw=args.raw,
        registry=REGISTRY if args.registry is None else args.registry,
        label=args.label,
        shareable=args.shareable,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(out, report.html)
    size = out.stat().st_size / 1e6
    if args.shareable:
        print(f"Shareable report, scores and charts only, {_count(report.runs, 'run')}, {size:.1f} MB: {out}")
    else:
        print(
            f"PRIVATE report with every reference and transcript, {_count(report.runs, 'run')}, {report.clips} clips,"
        )
        print(f"{size:.1f} MB. Never commit, upload or share it: {out}")
        print("Audio is linked relative to the report; keep the report and --dataset where they are.")
    warnings = list(report.warnings)
    if not args.shareable and "private" not in out.name.lower():
        warnings.append(f"{out.name} does not say it is private; a name with 'private' in it keeps that obvious")
    _warn(warnings)
    return 0


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _run_label(run: dict | None) -> str:
    if run is None:
        return "Run: no run.json, so the results carry no run identity"
    revision = run.get("dataset_revision") or "not recorded"
    return f"Run: {run['engine']}, {run['model_id']} at {run['model_revision']}, dataset revision {revision}"


def _scope(dataset: dict) -> str:
    version = dataset["version"] or "unknown"
    if dataset["scope"] == "manifest":
        return f"Scope: the {dataset['clips']} clips of the given manifest, not the whole dataset (version {version})"
    return f"Scope: every segment of the dataset, {dataset['clips']} clips (version {version})"


def _language(row: dict, include_excluded: bool) -> list[str]:
    from twasr.score import MIN_CI_BLOCKS

    metric = row["metric"].upper()
    lines = [f"{row['language']} ({row['reference_type']})"]
    if row["error_rate"] is None:
        lines.append(f"  {metric} undefined: the references have no tokens")
    elif row["ci95"] is None:
        lines.append(
            f"  {metric} {_percent(row['error_rate'])}, interval not reported: {row['blocks']} episodes,"
            f" at least {MIN_CI_BLOCKS} needed"
        )
    else:
        low, high = row["ci95"]
        lines.append(
            f"  {metric} {_percent(row['error_rate'])}, 95% CI {low:.2%} to {high:.2%} over {row['blocks']} episodes"
        )
    lines.append(
        f"  S {row['substitutions']}, D {row['deletions']}, I {row['insertions']},"
        f" {row['reference_length']} reference tokens"
    )
    flagged = sum(row["excluded"].values())
    reasons = ", ".join(f"{flag} {count}" for flag, count in row["excluded"].items())
    if not flagged:
        lines.append(f"  {row['utterances']} utterances scored")
    elif include_excluded:
        lines.append(
            f"  {row['utterances']} utterances scored, including {flagged} that dataset review flags ({reasons})"
        )
    else:
        lines.append(f"  {row['utterances']} utterances scored, {flagged} left out by dataset review ({reasons})")
    missing, failed = row["missing_predictions"], row["failed_predictions"]
    if missing or failed:
        lines.append(f"  {missing} missing and {failed} failed predictions, scored as empty hypotheses")
    if row["chrf"] is not None:
        lines.append(f"  chrF {row['chrf']:.3f}")
    if row["script_fidelity"] is not None:
        lines.append(
            f"  Script fidelity {row['script_fidelity']:.3f} ({row['traditional_chars']} Traditional-only,"
            f" {row['simplified_chars']} Simplified-only characters)"
        )
    if row["reference_type"] == "mandarin_rendering":
        lines.append(f"  {RENDERING}")
    return lines


def _score_warnings(summary: dict) -> list[str]:
    warnings = [
        f"{row['language']}: {row['missing_predictions']} of {row['utterances']} scored clips have no prediction"
        " and count as empty hypotheses; the run looks incomplete"
        for row in summary["languages"]
        if row["missing_predictions"]
    ]
    if summary["not_run"]:
        names = ", ".join(entry["language"] for entry in summary["not_run"])
        warnings.append(f"{names}: not in this run, so not scored")
    run, version = summary["run"], summary["dataset"]["version"]
    if run is None:
        warnings.append("no run.json beside the predictions file, so the summary has no run identity")
    elif run.get("dataset_revision") and version and run["dataset_revision"] != version:
        warnings.append(
            f"run.json says dataset revision {run['dataset_revision']} and the dataset says version {version}."
            " Every prediction id is in the dataset, but check that this is the data the run used"
        )
    if summary["dataset"]["include_excluded"]:
        warnings.append("--include-excluded scored the segments dataset review flags; these are not benchmark scores")
    return warnings


def _warn(warnings: list[str]) -> None:
    sys.stdout.flush()
    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)


def _percent(rate: float | None) -> str:
    return "undefined" if rate is None else f"{rate:.2%}"


def _points(difference: float | None) -> str:
    return "undefined" if difference is None else f"{difference * 100:+.2f} points"


def _transcriber(args: argparse.Namespace) -> Transcribe:
    if args.python:
        return python.load(args.python)
    if args.cmd:
        return command.from_template(args.cmd)
    api_key = None
    if args.api_key_env:
        api_key = os.environ.get(args.api_key_env)
        if not api_key:
            raise DriverError(f"environment variable {args.api_key_env} is not set")
    return openai_http.connect(args.openai_url, args.model_id, api_key, args.decoding)


def _describe(outcome: Hypotheses, total: int) -> str:
    answered = total - len(outcome.missing) - len(outcome.failed)
    return (
        f"{answered} of {total} clips answered, {len(outcome.failed)} failed, {len(outcome.missing)} missing."
        " Failed and missing clips are scored as empty hypotheses."
    )


def _print_problems(problems: list[str]) -> None:
    sys.stdout.flush()
    for problem in problems[:MAX_PROBLEMS_SHOWN]:
        print(problem, file=sys.stderr)
    if len(problems) > MAX_PROBLEMS_SHOWN:
        print(f"... and {len(problems) - MAX_PROBLEMS_SHOWN} more problems", file=sys.stderr)
    print("twasr: invalid", file=sys.stderr)


def _json_object(value: str) -> dict[str, Any]:
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise argparse.ArgumentTypeError(f"not valid JSON: {exc.msg}") from None
    if not isinstance(parsed, dict):
        raise argparse.ArgumentTypeError("must be a JSON object")
    return parsed


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="twasr", description="Taiwan ASR Benchmark toolkit")
    parser.add_argument("--version", action="version", version=f"twasr {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")

    validate = commands.add_parser(
        "validate",
        help="check a manifest and a run directory against the engine contract",
        description="Check manifest.jsonl, and the predictions.jsonl and run.json in RUN_DIR, against the contract.",
    )
    validate.add_argument("manifest", type=Path, help="manifest.jsonl")
    validate.add_argument("run_dir", type=Path, nargs="?", help="directory holding predictions.jsonl and run.json")
    validate.set_defaults(handler=_validate)

    run = commands.add_parser(
        "run",
        help="run an engine over a manifest",
        description="Run an engine over every clip in MANIFEST and write predictions.jsonl and run.json to --out."
        " Running again with the same arguments resumes: answered clips are skipped and failed clips are retried.",
    )
    run.add_argument("manifest", type=Path, help="manifest.jsonl")
    run.add_argument("-o", "--out", type=Path, required=True, help="run directory to write")
    driver = run.add_mutually_exclusive_group(required=True)
    driver.add_argument(
        "--python", metavar="MODULE:FUNCTION", help="call FUNCTION(audio_path, language) -> str from MODULE"
    )
    driver.add_argument("--openai-url", metavar="URL", help="POST to URL/audio/transcriptions, such as .../v1")
    driver.add_argument("--cmd", metavar="TEMPLATE", help="shell command with {audio} and {language}, prints text")
    run.add_argument("--model-id", required=True, help="model name; with --openai-url it is sent as 'model'")
    run.add_argument("--model-revision", required=True, help="commit, tag or dated snapshot of the model")
    run.add_argument("--access", required=True, choices=ACCESS)
    run.add_argument("--engine", help="engine name for run.json (default: --model-id)")
    run.add_argument("--no-language-hint", action="store_true", help="give the engine an empty language")
    run.add_argument(
        "--decoding",
        type=_json_object,
        default={},
        metavar="JSON",
        help="decoding settings for run.json; with --openai-url each key is also sent as a form field",
    )
    run.add_argument("--dataset-revision", help="dataset revision the manifest came from")
    run.add_argument("--api-key-env", metavar="VAR", help="with --openai-url, send $VAR as a bearer token")
    run.add_argument("--limit", type=_positive_int, metavar="N", help="process at most N clips this time")
    run.set_defaults(handler=_run)

    score = commands.add_parser(
        "score",
        help="score a run against the dataset",
        description="Join the predictions in RUN to the references in --dataset, score them, print a summary per"
        " language and write two files to --out: summary.public.json (scores and counts, safe to share) and"
        " private/utterances.private.jsonl (normalised texts and alignments, never commit or publish).",
    )
    score.add_argument(
        "run", type=Path, help="run directory with predictions.jsonl and run.json, or a predictions file"
    )
    score.add_argument(
        "--dataset", type=Path, required=True, metavar="DIR", help="dataset directory with <language>/metadata.jsonl"
    )
    score.add_argument(
        "--manifest",
        type=Path,
        help="the manifest the run used, when it covers only part of the dataset; only its clips are scored",
    )
    score.add_argument("-o", "--out", type=Path, required=True, help="directory to write the results to")
    score.add_argument(
        "--include-excluded",
        action="store_true",
        help="also score the segments that dataset review leaves out, to see what the exclusions change",
    )
    score.set_defaults(handler=_score)

    compare = commands.add_parser(
        "compare",
        help="compare two scored runs",
        description="Compare two directories written by twasr score, per language: difference, paired interval and"
        " sign-flip p-value. Refuses languages the two runs scored on different utterances or references.",
    )
    compare.add_argument("a", type=Path, help="results directory of run A")
    compare.add_argument("b", type=Path, help="results directory of run B")
    compare.set_defaults(handler=_compare)

    report = commands.add_parser(
        "report",
        help="write an HTML report of one or more scored runs",
        description="Write one self-contained HTML file that compares the runs in RESULTS and shows, clip by clip,"
        " what each model output, aligned against the reference, with the audio. It opens from disk with no server"
        " or network. The report holds transcripts: it is private unless --shareable, which keeps scores and charts"
        " only. Pass a run's default and --include-excluded results together to also inspect the segments that"
        " dataset review flags; its scores still come from the default one.",
    )
    report.add_argument("results", type=Path, nargs="+", help="directories written by twasr score")
    report.add_argument(
        "--dataset",
        type=Path,
        required=True,
        metavar="DIR",
        help="the dataset the runs were scored on: clip lengths, episodes, review flags and audio",
    )
    report.add_argument(
        "-o",
        "--out",
        type=Path,
        help="HTML file to write (default: twasr-report.private.html, or twasr-report.shareable.html)",
    )
    report.add_argument(
        "--shareable",
        action="store_true",
        help="scores and charts only: no reference or model text, no clip ids, no audio links",
    )
    report.add_argument(
        "--raw",
        type=Path,
        nargs="+",
        action="extend",
        default=[],
        metavar="RUN",
        help="run directories or predictions files, to show each clip's raw output; matched to RESULTS by hash",
    )
    report.add_argument(
        "--registry",
        type=Path,
        metavar="DIR",
        help="model registry with each model's claimed languages (default: adapters/models of this checkout)",
    )
    report.add_argument("--label", help="a label shown on the report, such as 'preview 2026-12-26'")
    report.set_defaults(handler=_report)
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
