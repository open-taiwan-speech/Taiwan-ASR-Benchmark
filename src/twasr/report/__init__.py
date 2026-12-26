"""`twasr report`: one HTML file that shows how scored runs did and what they output, clip by clip.

The page needs no server, network or build step. The data is inlined as gzip-compressed JSON in
base64, which the page unpacks with the browser's DecompressionStream. Audio is linked by a path
relative to the report, never embedded or copied.

    private    scores, charts and every clip: reference and hypothesis text, alignments, audio links.
               It holds transcripts of copyrighted broadcasts: never commit, upload or share it.
    shareable  scores and charts only: no reference or hypothesis text, no clip ids, no audio links.

Every number is read from the files `twasr score` wrote or summed from their per-utterance counts.
Nothing is rescored.
"""

import base64
import gzip
import hashlib
import html
import json
import os
import re
import tomllib
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from itertools import combinations
from pathlib import Path
from typing import Any
from urllib.parse import quote

from twasr import __version__
from twasr.contract import ContractError, read_bytes, read_jsonl, read_predictions
from twasr.data import shipped
from twasr.drivers.runner import PREDICTIONS
from twasr.results import ScoredRun, compare_runs, read_scored, references_sha256
from twasr.score import LANGUAGES, MIN_CI_BLOCKS, UtteranceScore

FORMAT = "twasr-report-1"
ASSETS = Path(__file__).parent
REGISTRY = shipped("adapters/models")  # each reference model's claimed languages
LENGTH_EDGES = (10.0, 15.0, 20.0, 25.0)  # seconds; bins are <10, 10-15, 15-20, 20-25, >=25
RUNAWAY_RATIO, RUNAWAY_EXTRA = 2, 10  # a hypothesis at least twice as long as the reference and 10 tokens longer
CURVE_POINTS = 40
_PRIVATE_STRIP = (
    "私人報告：內含參考字幕與模型輸出全文。勿提交、上傳或分享。"
    " Private report: contains caption references and model outputs. Never commit, upload or share it."
)
_SHAREABLE_STRIP = "可分享版：只含分數與圖表。 Shareable report: scores and charts only."
_OPS = {"match": "=", "substitution": "S", "deletion": "D", "insertion": "I"}
_PREDICTION = {"ok": 0, "missing": 1, "failed": 2}


@dataclass(frozen=True)
class Segment:
    """One dataset segment, from <language>/metadata.jsonl."""

    id: str
    language: str
    text: str
    block: str
    start: float | None
    duration: float | None
    audio: Path
    scored: bool
    flag: str | None
    programme: str | None
    episode: str | None
    published: str | None


@dataclass(frozen=True)
class Run:
    """One set of predictions. `scores` is the benchmark scoring when one was given; `clips` is the
    scoring with the most clips, which is the --include-excluded one when both were given."""

    name: str
    scores: ScoredRun
    clips: ScoredRun


@dataclass(frozen=True)
class Report:
    html: str
    runs: int
    clips: int
    warnings: tuple[str, ...]


def build_report(
    results: list[Path],
    dataset: Path,
    out: Path,
    *,
    raw: list[Path] = (),
    registry: Path | None = REGISTRY,
    label: str | None = None,
    shareable: bool = False,
) -> Report:
    """Read every results directory and the dataset they were scored on, and render the page for `out`."""
    warnings: list[str] = []
    runs = load_runs(results)
    segments = read_segments(dataset)
    if registry is None:
        warnings.append("no model registry, so no run shows the languages its model claims; pass --registry")
    elif not registry.is_dir():
        raise ContractError([f"{registry}: no such registry folder"])
    models = read_registry(registry) if registry else {}
    texts = {} if shareable else read_raw(raw, runs, warnings)
    payload = build_payload(runs, segments, models, texts, out.parent, label=label, shareable=shareable)
    for run in payload["runs"]:
        for row in run["languages"]:
            if not row["dataset_ok"]:
                warnings.append(f"{run['name']}: {row['language']} was scored on references --dataset does not hold")
            elif not row["comparable"]:
                warnings.append(
                    f"{run['name']}: {row['language']} was scored on other data or normaliser; not compared"
                )
            warnings += [
                f"{run['name']}: {row[f'{kind}_predictions']} {kind} predictions in {row['language']}"
                for kind in ("missing", "failed")
                if row[f"{kind}_predictions"]
            ]
    clips = 0 if shareable else len(payload["clips"]["id"])
    return Report(render(payload), len(runs), clips, tuple(warnings))


def load_runs(paths: list[Path]) -> list[Run]:
    """Read each results directory, pairing the scorings of one run with and without exclusions.

    Two scorings belong to one run when they share the predictions file, the run identity and the normaliser.
    """
    by_predictions: dict[tuple[str, str, str], list[tuple[Path, ScoredRun]]] = defaultdict(list)
    for path in paths:
        scored = read_scored(path)
        summary = scored.summary
        identity = json.dumps(summary["run"], sort_keys=True)
        by_predictions[summary["predictions_sha256"], identity, summary["normaliser_version"]].append((path, scored))
    runs = []
    for members in by_predictions.values():
        benchmark = [scored for _, scored in members if not scored.summary["dataset"]["include_excluded"]]
        if len(benchmark) > 1 or len(members) - len(benchmark) > 1:
            listed = ", ".join(str(path) for path, _ in members)
            raise ContractError([f"{listed}: the same predictions scored the same way more than once; pass one"])
        scores = benchmark[0] if benchmark else members[0][1]
        clips = max((scored for _, scored in members), key=lambda scored: len(scored.results.utterances))
        run = scores.summary["run"]
        runs.append(Run(run["engine"] if run else members[0][0].name, scores, clips))
    names = Counter(run.name for run in runs)
    seen: Counter = Counter()
    for index, run in enumerate(runs):
        if names[run.name] > 1:
            seen[run.name] += 1
            runs[index] = Run(f"{run.name} ({seen[run.name]})", run.scores, run.clips)
    return runs


def read_segments(directory: Path) -> dict[str, Segment]:
    segments: dict[str, Segment] = {}
    problems: list[str] = []
    for language in LANGUAGES:
        path = directory / language / "metadata.jsonl"
        if not path.exists():
            continue
        records, found = read_jsonl(path, "metadata")
        problems += found
        for _, record in records:
            segments[record["id"]] = Segment(
                id=record["id"],
                language=language,
                text=record["text"],
                block=record["source_video_id"],
                start=record.get("start"),
                duration=record.get("duration"),
                audio=directory / language / record.get("file_name", f"audio/{record['id']}.flac"),
                scored=record.get("scored", True),
                flag=record.get("flag"),
                programme=record.get("programme"),
                episode=record.get("episode"),
                published=record.get("publish_date"),
            )
    if not segments and not problems:
        problems.append(f"{directory}: no segments in any <language>/metadata.jsonl")
    if problems:
        raise ContractError(problems)
    return segments


def read_registry(directory: Path) -> dict[str, dict[str, Any]]:
    """Model name and model id -> the language support and contamination the registry records."""
    models: dict[str, dict[str, Any]] = {}
    for path in sorted(directory.glob("*.toml")):
        with path.open("rb") as file:
            record = tomllib.load(file)
        entry = {
            "support": {
                code: {"support": value.get("support"), "note": value.get("note", "")}
                for code, value in record.get("languages", {}).items()
            },
            "contamination": record.get("contamination"),
            "provenance": record.get("provenance"),
        }
        models[record.get("name", path.stem)] = entry
        models.setdefault(record.get("model_id", ""), entry)
    return models


def read_raw(paths: list[Path], runs: list[Run], warnings: list[str]) -> dict[str, dict[str, str]]:
    """Predictions hash -> the raw hypothesis of each clip, from the files the runs were scored with."""
    wanted = {run.scores.summary["predictions_sha256"] for run in runs}
    texts = {}
    for path in paths:
        file = path / PREDICTIONS if path.is_dir() else path
        digest = hashlib.sha256(read_bytes(file)).hexdigest()
        if digest not in wanted:
            warnings.append(f"{file}: not the predictions file any of these results was scored with; ignored")
            continue
        texts[digest] = {
            clip_id: prediction.text for clip_id, prediction in read_predictions(file).items() if not prediction.error
        }
    return texts


def build_payload(
    runs: list[Run],
    segments: dict[str, Segment],
    models: dict[str, dict[str, Any]],
    texts: dict[str, dict[str, str]],
    out_dir: Path,
    *,
    label: str | None,
    shareable: bool,
) -> dict[str, Any]:
    normaliser = Counter(run.scores.summary["normaliser_version"] for run in runs).most_common(1)[0][0]
    baseline = Counter(
        (row["language"], row["reference_type"], row["references_sha256"])
        for run in runs
        for row in run.scores.summary["languages"]
    )
    groups: dict[tuple[str, str], str] = {}
    for (language, reference_type, digest), _ in baseline.most_common():
        groups.setdefault((language, reference_type), digest)

    payload_runs = []
    usable: list[set[tuple[str, str]]] = []  # per run, the groups whose clips match --dataset
    for run in runs:
        summary = run.scores.summary
        info = summary["run"] or {}
        model = models.get(info.get("engine", "")) or models.get(info.get("model_id", ""))
        by_group = _rows_by_group(run.scores.results.utterances)
        dataset_ok = {key for key in by_group if _matches(run.scores, key, by_group[key], segments)}
        clip_groups = _rows_by_group(run.clips.results.utterances)
        usable.append({key for key in clip_groups if _matches(run.clips, key, clip_groups[key], segments)})
        languages = []
        for row in summary["languages"]:
            key = (row["language"], row["reference_type"])
            languages.append(
                {
                    **{name: value for name, value in row.items() if name != "references_sha256"},
                    "comparable": summary["normaliser_version"] == normaliser
                    and row["references_sha256"] == groups[key],
                    "dataset_ok": key in dataset_ok,
                    "anatomy": _anatomy(by_group[key], segments),
                }
            )
        notes = info.get("notes") or ""
        payload_runs.append(
            {
                "name": run.name,
                "engine": info.get("engine"),
                "model_id": info.get("model_id"),
                "model_revision": info.get("model_revision"),
                "access": info.get("access"),
                "uses_language_hint": info.get("uses_language_hint"),
                "date": info.get("date"),
                "dataset_revision": info.get("dataset_revision"),
                "notes": notes or None,
                "preview": bool(re.search(r"\bpreview\b", f"{notes} {info.get('dataset_revision') or ''}", re.I)),
                "normaliser_version": summary["normaliser_version"],
                "include_excluded": summary["dataset"]["include_excluded"],
                "flagged_clips": run.clips.summary["dataset"]["include_excluded"],
                "complete": summary["complete"],
                "not_run": summary["not_run"],
                "support": model["support"] if model else None,
                "contamination": model["contamination"] if model else None,
                "provenance": model["provenance"] if model else None,
                "languages": languages,
            }
        )

    payload: dict[str, Any] = {
        "format": FORMAT,
        "mode": "shareable" if shareable else "private",
        "generated": date.today().isoformat(),
        "twasr_version": __version__,
        "label": label,
        "normaliser_version": normaliser,
        "min_ci_blocks": MIN_CI_BLOCKS,
        "runaway": {"ratio": RUNAWAY_RATIO, "extra": RUNAWAY_EXTRA},
        "length_edges": list(LENGTH_EDGES),
        "groups": [_group(key, runs, segments) for key in _ordered(groups)],
        "runs": payload_runs,
        "pairs": _pairs(runs),
    }
    if not shareable:
        payload["clips"] = _clips(runs, usable, segments, texts, payload_runs, out_dir)
    return payload


def render(payload: dict[str, Any]) -> str:
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    blob = base64.b64encode(gzip.compress(data, compresslevel=6, mtime=0)).decode("ascii")
    private = payload["mode"] == "private"
    title = "Taiwan ASR Benchmark report: " + ("PRIVATE, contains transcripts" if private else "shareable, scores only")
    if payload["label"]:
        title += f" ({payload['label']})"
    page = (ASSETS / "page.html").read_text(encoding="utf-8")
    for token, value in (
        ("{{TITLE}}", html.escape(title)),
        ("{{MODE}}", payload["mode"]),
        ("{{STRIP}}", html.escape(_PRIVATE_STRIP if private else _SHAREABLE_STRIP)),
        ("/*{{CSS}}*/", (ASSETS / "report.css").read_text(encoding="utf-8")),
        ("/*{{JS}}*/", (ASSETS / "report.js").read_text(encoding="utf-8")),
        ("{{DATA}}", blob),
    ):
        page = page.replace(token, value)
    return page


def _rows_by_group(rows: tuple[UtteranceScore, ...]) -> dict[tuple[str, str], list[UtteranceScore]]:
    groups: dict[tuple[str, str], list[UtteranceScore]] = defaultdict(list)
    for row in rows:
        groups[row.language, row.reference_type].append(row)
    return groups


def _matches(scored: ScoredRun, key: tuple[str, str], rows: list[UtteranceScore], segments: dict[str, Segment]) -> bool:
    """Whether --dataset holds the references this group was scored on."""
    if any(row.id not in segments for row in rows):
        return False
    (summary,) = [r for r in scored.summary["languages"] if (r["language"], r["reference_type"]) == key]
    return references_sha256(segments[row.id] for row in rows) == summary["references_sha256"]


def _ordered(groups: dict[tuple[str, str], str]) -> list[tuple[str, str]]:
    return sorted(groups, key=lambda key: (list(LANGUAGES).index(key[0]), key[1]))


def _group(key: tuple[str, str], runs: list[Run], segments: dict[str, Segment]) -> dict[str, Any]:
    """A language group and its episodes, in programme and broadcast order, with their benchmark clip counts."""
    ids = {
        row.id
        for run in runs
        for row in run.scores.results.utterances
        if (row.language, row.reference_type) == key and row.id in segments
    }
    counts = Counter(segments[clip_id].block for clip_id in ids)
    first = {segments[clip_id].block: segments[clip_id] for clip_id in sorted(ids, reverse=True)}
    episodes = [
        {
            "id": block,
            "programme": segment.programme,
            "episode": segment.episode,
            "published": segment.published,
            "clips": counts[block],
        }
        for block, segment in sorted(
            first.items(), key=lambda item: (item[1].programme or "", item[1].published or "", item[0])
        )
    ]
    return {"language": key[0], "reference_type": key[1], "episodes": episodes}


def _anatomy(rows: list[UtteranceScore], segments: dict[str, Segment]) -> dict[str, Any]:
    """Where a run's errors in one group come from: episodes, clip length, concentration, runaway output."""
    episodes: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    lengths = [[0, 0, 0] for _ in range(len(LENGTH_EDGES) + 1)]
    errors = []
    runaway = runaway_insertions = insertions = 0
    for row in rows:
        wrong = row.substitutions + row.deletions + row.insertions
        errors.append(wrong)
        insertions += row.insertions
        segment = segments.get(row.id)
        for tally in (
            episodes[row.block],
            lengths[_length_bin(segment.duration if segment else None)],
        ):
            tally[0] += wrong
            tally[1] += row.reference_length
            tally[2] += 1
        if _runaway(row):
            runaway += 1
            runaway_insertions += row.insertions
    errors.sort(reverse=True)
    total = sum(errors)
    cumulative = [0]
    for count in errors:
        cumulative.append(cumulative[-1] + count)
    curve = [
        cumulative[round(len(errors) * k / CURVE_POINTS)] / total if total else 0.0 for k in range(CURVE_POINTS + 1)
    ]
    half = next((k for k, value in enumerate(cumulative) if total and value * 2 >= total), 0)
    return {
        "episodes": {block: tally for block, tally in episodes.items()},
        "lengths": lengths,
        "curve": curve,
        "top10": cumulative[round(len(errors) / 10)] / total if total else None,
        "half": half / len(errors) if total else None,
        "perfect": sum(count == 0 for count in errors) / len(errors) if errors else None,
        "runaway": runaway,
        "runaway_insertions": runaway_insertions / insertions if insertions else None,
    }


def _length_bin(duration: float | None) -> int:
    if duration is None:
        return 0
    return sum(duration >= edge for edge in LENGTH_EDGES)


def _hypothesis_length(row: UtteranceScore) -> int:
    return sum(token.hyp is not None for token in row.alignment)


def _runaway(row: UtteranceScore) -> bool:
    length = _hypothesis_length(row)
    return length >= RUNAWAY_RATIO * row.reference_length and length - row.reference_length >= RUNAWAY_EXTRA


def _pairs(runs: list[Run]) -> list[dict[str, Any]]:
    """`twasr compare` for every pair of runs: A is the earlier run, B the later one."""
    pairs = []
    for (a, run_a), (b, run_b) in combinations(enumerate(runs), 2):
        try:
            outcome = compare_runs(run_a.scores, run_b.scores)
        except ContractError as exc:
            pairs.append({"a": a, "b": b, "error": "; ".join(exc.problems), "rows": []})
            continue
        rows = [
            {
                "language": c.language,
                "reference_type": c.reference_type,
                "metric": c.metric,
                "error_rate_a": c.error_rate_a,
                "error_rate_b": c.error_rate_b,
                "difference": c.difference,
                "ci95": list(c.ci95) if c.ci95 else None,
                "p_value": c.p_value,
                "utterances": c.utterances,
                "blocks": c.blocks,
            }
            for c in outcome.comparisons
        ]
        pairs.append({"a": a, "b": b, "error": None, "rows": rows})
    return pairs


def _clips(
    runs: list[Run],
    usable: list[set[tuple[str, str]]],
    segments: dict[str, Segment],
    texts: dict[str, dict[str, str]],
    payload_runs: list[dict[str, Any]],
    out_dir: Path,
) -> dict[str, Any]:
    """Columns over every clip some run scored: one value per clip, and per run one value per clip."""
    rows = [
        {row.id: row for row in run.clips.results.utterances if (row.language, row.reference_type) in groups}
        for run, groups in zip(runs, usable, strict=True)
    ]
    here = out_dir.resolve()
    ids = sorted(
        {clip_id for by_id in rows for clip_id in by_id},
        key=lambda clip_id: (list(LANGUAGES).index(segments[clip_id].language), clip_id),
    )
    for run, by_id, payload_run in zip(runs, rows, payload_runs, strict=True):
        raw = texts.get(run.scores.summary["predictions_sha256"])
        found = [by_id.get(clip_id) for clip_id in ids]
        payload_run["clips"] = {
            "s": [row and row.substitutions for row in found],
            "d": [row and row.deletions for row in found],
            "i": [row and row.insertions for row in found],
            "n": [row and row.reference_length for row in found],
            "h": [row and _hypothesis_length(row) for row in found],
            "p": [row and _PREDICTION[row.prediction] for row in found],
            "a": [row and _alignment(row) for row in found],
            "raw": None
            if raw is None
            else [raw.get(clip_id) if row else None for clip_id, row in zip(ids, found, strict=True)],
        }
    return {
        "id": ids,
        "language": [segments[clip_id].language for clip_id in ids],
        "block": [segments[clip_id].block for clip_id in ids],
        "start": [segments[clip_id].start for clip_id in ids],
        "duration": [segments[clip_id].duration for clip_id in ids],
        "scored": [segments[clip_id].scored for clip_id in ids],
        "flag": [segments[clip_id].flag for clip_id in ids],
        "audio": [_link(segments[clip_id].audio, here) for clip_id in ids],
        "reference": [segments[clip_id].text for clip_id in ids],
    }


def _link(audio: Path, here: Path) -> str:
    """The audio file as a URL relative to the report's folder."""
    return quote(Path(os.path.relpath(audio.resolve(), here)).as_posix())


def _alignment(row: UtteranceScore) -> list[Any]:
    """[ops, tokens]: one op per aligned pair, and the tokens it needs in order.

    "=" match (one token), "~" match whose two sides are spelt differently (ref, hyp), "S"
    substitution (ref, hyp), "D" deletion (ref), "I" insertion (hyp).
    """
    ops, tokens = [], []
    for token in row.alignment:
        op = _OPS[token.op]
        if op == "=" and token.ref != token.hyp:
            op = "~"
        ops.append(op)
        if op in "=SD~":
            tokens.append(token.ref)
        if op in "SI~":
            tokens.append(token.hyp)
    return ["".join(ops), tokens]
