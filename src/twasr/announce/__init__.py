"""`twasr announce`: a readable results page, in the form of a model-launch post, built from scored runs.

The numbers come from the same code as `twasr report --shareable`: runs are loaded with
`twasr.report.load_runs` and summarised with `build_payload(..., mode="shareable")`. What the page says
comes from a copy file (docs/announce.md); with none, a generic page is built. This command never
reads predictions, and the renderer refuses any payload that is not the shareable one, so the page
holds scores and counts only: no clip id, caption, model output or local path.
"""

import json
import re
import tomllib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from twasr.announce.board import Board, Entry, Score
from twasr.announce.card import image_name, page_name
from twasr.announce.copy import Copy, load_copy
from twasr.announce.icon import TOUCH, load_icons
from twasr.announce.marks import MARKS
from twasr.announce.render import ALLOW_ALL, HEADERS, NOT_FOUND, ROBOTS_TXT, Options, Renderer, headers
from twasr.contract import ContractError, read_bytes
from twasr.report import REGISTRY, build_payload, load_runs, read_registry, read_segments
from twasr.results import SUMMARY

DEFAULT_COPY = Path("docs/announce/preview.toml")
GENERIC_COPY = Path(__file__).parent / "generic.toml"
EXPERIMENT = "Experiment, not the reference recipe"
SPEED_FORMAT = "twasr-speed-1"
UNKNOWN = "unknown"
TAIWAN = timezone(timedelta(hours=8))  # episode dates are Taiwan calendar dates


@dataclass(frozen=True)
class Announcement:
    html: str
    runs: int
    warnings: tuple[str, ...]
    beside: dict[str, str | bytes] = field(default_factory=dict)  # files written beside the page, by name
    card: str = ""  # the name of the link-preview card's page among them; render it to the PNG og:image names


def build_announcement(
    results: list[Path],
    dataset: Path,
    *,
    copy: Path | None,
    label: str | None = None,
    explorer_href: str | None = None,
    registry: Path | None = REGISTRY,
    speed: list[Path] = (),
    draft: bool = False,
    marks: Path = MARKS,
    url: str | None = None,
    index: bool = False,
    canonical: str | None = None,
) -> Announcement:
    """The page, and the files that go beside it: the touch icon, the robots header file, the card's page, the
    page for an unknown path (404.html) and, only for a page that may be indexed, a robots.txt that allows all.

    Search engines are told not to index the page (a robots meta tag and an X-Robots-Tag header in _headers) unless
    `index`, which only the page at its final address may set, so it needs `url`. `canonical` is for a rehearsal
    served at `url` of a page whose final address is known: the canonical link names it, and the link-preview tags
    keep `url`, where the card is."""
    for option, address in (("--url", url), ("--canonical", canonical)):
        if address is not None and not re.fullmatch(r"https://[^\s\"'<>]+", address):
            raise ContractError([f"{option} {address!r}: the page's address must be an https:// address"])
    if canonical is not None and url is None:
        raise ContractError(["--canonical needs --url, the address this build is served at"])
    if index and url is None:
        raise ContractError(["--index needs --url: only the page at its final address may be indexed"])
    payload, board, parsed = load_board(results, dataset, copy=copy, label=label, registry=registry, speed=speed)
    options = Options(explorer_href, draft, any(entry.speed for entry in board.entries), marks, url, index, canonical)
    html, card, missing = render(payload, board, parsed, options)
    name = page_name(board.generated)
    beside = {TOUCH: load_icons().touch, HEADERS: headers(index, image_name(board.generated)), name: card}
    beside[NOT_FOUND] = missing
    if index:  # a real robots.txt, which allows everything; a page that is not indexed has none
        beside[ROBOTS_TXT] = ALLOW_ALL
    return Announcement(html, len(board.entries), (*parsed.warnings, *board.warnings), beside, name)


def load_board(
    results: list[Path],
    dataset: Path,
    *,
    copy: Path | None,
    label: str | None = None,
    registry: Path | None = REGISTRY,
    speed: list[Path] = (),
) -> tuple[dict[str, Any], Board, Copy]:
    """The shareable payload, the Board every number on the page and its card comes from, and the parsed copy."""
    if registry is not None and not registry.is_dir():
        raise ContractError([f"{registry}: no such registry folder"])
    extras = _registry_extras(registry) if registry else {}
    parsed = load_copy(copy or GENERIC_COPY, set(extras) if registry else None)
    runs = load_runs(results)
    segments = read_segments(dataset)
    models = read_registry(registry) if registry else {}
    payload = build_payload(runs, segments, models, {}, Path("."), label=label, mode="shareable")
    hours = defaultdict(float)
    scored = {row.id for run in runs for row in run.scores.results.utterances if row.id in segments}
    for clip_id in scored:
        hours[segments[clip_id].language] += segments[clip_id].duration or 0.0
    board = make_board(payload, extras, parsed, dict(hours), _read_speed(speed), _videos(dataset))
    durations = [segments[clip_id].duration for clip_id in scored]
    if durations and None not in durations:
        board.clip_seconds = (min(durations), max(durations))
    board.dataset_versions = _dataset_versions(results)
    return payload, board, parsed


def render(payload: dict[str, Any], board: Board, copy: Copy, options: Options) -> tuple[str, str, str]:
    """The page, its link-preview card and its page for an unknown path. Refuses a payload that could carry
    transcripts."""
    if payload.get("mode") != "shareable" or "clips" in payload:
        raise ContractError(["twasr announce renders only a shareable payload: scores and counts, no clips or text"])
    renderer = Renderer(copy, board, options)
    return renderer.page(), renderer.card(), renderer.not_found()


def make_board(
    payload: dict[str, Any],
    extras: dict[str, dict[str, Any]],
    copy: Copy,
    hours: dict[str, float],
    speed: dict[str, dict[str, Any]],
    videos: dict[str, dict[str, str]] | None = None,
) -> Board:
    """One Entry per run, with its score in every language it was scored on comparably.

    `videos` maps an episode (its source video) to the channel the dataset metadata names."""
    entries = []
    warnings = []
    for index, run in enumerate(payload["runs"]):
        extra = extras.get(run.get("engine") or "") or extras.get(run.get("model_id") or "") or {}
        if run["support"] is None:
            warnings.append(f"{run['name']}: not in the model registry, so it is treated as claiming every language")
        scores = {}
        episodes = {}
        for row in run["languages"]:
            code = row["language"]
            if row["error_rate"] is None:
                continue
            if not row["comparable"]:
                warnings.append(f"{run['name']}: {code} was scored on other data or another normaliser; left out")
                continue
            if not row["dataset_ok"]:
                warnings.append(f"{run['name']}: {code} was scored on references --dataset does not hold")
            if code in scores:
                raise ContractError([f"{run['name']}: {code} was scored twice, with two reference types"])
            claim = ((run["support"] or {}).get(code) or {}).get("support") or (
                "supported" if run["support"] is None else "unsupported"
            )
            scores[code] = Score(
                rate=row["error_rate"],
                ci=tuple(row["ci95"]) if row["ci95"] else None,
                metric=row["metric"],
                claim=claim,
                sent=extra.get("model_language", {}).get(code),
                traditional=row.get("traditional_chars"),
                simplified=row.get("simplified_chars"),
            )
            tallies = (row.get("anatomy") or {}).get("episodes") or {}
            episodes[code] = {episode: (tally[0], tally[1]) for episode, tally in tallies.items()}
        known, problems = provenance(run, extra.get("record") or {})
        warnings += [f"{run['name']}: {problem}" for problem in problems]
        model = copy.models.get(run["name"], {})
        if copy.models and run["name"] not in copy.models:
            warnings.append(f"{run['name']}: no [models] entry in the copy file, so it is shown by its run name")
        entries.append(
            Entry(
                index=index,
                name=run["name"],
                label=model.get("label", run["name"]),
                maker=model.get("maker"),
                model_id=run.get("model_id"),
                access=run.get("access") or extra.get("access"),
                experiment=extra.get("experiment", False),
                mismatch=extra.get("mismatch"),
                contamination=run.get("contamination"),
                scores=scores,
                speed=speed.pop(run.get("engine") or run["name"], None) if run.get("access") != "api" else None,
                episodes=episodes,
                released=known["released"],
                released_about=known["released_about"],
                revision_date=known["revision_date"],
                source_url=known["source_url"],
                date=str(run["date"])[:10] if run.get("date") else None,
                license=(extra.get("record") or {}).get("license"),
            )
        )
    warnings += [f"{name}: a speed record for a run that is not here, or an API run; left out" for name in speed]
    pairs = {}
    for pair in payload["pairs"]:
        for row in pair["rows"]:
            pairs[pair["a"], pair["b"], row["language"]] = (row["difference"], row["ci95"] and tuple(row["ci95"]))
    data = {}
    published: dict[str, dict[str, str | None]] = {}
    programme_of: dict[str, dict[str, str]] = {}
    clips_by: dict[str, dict[str, Counter]] = defaultdict(lambda: {"programme": Counter(), "channel": Counter()})
    channels: Counter = Counter()
    for group in payload["groups"]:
        code = group["language"]
        for episode in group["episodes"]:
            video = (videos or {}).get(episode["id"], {})
            for kind, name in (("programme", episode.get("programme")), ("channel", video.get("channel"))):
                if name:
                    clips_by[code][kind][name] += episode["clips"]
            if video.get("channel"):
                channels[video["channel"]] += episode["clips"]
        published.setdefault(code, {}).update(
            {episode["id"]: episode.get("published") for episode in group["episodes"]}
        )
        programme_of.setdefault(code, {}).update(
            {episode["id"]: episode["programme"] for episode in group["episodes"] if episode.get("programme")}
        )
        clips, episodes, _ = data.get(code, (0, 0, 0.0))
        data[code] = (
            clips + sum(e["clips"] for e in group["episodes"]),
            episodes + len(group["episodes"]),
            hours.get(code, 0.0) / 3600,
        )
    board = Board(
        tuple(entries),
        pairs,
        data,
        payload["normaliser_version"],
        payload["generated"],
        payload["label"],
        published=published,
        sources={
            code: tuple(tuple(sorted(counts, key=lambda name: (-counts[name], name))) for counts in kinds.values())
            for code, kinds in clips_by.items()
        },
        channels=tuple(sorted(channels, key=lambda name: (-channels[name], name))),
        programme_of=programme_of,
    )
    for warning in warnings:
        board.warn(warning)
    return board


def _videos(dataset: Path) -> dict[str, dict[str, str]]:
    """Source video -> its channel, as the dataset metadata names it; nothing else is kept."""
    videos: dict[str, dict[str, str]] = {}
    for path in sorted(dataset.glob("*/metadata.jsonl")):
        with path.open(encoding="utf-8") as file:
            for line in file:
                if line.strip():
                    record = json.loads(line)
                    if record.get("source_video_id"):
                        keep = {"channel": record["channel"]} if record.get("channel") else {}
                        videos.setdefault(record["source_video_id"], {}).update(keep)
    return videos


def _dataset_versions(results: list[Path]) -> dict[str | None, tuple[str, ...]]:
    """Dataset version -> the runs scored on it, from every summary given, both scorings of a run included:
    load_runs keeps only one of two scorings that hold the same clips. None for a summary that records none."""
    versions: dict[str | None, dict[str, None]] = defaultdict(dict)
    for path in results:
        summary = json.loads(read_bytes(path / SUMMARY))  # load_runs has checked it against the schema
        versions[summary["dataset"]["version"]][(summary["run"] or {}).get("engine") or path.name] = None
    return {version: tuple(names) for version, names in versions.items()}


def _registry_extras(directory: Path) -> dict[str, dict[str, Any]]:
    """What the payload lacks from each registry entry: language codes sent, access, whether it is an experiment."""
    extras: dict[str, dict[str, Any]] = {}
    for path in sorted(directory.glob("*.toml")):
        with path.open("rb") as file:
            record = tomllib.load(file)
        entry = {
            "model_language": {
                code: value.get("model_language") for code, value in record.get("languages", {}).items()
            },
            "access": record.get("access"),
            "experiment": str((record.get("caveats") or [""])[0]).startswith(EXPERIMENT),
            "mismatch": (record.get("domain_mismatch") or {}).get("basis"),
        }
        entry["record"] = record
        extras[record.get("name", path.stem)] = entry
        extras.setdefault(record.get("model_id", ""), entry)
    extras.pop("", None)
    return extras


def provenance(run: dict[str, Any], record: dict[str, Any]) -> tuple[dict[str, str | None], list[str]]:
    """A model's release date, pinned-revision date and source page; None when unknown, absent or invalid.

    The only code that knows where these live: the payload run's `provenance` when the payload carries
    one, else the registry entry's [provenance] table, with `released` (YYYY-MM-DD, YYYY-MM or
    "unknown"), `revision_date` (a UTC timestamp, open weights only) and `source_url`. When the names
    change, change this function only. A value that does not parse is dropped with a problem, never guessed.
    The revision date is returned as the calendar date in UTC+8, the date an episode's publication is
    compared with.
    """
    table = run["provenance"] if "provenance" in run else record.get("provenance")
    table = table or {}
    known: dict[str, str | None] = {"released": None, "released_about": None, "revision_date": None, "source_url": None}
    problems = []
    released = table.get("released")
    if released is not None and released != UNKNOWN:
        text = released.isoformat() if isinstance(released, date) and not isinstance(released, datetime) else released
        if isinstance(text, str) and _calendar(text):
            known["released"] = text
        else:
            problems.append(f"provenance released {released!r} is not YYYY-MM-DD, YYYY-MM or unknown; shown as —")
    about = table.get("released_about")  # an estimate of the month, for a model whose maker states no date
    if known["released"] is None and isinstance(about, str) and re.fullmatch(r"\d{4}-\d{2}", about):
        known["released_about"] = about
    revision = table.get("revision_date")
    if revision is not None and revision != UNKNOWN:
        moment = revision
        if isinstance(revision, str):
            try:
                moment = datetime.fromisoformat(revision.replace("Z", "+00:00"))
            except ValueError:
                moment = None
        if isinstance(moment, datetime) and moment.tzinfo is not None:
            known["revision_date"] = moment.astimezone(TAIWAN).date().isoformat()
        else:
            problems.append(f"provenance revision_date {revision!r} is not a UTC timestamp; left out")
    url = table.get("source_url")
    if url is not None:
        if isinstance(url, str) and url.startswith("https://") and not re.search(r"[\s\"'<>]", url):
            known["source_url"] = url
        else:
            problems.append(f"provenance source_url {url!r} is not an https:// URL; the name is not linked")
    return known, problems


def _calendar(text: str) -> bool:
    """YYYY-MM-DD or YYYY-MM, and a real date."""
    if re.fullmatch(r"\d{4}-\d{2}", text):
        text += "-01"
    elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _read_speed(paths: list[Path]) -> dict[str, dict[str, Any]]:
    """Engine name -> RTFx, batch size and device, from speed.public.json files (format twasr-speed-1)."""
    found = {}
    for path in paths:
        try:
            record = json.loads(read_bytes(path))
        except ValueError as exc:
            raise ContractError([f"{path}: not readable JSON ({exc})"]) from None
        try:
            if record["format"] != SPEED_FORMAT:
                raise ContractError([f"{path}: format {record['format']!r}, expected {SPEED_FORMAT}"])
            found[record["run"]["engine"]] = {
                "rtfx": float(record["rtfx"]),
                "batch_size": record["setup"]["batch_size"],
                "device": record["setup"]["device"],
                "measured_by": record.get("measured_by"),
            }
        except (KeyError, TypeError) as exc:
            raise ContractError([f"{path}: not a {SPEED_FORMAT} record ({exc} missing)"]) from None
    return found
