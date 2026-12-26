"""Join a run to the dataset, score it, and write or read the two result files.

    OUT/summary.public.json               scores, counts and identities: safe to commit and publish
    OUT/private/utterances.private.jsonl  normalised references, hypotheses and alignments: never
                                          commit or publish, because a good engine's output is close
                                          to a copy of the broadcast

The private folder gets a .gitignore that ignores everything in it, so `git add` skips the file
even when OUT is inside a repository. summary.schema.json defines the public file.
"""

import dataclasses
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from twasr import __version__
from twasr.contract import (
    ContractError,
    check,
    read_bytes,
    read_jsonl,
    read_manifest,
    read_predictions,
    read_run,
    write_atomic,
)
from twasr.data import REBUILD_MANIFEST, manifest_revision, read_rebuild_manifest
from twasr.drivers.runner import PREDICTIONS, RUN
from twasr.normalize import __version__ as normaliser_version
from twasr.score import (
    LANGUAGES,
    AlignedToken,
    Comparison,
    LanguageSummary,
    Results,
    Utterance,
    UtteranceScore,
    compare,
    score,
)

SUMMARY = "summary.public.json"
PRIVATE = Path("private") / "utterances.private.jsonl"
FORMAT = "twasr-summary-1"
_GITIGNORE = "# Transcripts of copyrighted broadcasts. Never commit or publish this folder.\n*\n"


@dataclass(frozen=True)
class Reference:
    id: str
    language: str
    reference_type: str
    text: str
    block: str  # source video: the interval block is the episode
    excluded: str | None  # the review flag when the dataset leaves the segment out of scoring, else None


@dataclass(frozen=True)
class Dataset:
    references: dict[str, Reference]
    version: str | None  # dataset_version from build_report.json, else from dataset.json


@dataclass(frozen=True)
class Scored:
    summary: dict[str, Any]  # the public summary, valid against summary.schema.json
    private: str  # the private per-utterance file, JSON lines


@dataclass(frozen=True)
class ScoredRun:
    summary: dict[str, Any]
    results: Results


@dataclass(frozen=True)
class RunComparison:
    comparisons: tuple[Comparison, ...]
    refused: tuple[str, ...]  # groups both runs scored, but on different utterances or references
    one_sided: tuple[str, ...]  # groups only one run scored


def read_dataset(directory: Path) -> Dataset:
    """Read every <language>/metadata.jsonl under `directory`. A record without `scored` is scored."""
    references: dict[str, Reference] = {}
    problems: list[str] = []
    for language in LANGUAGES:
        path = directory / language / "metadata.jsonl"
        if not path.exists():
            continue
        records, found = read_jsonl(path, "metadata")
        problems += found
        for line, record in records:
            if record["language"] != language:
                problems.append(f"{path}:{line}: language {record['language']!r} in the {language} folder")
            elif record["id"] in references:
                problems.append(f"{path}:{line}: duplicate id {record['id']!r}")
            else:
                flag = None if record.get("scored", True) else record.get("flag") or "unspecified"
                references[record["id"]] = Reference(
                    record["id"], language, record["reference_type"], record["text"], record["source_video_id"], flag
                )
    if not references and not problems:
        problems.append(f"{directory}: no segments in any <language>/metadata.jsonl")
    if problems:
        raise ContractError(problems)
    return Dataset(references, _dataset_version(directory))


def score_run(
    run: Path,
    data: Path,
    manifest: Path | None = None,
    *,
    include_excluded: bool = False,
    rebuild_manifest: Path | None = REBUILD_MANIFEST,
) -> Scored:
    """Score a run directory, or a predictions file, against the dataset in `data`.

    The scope is every segment of the dataset, or only the ids of `manifest` when the run used a
    smaller one. A scope id with no prediction is scored as an empty hypothesis. A language with no
    prediction line at all is reported as not run and gets no score. Segments the dataset review
    leaves out are not scored unless `include_excluded`. A prediction id outside the scope is an error.

    Every segment in scope, scored or not, is compared with `rebuild_manifest`, the folder that pins the
    benchmark's references. A difference is recorded in the summary and never stops the scoring.
    """
    if run.is_dir():
        predictions_path, info = run / PREDICTIONS, read_run(run / RUN)
    else:
        predictions_path = run
        info = read_run(run.with_name(RUN)) if run.with_name(RUN).exists() else None
    dataset = read_dataset(data)
    references = dataset.references
    scope = list(references) if manifest is None else _manifest_scope(manifest, references, data)
    predictions_sha256 = _sha256(predictions_path)
    predictions = read_predictions(predictions_path)
    if _sha256(predictions_path) != predictions_sha256:
        raise ContractError([f"{predictions_path}: changed while it was read; wait until the run finishes"])
    if not predictions:
        raise ContractError([f"{predictions_path}: no predictions"])
    outside = sorted(set(predictions) - set(scope))
    if outside:
        where = f"the dataset at {data}" if manifest is None else f"the manifest {manifest}"
        revision = info.dataset_revision if info else None
        raise ContractError(
            [
                f"{predictions_path}: {len(outside)} of {len(predictions)} prediction ids are not in {where},"
                f" such as {', '.join(outside[:3])}.",
                f"The run says it used dataset revision {revision or 'unknown'}; the dataset is version"
                f" {dataset.version or 'unknown'}. Score against the data and manifest the run used.",
            ]
        )

    run_languages = {references[clip_id].language for clip_id in predictions}
    utterances: list[Utterance] = []
    flagged: dict[tuple[str, str], Counter] = defaultdict(Counter)
    not_run: Counter = Counter()
    for clip_id in scope:
        reference = references[clip_id]
        if reference.language not in run_languages:
            not_run[reference.language] += 1
            continue
        if reference.excluded:
            flagged[reference.language, reference.reference_type][reference.excluded] += 1
            if not include_excluded:
                continue
        prediction = predictions.get(clip_id)
        status = "missing" if prediction is None else "ok" if prediction.error is None else "failed"
        utterances.append(
            Utterance(
                clip_id,
                reference.language,
                reference.text,
                prediction.text if status == "ok" else "",
                reference.block,
                reference.reference_type,
                status,
            )
        )
    if not utterances:
        raise ContractError([f"{predictions_path}: every answered segment is excluded by dataset review"])
    results = score(utterances)

    private = "".join(json.dumps(dataclasses.asdict(row), ensure_ascii=False) + "\n" for row in results.utterances)
    ids = defaultdict(list)
    for row in results.utterances:
        ids[row.language, row.reference_type].append(row.id)
    languages = [
        {
            **dataclasses.asdict(summary),
            "ci95": list(summary.ci95) if summary.ci95 else None,
            "excluded": dict(sorted(flagged[summary.language, summary.reference_type].items())),
            "references_sha256": references_sha256(
                references[clip_id] for clip_id in ids[summary.language, summary.reference_type]
            ),
        }
        for summary in results.summaries
    ]
    summary = {
        "format": FORMAT,
        "twasr_version": __version__,
        "normaliser_version": normaliser_version,
        "run": None if info is None else {k: v for k, v in dataclasses.asdict(info).items() if v is not None},
        "predictions_sha256": predictions_sha256,
        "private_utterances_sha256": hashlib.sha256(private.encode("utf-8")).hexdigest(),
        "dataset": {
            "version": dataset.version,
            "scope": "dataset" if manifest is None else "manifest",
            "manifest_sha256": None if manifest is None else _sha256(manifest),
            "clips": len(scope),
            "include_excluded": include_excluded,
            "rebuild_manifest": _rebuild_identity(rebuild_manifest, references, scope),
        },
        "languages": languages,
        "not_run": [{"language": language, "clips": not_run[language]} for language in LANGUAGES if not_run[language]],
        "complete": not not_run
        and not any(row["missing_predictions"] or row["failed_predictions"] for row in languages),
    }
    return Scored(summary, private)


def write_scored(scored: Scored, out: Path) -> tuple[Path, Path]:
    """Write the private file, then the public summary that names its hash. Returns (public, private)."""
    private = out / PRIVATE
    private.parent.mkdir(parents=True, exist_ok=True)
    (private.parent / ".gitignore").write_text(_GITIGNORE, encoding="utf-8")
    write_atomic(private, scored.private)
    write_atomic(out / SUMMARY, json.dumps(scored.summary, ensure_ascii=False, indent=2) + "\n")
    return out / SUMMARY, private


def read_scored(out: Path) -> ScoredRun:
    """Read a directory that `twasr score` wrote, checking the private file is the one the summary names."""
    path = out / SUMMARY
    summary = _read_json(path)
    problems = check(summary, "summary")
    if problems:
        raise ContractError([f"{path}: {problem}" for problem in problems])
    private = read_bytes(out / PRIVATE)
    if hashlib.sha256(private).hexdigest() != summary["private_utterances_sha256"]:
        raise ContractError([f"{out / PRIVATE}: not the file {path} was scored with; run twasr score again"])
    return parse_scored(Scored(summary, private.decode("utf-8")))


def parse_scored(scored: Scored) -> ScoredRun:
    """The scoring `score_run` returned, read back as `read_scored` reads it from disk."""
    summary = scored.summary
    rows = []
    for line in scored.private.splitlines():
        row = json.loads(line)
        rows.append(UtteranceScore(**{**row, "alignment": tuple(AlignedToken(**t) for t in row["alignment"])}))
    names = [field.name for field in dataclasses.fields(LanguageSummary)]
    summaries = tuple(
        LanguageSummary(**{**{name: row[name] for name in names}, "ci95": row["ci95"] and tuple(row["ci95"])})
        for row in summary["languages"]
    )
    return ScoredRun(summary, Results(summaries, tuple(rows)))


def compare_runs(a: ScoredRun, b: ScoredRun) -> RunComparison:
    """Paired comparison per language of two runs scored on the same utterances and references.

    Refuses outright when the normaliser versions differ. A group both runs scored on different
    utterances or references is refused; a group only one run scored is listed as one-sided.
    """
    versions = a.summary["normaliser_version"], b.summary["normaliser_version"]
    if versions[0] != versions[1]:
        raise ContractError([f"the runs were scored with normalisers {versions[0]} and {versions[1]}; rescore both"])
    rows_a = {(row["language"], row["reference_type"]): row for row in a.summary["languages"]}
    rows_b = {(row["language"], row["reference_type"]): row for row in b.summary["languages"]}
    same = [
        key for key in rows_a if key in rows_b and rows_a[key]["references_sha256"] == rows_b[key]["references_sha256"]
    ]
    refused = tuple(
        f"{_group(key)}: scored on different utterances or references"
        for key in rows_a.keys() & rows_b.keys()
        if key not in same
    )
    one_sided = tuple(
        f"{_group(key)}: scored in {'A' if key in rows_a else 'B'} only" for key in rows_a.keys() ^ rows_b.keys()
    )
    comparisons = compare(_subset(a.results, same), _subset(b.results, same)) if same else ()
    return RunComparison(comparisons, tuple(sorted(refused)), tuple(sorted(one_sided)))


def _manifest_scope(manifest: Path, references: dict[str, Reference], data: Path) -> list[str]:
    entries = read_manifest(manifest)
    problems = []
    for clip_id, entry in entries.items():
        if clip_id not in references:
            problems.append(f"{manifest}: id {clip_id!r} is not in the dataset at {data}")
        elif references[clip_id].language != entry.language:
            language = references[clip_id].language
            problems.append(f"{manifest}: id {clip_id!r} is {entry.language} here and {language} in the dataset")
    if problems:
        raise ContractError(problems)
    return list(entries)


def _rebuild_identity(folder: Path | None, references: dict[str, Reference], scope: list[str]) -> dict | None:
    """The rebuild manifest's revision, and how many segments in scope differ from their row in it.

    A segment matches when its row exists and agrees on language, reference hash, reference type and
    scoring status, as `twasr check-data` compares them. A row with no segment in scope is no difference.
    """
    if folder is None:
        return None
    rows = {row["id"]: row for row in read_rebuild_manifest(folder)}
    differing = sum(not _matches(references[clip_id], rows.get(clip_id)) for clip_id in scope)
    revision = manifest_revision(folder)
    return {"revision": revision.name, "sha256": revision.sha256, "matches": differing == 0, "differing": differing}


def _matches(reference: Reference, row: dict[str, Any] | None) -> bool:
    return row is not None and (row["language"], row["text_sha256"], row["reference_type"], row["scored"]) == (
        reference.language,
        hashlib.sha256(reference.text.encode("utf-8")).hexdigest(),
        reference.reference_type,
        reference.excluded is None,
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(read_bytes(path)).hexdigest()


def references_sha256(references) -> str:
    """The identity of a scored group: its ids and the hash of each reference text."""
    lines = sorted(f"{r.id} {hashlib.sha256(r.text.encode('utf-8')).hexdigest()}\n" for r in references)
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def _subset(results: Results, groups: list[tuple[str, str]]) -> Results:
    return Results(
        tuple(s for s in results.summaries if (s.language, s.reference_type) in groups),
        tuple(u for u in results.utterances if (u.language, u.reference_type) in groups),
    )


def _group(key: tuple[str, str]) -> str:
    return f"{key[0]} ({key[1]})"


def _dataset_version(directory: Path) -> str | None:
    """dataset_version from build_report.json, which a build writes, else from dataset.json, which the
    Hugging Face copy carries."""
    for name in ("build_report.json", "dataset.json"):
        path = directory / name
        found = _read_json(path) if path.exists() else None
        version = found.get("dataset_version") if isinstance(found, dict) else None
        if isinstance(version, str):
            return version
    return None


def _read_json(path: Path) -> Any:
    try:
        return json.loads(read_bytes(path).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ContractError([f"{path}: not valid JSON ({exc})"]) from None
