"""The public results viewer: the files it serves, each data file written from a list of allowed fields, and the
checks a public build passes before anything is deployed (hosted/README.md, Public results viewer).

    index.html, app.js, app.css     the viewer, from hosted/viewer/; it loads only the files below
    data/index.json                 who publishes, the sample, each language, each run's support and full-set rate,
                                    each source video's credit
    data/clips.json                 each sampled clip's place in its video, its length in tokens, the start of its
                                    caption, and each run's error counts on it
    data/text/<video>/<id>.json     one clip's caption, and each run's alignment and raw output

The viewer carries none of the private or gated report's code or wording. No field leaves this module unless
FIELDS lists it.
"""

import html
import json
import re
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

from opencc import OpenCC

from twasr.contract import ContractError
from twasr.normalize.han import script_counts
from twasr.report import HAN_CHAR as HAN
from twasr.report import taiwan_text

VIEWER = Path(__file__).with_name("viewer")
FORMAT = "twasr-results-1"
LEAD = 24  # characters of a caption the clip list shows

# The written list of every field the public data may hold. A dict lists the keys of an object, "*" stands for
# any key of a map (a language code or a video id), a one-item list is a list of such objects, and None is a
# value: a string, number, boolean, null, or a list of those. `unlisted` refuses anything else.
FIELDS: dict[str, Any] = {
    "data/index.json": {
        "format": None,
        "label": None,
        "generated": None,
        "normaliser_version": None,
        "publisher": None,
        "contact": None,
        "links": {"results": None, "repository": None},
        "sample": {"per_language": None, "clips": None, "seed": None},
        "languages": {"*": {"reference_type": None, "metric": None}},
        "runs": [
            {
                "name": None,
                "engine": None,
                "experiment": None,
                "same_as": None,
                "support": {"*": None},
                "rates": {"*": None},
            }
        ],
        "sources": {"*": {"url": None, "channel": None, "programme": None, "episode": None, "published": None}},
    },
    "data/clips.json": {
        "clips": {
            "id": None,
            "language": None,
            "block": None,
            "start": None,
            "duration": None,
            "n": None,
            "lead": None,
        },
        "runs": [{"s": None, "d": None, "i": None, "p": None, "simplified": None}],
    },
    "data/text/": {"id": None, "reference": None, "a": None, "raw": None},
}
# Fields that hold a caption or a model's output. Their text is the broadcast's or the model's, so the word
# check below reads every other string and not these.
TEXT_FIELDS = frozenset({"reference", "a", "raw", "lead"})
# Wording no served file may carry outside TEXT_FIELDS (owner decision of 2026-12-26: the public site gives no
# handle for an argument about broadcasters' rights, and carries nothing of the private or gated report).
FORBIDDEN = re.compile(
    r"下架|移除|撤|授權|授予|使用條款|許可|申請|主張|勿|takedown|remov|permission|grant|claim|licen[cs]e|terms of use"
    r"|access key|local path|sha256|gated|private|sign.?in",
    re.I,
)
TOKEN = re.compile(r"\b(?:hf|sk|ghp|gho)_[A-Za-z0-9]{20,}")  # Hugging Face, API and GitHub tokens
_TO_TAIWAN = OpenCC("s2tw")
# Paths an earlier public site served that this one does not. Pages' cache keeps serving a dropped path for up to a
# week; a file at the path replaces the cached copy at once (hosted/README.md, Why removed paths serve `{}`).
RETIRED = {"hosted.js": b"'use strict';\n"}


def site_files(payload: dict[str, Any], sources: dict[str, dict[str, Any]], config: Any) -> dict[str, bytes]:
    """Every file of the public site, by path, from a payload of `build_payload` reduced to the sample. `sources`
    is dataset/sources.yaml's record of each video."""
    clips, runs = payload["clips"], payload["runs"]
    videos = set(clips["block"])
    same_as = repeats(runs)
    index = {
        "format": FORMAT,
        "label": payload["label"],
        "generated": payload["generated"],
        "normaliser_version": payload["normaliser_version"],
        "publisher": config.publisher,
        "contact": config.contact,
        "links": {key: config.links[key] for key in ("results", "repository")},
        "sample": {key: payload["sample"][key] for key in ("per_language", "clips", "seed")},
        "languages": {
            group["language"]: {
                "reference_type": group["reference_type"],
                "metric": "wer" if group["language"] == "en" else "cer",
            }
            for group in payload["groups"]
            if group["language"] in clips["language"]
        },
        "runs": [
            {
                "name": run["name"],
                "engine": run["engine"],
                "experiment": run["experiment"],
                "same_as": same_as.get(run["name"]),
                "support": {code: (entry or {}).get("support") for code, entry in (run["support"] or {}).items()},
                "rates": {
                    row["language"]: row["error_rate"]
                    for row in run["languages"]
                    if row["comparable"] and row["dataset_ok"] and not run["include_excluded"]
                },
            }
            for run in runs
        ],
        "sources": {
            video: {key: record[key] for key in ("url", "channel", "programme", "episode", "published")}
            for video, record in sorted(sources.items())
            if video in videos
        },
    }
    lengths = [_one({run["clips"]["n"][i] for run in runs} - {None}, clips["id"][i]) for i in range(len(clips["id"]))]
    counts = {
        "clips": {
            **{key: clips[key] for key in ("id", "language", "block", "start", "duration")},
            "n": lengths,
            "lead": [_lead(text) for text in clips["reference"]],
        },
        "runs": [{key: run["clips"][key] for key in ("s", "d", "i", "p", "simplified")} for run in runs],
    }
    files = {
        "index.html": page(config, payload).encode("utf-8"),
        "app.js": (VIEWER / "app.js").read_bytes(),
        "app.css": (VIEWER / "app.css").read_bytes(),
        "data/index.json": _json(index),
        "data/clips.json": _json(counts),
        **RETIRED,
    }
    for i, (clip_id, video) in enumerate(zip(clips["id"], clips["block"], strict=True)):
        files[f"data/text/{video}/{clip_id}.json"] = _json(
            {
                "id": clip_id,
                "reference": clips["reference"][i],
                "a": [run["clips"]["a"][i] for run in runs],
                "raw": [None if run["clips"]["raw"] is None else run["clips"]["raw"][i] for run in runs],
            }
        )
    return files


def repeats(runs: list[dict[str, Any]]) -> dict[str, str]:
    """For each experiment, the first run that is not one and wrote the same output on every clip of the site, so
    the page can say so when it shows the experiment."""
    found = {}
    for run in runs:
        outputs = run["clips"]["raw"]
        if run["experiment"] and outputs is not None:
            same = [other["name"] for other in runs if not other["experiment"] and other["clips"]["raw"] == outputs]
            if same:
                found[run["name"]] = same[0]
    return found


def _one(values: set[int], clip_id: str) -> int | None:
    if len(values) > 1:
        raise ContractError([f"{clip_id}: runs disagree on the caption's length in tokens: {sorted(values)}"])
    return next(iter(values), None)


def _lead(text: str) -> str:
    """The start of a caption, cut at a word boundary where it has spaces, with an ellipsis when cut."""
    text = " ".join(text.split())
    if len(text) <= LEAD:
        return text
    cut = text[:LEAD]
    if " " in cut and re.search(r"[A-Za-z]", cut):
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip() + "…"


def _json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


TITLE = {
    "zh": "逐句比較：語音辨識模型寫了什麼｜台灣語音辨識評測",
    "en": "Clip by clip: what speech recognition models wrote | Taiwan ASR Benchmark",
}
DESCRIPTION = (
    "華語、台語、客語、英語各隨機抽出 100 句電視節目片段，逐句並排閱讀 20 個語音辨識模型寫下的文字，"
    "與電視台字幕對照。字幕未經人工校對。"
)
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:;"
    " base-uri 'none'; form-action 'none'; frame-src https://www.youtube-nocookie.com"
)


def page(config: Any, payload: dict[str, Any]) -> str:
    """index.html: the title, description and link-preview tags in Traditional Chinese; the results report's card
    image when the report's address is set and its page names one; noindex unless the config's `index` is on."""
    results = config.links.get("results")
    image = read_card(results) if results else None
    tags = [
        ("name", "description", DESCRIPTION),
        ("property", "og:type", "website"),
        ("property", "og:site_name", "台灣語音辨識評測 Taiwan ASR Benchmark"),
        ("property", "og:title", TITLE["zh"]),
        ("property", "og:description", DESCRIPTION),
        ("property", "og:locale", "zh_TW"),
        ("name", "twitter:card", "summary_large_image" if image else "summary"),
        ("name", "twitter:title", TITLE["zh"]),
        ("name", "twitter:description", DESCRIPTION),
    ]
    if image:
        tags += [("property", "og:image", image), ("name", "twitter:image", image)]
    if not config.index:
        tags.insert(0, ("name", "robots", "noindex, nofollow, noarchive"))
    meta = "\n".join(f'<meta {kind}="{name}" content="{html.escape(value)}">' for kind, name, value in tags)
    template = (VIEWER / "page.html").read_text(encoding="utf-8")
    for token, value in (("{{TITLE}}", html.escape(TITLE["zh"])), ("{{META}}", meta), ("{{CSP}}", CSP)):
        template = template.replace(token, value)
    return template


def read_card(results: str) -> str | None:
    """The link-preview image the results report's page names (its og:image), as an absolute https address; None
    when the page cannot be read or names none, so a report not yet published leaves the viewer without one."""
    try:
        request = urllib.request.Request(results, headers={"User-Agent": "twasr-hosted-build"})
        with urllib.request.urlopen(request, timeout=15) as response:
            text = response.read(1_000_000).decode("utf-8", "replace")
    except (OSError, ValueError):
        return None
    found = re.search(r'<meta\s+property="og:image"\s+content="([^"]+)"', text)
    image = urljoin(results, html.unescape(found[1])) if found else None
    return image if image and image.startswith("https://") else None


def unlisted(value: Any, fields: Any, where: str = "") -> list[str]:
    """Every key of `value` that `fields` does not list, by its path; and every value of the wrong shape."""
    if fields is None:
        scalar = (str, int, float, bool, type(None))
        flat = isinstance(value, scalar) or (isinstance(value, list) and all(_flat(item) for item in value))
        return [] if flat else [f"{where}: an object where FIELDS lists a value"]
    if isinstance(fields, list):
        if not isinstance(value, list):
            return [f"{where}: not a list"]
        return [problem for k, item in enumerate(value) for problem in unlisted(item, fields[0], f"{where}[{k}]")]
    if not isinstance(value, dict):
        return [f"{where}: not an object"]
    problems = []
    for key, item in value.items():
        listed = fields.get(key, fields.get("*", ...))
        if listed is ...:
            problems.append(f"{where}.{key}: not in FIELDS")
        else:
            problems += unlisted(item, listed, f"{where}.{key}")
    return problems


def _flat(item: Any) -> bool:
    if isinstance(item, list):
        return all(_flat(part) for part in item)
    return isinstance(item, (str, int, float, bool, type(None)))


def fields_of(path: str) -> Any:
    return FIELDS["data/text/"] if path.startswith("data/text/") else FIELDS.get(path)


def check(files: dict[str, bytes], outside: set[str], names: set[str] = frozenset()) -> list[str]:
    """What stops a public build: a data field FIELDS does not list; forbidden wording, a token or one of `names`
    (such as the account the build ran under) outside TEXT_FIELDS; the id of a clip outside the sample anywhere;
    marks that disagree with the scored counts; and a Han character on the output side of a comparison that is not
    shown in Taiwan Traditional."""
    problems = []
    for path, content in files.items():
        if not path.endswith((".json", ".html", ".js", ".css")):
            continue
        text = content.decode("utf-8")
        if path.endswith(".json"):
            value = json.loads(text)
            listed = fields_of(path)
            problems += (
                [f"{path}: {p}" for p in unlisted(value, listed)] if listed is not None else [f"{path}: unlisted"]
            )
            strings = list(_strings(value))
        else:
            strings = [text]
        problems += [f"{path}: says {found!r}" for s in strings for found in FORBIDDEN.findall(s)]
        problems += [f"{path}: holds a token" for s in strings if TOKEN.search(s)]
        problems += [f"{path}: names {name!r}" for s in strings for name in names if name and name in s]
    words = set(
        re.findall(r"[A-Za-z0-9_-]+", "\n".join([*files, *(c.decode("utf-8", "replace") for c in files.values())]))
    )
    problems += [f"clip {clip} is outside the sample but named in the site" for clip in sorted(outside & words)]
    clips = json.loads(files["data/clips.json"])
    for k, (clip_id, video) in enumerate(zip(clips["clips"]["id"], clips["clips"]["block"], strict=True)):
        text = json.loads(files[f"data/text/{video}/{clip_id}.json"])
        for r, (encoded, raw) in enumerate(zip(text["a"], text["raw"], strict=True)):
            if encoded is None:
                continue
            counts = {key: clips["runs"][r][key][k] for key in ("s", "d", "i")}
            problems += [f"{clip_id} run {r}: {p}" for p in marks(encoded, counts, clips["clips"]["n"][k])]
            problems += [f"{clip_id} run {r}: {p}" for p in script(encoded, raw)]
    return problems


def _strings(value: Any, key: str | None = None):
    if key in TEXT_FIELDS:
        return
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, dict):
        for name, item in value.items():
            yield name
            yield from _strings(item, name)


def sides(encoded: list[Any]) -> tuple[str, list[str | None], list[str | None]]:
    """An alignment's ops and, per op, the token shown on the caption side and on the output side."""
    ops, tokens = encoded
    refs, hyps, k = [], [], 0
    for op in ops:
        if op in "=D":
            refs.append(tokens[k])
            hyps.append(tokens[k] if op == "=" else None)
            k += 1
        elif op in "S~:":
            refs.append(tokens[k])
            hyps.append(tokens[k + 1])
            k += 2
        else:
            refs.append(None)
            hyps.append(tokens[k])
            k += 1
    if k != len(tokens):
        raise ContractError([f"an alignment has {len(tokens)} tokens and its ops use {k}"])
    return ops, refs, hyps


def marks(encoded: list[Any], counts: dict[str, int], length: int) -> list[str]:
    """The marks the page draws against the scorer's counts: as many S, D and I marks as it counted, and as many
    caption words as the caption has (an English match can join two caption words, as in "every one")."""
    ops, refs, _ = sides(encoded)
    shown = {key: ops.count(key.upper()) for key in counts}
    problems = [
        f"{shown[key]} {key.upper()} marks, {counts[key]} scored" for key in counts if shown[key] != counts[key]
    ]
    words = sum(len(ref.split()) for ref in refs if ref is not None)
    if words != length:
        problems.append(f"{words} caption tokens shown, {length} scored")
    return problems


def script(encoded: list[Any], raw: str | None) -> list[str]:
    """No Simplified-only character on the output side; and, for an output not written in Traditional, no Han
    character that is neither in the output's own Taiwan Traditional text (`taiwan_text`, in its context) nor
    one OpenCC s2tw leaves as it is (a numeral the normaliser spelt out, say)."""
    _, _, hyps = sides(encoded)
    shown = "".join(token for token in hyps if token)
    if not shown:
        return []
    problems = []
    if script_counts(shown).simplified:
        problems.append(f"{script_counts(shown).simplified} Simplified-only characters on the output side")
    written = script_counts(raw or "")
    if raw and not written.traditional > written.simplified:
        own = set(taiwan_text(raw)) | set("".join(taiwan_text(word) for word in raw.split()))
        left = sorted({char for char in HAN.findall(shown) if char not in own and _TO_TAIWAN.convert(char) != char})
        if left:
            problems.append(f"{len(left)} characters on the output side not in Taiwan Traditional")
    return problems
