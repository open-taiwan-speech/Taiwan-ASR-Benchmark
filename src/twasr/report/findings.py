"""Findings: claims the maintainers write in a TOML file, with every number computed from the scored runs
when the report is built, so a finding is edited without touching code and never carries a typed number.

    [[finding]]
    id = "slug"                                   # stable: the page links to it as #finding/slug
    title = { en = "...", zh = "..." }            # the claim, in one line
    text = { en = "...", zh = "..." }             # the explanation; {fact args} becomes a number
    numbers = [{ label = { en = "...", zh = "..." }, value = "fact args" }]
    caveat = { en = "...", zh = "..." }           # optional
    checks = ["lowest blackbear-asr hak-TW"]      # optional; a failed check marks the finding as not holding
    examples = [{ clip = "<clip id>", note = { en = "...", zh = "..." } }]

A text may be given in one language only; the page then shows it in both. Facts and checks are listed in
FACTS and CHECKS below. A RUN argument is a run name, or @claimed for every run whose model claims the
language: the fact then reads as the range over those runs. A CLASS sorts a clip by a run's raw output,
and joins classes with +: han (any Han character), mostly_han (Han characters outnumber Latin-script
words), only_han, only_latin, empty, short (under 30% of the reference's tokens) and runaway.

Findings files hold no transcript text: facts that show model output, such as shared_tokens, only
render it into the page.
"""

import math
import re
import tomllib
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import regex

from twasr.contract import ContractError
from twasr.results import compare_runs
from twasr.score import LANGUAGES, UtteranceScore, _interval

_HAN = regex.compile(r"\p{Han}")
_LATIN = regex.compile(r"\p{Latin}")
_WORD = regex.compile(r"\p{Latin}+(?:['’]\p{Latin}+)*")
_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
_KEYS = {"id", "title", "text", "numbers", "caveat", "checks", "examples"}
SHORT = 0.3
TOP_TOKENS = 8


@dataclass(frozen=True)
class Context:
    runs: dict[str, Any]  # name -> twasr.report.Run
    texts: dict[str, dict[str, str]]  # name -> clip id -> raw output
    claims: dict[str, set[str]]  # language -> names of runs whose model claims it
    segments: dict[str, Any]
    withheld: frozenset[str]


@dataclass(frozen=True)
class Value:
    """A computed number and how to print it."""

    number: float | None
    kind: str  # percent, points, signed, count, ratio, multiple, p, interval, text
    text: str = ""
    low: float | None = None
    high: float | None = None


def render_findings(
    path: Path,
    runs: list[Any],
    texts: dict[str, dict[str, str]],
    models: dict[str, dict[str, Any]],
    segments: dict[str, Any],
    withheld: frozenset[str] = frozenset(),
) -> tuple[list[dict[str, Any]], list[str]]:
    """Every finding in `path`, its placeholders filled. Returns (findings, warnings). An authoring mistake,
    such as an unknown fact or run, is an error; a check that fails or a missing example is a warning. Examples
    from a withheld (taken down) video are left out, and a finding that names one is reported, so its author
    can rewrite it."""
    source = path.read_text(encoding="utf-8")
    try:
        document = tomllib.loads(source)
    except tomllib.TOMLDecodeError as exc:
        raise ContractError([f"{path}: {exc}"]) from None
    # Per language, the runs whose model claims it and that scored it: a variant run over one language
    # stays out of the others.
    claims: dict[str, set[str]] = {language: set() for language in LANGUAGES}
    for run in runs:
        info = run.scores.summary["run"] or {}
        model = models.get(info.get("engine", "")) or models.get(info.get("model_id", ""))
        scored = {row.language for row in run.scores.results.utterances}
        for language in scored & set(LANGUAGES):
            if model and (model["support"].get(language) or {}).get("support") == "supported":
                claims[language].add(run.name)
    context = Context(
        runs={run.name: run for run in runs},
        texts={run.name: texts.get(run.scores.summary["predictions_sha256"], {}) for run in runs},
        claims=claims,
        segments=segments,
        withheld=withheld,
    )
    findings, warnings, problems = [], [], []
    seen = set()
    for index, entry in enumerate(document.get("finding", [])):
        where = f"{path}: finding {entry.get('id', index + 1)}"
        try:
            finding = _render(entry, context, where)
        except ContractError as exc:
            problems += exc.problems
            continue
        if finding["id"] in seen:
            problems.append(f"{where}: duplicate id")
        seen.add(finding["id"])
        warnings += [
            f"{where}: check failed: {c['check']} ({c['detail']})" for c in finding["checks"] if not c["holds"]
        ]
        warnings += [
            f"{where}: example {e['clip']} is not on the page" for e in finding["examples"] if not e["present"]
        ]
        warnings += [
            f"{where}: names {video}, which is withheld; rewrite it"
            for video in sorted(withheld)
            if video in str(entry)
        ]
        findings.append(finding)
    if set(document) - {"finding"}:
        problems.append(f"{path}: unknown top-level keys {sorted(set(document) - {'finding'})}")
    if problems:
        raise ContractError(problems)
    return findings, warnings


def _render(entry: dict[str, Any], context: Context, where: str) -> dict[str, Any]:
    unknown = set(entry) - _KEYS
    missing = {"id", "title", "text"} - set(entry)
    if unknown or missing:
        raise ContractError([f"{where}: unknown keys {sorted(unknown)}, missing keys {sorted(missing)}"])
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", entry["id"]):
        raise ContractError([f"{where}: id must be lowercase letters, digits and hyphens"])
    checks = [_check(text, context, where) for text in entry.get("checks", [])]
    return {
        "id": entry["id"],
        "title": _localised(entry["title"], context, where),
        "text": _localised(entry["text"], context, where),
        "numbers": [
            {"label": _localised(number["label"], context, where), "value": _fact_text(number["value"], context, where)}
            for number in entry.get("numbers", [])
        ],
        "caveat": _localised(entry["caveat"], context, where) if "caveat" in entry else None,
        "examples": [
            {
                "clip": example["clip"],
                "note": _localised(example["note"], context, where) if "note" in example else None,
                "present": example["clip"] in context.segments,
            }
            for example in entry.get("examples", [])
            if example["clip"] not in context.segments
            or context.segments[example["clip"]].block not in context.withheld
        ],
        "checks": checks,
        "holds": all(check["holds"] for check in checks),
    }


def _localised(value: Any, context: Context, where: str) -> dict[str, str]:
    if isinstance(value, str):
        value = {"en": value}
    if not isinstance(value, dict) or not value or set(value) - {"en", "zh"}:
        raise ContractError([f"{where}: a text is a string or a table with en and zh"])
    filled = {}
    for language, text in value.items():
        if text.count("{") != text.count("}"):
            raise ContractError([f"{where}: unbalanced braces in {text[:40]!r}"])
        filled[language] = _PLACEHOLDER.sub(lambda m, lang=language: _fact_text(m[1], context, where)[lang], text)
    return {"en": filled.get("en", filled.get("zh")), "zh": filled.get("zh", filled.get("en"))}


def _fact_text(call: str, context: Context, where: str) -> dict[str, str]:
    name, *args = call.split()
    if name not in FACTS:
        raise ContractError([f"{where}: unknown fact {name!r} in {{{call}}}; facts: {', '.join(sorted(FACTS))}"])
    spec, function = FACTS[name]
    params = spec.split()
    optional = sum(param.endswith("?") for param in params)
    if not len(params) - optional <= len(args) <= len(params):
        raise ContractError([f"{where}: {{{call}}} takes {spec}"])
    if params and params[0] == "run" and args[0] == "@claimed":
        language = args[1]
        names = sorted(context.claims.get(language, ()))
        if not names:
            raise ContractError([f"{where}: {{{call}}}: no run claims {language}"])
        values = [function(context, *_parse(spec, [n, *args[1:]], context, where, call)) for n in names]
        return _format_range(values)
    return _format(function(context, *_parse(spec, args, context, where, call)))


def _parse(spec: str, args: list[str], context: Context, where: str, call: str) -> list[Any]:
    parsed = []
    for param, arg in zip(spec.split(), args, strict=False):
        param = param.rstrip("?")
        if param == "run" and arg not in context.runs:
            raise ContractError([f"{where}: {{{call}}}: no run named {arg!r}; runs: {', '.join(context.runs)}"])
        if param == "lang" and arg not in LANGUAGES:
            raise ContractError([f"{where}: {{{call}}}: {arg!r} is not one of {', '.join(LANGUAGES)}"])
        if param == "class" and set(arg.split("+")) - set(CLASSES):
            raise ContractError([f"{where}: {{{call}}}: classes are {', '.join(CLASSES)}"])
        if param == "op" and arg not in ("s", "d", "i"):
            raise ContractError([f"{where}: {{{call}}}: the error kind is s, d or i"])
        parsed.append(float(arg.rstrip("%")) / 100 if param == "percent" else arg)
    return parsed


def _check(text: str, context: Context, where: str) -> dict[str, Any]:
    name, *args = text.split()
    if name not in CHECKS:
        raise ContractError([f"{where}: unknown check {name!r}; checks: {', '.join(sorted(CHECKS))}"])
    spec, function = CHECKS[name]
    if len(args) != len(spec.split()):
        raise ContractError([f"{where}: check {text!r} takes {spec}"])
    holds, detail = function(context, *_parse(spec, args, context, where, text))
    return {"check": text, "holds": holds, "detail": detail}


# ---------- the data a fact reads ----------


def _rows(context: Context, run: str, language: str) -> list[UtteranceScore]:
    rows = [row for row in context.runs[run].scores.results.utterances if row.language == language]
    if not rows:
        raise ContractError([f"run {run} scored no {language} clip"])
    return rows


def _rate(rows: list[UtteranceScore]) -> float | None:
    total = sum(row.reference_length for row in rows)
    return sum(row.substitutions + row.deletions + row.insertions for row in rows) / total if total else None


def _width(rows: list[UtteranceScore]) -> float | None:
    blocks: dict[str, list[int]] = {}
    for row in rows:
        tally = blocks.setdefault(row.block, [0, 0])
        tally[0] += row.substitutions + row.deletions + row.insertions
        tally[1] += row.reference_length
    interval = _interval([tuple(blocks[name]) for name in sorted(blocks)], log_scale=True) if len(blocks) > 1 else None
    return interval[1] - interval[0] if interval else None


def _hypothesis_length(row: UtteranceScore) -> int:
    return sum(token.hyp is not None for token in row.alignment)


def _in_class(context: Context, run: str, row: UtteranceScore, classes: str) -> bool:
    text = context.texts[run].get(row.id, "")
    han, latin, words = len(_HAN.findall(text)), len(_LATIN.findall(text)), len(_WORD.findall(text))
    length = _hypothesis_length(row)
    tests = {
        "han": han > 0,
        "mostly_han": han > words,
        "only_han": han > 0 and latin == 0,
        "only_latin": latin > 0 and han == 0,
        "empty": han == 0 and latin == 0 and not text.strip(),
        "short": length < SHORT * row.reference_length,
        "runaway": length >= 2 * row.reference_length and length - row.reference_length >= 10,
    }
    return all(tests[name] for name in classes.split("+"))


CLASSES = ("han", "mostly_han", "only_han", "only_latin", "empty", "short", "runaway")


def _comparison(context: Context, a: str, b: str, language: str):
    outcome = compare_runs(context.runs[a].scores, context.runs[b].scores)
    for row in outcome.comparisons:
        if row.language == language:
            return row
    raise ContractError([f"runs {a} and {b} cannot be compared on {language}"])


def _summary(context: Context, run: str, language: str) -> dict[str, Any]:
    for row in context.runs[run].scores.summary["languages"]:
        if row["language"] == language:
            return row
    raise ContractError([f"run {run} scored no {language} clip"])


def _shared(context: Context, language: str) -> tuple[int, int, Counter, dict[str, int]]:
    """Insertions every claiming run makes at the same place with the same token, on the clips all of them
    scored: (shared count, reference tokens, shared tokens, each run's insertions on those clips)."""
    names = sorted(context.claims[language])
    if len(names) < 2:
        raise ContractError([f"fewer than two runs claim {language}"])
    by_run = {name: {row.id: row for row in _rows(context, name, language)} for name in names}
    ids = sorted(set.intersection(*(set(rows) for rows in by_run.values())))
    shared, tokens, own = 0, Counter(), Counter()
    for clip_id in ids:
        sites = {}
        for name in names:
            position, found = 0, Counter()
            for token in by_run[name][clip_id].alignment:
                if token.op == "insertion":
                    found[position, token.hyp] += 1
                else:
                    position += 1
            sites[name] = found
            own[name] += sum(found.values())
        for key in set.intersection(*(set(found) for found in sites.values())):
            count = min(found[key] for found in sites.values())
            shared += count
            tokens[key[1]] += count
    reference = sum(by_run[names[0]][clip_id].reference_length for clip_id in ids)
    return shared, reference, tokens, dict(own)


def _without(context: Context, run: str, language: str, video: str) -> list[UtteranceScore]:
    rows = _rows(context, run, language)
    rest = [row for row in rows if row.block != video]
    if len(rest) == len(rows):
        raise ContractError([f"video {video} has no scored {language} clip in run {run}"])
    return rest


def _rates(context: Context, language: str) -> list[tuple[float, str]]:
    """(rate, run) of every run that scored the language, lowest first."""
    found = []
    for name, run in context.runs.items():
        rows = [row for row in run.scores.results.utterances if row.language == language]
        if rows:
            found.append((_rate(rows), name))
    return sorted(found)


def _nth(context: Context, language: str, n: str) -> tuple[float, str]:
    rates = _rates(context, language)
    if not n.isdigit() or not 1 <= int(n) <= len(rates):
        raise ContractError([f"{language}: rank {n} is not between 1 and {len(rates)}"])
    return rates[int(n) - 1]


def _total(rows: list[UtteranceScore], attribute: str) -> int:
    return sum(getattr(row, attribute) for row in rows)


def _fact_ci(c: Context, run: str, language: str) -> Value:
    low, high = _summary(c, run, language)["ci95"] or (None, None)
    return Value(None, "interval", low=low, high=high)


def _fact_diff_ci(c: Context, a: str, b: str, language: str) -> Value:
    low, high = _comparison(c, a, b, language).ci95 or (None, None)
    return Value(None, "signed_interval", low=low, high=high)


def _fact_clips(c: Context, run: str, language: str, classes: str | None = None) -> Value:
    rows = _rows(c, run, language)
    return Value(sum(1 for row in rows if classes is None or _in_class(c, run, row, classes)), "count")


def _fact_rate_on(c: Context, run: str, language: str, by: str, classes: str) -> Value:
    chosen = {row.id for row in _rows(c, by, language) if _in_class(c, by, row, classes)}
    return Value(_rate([row for row in _rows(c, run, language) if row.id in chosen]), "percent")


def _fact_part(c: Context, run: str, language: str, op: str) -> Value:
    rows = _rows(c, run, language)
    name = {"s": "substitutions", "d": "deletions", "i": "insertions"}[op]
    return Value(_total(rows, name) / _total(rows, "reference_length"), "points")


def _fact_length(c: Context, run: str, language: str) -> Value:
    rows = _rows(c, run, language)
    return Value(sum(_hypothesis_length(row) for row in rows) / _total(rows, "reference_length"), "ratio")


def _fact_adds(c: Context, run: str, language: str, video: str) -> Value:
    return Value(_rate(_rows(c, run, language)) - _rate(_without(c, run, language, video)), "points")


def _fact_widens(c: Context, run: str, language: str, video: str) -> Value:
    return Value(_width(_rows(c, run, language)) / _width(_without(c, run, language, video)), "multiple")


def _fact_video_clips(c: Context, run: str, language: str, video: str) -> Value:
    return Value(sum(row.block == video for row in _rows(c, run, language)), "count")


def _fact_shared(c: Context, language: str) -> Value:
    shared, reference, _, _ = _shared(c, language)
    return Value(shared / reference, "points")


def _fact_shared_share(c: Context, run: str, language: str) -> Value:
    if run not in c.claims[language]:
        raise ContractError([f"run {run} does not claim {language}"])
    shared, _, _, own = _shared(c, language)
    return Value(shared / own[run], "percent")


def _fact_shared_tokens(c: Context, language: str) -> Value:
    tokens = _shared(c, language)[2]
    return Value(None, "text", text=" ".join(token for token, _ in tokens.most_common(TOP_TOKENS)))


FACTS: dict[str, tuple[str, Callable[..., Value]]] = {
    "rate": ("run lang", lambda c, run, lang: Value(_rate(_rows(c, run, lang)), "percent")),
    "ci": ("run lang", _fact_ci),
    "diff": ("run run lang", lambda c, a, b, lang: Value(_comparison(c, a, b, lang).difference, "signed")),
    "diff_ci": ("run run lang", _fact_diff_ci),
    "p": ("run run lang", lambda c, a, b, lang: Value(_comparison(c, a, b, lang).p_value, "p")),
    "clips": ("run lang class?", _fact_clips),
    "rate_on": ("run lang run class", _fact_rate_on),
    "part": ("run lang op", _fact_part),
    "length": ("run lang", _fact_length),
    "without": ("run lang video", lambda c, run, lang, video: Value(_rate(_without(c, run, lang, video)), "percent")),
    "adds": ("run lang video", _fact_adds),
    "widens": ("run lang video", _fact_widens),
    "video_clips": ("run lang video", _fact_video_clips),
    "nth": ("lang rank", lambda c, lang, n: Value(_nth(c, lang, n)[0], "percent")),
    "nth_run": ("lang rank", lambda c, lang, n: Value(None, "text", text=_nth(c, lang, n)[1])),
    "runs": ("lang", lambda c, lang: Value(len(c.claims[lang]), "count")),
    "shared": ("lang", _fact_shared),
    "shared_count": ("lang", lambda c, lang: Value(_shared(c, lang)[0], "count")),
    "shared_share": ("run lang", _fact_shared_share),
    "shared_tokens": ("lang", _fact_shared_tokens),
}


def _lowest(context: Context, run: str, language: str) -> tuple[bool, str]:
    rate, best = _rates(context, language)[0]
    return best == run, f"lowest is {best} at {rate * 100:.1f}%"


def _level(context: Context, a: str, b: str, language: str) -> tuple[bool, str]:
    row = _comparison(context, a, b, language)
    if not row.ci95:
        return False, "no interval"
    return row.ci95[0] <= 0 <= row.ci95[
        1
    ], f"difference {row.difference * 100:+.1f}, interval {row.ci95[0] * 100:+.1f} to {row.ci95[1] * 100:+.1f}"


def _better(context: Context, a: str, b: str, language: str) -> tuple[bool, str]:
    row = _comparison(context, a, b, language)
    if not row.ci95:
        return False, "no interval"
    return row.ci95[
        1
    ] < 0, f"difference {row.difference * 100:+.1f}, interval {row.ci95[0] * 100:+.1f} to {row.ci95[1] * 100:+.1f}"


def _bound(above: bool):
    def check(context: Context, run: str, language: str, limit: float) -> tuple[bool, str]:
        rate = _rate(_rows(context, run, language))
        return (rate > limit) if above else (rate < limit), f"rate {rate * 100:.1f}%"

    return check


CHECKS: dict[str, tuple[str, Callable[..., tuple[bool, str]]]] = {
    "lowest": ("run lang", _lowest),
    "level": ("run run lang", _level),
    "better": ("run run lang", _better),
    "above": ("run lang percent", _bound(True)),
    "below": ("run lang percent", _bound(False)),
}


# ---------- printing ----------

_MINUS = "\u2212"


def _number(value: float, kind: str) -> str:
    if kind == "percent":
        return f"{value * 100:.1f}%"
    if kind == "points":
        return f"{value * 100:.1f}".replace("-", _MINUS)
    if kind == "signed":
        return f"{value * 100:+.1f}".replace("-", _MINUS)
    if kind == "count":
        return f"{int(value):,}"
    if kind == "ratio":
        return f"{value:.2f}"
    if kind == "multiple":
        return f"{value:.1f}\u00d7"
    if kind == "p":
        return "< 0.001" if value < 0.001 else f"{value:.3f}"
    raise ValueError(kind)


def _format(value: Value) -> dict[str, str]:
    if value.kind == "text":
        return {"en": value.text, "zh": value.text}
    if value.kind in ("interval", "signed_interval"):
        if value.low is None:
            return {"en": "not reported", "zh": "未報"}
        kind = "percent" if value.kind == "interval" else "signed"
        low, high = _number(value.low, kind), _number(value.high, kind)
        if value.kind == "interval":
            return {"en": f"{low[:-1]}\u2013{high}", "zh": f"{low[:-1]}\u2013{high}"}
        return {"en": f"{low} to {high}", "zh": f"{low} 至 {high}"}
    if value.number is None or (isinstance(value.number, float) and math.isnan(value.number)):
        return {"en": "n/a", "zh": "無"}
    text = _number(value.number, value.kind)
    return {"en": text, "zh": text}


def _format_range(values: list[Value]) -> dict[str, str]:
    numbers = [value.number for value in values if value.number is not None]
    if not numbers or values[0].kind in ("text", "interval", "signed_interval"):
        raise ContractError(["@claimed takes a fact with one number per run"])
    low, high = _number(min(numbers), values[0].kind), _number(max(numbers), values[0].kind)
    if low == high:
        return {"en": low, "zh": low}
    return {"en": f"{low} to {high}", "zh": f"{low} 至 {high}"}
