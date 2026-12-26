"""Build the hosted full report, or the public viewer, from whatever finished runs the config's folders hold.

Every run is scored here, in memory, against the config's dataset, with and without the segments that
dataset review excludes, by the same code as `twasr score`. Nothing is read from earlier scorings, so the
site always matches the predictions on disk.

    <out>/public/                  the site: the page, data/, audio/ (if `audio`), robots.txt, 404.html, _headers
    <out>/gate/functions/          the access gate that `deploy` uploads with a gated site; never for a public one
    <out>/build.json               what went in: runs, skipped folders, counts and sizes, no text

Nothing served may name a path on this machine: run notes are scrubbed, and the build fails if any written
file still holds one.
"""

import csv
import datetime as dt
import hashlib
import json
import re
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dataset.registry import RegistryError, load_registry, parse_registry
from hosted import public as viewer
from twasr.contract import ContractError, read_predictions
from twasr.drivers.runner import PREDICTIONS, RUN
from twasr.report import (
    REGISTRY,
    YOUTUBE_FRAMES,
    Run,
    build_payload,
    payload_warnings,
    read_registry,
    read_segments,
    write_site,
)
from twasr.report.findings import render_findings
from twasr.results import parse_scored, score_run

HERE = Path(__file__).parent
REPO = HERE.parent
GATE = HERE / "gate" / "functions" / "_middleware.js"
REVIEW = REPO / "dataset" / "review.tsv"
ICON = REPO / "assets" / "icon"
# The site's icon files, as the page names them (twasr.report.SITE_ICONS), and where each comes from.
ICONS = {"icon.svg": "icon-navy.svg", "icon-32.png": "icon-navy-32.png", "apple-touch-icon.png": "icon-navy-180.png"}
SOURCES = REPO / "dataset" / "sources.yaml"

# Sent with every response, private or public. The gate sends them too, on the responses it makes itself.
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline';"
    " connect-src 'self'; media-src 'self' blob:; img-src 'self' data:; base-uri 'none'; form-action 'self';"
    " frame-ancestors 'none'",
    "X-Robots-Tag": "noindex, nofollow, noarchive",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Strict-Transport-Security": "max-age=31536000",
}
# Pages adds `Access-Control-Allow-Origin: *` to every static file; detached, other sites' scripts cannot read
# the data. Fetching it directly still works: this is not access control.
DETACHED = ("Access-Control-Allow-Origin",)
ROBOTS = "User-agent: *\nDisallow: /\n"
ALLOW_ROBOTS = "User-agent: *\nAllow: /\n"  # a public site whose config turns `index` on
# What the path of a removed file serves. Pages keeps serving a file a later deployment no longer has from
# the cache of every data center that served it, for up to a week; a file at the path replaces it at once
# (hosted/README.md, Takedown).
PLACEHOLDER = b"{}\n"
# Pages answers an unknown path with index.html unless a 404.html exists; this one says only that.
NOT_FOUND = '<!DOCTYPE html>\n<meta charset="utf-8"><title>Not found</title>\n<p>Not found.\n'


LINKS = ("results", "repository", "dataset_url")
# An absolute path on a Unix or macOS machine, where a note names a file it was made from.
LOCAL_PATH = re.compile(r"(?<![\w.:/~-])/(?:mnt|home|Users|root|tmp|var|srv|opt|media|private)/[^\s,;)\]\"']*")


@dataclass(frozen=True)
class Config:
    project: str  # Cloudflare Pages project
    label: str
    dataset: Path
    runs: tuple[Path, ...]  # run folders, or folders of run folders
    out: Path
    findings: Path | None
    contact: str
    public: bool  # no access gate, and the page says it is public; the owner's decision, see hosted/README.md
    audio: bool  # serve each clip's audio; when false the page has no player and points to the gated dataset
    links: dict[str, str]  # results, repository, dataset: where the page sends readers
    sample_per_language: int | None  # the text of only this many clips per language; None for every clip
    publisher: str | None = None  # the name a public site shows as its publisher
    index: bool = False  # a public site lets search engines index it; off: noindex everywhere and robots.txt says no


def load_config(path: Path) -> Config:
    with path.open("rb") as file:
        raw = tomllib.load(file)

    def resolve(value: str) -> Path:
        candidate = Path(value).expanduser()
        return candidate if candidate.is_absolute() else REPO / candidate

    config = Config(
        project=raw["project"],
        label=raw["label"],
        dataset=resolve(raw["dataset"]),
        runs=tuple(resolve(value) for value in raw["runs"]),
        out=resolve(raw["out"]),
        findings=resolve(raw["findings"]) if raw.get("findings") else None,
        contact=raw["contact"],
        public=raw.get("public", False),
        audio=raw.get("audio", not raw.get("public", False)),
        links={key: raw[key] for key in LINKS if raw.get(key)},
        sample_per_language=raw.get("sample_per_language"),
        publisher=raw.get("publisher"),
        index=raw.get("index", False),
    )
    if config.index and not config.public:
        raise ContractError([f"{path}: only a public site can be indexed"])
    if config.public and config.audio:
        raise ContractError([f"{path}: a public site never serves audio (owner decision of 2026-12-26)"])
    if config.public and set(LINKS) - set(config.links):
        raise ContractError([f"{path}: a public site needs {', '.join(LINKS)}"])
    if config.public and not config.publisher:
        raise ContractError([f"{path}: a public site needs publisher, the name it shows"])
    if config.out.resolve().is_relative_to(REPO.resolve()):
        raise ContractError(
            [f"{path}: out {config.out} is inside the repository; the site holds audio and transcripts"]
        )
    return config


@dataclass(frozen=True)
class Found:
    runs: list[Path]
    skipped: list[str]


def discover(folders: tuple[Path, ...], dataset_ids: dict[str, set[str]]) -> Found:
    """Finished runs: a folder with run.json and predictions.jsonl, given directly or as a child of a listed
    folder (children whose name starts with _ or . are work folders and are skipped). A run is finished when,
    in every language it has any prediction in, it has a line for every clip of the dataset; a run still
    being written, or one over a sample, is skipped and reported."""
    runs, skipped = [], []
    for folder in folders:
        if not folder.is_dir():
            skipped.append(f"{folder}: no such folder")
            continue
        if (folder / RUN).exists():
            candidates = [folder]
        else:
            candidates = sorted(
                child for child in folder.iterdir() if child.is_dir() and not child.name.startswith(("_", "."))
            )
        for candidate in candidates:
            if not (candidate / RUN).exists() or not (candidate / PREDICTIONS).exists():
                skipped.append(f"{candidate}: no {RUN} and {PREDICTIONS}")
                continue
            try:
                ids = set(read_predictions(candidate / PREDICTIONS))
            except ContractError as exc:
                skipped.append(f"{candidate}: {'; '.join(exc.problems[:2])}")
                continue
            short = {
                language: len(expected - ids)
                for language, expected in dataset_ids.items()
                if expected & ids and expected - ids
            }
            outside = ids - set().union(*dataset_ids.values())
            if outside:
                skipped.append(f"{candidate}: {len(outside)} predictions for clips the dataset does not hold")
            elif not ids:
                skipped.append(f"{candidate}: no predictions")
            elif short:
                missing = ", ".join(f"{language} {count}" for language, count in short.items())
                skipped.append(f"{candidate}: not finished, clips without a prediction: {missing}")
            else:
                runs.append(candidate)
    return Found(runs, skipped)


def score(folders: list[Path], dataset: Path) -> tuple[list[Run], dict[str, dict[str, str]]]:
    """Each run scored with and without excluded segments, named by engine, and its raw outputs by hash."""
    runs, texts = [], {}
    for folder in folders:
        scores = parse_scored(score_run(folder, dataset))
        clips = parse_scored(score_run(folder, dataset, include_excluded=True))
        if scores.summary["predictions_sha256"] != clips.summary["predictions_sha256"]:
            raise ContractError([f"{folder}: predictions changed between two scorings; wait until the run finishes"])
        engine = (scores.summary["run"] or {}).get("engine") or folder.name
        runs.append(Run(engine, scores, clips))
        texts[scores.summary["predictions_sha256"]] = {
            clip_id: prediction.text
            for clip_id, prediction in read_predictions(folder / PREDICTIONS).items()
            if not prediction.error
        }
    taken: dict[str, int] = {}
    for run in runs:
        taken[run.name] = taken.get(run.name, 0) + 1
    for index, (run, folder) in enumerate(zip(runs, folders, strict=True)):
        if taken[run.name] > 1:
            runs[index] = Run(f"{run.name} ({folder.parent.name}/{folder.name})", run.scores, run.clips)
    return runs, texts


def read_sources(path: Path = SOURCES) -> dict[str, dict[str, Any]]:
    """Every registered source video: programme, broadcaster and link, from the one home of rights information."""
    return {
        source.video_id: {
            "url": source.url,
            "language": str(source.language),
            "reference_type": str(source.reference_type),
            "channel": source.channel,
            "programme": source.programme,
            "episode": source.episode,
            "published": source.publish_date.isoformat(),
            "rights_holder": source.rights_holder,
            "license": source.license,
            "terms_url": source.terms_url,
        }
        for source in load_registry(path).sources
    }


def withdraw_sources(text: str, videos: list[str], date: dt.date) -> tuple[str, list[str]]:
    """sources.yaml with `withdrawn: <date>` added to the records of `videos`, its minor version bumped when any
    changed (step 3 of the takedown procedure in dataset/README.md). The records stay, as the record of the
    takedown; the registry leaves them out of its sources, so the build withholds their clips. Returns the new
    text and the videos it withdrew; one already withdrawn, or not in the file, is left as it is."""
    withdrawn = []
    for video in videos:
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
            raise ContractError([f"{video}: not a YouTube video id"])
        record = re.search(rf"^  - video_id: {re.escape(video)}\n((?:(?!  - video_id:).*\n?)*)", text, re.M)
        if record and not re.search(r"^    withdrawn:", record[1], re.M):
            text = f"{text[: record.start(1)]}    withdrawn: {date.isoformat()}\n{text[record.start(1) :]}"
            withdrawn.append(video)
    if withdrawn:
        version = re.search(r'^version: "(\d+)\.(\d+)\.(\d+)"$', text, re.M)
        if not version:
            raise ContractError(["sources.yaml has no version line to bump"])
        text = f'{text[: version.start()]}version: "{version[1]}.{int(version[2]) + 1}.0"{text[version.end() :]}'
        try:
            registry = parse_registry(text)
        except RegistryError as exc:
            raise ContractError([f"sources.yaml would not parse after the takedown: {exc}"]) from None
        if not set(withdrawn) <= {source.video_id for source in registry.withdrawn}:
            raise ContractError(["sources.yaml: the registry does not read the new records as withdrawn"])
    return text, withdrawn


def read_evidence(path: Path = REVIEW) -> dict[str, tuple[str, str]]:
    """Clip id -> (flag, evidence) from dataset/review.tsv. The evidence column holds numbers, never text."""
    with path.open(encoding="utf-8", newline="") as file:
        return {row["id"]: (row["flag"], row["evidence"]) for row in csv.DictReader(file, delimiter="\t")}


SEED = "twasr-public-sample-1"


def sample_clips(clips: dict[str, list[Any]], per_language: int, seed: str = SEED) -> list[int]:
    """`per_language` scored clips of each language (all of them if it has fewer), drawn at random without
    looking at any run: each episode gets a share in proportion to its scored clips and at least one, and
    takes the clips that come first in an order set by a hash of the seed and the clip id. The same clips and
    seed always give the same sample. Returns indices into `clips`."""

    def key(text: str) -> str:
        return hashlib.sha256(f"{seed}:{text}".encode()).hexdigest()

    chosen = []
    for language in dict.fromkeys(clips["language"]):
        episodes: dict[str, list[int]] = {}
        for i, (found, video) in enumerate(zip(clips["language"], clips["block"], strict=True)):
            if found == language and clips["scored"][i]:
                episodes.setdefault(video, []).append(i)
        shares = _shares({video: len(rows) for video, rows in episodes.items()}, per_language, key)
        for video, rows in episodes.items():
            chosen += sorted(rows, key=lambda i: key(clips["id"][i]))[: shares[video]]
    return sorted(chosen)


def _shares(sizes: dict[str, int], n: int, key: Any) -> dict[str, int]:
    """n split over episodes in proportion to their sizes, each at least one, by largest remainder; ties go by
    the seeded hash of the episode."""
    total = sum(sizes.values())
    if total <= n:
        return dict(sizes)
    if len(sizes) >= n:  # too few clips for every episode: one each from the first n in seeded order
        return {video: int(k < n) for k, video in enumerate(sorted(sizes, key=key))}
    exact = {video: n * size / total for video, size in sizes.items()}
    shares = {video: min(sizes[video], max(1, int(exact[video]))) for video in sizes}
    order = sorted(sizes, key=lambda video: (int(exact[video]) - exact[video], key(video)))
    while sum(shares.values()) < n:
        for video in order:
            if shares[video] < sizes[video] and sum(shares.values()) < n:
                shares[video] += 1
    while sum(shares.values()) > n:  # the minimum of one gave small episodes more than their share
        video = max((v for v in shares if shares[v] > 1), key=lambda v: (shares[v] - exact[v], key(v)))
        shares[video] -= 1
    return shares


def keep_clips(payload: dict[str, Any], rows: list[int]) -> None:
    """Reduce the payload's per-clip columns, and every run's, to `rows`. Scores stay those of every clip."""
    payload["clips"] = {name: [column[i] for i in rows] for name, column in payload["clips"].items()}
    for run in payload["runs"]:
        run["clips"] = {
            name: None if column is None else [column[i] for i in rows] for name, column in run["clips"].items()
        }


def build(
    config: Config, *, sources_path: Path = SOURCES, review_path: Path = REVIEW, sample: int | None = None
) -> dict[str, Any]:
    """Write <out>/public, <out>/gate (gated sites only) and <out>/build.json. Returns build.json's content.
    With `sample`, the site holds the text of only that many clips per language (`sample_clips`)."""
    segments = read_segments(config.dataset)
    dataset_ids: dict[str, set[str]] = {}
    for segment in segments.values():
        dataset_ids.setdefault(segment.language, set()).add(segment.id)
    found = discover(config.runs, dataset_ids)
    if not found.runs:
        raise ContractError(["no finished run in " + ", ".join(map(str, config.runs)), *found.skipped])
    runs, texts = score(found.runs, config.dataset)
    models = read_registry(REGISTRY)
    sources = read_sources(sources_path)
    withheld = frozenset(segment.block for segment in segments.values()) - set(sources)
    reviews = read_evidence(review_path)
    evidence = {
        clip_id: found_evidence
        for clip_id, (flag, found_evidence) in reviews.items()
        if clip_id in segments and segments[clip_id].flag == flag
    }
    findings, finding_warnings = (
        render_findings(config.findings, runs, texts, models, segments, withheld) if config.findings else ([], [])
    )
    shown = {video: record for video, record in sources.items() if video not in withheld}
    extra = None
    if not config.public:
        channels: dict[str, list[str]] = {}
        for record in shown.values():
            channels.setdefault(record["rights_holder"], [])
            if record["channel"] not in channels[record["rights_holder"]]:
                channels[record["rights_holder"]].append(record["channel"])
        access = {"contact": config.contact, "rights_holders": sorted(channels), "channels": channels}
        extra = {"sources": shown, "findings": findings, "access": {**access, "links": config.links}}
    payload = build_payload(
        runs,
        segments,
        models,
        texts,
        config.out / "public",
        label=config.label,
        mode="public" if config.public else "hosted",
        evidence=evidence,
        withheld=withheld,
        extra=extra,
    )
    for run in payload["runs"]:
        if run["notes"]:
            run["notes"] = LOCAL_PATH.sub("[local path]", run["notes"])
    if sample is not None:
        total = len(payload["clips"]["id"])
        keep_clips(payload, sample_clips(payload["clips"], sample))
        payload["sample"] = {"per_language": sample, "clips": len(payload["clips"]["id"]), "of": total, "seed": SEED}
    files = None
    if config.public:
        if sample is None:
            raise ContractError(["a public site shows a sample of clips; set sample_per_language"])
        experiments = [run["experiment"] for run in payload["runs"]]
        files = viewer.site_files(payload, shown, config, repeats(runs, texts, experiments))
        outside = set(segments) - set(payload["clips"]["id"])
        problems = viewer.check(files, outside, {Path.home().name})
        if problems:
            raise ContractError(["the public site fails its checks; nothing was written:", *problems[:20]])
    marker = config.out / "build.json"
    if config.out.exists():
        if not marker.exists():
            raise ContractError([f"{config.out}: exists and was not written by this build; choose another out"])
        shutil.rmtree(config.out / "public", ignore_errors=True)
        shutil.rmtree(config.out / "gate", ignore_errors=True)
    public = config.out / "public"
    written = write_files(public, files) if files else write_site(payload, segments, public, audio=config.audio)
    (public / "robots.txt").write_text(ALLOW_ROBOTS if config.index else ROBOTS, encoding="utf-8")
    (public / "404.html").write_text(NOT_FOUND, encoding="utf-8")
    for name, source in ICONS.items():
        shutil.copyfile(ICON / source, public / name)
    for segment in segments.values():
        if segment.block in withheld:
            removed = [f"data/text/{segment.block}/{segment.id}.json", f"audio/{segment.block}/{segment.id}.flac"]
            for name in removed[: 2 if config.audio else 1]:
                (public / name).parent.mkdir(parents=True, exist_ok=True)
                (public / name).write_bytes(PLACEHOLDER)
    headers = dict(HEADERS)
    if not config.audio:
        headers["Content-Security-Policy"] += f"; {YOUTUBE_FRAMES}"
    if config.public:
        headers["Content-Security-Policy"] = viewer.CSP + "; frame-ancestors 'none'"
    if config.index:
        del headers["X-Robots-Tag"]
    rules = "".join(f"  {name}: {value}\n" for name, value in headers.items())
    rules += "".join(f"  ! {name}\n" for name in DETACHED)
    (public / "_headers").write_text(f"/*\n{rules}  Cache-Control: no-cache\n", encoding="utf-8")
    leaks = local_paths(public, config)
    if leaks:
        raise ContractError(["the site names paths on this machine; nothing was deployed:", *leaks[:10]])
    if not config.public:
        gate = config.out / "gate" / "functions" / "_middleware.js"
        gate.parent.mkdir(parents=True)
        shutil.copyfile(GATE, gate)
    report = {
        "label": config.label,
        "public": config.public,
        "audio": config.audio,
        "sample": payload.get("sample"),
        "dataset": str(config.dataset),
        "runs": [
            {
                "name": run.name,
                "folder": str(folder),
                "predictions_sha256": run.scores.summary["predictions_sha256"],
                "normaliser_version": run.scores.summary["normaliser_version"],
            }
            for run, folder in zip(runs, found.runs, strict=True)
        ],
        "skipped": found.skipped,
        "withheld_videos": sorted(withheld),
        "clips": len(payload["clips"]["id"]),
        "files": written["files"] + 3 + len(ICONS),
        "largest": max(
            (path.stat().st_size, str(path.relative_to(public))) for path in public.rglob("*") if path.is_file()
        ),
        "bytes": written["bytes"],
        "findings": [{"id": finding["id"], "holds": finding["holds"]} for finding in findings],
        "warnings": payload_warnings(payload) + finding_warnings,
    }
    marker.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def repeats(runs: list[Run], texts: dict[str, dict[str, str]], experiments: list[bool]) -> dict[str, str]:
    """For each experiment, the first run that is not one and wrote the same output on every clip of the benchmark,
    so the page can say the two are the same."""
    found = {}
    for run, experiment in zip(runs, experiments, strict=True):
        output = texts[run.scores.summary["predictions_sha256"]]
        for other, other_experiment in zip(runs, experiments, strict=True):
            same = texts[other.scores.summary["predictions_sha256"]] == output
            if experiment and not other_experiment and same:
                found[run.name] = other.name
                break
    return found


def write_files(site: Path, files: dict[str, bytes]) -> dict[str, int]:
    for name, content in files.items():
        (site / name).parent.mkdir(parents=True, exist_ok=True)
        (site / name).write_bytes(content)
    return {"files": len(files), "bytes": sum(map(len, files.values()))}


def local_paths(site: Path, config: Config) -> list[str]:
    """Each file of `site` that names the repository, the home folder, the config's folders, or any other absolute
    path under a Unix or macOS root, with what it names."""
    named = {str(path) for path in (REPO.resolve(), Path.home(), config.dataset, config.out, *config.runs)}
    found = []
    for path in sorted(site.rglob("*")):
        if not path.is_file() or path.suffix in (".flac", ".png"):
            continue
        text = path.read_text(encoding="utf-8")
        hits = sorted({name for name in named if name in text} | set(LOCAL_PATH.findall(text)))
        found += [f"{path.relative_to(site)}: {hit}" for hit in hits]
    return found
