"""Draw the new episodes of a dataset version from a survey of the broadcasters' channels, before any model runs.

    uv run python -m dataset.select draw --survey S --out W/select     # offline: the order of every programme
    uv run python -m dataset.select walk --out W/select                # fetch captions in that order until filled
    uv run python -m dataset.select records --out W/select > add.yaml  # sources.yaml records of the accepted videos

The draw is a function of the survey listings, dataset/selection/programmes-<version>.yaml, sources.yaml and
the seed, so anyone with the same listings gets the same order. Nothing in it reads a model output.

Rules, in the order they apply:

- A programme of each language keeps its 0.3.0 episodes. New programmes are chosen per language: first one
  for each genre the language lacks, in seeded order, then seeded at random from the rest, until it has
  NEW_PROGRAMMES new ones. A programme qualifies with at least MIN_POOL eligible episodes.
- New episodes fill each language to TARGET_EPISODES broadcast episodes: each goes to the chosen programme
  with the fewest, ties broken by a seeded hash.
- Within a programme, episodes are taken month by month in seeded order, one month after another, and within
  a month by a seeded hash of the video id. One video per broadcast episode.
- A video is excluded when it is already used (sources.yaml, its git history, or the given data directory),
  repeats an episode already used or drawn, has a title marking a trailer, highlight or compilation, is
  shorter than MIN_DURATION_S, is or was live, is not public, or has no manual caption track in the
  programme's language. Uploads before EARLIEST are used only when a language cannot fill otherwise.
- A new programme is left out when the survey probed at least YIELD_AFTER // 2 of its eligible episodes and
  fewer than YIELD_MIN in YIELD_AFTER of them carry a manual caption track; the walk applies the same rule to
  the videos it fetches, and replaces such a programme by the next one the choice rule gives.
- The walk fetches each drawn video's manual captions and also excludes it when the captions overlap a used
  or accepted video (dataset/overlap.py), are written in Taigi or Hakka characters where a Mandarin
  rendering is expected (or are not in the expected script), or hold less than MIN_CAPTIONED_MS of speech
  in the episode's window. It accepts each programme's quota and RESERVES more.
- A video whose captions span more than WINDOW_MS is cut to a window of that length at a seeded offset,
  written into its record as two exclude spans with the reason episode_cap.
- After the build, a drawn video is replaced when dataset.timing proposes a correction for its captions;
  when at least 5 of its timing windows are measured and every one is 250 ms or more off, with no single
  timing (the case no correction fixes); or when fewer than half (MIN_IN_LANGUAGE) of its window's clips are
  in the programme's language, that is, not flagged language_mismatch by dataset.flag. These checks run on
  the built segments, so the walk cannot apply them. selection/<version>/replacements.tsv lists these videos
  and why; the walk, given that file with --rejected, logs each with its reason and takes the next video in
  draw order. `python -m dataset.select language --data D` lists the videos under the language rule.
- A new English video is also replaced when its manual track departs from YouTube's automatic English track by
  more than MAX_CAPTION_WER inside its window (`python -m dataset.select fidelity --data D`): its captions are
  not a verbatim reference. A reserve is measured the same way before it takes the place (pass the candidate
  registry with --registry).
"""

import argparse
import contextlib
import csv
import datetime as dt
import hashlib
import json
import random
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from dataset import overlap
from dataset.captions import clean_cues, parse_vtt
from dataset.flag import HAKKA_MARKS, SHARED_MARKS, TAIGI_MARKS
from dataset.registry import REGISTRY_PATH, Language, load_registry

SELECTION = Path(__file__).parent / "selection"
TARGET_EPISODES = 20
NEW_PROGRAMMES = 2
RESERVES = 2
MIN_POOL = 7  # up to 5 drawn episodes and 2 reserves
MIN_DURATION_S = 360
EARLIEST = dt.date(2026, 1, 1)
WINDOW_MS = 12 * 60_000
YIELD_AFTER, YIELD_MIN = 10, 3  # a new programme with fewer acceptances among its first fetches is replaced
MIN_CAPTIONED_MS = 5 * 60_000
DIALECT_SHARE = 0.01  # dialect characters per Han character above which captions are not a Mandarin rendering
MIN_IN_LANGUAGE = 0.5  # share of a video's clips that must be in the programme's language after flagging
MAX_CAPTION_WER = 0.15  # a new English video's manual track against YouTube's automatic one, inside its window
LANGUAGE_ORDER = ("en", "hak-TW", "nan-TW", "zh-TW")  # the owner's priority
EXCLUDED_TITLE = re.compile(
    r"精華|預告|搶先看|花絮|合輯|懶人包|(?i:#shorts|\bshorts?\b|highlights?|trailer|teaser|compilation|recap)"
)
DATE_IN_TITLE = (
    (re.compile(r"(20\d\d)[./-](\d{1,2})[./-](\d{1,2})"), (1, 2, 3)),
    (re.compile(r"(?<!\d)(20\d\d)(\d\d)(\d\d)(?!\d)"), (1, 2, 3)),
    (re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(20\d\d)"), (3, 1, 2)),
)
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
MONTH_DATE = re.compile(r"(?i)\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2}),?\s+(20\d\d)")


def h(*parts: object) -> str:
    return hashlib.sha256(":".join(map(str, parts)).encode()).hexdigest()


@dataclass(frozen=True)
class Programme:
    language: str
    name: str
    status: str
    genre: str
    prefix: str
    rights_from: str
    channels: tuple[str, ...] = ()
    playlists: tuple[str, ...] = ()
    title: re.Pattern | None = None
    episode: re.Pattern | None = None


@dataclass
class Video:
    video_id: str
    title: str
    duration: float | None
    upload: dt.date | None
    probe: dict | None = None
    sources: set = field(default_factory=set)


def load_programmes(path: Path) -> list[Programme]:
    out = []
    for language, items in yaml.safe_load(path.read_text(encoding="utf-8")).items():
        for p in items:
            out.append(
                Programme(
                    language,
                    p["name"],
                    p["status"],
                    p["genre"],
                    p["prefix"],
                    p["rights_from"],
                    tuple(p.get("channels") or ()),
                    tuple(p.get("playlists") or ()),
                    re.compile(p["title"]) if p.get("title") else None,
                    re.compile(p["episode"]) if p.get("episode") else None,
                )
            )
    return out


def load_survey(survey: Path) -> tuple[dict[str, Video], dict[str, list[str]]]:
    """Every listed video, and the video ids of each channel or playlist listing."""
    videos: dict[str, Video] = {}
    lists: dict[str, list[str]] = {}

    def add(entry: dict, listing: str) -> None:
        vid = entry.get("id")
        if not vid or entry.get("_type") == "playlist" or len(vid) != 11:
            return
        ts = entry.get("timestamp") or entry.get("release_timestamp")
        upload = dt.datetime.fromtimestamp(ts, dt.UTC).date() if ts else None
        v = videos.setdefault(vid, Video(vid, entry.get("title") or "", entry.get("duration"), upload))
        v.duration = v.duration or entry.get("duration")
        v.upload = v.upload or upload
        v.title = v.title or entry.get("title") or ""
        v.sources.add(listing)
        lists.setdefault(listing, []).append(vid)

    for path in sorted((survey / "flat").glob("UC*.json")) + sorted((survey / "playlists").glob("PL*.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        for entry in d.get("entries") or []:
            add(entry, path.stem)
    for path in sorted((survey / "probe").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            v = videos.get(row.get("id"))
            if v is None:
                continue
            v.probe = row
            if (d := str(row.get("upload_date") or "")).isdigit() and len(d) == 8:
                v.upload = dt.date(int(d[:4]), int(d[4:6]), int(d[6:]))
            if str(row.get("duration") or "").replace(".", "").isdigit():
                v.duration = float(row["duration"])
    return videos, lists


def episode_key(p: Programme, title: str, upload: dt.date | None, video_id: str, exact: bool) -> str:
    """The broadcast a video carries: its episode number, else a date in its title, else its upload date when
    that is exact. A flat channel listing gives only an approximate date ("3 months ago"), so such a video is
    keyed by its id here and by its exact upload date once the walk has fetched it."""
    if p.episode and (m := p.episode.search(title)):
        return str(int(m.group(1)))
    for pattern, (y, mo, d) in DATE_IN_TITLE:
        if m := pattern.search(title):
            try:
                return dt.date(int(m.group(y)), int(m.group(mo)), int(m.group(d))).isoformat()
            except ValueError:
                pass
    if m := MONTH_DATE.search(title):
        try:
            return dt.date(int(m.group(3)), MONTHS[m.group(1).lower()[:3]], int(m.group(2))).isoformat()
        except ValueError:
            pass
    return upload.isoformat() if upload and exact else f"video:{video_id}"


def used_ids(registry_path: Path, data_dirs: list[Path]) -> set[str]:
    ids = {s.video_id for s in load_registry(registry_path).sources}
    ids |= {s.video_id for s in load_registry(registry_path).withdrawn}
    log = subprocess.run(  # every video sources.yaml has listed on main, so a withdrawn one is never drawn again
        ["git", "log", "main", "-p", "--", "dataset/sources.yaml"],
        capture_output=True,
        text=True,
        cwd=Path(__file__).parent.parent,
    ).stdout
    ids |= set(re.findall(r"video_id:\s*([A-Za-z0-9_-]{11})", log))
    for d in data_dirs:
        for meta in d.glob("*/metadata.jsonl"):
            ids |= {
                json.loads(x)["source_video_id"] for x in meta.read_text(encoding="utf-8").splitlines() if x.strip()
            }
    return ids


def probe_exclusion(v: Video, prefix: str) -> str | None:
    p = v.probe
    if p is None:
        return None
    if (
        str(p.get("live_status")) in ("is_live", "is_upcoming", "post_live", "was_live")
        or str(p.get("was_live")) == "True"
    ):
        return "live"
    if p.get("availability") not in (None, "None", "public"):
        return "not_public"
    tracks = p.get("subtitles")
    tracks = tracks if isinstance(tracks, list) else re.findall(r"'([^']+)'", str(tracks))
    if not any(t.split("-")[0] == prefix for t in tracks):
        return "no_manual_track"
    return None


def choose(new: list[Programme], have: set[str], seed: str, language: str, n: int) -> list[Programme]:
    """Up to n of the new programmes: one for each genre missing from `have`, in seeded order, then seeded at
    random from the rest."""
    chosen = []
    for g in sorted({p.genre for p in new} - have, key=lambda g: h(seed, language, "genre", g)):
        options = sorted((p for p in new if p.genre == g), key=lambda p: h(seed, p.name))
        if len(chosen) < n:
            chosen.append(options[0])
    rest = sorted((p for p in new if p not in chosen), key=lambda p: h(seed, p.name))
    return chosen + rest[: n - len(chosen)]


def draw(args) -> int:
    seed = args.seed
    registry = load_registry(args.registry)
    programmes = load_programmes(args.programmes)
    videos, lists = load_survey(args.survey)
    used = used_ids(args.registry, args.data)
    old_keys = defaultdict(set)  # programme -> broadcast keys already in the dataset
    old_counts = Counter()
    for s in registry.sources:
        key = s.episode if s.episode is not None else s.publish_date.isoformat()
        if key not in old_keys[s.programme]:
            old_keys[s.programme].add(key)
            if not any(p.name == s.programme and p.status == "closed" for p in programmes):
                old_counts[s.programme] += 1

    rows, pools = [], {}
    for p in programmes:
        if p.status == "closed":
            continue
        members = [vid for listing in p.channels + p.playlists for vid in lists.get(listing, [])]
        seen, pool, older = set(old_keys[p.name]), [], []
        candidates = []
        for vid in dict.fromkeys(members):
            v = videos[vid]
            if p.title and not p.title.search(v.title) and not (v.probe and p.title.search(str(v.probe.get("title")))):
                continue
            title = str(v.probe.get("title")) if v.probe else v.title
            candidates.append((v, title))
        month_of = lambda v: v.upload.strftime("%Y-%m") if v.upload else "unknown"  # noqa: E731
        by_month = defaultdict(list)
        for v, title in candidates:
            by_month[month_of(v)].append((v, title))
        months = sorted(by_month, key=lambda m: h(seed, p.name, m))
        for m in months:
            by_month[m].sort(key=lambda vt: h(seed, vt[0].video_id))
        ordered = []
        while any(by_month[m] for m in months):
            for m in months:
                if by_month[m]:
                    ordered.append(by_month[m].pop(0))
        probed = tracked = 0
        for rank, (v, title) in enumerate(ordered):
            key = episode_key(p, title, v.upload, v.video_id, bool(v.probe and v.probe.get("upload_date")))
            reason = None
            if v.video_id in used:
                reason = "already_used"
            elif EXCLUDED_TITLE.search(title):
                reason = "title_marks_excerpt"
            elif v.duration is not None and v.duration < MIN_DURATION_S:
                reason = "too_short"
            elif key in seen:
                reason = "episode_already_used_or_drawn"
            elif r := probe_exclusion(v, p.prefix):
                reason = r
            if v.probe and reason in (None, "no_manual_track"):
                probed += 1
                tracked += reason is None
            if reason is None:
                seen.add(key)
                (pool if v.upload and v.upload >= EARLIEST else older).append(v.video_id)
            rows.append(
                {
                    "language": p.language,
                    "programme": p.name,
                    "rank": rank,
                    "video_id": v.video_id,
                    "upload_date": v.upload.isoformat() if v.upload else "",
                    "duration_s": int(v.duration) if v.duration else "",
                    "episode": key,
                    "probed": "yes" if v.probe else "no",
                    "draw": reason or ("pool" if v.upload and v.upload >= EARLIEST else "older_pool"),
                }
            )
        low = probed >= YIELD_AFTER // 2 and tracked < probed * YIELD_MIN / YIELD_AFTER
        pools[p.name] = {"pool": [] if low else pool, "older": [] if low else older, "survey": (tracked, probed)}

    plan = {"seed": seed, "languages": {}}
    for language in LANGUAGE_ORDER:
        mine = [p for p in programmes if p.language == language and p.status != "closed"]
        existing = [p for p in mine if p.status == "existing"]
        new = [p for p in mine if p.status == "new" and len(pools[p.name]["pool"]) >= MIN_POOL]
        chosen = choose(new, {p.genre for p in existing}, seed, language, NEW_PROGRAMMES)
        counts = {p.name: old_counts[p.name] for p in existing + chosen}
        quota = Counter()
        open_ = [p.name for p in existing + chosen if pools[p.name]["pool"]]
        while sum(counts.values()) < TARGET_EPISODES and open_:
            name = min(open_, key=lambda n: (counts[n], h(seed, language, n)))
            counts[name] += 1
            quota[name] += 1
            if quota[name] >= len(pools[name]["pool"]):
                open_.remove(name)
        plan["languages"][language] = {
            "existing": {p.name: old_counts[p.name] for p in existing},
            "chosen_new": [p.name for p in chosen],
            "eligible_new": {p.name: len(pools[p.name]["pool"]) for p in mine if p.status == "new"},
            "survey_tracked_of_probed": {p.name: pools[p.name]["survey"] for p in mine},
            "quota": dict(quota),
            "target": TARGET_EPISODES,
        }
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "draw.tsv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    (args.out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for language, p in plan["languages"].items():
        print(f"{language}: existing {p['existing']} new {p['chosen_new']} quota {p['quota']}")
    return 0


# ---- walk: fetch captions in draw order ----


class Blocked(RuntimeError):
    pass


def _ydl():
    import deno
    import yt_dlp

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "js_runtimes": {"deno": {"path": deno.find_deno_bin()}},
    }
    return yt_dlp.YoutubeDL(opts)


def choose_track(subtitles: dict, prefix: str) -> str | None:
    tracks = [t for t in subtitles if t.split("-")[0] == prefix]
    order = {"zh": ("zh-TW", "zh-Hant", "zh", "zh-HK", "zh-Hans", "zh-CN"), "en": ("en", "en-US", "en-GB")}[prefix]
    for t in order:
        if t in tracks:
            return t
    return sorted(tracks)[0] if tracks else None


def fetch(video_id: str, prefix: str, cache: Path) -> dict:
    """Metadata and the manual caption track of one video, cached on disk. One page request and one caption
    request; raises Blocked on a rate limit or a sign-in wall."""
    import yt_dlp

    vdir = cache / video_id
    meta = vdir / "info.json"
    if meta.exists():
        return json.loads(meta.read_text(encoding="utf-8"))
    vdir.mkdir(parents=True, exist_ok=True)
    try:
        with _ydl() as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
            subs = info.get("subtitles") or {}
            track = choose_track(subs, prefix)
            if track:
                url = next((s["url"] for s in subs[track] if s.get("ext") == "vtt"), None)
                if url:
                    (vdir / f"subtitles.{track}.vtt").write_bytes(ydl.urlopen(url).read())
    except yt_dlp.utils.DownloadError as e:
        text = str(e)
        if re.search(r"(?i)sign in to confirm|429|too many requests|rate.?limit", text):
            raise Blocked(text) from e
        record = {"error": text[:300]}
        meta.write_text(json.dumps(record) + "\n", encoding="utf-8")
        return record
    keys = (
        "upload_date",
        "duration",
        "live_status",
        "was_live",
        "availability",
        "channel",
        "channel_id",
        "media_type",
        "language",
    )
    record = {k: info.get(k) for k in keys} | {"manual_tracks": sorted(subs), "track": track}
    meta.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    return record


def window(video_id: str, cues, seed: str) -> tuple[int, int] | None:
    kept = [c for c in cues if c.drop is None]
    if not kept:
        return None
    first, last = kept[0].start_ms, kept[-1].end_ms
    if last - first <= WINDOW_MS:
        return None
    u = int(h(seed, "window", video_id)[:8], 16) / 16**8
    start = first + int(u * (last - first - WINDOW_MS))
    return start, start + WINDOW_MS


def caption_problem(language: str, cues) -> str | None:
    text = "".join(c.text for c in cues if c.drop is None)
    han = [ch for ch in text if "\u3400" <= ch <= "\u9fff"]
    letters = sum(ch.isascii() and ch.isalpha() for ch in text)
    if language == "en":
        return None if letters >= 0.9 * (letters + len(han)) and letters else "captions_not_english"
    if len(han) < 0.8 * (letters + len(han)) or not han:
        return "captions_not_han"
    marks = TAIGI_MARKS | HAKKA_MARKS | SHARED_MARKS
    if sum(ch in marks for ch in han) / len(han) > DIALECT_SHARE:
        return "captions_in_dialect_characters"
    return None


def survey_guard(survey: Path | None):
    """A function that waits while another process's probe file under survey/probe is growing on one of the
    given channels, so two processes never request the same channel at once."""
    owner, playlist_channel = {}, {}
    for f in sorted(survey.glob("flat/UC*.json")) if survey else ():
        for e in json.loads(f.read_text(encoding="utf-8")).get("entries") or []:
            owner[e.get("id")] = f.stem
    for f in sorted(survey.glob("playlists/PL*.json")) if survey else ():
        d = json.loads(f.read_text(encoding="utf-8"))
        playlist_channel[f.stem] = d.get("channel_id")
        for e in d.get("entries") or []:
            owner.setdefault(e.get("id"), d.get("channel_id"))

    def channels_of(p: Programme) -> set[str]:
        return set(p.channels) | {playlist_channel.get(pl) for pl in p.playlists}

    def wait(p: Programme) -> None:
        while survey:
            busy = set()
            for f in survey.glob("probe/*.jsonl"):
                if time.time() - f.stat().st_mtime < 90:
                    with contextlib.suppress(ValueError, KeyError, IndexError):
                        busy.add(owner.get(json.loads(f.read_bytes().rstrip().rsplit(b"\n", 1)[-1])["id"]))
            if not busy & channels_of(p):
                return
            print(
                f"{time.strftime('%T')} survey is probing {busy & channels_of(p)}; waiting", file=sys.stderr, flush=True
            )
            time.sleep(30)

    return wait


def walk(args) -> int:
    """Fetch captions in draw order until every programme has its quota and RESERVES more. A programme that
    runs out passes its shortfall to the language's other programmes, fewest episodes first; uploads before
    EARLIEST are used only when no programme of the language can fill from later ones."""
    plan = json.loads((args.out / "plan.json").read_text(encoding="utf-8"))
    seed = plan["seed"]
    reserves = args.reserves
    rejected = load_rejected(args.rejected) if args.rejected else {}
    programmes = {p.name: p for p in load_programmes(args.programmes)}
    rows = list(csv.DictReader((args.out / "draw.tsv").open(encoding="utf-8"), delimiter="\t"))
    registry = load_registry(args.registry)
    cache = args.out / "captions"
    used = {}
    for s in registry.sources:
        vtt = args.data / "cache" / s.video_id / f"subtitles.{s.subtitle_track}.vtt"
        if vtt.exists():
            cues = clean_cues(parse_vtt(vtt.read_text(encoding="utf-8")), duration_ms=10**10, timing=s.caption_timing)
            used[s.video_id] = (s.language, overlap.caption_shingles(cues, s.language))
    keys = defaultdict(set)  # programme -> broadcasts already used or accepted
    for s in registry.sources:
        keys[s.programme].add(s.episode if s.episode is not None else s.publish_date.isoformat())
    accepted, log = [], []
    clock = {"last": 0.0}
    wait_for_survey = survey_guard(args.survey)

    def take(language: str, name: str, pool: str, want: int, got: Counter, tried: Counter) -> str:
        """Walk `name`'s rows of `pool` until it has `want` accepted: filled, exhausted, or low_yield for a new
        programme whose first YIELD_AFTER fetched videos give fewer than YIELD_MIN acceptances, or whose rows
        run out before it has YIELD_MIN."""
        p = programmes[name]
        for r in (r for r in rows if r["programme"] == name and r["draw"] == pool):
            if got[name] >= want:
                return "filled"
            if p.status == "new" and tried[name] >= YIELD_AFTER and got[name] < YIELD_MIN:
                return "low_yield"
            vid = r["video_id"]
            if any(x[2] == vid for x in log):
                continue
            if vid in rejected:  # fetched and accepted once, then replaced after the build
                tried[name] += 1
                log.append((language, name, vid, rejected[vid]))
                continue
            if not (cache / vid / "info.json").exists():
                wait_for_survey(p)
                time.sleep(max(0.0, clock["last"] + args.pause + random.uniform(0, 2) - time.time()))
                clock["last"] = time.time()
            info = fetch(vid, p.prefix, cache)
            tried[name] += 1
            key, upload = r["episode"], str(info.get("upload_date") or "")
            if key.startswith("video:") and len(upload) == 8:
                key = f"{upload[:4]}-{upload[4:6]}-{upload[6:]}"
            if pool == "pool" and upload < EARLIEST.strftime("%Y%m%d"):
                reason = "uploaded_before_earliest"
            elif key in keys[name] or key.startswith("video:"):
                reason = "episode_already_used_or_drawn" if key in keys[name] else "no_upload_date"
            else:
                reason = _check(info, vid, language, p, cache, used, accepted, seed)
            log.append((language, name, vid, reason or f"accepted_{pool}"))
            if reason is None:
                keys[name].add(key)
                accepted[-1]["episode"] = key
                got[name] += 1
                print(f"{language} {name} {vid} accepted ({got[name]} of {want})", file=sys.stderr, flush=True)
        if got[name] >= want:
            return "filled"
        return "low_yield" if p.status == "new" and got[name] < min(YIELD_MIN, want) else "exhausted"

    try:
        for language in [lang for lang in LANGUAGE_ORDER if lang in args.languages]:
            lp = plan["languages"][language]
            quota = dict(lp["quota"])
            base = dict(lp["existing"]) | {n: 0 for n in lp["chosen_new"]}
            eligible = [programmes[n] for n, c in lp["eligible_new"].items() if c >= MIN_POOL]
            got, tried = Counter(), Counter()
            exhausted, dropped = set(), []
            while True:
                pending = [n for n in quota if n not in exhausted and got[n] < quota[n] + reserves]
                if pending:
                    name = pending[0]
                    result = take(language, name, "pool", quota[name] + reserves, got, tried)
                    if result == "exhausted":
                        exhausted.add(name)
                    elif result == "low_yield":
                        keys[name] -= {a["episode"] for a in accepted if a["programme"] == name}
                        accepted[:] = [a for a in accepted if a["programme"] != name]
                        got[name] = 0
                        dropped.append(name)
                        log.append((language, name, "-", f"programme_dropped_low_caption_yield_{tried[name]}_fetched"))
                        have = {programmes[n].genre for n in base if n != name}
                        left = [p for p in eligible if p.name not in base and p.name not in dropped]
                        alt = choose(left, have, seed, language, 1)
                        base.pop(name)
                        if alt:
                            quota[alt[0].name] = quota.pop(name)
                            base[alt[0].name] = 0
                        else:
                            exhausted.add(name)
                        print(
                            f"{language}: dropped {name}; replaced by {alt[0].name if alt else None}", file=sys.stderr
                        )
                    continue
                short = {n: quota[n] - got[n] for n in quota if got[n] < quota[n]}
                if not short:
                    break
                receivers = [n for n in base if n not in exhausted and n not in short]
                if not receivers:
                    for name, missing in short.items():  # last resort: uploads before EARLIEST
                        take(language, name, "older_pool", got[name] + missing, got, tried)
                    break
                for name, missing in short.items():
                    quota[name] = got[name]
                    for _ in range(missing):
                        r = min(receivers, key=lambda n: (base[n] + quota.get(n, 0), h(seed, language, n)))
                        quota[r] = quota.get(r, 0) + 1
                print(f"{language}: shortfall {short} moved; quota now {quota}", file=sys.stderr, flush=True)
            lp["final_quota"] = {n: min(quota[n], got[n]) for n in quota if got[n]}
            lp["dropped"] = dropped
    except Blocked as e:
        print(f"BLOCKED: {str(e)[:200]}", file=sys.stderr)
        _finish(args, plan, accepted, log)
        return 3
    _finish(args, plan, accepted, log)
    return 0


def load_rejected(path: Path) -> dict[str, str]:
    """replacements.tsv: video_id -> the reason it was replaced after the build."""
    return {r["video_id"]: r["reason"] for r in csv.DictReader(path.open(encoding="utf-8"), delimiter="\t")}


def in_language(metadata: Iterable[dict]) -> dict[str, tuple[int, int]]:
    """Per video, (clips in the programme's language, clips). A clip is in another language when dataset.flag or
    the owner marked it language_mismatch and the owner has not cleared it."""
    counts = defaultdict(lambda: [0, 0])
    for r in metadata:
        c = counts[r["source_video_id"]]
        c[0] += not (r.get("flag") == "language_mismatch" and r.get("review") in ("auto", "manual"))
        c[1] += 1
    return {video: (inside, total) for video, (inside, total) in counts.items()}


def language(args) -> int:
    """Print the videos under MIN_IN_LANGUAGE; exit 1 if one of them is not in --old-registry."""
    rows = [json.loads(x) for p in sorted(args.data.glob("*/metadata.jsonl")) for x in p.read_text().splitlines()]
    old = {s.video_id for s in load_registry(args.old_registry).sources} if args.old_registry else set()
    under = sorted((i / n, v) for v, (i, n) in in_language(rows).items() if i / n < MIN_IN_LANGUAGE)
    for share, video in under:
        i, n = in_language(r for r in rows if r["source_video_id"] == video)[video]
        print(f"{video}\t{i}/{n}\t{share:.2f}\t{'kept: in the old version' if video in old else 'replace'}")
    print(f"{len(under)} videos under {MIN_IN_LANGUAGE:.0%} in the programme's language", file=sys.stderr)
    return 1 if any(v not in old for _, v in under) else 0


def vtt_words(text: str, inside) -> list[str]:
    """Lower-case words of a VTT track's cues whose midpoint `inside(ms)` accepts; bracketed sound tags left out.
    A line repeated from the cue before is read once, as YouTube's automatic tracks roll each line twice."""
    words, start, end, previous = [], None, None, None
    for line in text.splitlines():
        if "-->" in line:
            start, end = (_vtt_ms(t.strip().split()[0]) for t in line.split("-->")[:2])
            continue
        line = re.sub(r"<[^>]+>", "", line).replace("&nbsp;", " ").strip()
        if not line or start is None or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or line == previous:
            continue
        previous = line
        if inside((start + end) / 2):
            words += re.findall(r"[a-z0-9']+", re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", line.lower()))
    return words


def _vtt_ms(t: str) -> int:
    h, m, s = ([0] + t.split(":"))[-3:]
    return round((int(h) * 3600 + int(m) * 60 + float(s)) * 1000)


def caption_wer(manual: list[str], automatic: list[str]) -> float:
    """Word error rate of YouTube's automatic track against the manual one, after collapsing the automatic track's
    immediate repeats of 1 to 8 words (its rolling lines)."""
    from rapidfuzz.distance import Levenshtein

    for n in range(8, 0, -1):
        i, kept = 0, []
        while i < len(automatic):
            if i >= n and automatic[i : i + n] == kept[-n:]:
                i += n
                continue
            kept.append(automatic[i])
            i += 1
        automatic = kept
    return Levenshtein.distance(manual, automatic) / max(len(manual), 1)


def fetch_automatic(video_id: str, cache: Path) -> Path | None:
    """YouTube's automatic English track (en-orig) of one video, cached on disk; None if it has none."""
    import yt_dlp

    path = cache / video_id / "automatic.en-orig.vtt"
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with _ydl() as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
            formats = (info.get("automatic_captions") or {}).get("en-orig") or []
            url = next((f["url"] for f in formats if f.get("ext") == "vtt"), None)
            if url is None:
                return None
            path.write_bytes(ydl.urlopen(url).read())
    except yt_dlp.utils.DownloadError as e:
        if re.search(r"(?i)sign in to confirm|429|too many requests|rate.?limit", str(e)):
            raise Blocked(str(e)) from e
        return None
    return path


def fidelity(args) -> int:
    """Print each new English video's caption WER inside its window; exit 1 if one is over MAX_CAPTION_WER."""
    old = {s.video_id for s in load_registry(args.old_registry).sources}
    worst = 0.0
    for s in load_registry(args.registry).sources:
        if s.language != Language.EN or s.video_id in old:
            continue
        cap = [e for e in s.exclude if e.reason == "episode_cap"]

        def inside(ms, cap=cap):
            return not any(e.start_ms <= ms < e.end_ms for e in cap)

        manual = args.data / "cache" / s.video_id / f"subtitles.{s.subtitle_track}.vtt"
        if not (args.out / s.video_id / "automatic.en-orig.vtt").exists():
            time.sleep(args.pause)
        automatic = fetch_automatic(s.video_id, args.out)
        if automatic is None:
            print(f"{s.video_id}\t{s.programme}\tno automatic track")
            continue
        m = vtt_words(manual.read_text(encoding="utf-8"), inside)
        wer = caption_wer(m, vtt_words(automatic.read_text(encoding="utf-8", errors="replace"), inside))
        worst = max(worst, wer)
        verdict = "replace" if wer > MAX_CAPTION_WER else "ok"
        print(f"{s.video_id}\t{s.programme}\t{len(m)} words\t{wer:.3f}\t{verdict}")
    return 1 if worst > MAX_CAPTION_WER else 0


def _finish(args, plan, accepted, log) -> None:
    older = {x[2] for x in log if x[3] == "accepted_older_pool"}
    seen = Counter()
    for a in accepted:
        q = plan["languages"][a["language"]].get("final_quota", plan["languages"][a["language"]]["quota"])
        seen[a["programme"]] += 1
        a["role"] = "quota" if seen[a["programme"]] <= q.get(a["programme"], 0) else "reserve"
        a["older"] = "yes" if a["video_id"] in older else "no"
    _write_accepted(args.out / "accepted.tsv", accepted)
    (args.out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (args.out / "walk.tsv").open("w", encoding="utf-8") as f:
        f.write("language\tprogramme\tvideo_id\tresult\n" + "".join("\t".join(x) + "\n" for x in log))
    roles = Counter((a["language"], a["role"]) for a in accepted)
    print(f"accepted {len(accepted)} {dict(roles)}; log {args.out / 'walk.tsv'}")


def _check(info, vid, language, p, cache, used, accepted, seed) -> str | None:
    if "error" in info:
        return "unavailable"
    if str(info.get("live_status")) in ("is_live", "is_upcoming", "post_live", "was_live") or info.get("was_live"):
        return "live"
    if info.get("availability") not in (None, "public"):
        return "not_public"
    if (info.get("duration") or 0) < MIN_DURATION_S:
        return "too_short"
    if not info.get("track"):
        return "no_manual_track"
    if language == "en" and info.get("language") and not str(info["language"]).startswith("en"):
        return "audio_language_not_english"
    vtt = cache / vid / f"subtitles.{info['track']}.vtt"
    if not vtt.exists():
        return "caption_not_fetched"
    duration_ms = int((info.get("duration") or 0) * 1000)
    cues = clean_cues(parse_vtt(vtt.read_text(encoding="utf-8")), duration_ms=duration_ms)
    if problem := caption_problem(language, cues):
        return problem
    win = window(vid, cues, seed)
    inside = [c for c in cues if c.drop is None and (win is None or win[0] <= (c.start_ms + c.end_ms) / 2 <= win[1])]
    if sum(c.end_ms - c.start_ms for c in inside) < MIN_CAPTIONED_MS:
        return "too_little_caption"
    lang = Language(language)
    mine = overlap.caption_shingles(cues, lang)
    for other, (other_lang, other_set) in list(used.items()) + [(a["video_id"], (lang, a["_set"])) for a in accepted]:
        if other_lang == lang and overlap.share(mine, other_set) >= overlap.THRESHOLD:
            return f"captions_repeat_{other}"
    accepted.append(
        {
            "language": language,
            "programme": p.name,
            "video_id": vid,
            "track": info["track"],
            "upload_date": info.get("upload_date") or "",
            "duration_ms": duration_ms,
            "channel": info.get("channel") or "",
            "window_start_ms": win[0] if win else "",
            "window_end_ms": win[1] if win else "",
            "_set": mine,
        }
    )
    return None


def _write_accepted(path: Path, accepted: list[dict]) -> None:
    fields = [
        "language",
        "programme",
        "video_id",
        "role",
        "older",
        "track",
        "upload_date",
        "duration_ms",
        "channel",
        "window_start_ms",
        "window_end_ms",
        "episode",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        w.writerows(accepted)


# ---- records: sources.yaml entries of the accepted videos ----


def _ts(ms: int) -> str:
    s, ms = divmod(ms, 1000)
    m, s = divmod(s, 60)
    hh, m = divmod(m, 60)
    return f"{hh:02d}:{m:02d}:{s:02d}.{ms:03d}"


def records(args) -> int:
    programmes = {p.name: p for p in load_programmes(args.programmes)}
    rows = list(csv.DictReader((args.out / "accepted.tsv").open(encoding="utf-8"), delimiter="\t"))
    template = {}
    text = REGISTRY_PATH.read_text(encoding="utf-8") if args.registry == REGISTRY_PATH else args.registry.read_text()
    raw = yaml.safe_load(text)
    for rec in raw["sources"]:
        template[rec["video_id"]] = rec
    skip = set(args.skip or ())
    out = []
    for r in rows:
        if r["video_id"] in skip or (r["role"] == "reserve" and not args.with_reserves):
            continue
        p = programmes[r["programme"]]
        t = template[p.rights_from]
        d = r["upload_date"]
        lines = [
            f"  - video_id: {r['video_id']}",
            f"    url: https://www.youtube.com/watch?v={r['video_id']}",
            f"    language: {p.language}",
            f"    reference_type: {'verbatim' if p.language in ('en', 'zh-TW') else 'mandarin_rendering'}",
            f"    subtitle_track: {r['track']}",
            f"    channel: {json.dumps(r['channel'], ensure_ascii=False)}",
            f"    programme: {json.dumps(p.name, ensure_ascii=False)}",
            f"    episode: {json.dumps(r['episode'])}",
            f"    genre: {p.genre}",
            f"    publish_date: {d[:4]}-{d[4:6]}-{d[6:]}",
            f"    rights_holder: {json.dumps(t['rights_holder'], ensure_ascii=False)}",
        ]
        if t.get("rights_note"):
            lines.append(f"    rights_note: {json.dumps(t['rights_note'], ensure_ascii=False)}")
        if t.get("terms_url"):
            lines.append(f"    terms_url: {t['terms_url']}")
        lines.append(f"    license: {t['license']}")
        if r["window_start_ms"]:
            w0, w1, end = int(r["window_start_ms"]), int(r["window_end_ms"]), int(r["duration_ms"]) + 60_000
            lines.append("    exclude:")
            if w0 > 0:
                lines.append(f'      - {{start: "{_ts(0)}", end: "{_ts(w0)}", reason: episode_cap}}')
            lines.append(f'      - {{start: "{_ts(w1)}", end: "{_ts(max(end, w1 + 1))}", reason: episode_cap}}')
        out.append("\n".join(lines) + "\n")
    sys.stdout.write("\n".join(out))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dataset.select", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("language")
    sub.add_parser("fidelity")
    for name in ("draw", "walk", "records"):
        p = sub.add_parser(name)
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--programmes", type=Path, default=SELECTION / "programmes-0.4.0.yaml")
        p.add_argument("--registry", type=Path, default=REGISTRY_PATH)
    sub.choices["draw"].add_argument("--survey", type=Path, required=True)
    sub.choices["draw"].add_argument("--seed", default="twasr-0.4.0")
    sub.choices["draw"].add_argument("--data", type=Path, nargs="*", default=[], help="data dirs whose videos are used")
    sub.choices["walk"].add_argument("--data", type=Path, required=True, help="data dir with the used videos' captions")
    sub.choices["walk"].add_argument("--survey", type=Path, help="live survey dir: wait while it probes a channel")
    sub.choices["walk"].add_argument("--languages", nargs="*", default=list(LANGUAGE_ORDER))
    sub.choices["walk"].add_argument("--pause", type=float, default=4.0, help="seconds between requests")
    sub.choices["walk"].add_argument("--reserves", type=int, default=RESERVES, help="videos kept beyond each quota")
    sub.choices["walk"].add_argument("--rejected", type=Path, help="replacements.tsv: videos replaced after the build")
    sub.choices["records"].add_argument("--with-reserves", action="store_true")
    sub.choices["records"].add_argument("--skip", nargs="*", help="video ids to leave out")
    sub.choices["language"].add_argument("--data", type=Path, required=True, help="a built, flagged data dir")
    sub.choices["language"].add_argument("--old-registry", type=Path, help="videos kept from the previous version")
    fid = sub.choices["fidelity"]
    fid.add_argument("--data", type=Path, required=True, help="data dir whose cache holds the manual tracks")
    fid.add_argument("--old-registry", type=Path, required=True, help="videos kept from the previous version")
    fid.add_argument("--registry", type=Path, default=REGISTRY_PATH)
    fid.add_argument("--out", type=Path, required=True, help="cache for the automatic tracks")
    fid.add_argument("--pause", type=float, default=4.0, help="seconds between requests")
    args = parser.parse_args(argv)
    commands = {"draw": draw, "walk": walk, "records": records, "language": language, "fidelity": fidelity}
    return commands[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
