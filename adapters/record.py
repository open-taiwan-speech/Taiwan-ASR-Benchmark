"""Write a model's benchmark result into its registry file, from a run's `summary.public.json`.

A score is only readable beside the dataset version, the normaliser version and the model revision
it was measured with, so the record carries all three, the code sent for each language, and the
sha256 of the summary it was made from. Nothing here is typed by hand: everything comes from the
summary or from the entry's own `[languages.<code>]` tables. A summary file is the only input, so
no transcript and no reference text can reach the registry through this command.
"""

import hashlib
import json
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adapters import registry
from adapters.registry import Model, RegistryError

FORMAT = "twasr-summary-1"
SUMMARY = "summary.public.json"


def read_summary(path: Path) -> tuple[dict[str, Any], str]:
    """One run's public summary and the sha256 of the file, refusing anything else."""
    if path.is_dir():
        path = path / SUMMARY
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raise RegistryError([f"{path}: no such summary. Score the run first: twasr score"]) from None
    try:
        summary = json.loads(raw)
    except ValueError as exc:
        raise RegistryError([f"{path}: not valid JSON ({exc})"]) from None
    problems = []
    if summary.get("format") != FORMAT:
        problems.append(f"{path}: not a {FORMAT} summary, got {summary.get('format')!r}")
    data = summary.get("dataset", {})
    scored = {language["language"] for language in summary.get("languages", [])}
    if data.get("scope") != "dataset" and len(scored) == len(registry.LANGUAGES):
        # An experiment may cover one language, scored over a manifest of that language's clips. A
        # run of all four over a smaller manifest is a partial run, and not a result of the benchmark.
        problems.append(f"{path}: all four languages scored over a {data.get('scope')!r} scope, not the dataset")
    if data.get("include_excluded"):
        problems.append(f"{path}: scored with the clips dataset review leaves out; that is not a benchmark result")
    for language in summary.get("languages", []):
        if language["normaliser_version"] != summary["normaliser_version"]:
            problems.append(f"{path}: {language['language']} was scored with another normaliser version")
    if problems:
        raise RegistryError(problems)
    return summary, hashlib.sha256(raw).hexdigest()


def build(
    model: Model,
    summary: dict[str, Any],
    digest: str,
    note: str,
    others: Sequence[dict[str, Any]] = (),
    status: str = "preview",
    recorded_pass: int = 1,
) -> dict[str, Any]:
    """The record for one scored run. `others` are the summaries of the run's other passes."""
    run = summary["run"]
    _check(model, summary, others)
    languages: dict[str, Any] = {}
    for scores in summary["languages"]:
        code = scores["language"]
        rates = [scores["error_rate"], *(_rate(other, code) for other in others)]
        row: dict[str, Any] = {
            "sent": model.languages[code].model_language,
            "reference_type": scores["reference_type"],
            "metric": scores["metric"],
            "error_rate": _points(scores["error_rate"]),
            "ci95": [_points(bound) for bound in scores["ci95"]],
            "utterances": scores["utterances"],
        }
        if others:
            row["error_rate_range"] = [_points(min(rates)), _points(max(rates))]
        for key in ("chrf", "script_fidelity"):
            if scores[key] is not None:
                row[key] = round(scores[key], 4)
        for key in ("missing_predictions", "failed_predictions"):
            if scores[key]:
                row[key] = scores[key]
        languages[code] = row
    record = {
        "date": run["date"],
        "dataset": summary["dataset"]["version"],
        "normaliser": summary["normaliser_version"],
        "model_revision": run["model_revision"],
        "status": status,
        "complete": summary["complete"],
        "clips": summary["dataset"]["clips"],
        "passes": 1 + len(others),
        "summary_sha256": digest,
        "predictions_sha256": summary["predictions_sha256"],
        "note": note,
    }
    if others:
        record["recorded_pass"] = recorded_pass
    if not_run := [code for code in registry.LANGUAGES if code not in languages]:
        record["not_run"] = not_run
    record["languages"] = languages
    return record


def _check(model: Model, summary: dict[str, Any], others: Sequence[dict[str, Any]]) -> None:
    """Refuse a summary that measured another model, or passes that are not of the same run."""
    run = summary["run"]
    problems = []
    if run["engine"] != model.name:
        problems.append(f"the summary is of {run['engine']!r}, not {model.name!r}")
    if run["model_id"] != model.model_id:
        problems.append(f"the summary ran {run['model_id']!r}, the entry pins {model.model_id!r}")
    if model.access == "open-weights" and run["model_revision"] != model.revision:
        problems.append(f"the summary ran revision {run['model_revision']!r}, the entry pins {model.revision!r}")
    if run["decoding"] != dict(model.decoding):
        problems.append(f"the summary's decoding differs from the entry's: {run['decoding']}")
    scored = [scores["language"] for scores in summary["languages"]]
    if not scored or set(scored) - set(registry.LANGUAGES):
        problems.append(f"the summary scores {scored or 'no language'}, not benchmark languages")
    for other in others:
        same = ("engine", "model_revision")
        if [other["run"][key] for key in same] != [run[key] for key in same]:
            problems.append(f"a --range-from pass is of {other['run']['engine']!r} at another revision")
        elif other["dataset"]["version"] != summary["dataset"]["version"]:
            problems.append(f"a --range-from pass was scored on dataset {other['dataset']['version']}")
        elif other["normaliser_version"] != summary["normaliser_version"]:
            problems.append(f"a --range-from pass was scored with normaliser {other['normaliser_version']}")
        elif other["predictions_sha256"] == summary["predictions_sha256"]:
            problems.append("a --range-from pass holds the same predictions as the pass being recorded")
    if problems:
        raise RegistryError([f"{model.name}: {problem}" for problem in problems])


def _rate(summary: dict[str, Any], code: str) -> float:
    for scores in summary["languages"]:
        if scores["language"] == code:
            return scores["error_rate"]
    raise RegistryError([f"a --range-from pass has no score for {code}"])


def _points(value: float) -> float:
    """An error rate as the docs and the leaderboard show it: a percentage with two decimals."""
    return round(value * 100, 2)


PERCENTAGES = ("error_rate", "ci95", "error_rate_range")
"""Written with two decimals, as the docs and the leaderboard show an error rate."""


def render(record: dict[str, Any]) -> str:
    """The record as a `[[results]]` block. A formatted block is enough; nothing here rewrites TOML."""
    lines = ["[[results]]"]
    lines += [f"{key} = {_value(value, key)}" for key, value in record.items() if key != "languages"]
    for code, scores in record["languages"].items():
        lines += ["", f"[results.languages.{code}]"]
        lines += [f"{key} = {_value(value, key)}" for key, value in scores.items()]
    return "\n".join(lines) + "\n"


def _value(value: Any, key: str = "") -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(_value(item, key) for item in value) + "]"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if key in PERCENTAGES:
        return f"{value:.2f}"
    return repr(value)


def write(name: str, record: dict[str, Any]) -> str:
    """Append the record to the model's registry file, unless the same summary is already recorded."""
    path = registry.MODELS_DIR / f"{name}.toml"
    text = path.read_text(encoding="utf-8")
    for existing in tomllib.loads(text).get("results", []):
        if existing.get("summary_sha256") == record["summary_sha256"]:
            return f"{path}: already holds the result of this summary"
    path.write_text(text.rstrip("\n") + "\n\n" + render(record), encoding="utf-8")
    try:
        registry.load(name)
    except RegistryError:
        path.write_text(text, encoding="utf-8")
        raise
    return f"{path}: recorded the {record['status']} result for dataset {record['dataset']}"
