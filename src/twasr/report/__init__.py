"""`twasr report`: one HTML file that shows how scored runs did and what they output, clip by clip.

The page needs no server, network or build step. The data is inlined as gzip-compressed JSON in
base64, which the page unpacks with the browser's DecompressionStream. Audio is linked by a path
relative to the report, never embedded or copied.

    private    scores, charts and every clip: reference and hypothesis text, alignments, audio links.
               It holds transcripts of copyrighted broadcasts: never commit, upload or share it.
    shareable  scores and charts only: no reference or hypothesis text, no clip ids, no audio links.
    hosted     what private holds, written by `write_site` as a folder for a web server behind access
               control: the page, data/index.json with the scores, data/clips.json with each clip's
               counts, one data/text/<video>/<clip>.json per clip with its reference and outputs, and
               optionally each clip's audio. The page fetches a clip's text only when it is opened.
    public     a hosted site with no access control, by owner decision of 2026-12-26: the page says so,
               names the rights holders and how to ask for removal.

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
import shutil
import tomllib
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from functools import cache
from itertools import combinations
from pathlib import Path
from typing import Any
from urllib.parse import quote

import regex
from opencc import OpenCC

from twasr import __version__
from twasr.contract import ContractError, read_bytes, read_jsonl, read_predictions
from twasr.data import shipped
from twasr.drivers.runner import PREDICTIONS
from twasr.normalize.han import normalize_han, script_counts
from twasr.results import ScoredRun, compare_runs, read_scored, references_sha256
from twasr.score import LANGUAGES, MIN_CI_BLOCKS, UtteranceScore

MODES = ("private", "shareable", "hosted", "public")
SITES = ("hosted", "public")  # the modes `write_site` writes as a folder

FORMAT = "twasr-report-1"
ASSETS = Path(__file__).parent
REGISTRY = shipped("adapters/models")  # each reference model's claimed languages
LENGTH_EDGES = (10.0, 15.0, 20.0, 25.0)  # seconds; bins are <10, 10-15, 15-20, 20-25, >=25
RUNAWAY_RATIO, RUNAWAY_EXTRA = 2, 10  # a hypothesis at least twice as long as the reference and 10 tokens longer
CURVE_POINTS = 40
_STRIPS = {
    "private": "私人報告：內含參考字幕與模型輸出全文。勿提交、上傳或分享。"
    " Private report: contains caption references and model outputs. Never commit, upload or share it.",
    "shareable": "可分享版：只含分數與圖表。 Shareable report: scores and charts only.",
    "hosted": "限定存取的完整報告：內含節目音檔、字幕與模型輸出。勿轉傳連結或金鑰。"
    " Access-restricted full report: holds broadcast audio, captions and model outputs. Do not pass on the link"
    " or the key.",
    "public": "參考答案是電視台字幕，未經人工校對。節目內容版權屬各電視台所有。僅供研究與評測使用。"
    " References are broadcaster captions with no human verification. Programme content © the respective"
    " broadcasters. Research and evaluation use.",
}
_TITLES = {
    "private": "PRIVATE, contains transcripts",
    "shareable": "shareable, scores only",
    "hosted": "full report, access-restricted",
    "public": "recognition results by clip",
}
_FILE_CSP = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src 'self' file:; img-src data:"
)
# frame-ancestors cannot sit in a meta tag; the server sends it with the other headers (hosted/README.md).
_HOSTED_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self';"
    " media-src 'self' blob:; img-src 'self' data:; base-uri 'none'; form-action 'none'"
)
# A site without audio plays each clip from the broadcaster's YouTube video, embedded when the reader clicks.
YOUTUBE_FRAMES = "frame-src https://www.youtube-nocookie.com"
# A site serves the project icon next to the page (hosted/build.py copies it from assets/icon/); a single
# file has none, so it requests nothing.
SITE_ICONS = (
    '<link rel="icon" href="icon.svg" type="image/svg+xml">\n'
    '<link rel="icon" href="icon-32.png" sizes="32x32" type="image/png">\n'
    '<link rel="apple-touch-icon" href="apple-touch-icon.png">'
)
# A single file makes no request, so its icon is inline: the published scores-only page carries the project's
# small mark; a private page, which stays on one machine, carries none.
_NO_ICON = '<link rel="icon" href="data:,">'
_ROBOTS = '<meta name="robots" content="noindex, nofollow, noarchive">'
# The link back to the page a published report sits beside: an https address, or a relative path with no scheme.
_HOME_HREF = re.compile(r"https://[^\s\"'<>]+|[A-Za-z0-9._~/#?=&%-]+")
_HOME_LABEL = "← 返回結果報告 Back to results report"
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
    review: str | None  # auto, manual or cleared: who set the flag, from dataset/review.tsv
    spoken_language: str | None  # the language a check heard, where it differs from the programme's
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
    home_href: str | None = None,
    index: bool = False,
) -> Report:
    """Read every results directory and the dataset they were scored on, and render the page for `out`.

    `home_href` puts a link back to the page this report is published beside at the top of it. `index` lets
    search engines index a shareable report: without it every report asks them not to.
    """
    if home_href is not None and not _HOME_HREF.fullmatch(home_href):
        raise ContractError([f"--home-href {home_href!r}: give an https address or a relative path"])
    if index and not shareable:
        raise ContractError(["--index is for a --shareable report: a report with transcripts is never indexed"])
    warnings: list[str] = []
    runs = load_runs(results)
    segments = read_segments(dataset)
    if registry is None:
        warnings.append("no model registry, so no run shows the languages its model claims; pass --registry")
    elif not registry.is_dir():
        raise ContractError([f"{registry}: no such registry folder"])
    models = read_registry(registry) if registry else {}
    texts = {} if shareable else read_raw(raw, runs, warnings)
    mode = "shareable" if shareable else "private"
    payload = build_payload(runs, segments, models, texts, out.parent, label=label, mode=mode)
    warnings += payload_warnings(payload)
    clips = 0 if shareable else len(payload["clips"]["id"])
    return Report(render(payload, home_href, index=index), len(runs), clips, tuple(warnings))


def payload_warnings(payload: dict[str, Any]) -> list[str]:
    """What a reader of the page should know about the runs it compares."""
    warnings = []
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
    return warnings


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
                review=record.get("review"),
                spoken_language=record.get("spoken_language"),
                programme=record.get("programme"),
                episode=record.get("episode"),
                published=record.get("publish_date"),
            )
    if not segments and not problems:
        problems.append(f"{directory}: no segments in any <language>/metadata.jsonl")
    if problems:
        raise ContractError(problems)
    return segments


EXPERIMENT = "Experiment, not the reference recipe"


def read_registry(directory: Path) -> dict[str, dict[str, Any]]:
    """Model name and model id -> the language support, language codes and contamination the registry records."""
    models: dict[str, dict[str, Any]] = {}
    for path in sorted(directory.glob("*.toml")):
        with path.open("rb") as file:
            record = tomllib.load(file)
        entry = {
            "name": record.get("name", path.stem),
            "support": {
                code: {
                    "support": value.get("support"),
                    "note": value.get("note", ""),
                    "model_language": value.get("model_language"),
                }
                for code, value in record.get("languages", {}).items()
            },
            "no_hint_language": record.get("no_hint_language"),
            "contamination": record.get("contamination"),
            "provenance": record.get("provenance"),
            # The registry opens an experiment's caveats with this phrase: a variant of a reference entry, not
            # the reference recipe (adapters/models/*-autodetect*.toml and others).
            "experiment": any(str(c).startswith(EXPERIMENT) for c in record.get("caveats", [])),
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
    mode: str = "private",
    evidence: dict[str, str] | None = None,
    withheld: frozenset[str] = frozenset(),
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The data the page reads. `evidence` is each flagged clip's review evidence. No clip of a source video
    in `withheld` is shown: no text, no audio, no output. `extra` adds top-level keys the page knows, such as
    `sources`, `findings` and `access` for the hosted report."""
    if mode not in MODES:
        raise ValueError(f"mode {mode!r} is not one of {MODES}")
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
                    "anatomy": _anatomy(by_group[key], segments, withheld),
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
                "language_map": info.get("language_map"),
                "codes": _codes(info, model),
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
                "experiment": bool(model and model["experiment"]),
                "provenance": model["provenance"] if model else None,
                "languages": languages,
            }
        )

    payload: dict[str, Any] = {
        "format": FORMAT,
        "mode": mode,
        "generated": date.today().isoformat(),
        "twasr_version": __version__,
        "label": label,
        "normaliser_version": normaliser,
        "min_ci_blocks": MIN_CI_BLOCKS,
        "runaway": {"ratio": RUNAWAY_RATIO, "extra": RUNAWAY_EXTRA},
        "length_edges": list(LENGTH_EDGES),
        "groups": [_group(key, runs, segments, withheld) for key in _ordered(groups)],
        "runs": payload_runs,
        "pairs": _pairs(runs),
        **(extra or {}),
    }
    if mode != "shareable":
        payload["clips"] = _clips(runs, usable, segments, texts, payload_runs, out_dir, evidence or {}, withheld)
    return payload


def render(payload: dict[str, Any], home_href: str | None = None, *, index: bool = False) -> str:
    """The page. A private or shareable page carries its data, script and styles inline; a hosted page
    loads app.js, app.css and its data from its own origin, so its policy allows no inline script."""
    mode = payload["mode"]
    title = "Taiwan ASR Benchmark report: " + _TITLES[mode]
    if payload["label"]:
        title += f" ({payload['label']})"
    if mode in SITES:
        csp, style, script, blob = (
            _HOSTED_CSP if payload.get("audio", True) else f"{_HOSTED_CSP}; {YOUTUBE_FRAMES}",
            '<link rel="stylesheet" href="app.css">',
            '<script src="hosted.js"></script>\n<script src="app.js"></script>',
            "",
        )
    else:
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        blob = base64.b64encode(gzip.compress(data, compresslevel=6, mtime=0)).decode("ascii")
        css, js = (ASSETS / "report.css").read_text(encoding="utf-8"), _script("report.js", mode)
        csp, style, script = _FILE_CSP, f"<style>{css}</style>", f"<script>{js}</script>"
    page = (ASSETS / "page.html").read_text(encoding="utf-8")
    for token, value in (
        ("{{TITLE}}", html.escape(title)),
        ("{{MODE}}", mode),
        ("{{CSP}}", csp),
        ("{{ICONS}}", SITE_ICONS if mode in SITES else _inline_icons() if mode == "shareable" else _NO_ICON),
        ("{{ROBOTS}}", "" if index and mode == "shareable" else _ROBOTS),
        ("{{HOME}}", f'<p class="home"><a href="{html.escape(home_href)}">{_HOME_LABEL}</a></p>' if home_href else ""),
        ("{{STRIP}}", html.escape(_STRIPS[mode])),
        ("{{STYLE}}", style),
        ("{{DATA}}", blob),
        ("{{SCRIPT}}", script),
    ):
        page = page.replace(token, value)
    return page


# Code and wording only a gated site uses: its sign-in, its audio, its rights text. Every page that is published
# openly leaves these lines out of its copy of report.js and hosted.js, so nothing of them is served there: a
# public site's files, and the script a shareable report carries inline.
_OPEN = ("public", "shareable")
_GATED_ONLY = re.compile(r"^[ \t]*// gated-only \{\n.*?^[ \t]*// \} gated-only\n", re.M | re.S)


def _inline_icons() -> str:
    """The project's small mark as data URIs, the same two the results page (`twasr announce`) carries."""
    from twasr.announce.icon import load_icons  # here, not at the top: twasr.announce imports this module

    icons = load_icons()
    svg, png = (base64.b64encode(data).decode("ascii") for data in (icons.svg, icons.png32))
    return (
        f'<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,{svg}">\n'
        f'<link rel="icon" type="image/png" sizes="32x32" href="data:image/png;base64,{png}">'
    )


def _script(name: str, mode: str) -> str:
    text = (ASSETS / name).read_text(encoding="utf-8")
    return _GATED_ONLY.sub("", text) if mode in _OPEN else text


def _site_script(name: str, mode: str) -> bytes:
    return _script(name, mode).encode("utf-8")


def write_site(
    payload: dict[str, Any], segments: dict[str, Segment], out: Path, *, audio: bool = True
) -> dict[str, int]:
    """Write a hosted or public payload as a folder for a web server, into `out`, which must not exist yet.

        index.html, app.js, app.css   the page, loading everything else from its own origin
        hosted.js                     the page's only network code: fetches data and audio
        data/index.json               scores, sources and pairs: what the first view needs, no clip
        data/clips.json               each clip's language, source, flags and per-run error counts, no text
        data/text/<video>/<id>.json   one clip's reference, and each run's alignment and raw output
        audio/<video>/<id>.flac       each clip's audio, linked or copied from the dataset; only with `audio`

    Every file of a clip lives under its source video's id, so a takedown removes whole folders. Returns the
    number of files and bytes written.
    """
    if payload["mode"] not in SITES:
        raise ValueError("write_site takes a hosted or public payload")
    if out.exists():
        raise FileExistsError(f"{out}: already exists; write the site into a new folder")
    index = json.loads(json.dumps(payload))  # a copy, emptied of the per-clip columns below
    clips = index.pop("clips")
    references = clips.pop("reference")
    clips.pop("audio", None)
    counts = [run.pop("clips") for run in index["runs"]]
    heavy = [(run_clips.pop("a"), run_clips.pop("raw")) for run_clips in counts]
    index["audio"] = audio

    files: dict[str, bytes] = {
        "index.html": render(index).encode("utf-8"),
        "app.js": _site_script("report.js", payload["mode"]),
        "hosted.js": _site_script("hosted.js", payload["mode"]),
        "app.css": (ASSETS / "report.css").read_bytes(),
        "data/index.json": _json(index),
        "data/clips.json": _json({"clips": clips, "runs": counts}),
    }
    for i, (clip_id, video) in enumerate(zip(clips["id"], clips["block"], strict=True)):
        files[f"data/text/{video}/{clip_id}.json"] = _json(
            {
                "video": video,
                "ids": [clip_id],
                "reference": [references[i]],
                "a": [[a[i]] for a, _ in heavy],
                "raw": [None if raw is None else [raw[i]] for _, raw in heavy],
            }
        )
    written = 0
    for name, content in files.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        written += len(content)
    if not audio:
        return {"files": len(files), "bytes": written}
    for clip_id, block in zip(clips["id"], clips["block"], strict=True):
        source = segments[clip_id].audio
        if source.suffix != ".flac":
            raise ContractError([f"{source}: the hosted page plays FLAC only"])
        target = out / "audio" / block / f"{clip_id}.flac"
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, target)
        except OSError:
            shutil.copyfile(source, target)
        written += target.stat().st_size
    return {"files": len(files) + len(clips["id"]), "bytes": written}


def _json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def _codes(info: dict[str, Any], model: dict[str, Any] | None) -> dict[str, str | None] | None:
    """The language setting the model received for each benchmark language: twasr hands the adapter the
    clip's tag, or the run's language_map entry, or nothing without a hint, and the registry maps that to
    the model's own setting. None when the run did not use the registry entry of its engine's name."""
    if not model or model["name"] != info.get("engine"):
        return None
    hint, mapping = info.get("uses_language_hint"), info.get("language_map") or {}
    codes = {}
    for code in LANGUAGES:
        tag = mapping.get(code, code) if hint else ""
        codes[code] = model["no_hint_language"] if tag == "" else model["support"].get(tag, {}).get("model_language")
    return codes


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


def _group(
    key: tuple[str, str], runs: list[Run], segments: dict[str, Segment], withheld: frozenset[str]
) -> dict[str, Any]:
    """A language group and its episodes, in programme and broadcast order, with their benchmark clip counts."""
    ids = {
        row.id
        for run in runs
        for row in run.scores.results.utterances
        if (row.language, row.reference_type) == key and row.id in segments and row.block not in withheld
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


def _anatomy(rows: list[UtteranceScore], segments: dict[str, Segment], withheld: frozenset[str]) -> dict[str, Any]:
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
        "episodes": {block: tally for block, tally in episodes.items() if block not in withheld},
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
    evidence: dict[str, str],
    withheld: frozenset[str],
) -> dict[str, Any]:
    """Columns over every clip some run scored: one value per clip, and per run one value per clip."""
    rows = [
        {
            row.id: row
            for row in run.clips.results.utterances
            if (row.language, row.reference_type) in groups and row.block not in withheld
        }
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
            "a": [row and _alignment(row, segments[row.id].text, raw.get(row.id) if raw else None) for row in found],
            "simplified": None
            if raw is None
            else [row and _written_in_simplified(row, raw.get(row.id)) for row in found],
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
        "review": [segments[clip_id].review for clip_id in ids],
        "spoken": [segments[clip_id].spoken_language for clip_id in ids],
        "evidence": [evidence.get(clip_id) for clip_id in ids],
        "audio": [_link(segments[clip_id].audio, here) for clip_id in ids],
        "reference": [segments[clip_id].text for clip_id in ids],
    }


def _link(audio: Path, here: Path) -> str:
    """The audio file as a URL relative to the report's folder."""
    return quote(Path(os.path.relpath(audio.resolve(), here)).as_posix())


def _alignment(row: UtteranceScore, reference: str | None = None, output: str | None = None) -> list[Any]:
    """[ops, tokens]: one op per aligned pair, and the tokens it needs in order.

    "=" match (one token), "~" match whose two sides are spelt differently (ref, hyp), ":" match
    whose two sides are shown in different characters (ref, hyp), "S" substitution (ref, hyp), "D"
    deletion (ref), "I" insertion (hyp). The ops are the scorer's. For Han text the tokens are shown
    as `display_tokens` gives them: the caption's own characters on the reference side, and the
    output's in Taiwan Traditional (`taiwan_text`) on the hypothesis side, never the folded form the
    scorer compared. Han in an English clip's output is shown in Taiwan Traditional too.
    """
    refs = [token.ref for token in row.alignment if token.ref is not None]
    hyps = [token.hyp for token in row.alignment if token.hyp is not None]
    if row.language != "en":
        refs, hyps = display_tokens(reference, refs), display_tokens(output, hyps, taiwan=True)
    elif output:
        hyps = [taiwan_text(token) if HAN_CHAR.search(token) else token for token in hyps]
    shown_refs, shown_hyps = iter(refs), iter(hyps)
    ops, tokens = [], []
    for token in row.alignment:
        op = _OPS[token.op]
        ref = next(shown_refs) if token.ref is not None else None
        hyp = next(shown_hyps) if token.hyp is not None else None
        if op == "=" and token.ref != token.hyp:
            op = "~"
        elif op == "=" and ref != hyp:
            op = ":"
        ops.append(op)
        if op in "=SD~:":
            tokens.append(ref)
        if op in "SI~:":
            tokens.append(hyp)
    return ["".join(ops), tokens]


HAN_CHAR = regex.compile(r"\p{Han}")
_TO_TAIWAN = OpenCC("s2tw")
_TO_TRADITIONAL = OpenCC("s2t")
_TO_SIMPLIFIED = OpenCC("t2s")


def taiwan_text(text: str | None) -> str | None:
    """`text` in the characters a reader in Taiwan expects. Text written in Traditional (more Traditional-only
    than Simplified-only characters) keeps its own characters and has only its Simplified-only ones converted;
    any other text is converted whole with OpenCC s2tw, in context, so a character both scripts use, such as
    后 or 里, becomes the one Taiwan writes there."""
    if not text:
        return text
    counts = script_counts(text)
    if counts.traditional > counts.simplified:
        return "".join(_TO_TAIWAN.convert(char) if _simplified(char) else char for char in text)
    return _TO_TAIWAN.convert(text)


def display_tokens(original: str | None, tokens: list[str], *, taiwan: bool = False) -> list[str]:
    """Han tokens as scored (folded to Simplified by the normaliser), in the characters a reader in Taiwan
    expects: each one the scorer took from a character of `original` is shown as that character, or with
    `taiwan` as the character in its place in `taiwan_text(original)`, and every other one, such as a number
    the normaliser spelt out, is converted with OpenCC s2tw. Only glyphs change: one token stays one token,
    and other tokens stay as they are."""
    shown = list(tokens)
    han = [k for k, token in enumerate(tokens) if HAN_CHAR.fullmatch(token)]
    if not han:
        return shown
    folded = "".join(tokens[k] for k in han)
    converted = _TO_TAIWAN.convert(folded)  # in context, so 发 becomes 髮 or 發 as the phrase needs
    if len(converted) != len(folded):
        converted = "".join(_TO_TAIWAN.convert(char) for char in folded)
    if len(converted) != len(folded):
        converted = folded
    for k, char in zip(han, converted, strict=True):
        # The conversion may pick a character the normaliser folds elsewhere (链 to 鍊, which folds to 炼);
        # then the token alone, or the token itself, which folding leaves as it is.
        candidates = (char, _TO_TAIWAN.convert(tokens[k]), _TO_TRADITIONAL.convert(tokens[k]))
        shown[k] = next((c for c in candidates if len(c) == 1 and _fold(c) == tokens[k]), tokens[k])
    if original:
        # Lined up on the original's own characters, since the normaliser may fold a converted one elsewhere
        # (么 folds to 幺, but 麼, its Taiwan form, to 么).
        chars = HAN_CHAR.findall(original)
        display = HAN_CHAR.findall(taiwan_text(original)) if taiwan else chars
        if len(display) != len(chars):
            display = [next(iter(HAN_CHAR.findall(taiwan_text(char))), char) for char in chars]
        matcher = SequenceMatcher(None, [_fold(char) for char in chars], list(folded), autojunk=False)
        for tag, a0, a1, b0, b1 in matcher.get_opcodes():
            if tag != "equal" and (tag != "replace" or a1 - a0 != b1 - b0):
                continue
            for a, b in zip(range(a0, a1), range(b0, b1), strict=True):
                # A pair the matcher lines up only by position must still be the same character in another
                # script: 乾 folds to 干 alone but stays 乾 in 乾隆.
                same = tag == "equal" or _TO_SIMPLIFIED.convert(chars[a]) == _TO_SIMPLIFIED.convert(folded[b])
                if same:
                    shown[han[b]] = display[a]
    return shown


@cache
def _fold(char: str) -> str:
    return normalize_han(char)


@cache
def _simplified(char: str) -> bool:
    return script_counts(char).simplified > 0


def _written_in_simplified(row: UtteranceScore, output: str | None) -> int | None:
    """1 when a Han clip's output has more Simplified-only than Traditional-only characters."""
    if row.language == "en" or not output:
        return None
    counts = script_counts(output)
    return int(counts.simplified > counts.traditional)
