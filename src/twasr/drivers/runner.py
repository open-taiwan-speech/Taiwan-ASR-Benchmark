import os
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path

from twasr.contract import (
    Hypotheses,
    Manifest,
    Prediction,
    Predictions,
    RunInfo,
    Timing,
    append_prediction,
    hypotheses,
    read_predictions,
    read_run,
    write_predictions,
    write_run,
)
from twasr.drivers import DriverError, Transcribe

PREDICTIONS = "predictions.jsonl"
RUN = "run.json"

IDENTITY_FIELDS = (
    "engine",
    "model_id",
    "model_revision",
    "access",
    "uses_language_hint",
    "language_map",
    "decoding",
    "dataset_revision",
)
DESCRIPTIVE_FIELDS = ("notes", "hardware")


@dataclass(frozen=True)
class RunReport:
    processed: int
    outcome: Hypotheses


def run_engine(
    manifest: Manifest, transcribe: Transcribe, out_dir: Path, info: RunInfo, limit: int | None = None
) -> RunReport:
    """Write predictions.jsonl and run.json in `out_dir`, resuming whatever a previous run left there.

    Ids with an answer are skipped, failed ids are retried, and the finished file holds one line
    per attempted id in manifest order, so any sequence of interrupted runs ends with the same id
    and text on every line. Each answer keeps its latency, so run.json's timing covers every
    invocation of a resumed run. `notes` and `hardware` given on a resume replace the recorded ones.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    predictions_path, run_path = out_dir / PREDICTIONS, out_dir / RUN
    previous = _previous_run(run_path, predictions_path, info)
    record = info if previous is None else replace(previous, **_described(info))
    if record != previous:
        write_run(run_path, record)

    done = {key: p for key, p in _resume(predictions_path, manifest).items() if p.error is None}
    write_predictions(predictions_path, (done[key] for key in manifest if key in done))

    pending = [entry for key, entry in manifest.items() if key not in done][:limit]
    for number, entry in enumerate(pending, start=1):
        started = time.perf_counter()
        try:
            text = transcribe(entry.audio, info.language_for(entry.language))
            if not isinstance(text, str):
                raise TypeError(f"engine returned {type(text).__name__}, expected str")
            elapsed = time.perf_counter() - started
            prediction = Prediction(entry.id, text, latency_s=round(elapsed, 3))
            status = f"ok ({elapsed:.2f} s)"
        except Exception as exc:
            prediction = Prediction(entry.id, "", error=f"{type(exc).__name__}: {exc}")
            status = f"failed: {prediction.error}"
        append_prediction(predictions_path, prediction)
        done[entry.id] = prediction
        print(f"[{number}/{len(pending)}] {entry.id} {status}", file=sys.stderr)

    write_predictions(predictions_path, (done[key] for key in manifest if key in done))
    if pending:
        write_run(run_path, replace(record, date=info.date, timing=_timing(manifest, done)))
    return RunReport(len(pending), hypotheses(manifest, done))


def _described(info: RunInfo) -> dict[str, str]:
    """The descriptive fields this invocation was given, which a resume may change."""
    return {name: getattr(info, name) for name in DESCRIPTIVE_FIELDS if getattr(info, name) is not None}


def _timing(manifest: Manifest, predictions: Predictions) -> Timing | None:
    """Speed over the answered clips that carry a latency, summed from each clip's own measurement."""
    timed = [p for p in predictions.values() if p.error is None and p.latency_s is not None]
    if not timed:
        return None
    audio_s = sum(manifest[p.id].duration for p in timed)
    return Timing(len(timed), round(audio_s, 3), round(sum(p.latency_s for p in timed), 3))


def _previous_run(run_path: Path, predictions_path: Path, info: RunInfo) -> RunInfo | None:
    if not run_path.exists():
        if predictions_path.exists():
            raise DriverError(
                f"{predictions_path} exists without {RUN}, so its engine is unknown. Use a new directory."
            )
        return None
    previous = read_run(run_path)
    changed = [
        f"{name} is {getattr(previous, name)!r} there but {getattr(info, name)!r} now"
        for name in IDENTITY_FIELDS
        if getattr(previous, name) != getattr(info, name)
    ]
    if changed:
        raise DriverError(f"{run_path} records a different run: {'; '.join(changed)}. Use a new directory.")
    return previous


def _resume(predictions_path: Path, manifest: Manifest) -> Predictions:
    """Read what an earlier run wrote. A last line with no newline is a write cut short, so drop it."""
    if not predictions_path.exists():
        return {}
    data = predictions_path.read_bytes()
    if not data.endswith(b"\n"):
        os.truncate(predictions_path, data.rfind(b"\n") + 1)
    return read_predictions(predictions_path, manifest)
