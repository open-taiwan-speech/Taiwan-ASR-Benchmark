"""Run the reference models: `python -m adapters {list,manifest,run,smoke}`.

This command runs in the repository's own environment. It starts `twasr run` inside the model's
environment, or in this one for a hosted model, with the model's registry file selected, so nothing
about a model is typed by hand.
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

from adapters import registry, smoke
from adapters.api import client
from adapters.registry import Model, RegistryError

REPO = registry.ADAPTERS_DIR.parent
ENVS_ENV = "TWASR_ENVS"
OFFLINE = {"HF_HUB_OFFLINE": "1", "USE_HUB_KERNELS": "NO"}
"""A run reads pinned files from the local cache and fetches nothing. Transformers would otherwise
swap in compiled kernels downloaded from the Hub, which are neither pinned nor recorded."""


def envs_dir() -> Path:
    """Where the model environments live. They are large, so they stay out of the repository."""
    if value := os.environ.get(ENVS_ENV):
        return Path(value)
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "twasr" / "envs"


def run_command(model: Model, manifest: Path, out: Path, extra: list[str]) -> tuple[list[str], dict[str, str]]:
    """The `twasr run` command line and environment that run one registry model."""
    selected = {registry.MODEL_ENV: str(registry.MODELS_DIR / f"{model.name}.toml")}
    if model.api is not None:
        # A hosted model runs in this repository's environment: its adapter needs the standard library only.
        if not os.environ.get(model.api.key_env):
            raise RegistryError([f"{model.name} reads its API key from {model.api.key_env}, which is not set"])
        twasr = [sys.executable, "-m", "twasr.cli"]
        env = {**os.environ, **selected, client.LOG_ENV: str(out.resolve() / client.LOG_FILE)}
    elif model.env is None:
        raise RegistryError([f"{model.name} has no environment: only open-weights models run through this command"])
    else:
        path = envs_dir() / model.env / "bin" / "twasr"
        if not path.exists():
            raise RegistryError(
                [f"{path} does not exist. Build the environment first: bash adapters/envs/{model.env}.sh"]
            )
        twasr = [str(path)]
        # Kernels that Triton compiles on first use are kept with the environment, not in the home directory.
        defaults = {**OFFLINE, "TRITON_CACHE_DIR": str(path.parents[1] / ".cache" / "triton")}
        env = {**defaults, **os.environ, **selected}
    argv = [*twasr, "run", str(manifest.resolve()), "-o", str(out.resolve())]
    argv += ["--python", f"{model.adapter}:transcribe", "--engine", model.name]
    argv += ["--model-id", model.model_id, "--model-revision", revision(model, out), "--access", model.access]
    argv += ["--decoding", json.dumps(dict(model.decoding), ensure_ascii=False, sort_keys=True), *extra]
    return argv, env


def revision(model: Model, out: Path) -> str:
    """The revision `run.json` records.

    A hosted model with no snapshot name in its entry is identified by the date its run started.
    A resumed run keeps that date, because `twasr run` refuses to resume a run whose identity changed.
    """
    if model.revision or model.api is None:
        return model.revision
    try:
        return json.loads((out / "run.json").read_text(encoding="utf-8"))["model_revision"]
    except (FileNotFoundError, KeyError, ValueError):
        return date.today().isoformat()


def write_manifest(data_dir: Path, out: Path, per_language: int | None) -> int:
    """Turn the dataset's metadata into a contract manifest, which carries no reference text."""
    lines = []
    for language in registry.LANGUAGES:
        metadata = data_dir / language / "metadata.jsonl"
        if not metadata.exists():
            continue
        clips = [json.loads(line) for line in metadata.read_text(encoding="utf-8").splitlines()]
        clips.sort(key=lambda clip: (clip["duration"], clip["id"]))
        if per_language is not None and per_language < len(clips):
            # Evenly spaced through the durations, so a few clips still cover short and long audio.
            clips = [clips[(2 * index + 1) * len(clips) // (2 * per_language)] for index in range(per_language)]
        for clip in sorted(clips, key=lambda clip: clip["id"]):
            audio = (data_dir / language / clip["file_name"]).resolve()
            record = {"id": clip["id"], "audio": str(audio), "language": language}
            lines.append(json.dumps({**record, "sampling_rate": 16000, "duration": clip["duration"]}))
    if not lines:
        raise RegistryError([f"{data_dir}: no <language>/metadata.jsonl found"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(lines)


def table(models: list[Model]) -> str:
    """The registry as a Markdown table: what each model claims, and what its smoke run showed."""
    header = ["model", "repo @ revision", "env", "licence", *registry.LANGUAGES, "zh script", "contamination"]
    header += ["peak GPU MiB", "s per clip"]
    rows = [header, ["---"] * len(header)]
    for model in models:
        smoke_run = model.smoke or {}
        measured = smoke_run.get("languages", {})
        languages = [
            model.languages[code].support + (f" ({measured[code]['verdict']})" if code in measured else "")
            for code in registry.LANGUAGES
        ]
        source = f"{model.model_id} @ {model.revision[:10]}" if model.revision else f"{model.model_id} ({model.access})"
        row = [model.name, source, model.env or "", model.license, *languages]
        row += [model.output_script, model.contamination_flag]
        row += [str(smoke_run.get("peak_gpu_mem_mib", "")), str(smoke_run.get("s_per_clip", ""))]
        rows.append(row)
    return "\n".join("| " + " | ".join(row) + " |" for row in rows)


def _list(args: argparse.Namespace) -> int:
    print(table(registry.load_all()))
    return 0


def _manifest(args: argparse.Namespace) -> int:
    count = write_manifest(args.data_dir, args.out, args.per_language)
    print(f"{args.out}: {count} clips")
    return 0


def _run(args: argparse.Namespace) -> int:
    argv, env = run_command(registry.load(args.model), args.manifest, args.out, args.twasr_args)
    return subprocess.call(argv, env=env, cwd=REPO)


def _smoke(args: argparse.Namespace) -> int:
    from twasr.cli import main as twasr

    model = registry.load(args.model)
    argv, env = run_command(model, args.manifest, args.out, [])
    status, wall_s, peak = smoke.run_measured(argv, env, REPO)
    if not (args.out / "run.json").exists():
        print(f"adapters: {model.name} wrote no run.json (twasr run exited with {status})", file=sys.stderr)
        return 1
    valid = twasr(["validate", str(args.manifest), str(args.out)])
    hosted = model.api is not None
    summary = smoke.summarise(model, args.manifest, args.out, wall_s, peak, None if hosted else _hardware())
    if hosted:
        summary["revision"] = revision(model, args.out)
        summary["api"] = client.log_summary(args.out / client.LOG_FILE)
    summary["twasr_run_exit"] = status
    summary["twasr_validate_exit"] = valid
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    (args.out / "smoke.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 1 if status or valid else 0


def _hardware() -> str | None:
    query = ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"]
    try:
        rows = subprocess.run(query, capture_output=True, text=True, check=True).stdout.splitlines()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    return "; ".join(row.strip() for row in rows) or None


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m adapters", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)

    listing = commands.add_parser("list", help="list the models in the registry")
    listing.set_defaults(handler=_list)

    manifest = commands.add_parser("manifest", help="write a contract manifest from a dataset directory")
    manifest.add_argument("data_dir", type=Path, help="directory holding <language>/metadata.jsonl and audio/")
    manifest.add_argument("-o", "--out", type=Path, required=True, help="manifest.jsonl to write")
    manifest.add_argument("--per-language", type=_positive_int, metavar="N", help="keep N clips per language")
    manifest.set_defaults(handler=_manifest)

    run = commands.add_parser(
        "run",
        help="run one model over a manifest with twasr run",
        epilog="Any other option, such as --limit 5 or --no-language-hint, is passed on to twasr run.",
        allow_abbrev=False,
    )
    run.add_argument("model", help="registry name, such as breeze-asr-26")
    run.add_argument("manifest", type=Path)
    run.add_argument("-o", "--out", type=Path, required=True, help="run directory to write")
    run.set_defaults(handler=_run)

    smoke_test = commands.add_parser("smoke", help="run one model over a small manifest, validate and summarise")
    smoke_test.add_argument("model")
    smoke_test.add_argument("manifest", type=Path)
    smoke_test.add_argument("-o", "--out", type=Path, required=True, help="new run directory to write")
    smoke_test.set_defaults(handler=_smoke)
    return parser


def main(argv: list[str] | None = None) -> int:
    # `run` hands the options it does not know to twasr run. They are collected with
    # parse_known_args, because argparse on Python 3.11 rejects options that follow a "--".
    parser = _parser()
    args, args.twasr_args = parser.parse_known_args(argv)
    if args.twasr_args and args.handler is not _run:
        parser.error(f"unrecognized arguments: {' '.join(args.twasr_args)}")
    try:
        return args.handler(args)
    except RegistryError as exc:
        for problem in exc.problems:
            print(problem, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
