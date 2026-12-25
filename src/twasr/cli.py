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
)
from twasr.drivers import DriverError, Transcribe, command, openai_http, python
from twasr.drivers.runner import PREDICTIONS, RUN, run_engine

MAX_PROBLEMS_SHOWN = 20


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
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
