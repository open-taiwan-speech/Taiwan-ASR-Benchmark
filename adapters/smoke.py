"""Run one model over a small manifest and describe what came out, without quoting any of it.

The summary holds counts and timings only. Transcripts of benchmark clips stay in the run
directory, which is outside git.
"""

import json
import os
import re
import signal
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from adapters.registry import Model
from twasr.data import REBUILD_MANIFEST, read_rebuild_manifest

POLL_S = 0.5
HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0003134f]")
LATIN = re.compile(r"[A-Za-z]")
LOOP = re.compile(r"(.{1,20}?)\1{4,}", re.DOTALL)
"""The same run of up to 20 characters five or more times in a row."""


def gpu_mib(group: int) -> int | None:
    """GPU memory held right now by the processes of one process group, or None without nvidia-smi."""
    query = ["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"]
    try:
        rows = subprocess.run(query, capture_output=True, text=True, check=True).stdout.splitlines()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    total = 0
    for row in rows:
        try:
            pid, mib = (int(cell) for cell in row.split(","))
            if os.getpgid(pid) == group:
                total += mib
        except (ValueError, ProcessLookupError, PermissionError):
            continue
    return total


def run_measured(argv: list[str], env: dict[str, str], cwd: Path) -> tuple[int, float, int | None]:
    """Run a command in its own process group. Returns its exit status, wall time and peak GPU MiB."""
    started = time.perf_counter()
    process = subprocess.Popen(argv, env=env, cwd=cwd, start_new_session=True)
    peak: list[int] = []
    stop = threading.Event()

    def poll() -> None:
        while not stop.wait(POLL_S):
            if (used := gpu_mib(process.pid)) is not None:
                peak.append(used)

    poller = threading.Thread(target=poll, daemon=True)
    poller.start()
    try:
        status = process.wait()
    except KeyboardInterrupt:
        os.killpg(process.pid, signal.SIGTERM)
        raise
    finally:
        stop.set()
        poller.join()
    return status, time.perf_counter() - started, max(peak) if peak else None


def script_of(han: int, traditional_only: int, simplified_only: int, latin: int) -> str:
    """Name the script of some text from its character counts."""
    if han == 0 and latin == 0:
        return "none"
    if latin > han:
        return "Latn"
    marked = traditional_only + simplified_only
    if marked == 0:
        return "Han"
    share = traditional_only / marked
    return "Hant" if share >= 0.9 else "Hans" if share <= 0.1 else "mixed"


def describe(texts: list[str], errors: int) -> dict[str, Any]:
    """Counts for one language's hypotheses."""
    from twasr.normalize.han import script_counts

    joined = "".join(texts)
    counts = script_counts(joined)
    han, latin = len(HAN.findall(joined)), len(LATIN.findall(joined))
    return {
        "clips": len(texts),
        "nonempty": sum(bool(text.strip()) for text in texts),
        "errors": errors,
        "loops": sum(bool(LOOP.search(text)) for text in texts),
        "script": script_of(han, counts.traditional, counts.simplified, latin),
        "han": han,
        "traditional_only": counts.traditional,
        "simplified_only": counts.simplified,
        "latin": latin,
    }


def summarise(
    model: Model, manifest: Path, out: Path, wall_s: float, peak_gpu_mem_mib: int | None, hardware: str | None
) -> dict[str, Any]:
    languages = {
        clip["id"]: clip["language"] for clip in map(json.loads, manifest.read_text(encoding="utf-8").splitlines())
    }
    predictions = {
        row["id"]: row for row in map(json.loads, (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines())
    }
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    timing = run.get("timing") or {"clips": 0, "audio_s": 0.0, "wall_s": 0.0}
    per_language = {}
    for code in dict.fromkeys(languages.values()):
        rows = [predictions.get(clip_id, {"text": ""}) for clip_id, language in languages.items() if language == code]
        per_language[code] = describe([row["text"] for row in rows], sum(row.get("error") is not None for row in rows))
    s_per_clip = timing["wall_s"] / timing["clips"] if timing["clips"] else None
    load_s = wall_s - timing["wall_s"]
    full_run_clips = len(read_rebuild_manifest(REBUILD_MANIFEST))
    return {
        "model": model.name,
        "model_id": model.model_id,
        "revision": model.revision,
        "date": run.get("date"),
        "hardware": hardware,
        "clips": len(languages),
        "answered": timing["clips"],
        "peak_gpu_mem_mib": peak_gpu_mem_mib,
        "load_s": round(load_s, 1),
        "s_per_clip": round(s_per_clip, 3) if s_per_clip is not None else None,
        "rtfx": round(timing["audio_s"] / timing["wall_s"], 2) if timing["wall_s"] else None,
        "mean_clip_s": round(timing["audio_s"] / timing["clips"], 2) if timing["clips"] else None,
        "full_run_clips": full_run_clips,
        "estimated_full_run_s": round(load_s + full_run_clips * s_per_clip) if s_per_clip is not None else None,
        "unsupported_languages": list(model.unsupported_languages()),
        "languages": per_language,
    }
