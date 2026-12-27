"""The copy file of `twasr announce`: what the page says, and the facts and checks that tie it to the data.

`load_copy` parses the TOML and lints everything that needs no scores: block types and fields, the
grammar of every fact and check, footnote ids and the run names, which must be in the model registry.
What it returns is trusted by the renderer. Whether a check holds is decided later, on the data.
"""

import re
import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from twasr.contract import ContractError

LANGUAGES = ("zh-TW", "nan-TW", "hak-TW", "en")
SETS = ("@all", "@claimed", "@unclaimed", "@api", "@open", "@level", "@mismatch")
BEST = "@best"
RESERVED_IDS = ("zh", "en")  # #en and #zh select the page language
EMAIL = re.compile(r"[^@\s<>\"'&]+@[^@\s<>\"'&]+\.[a-z]{2,}", re.I)
TARGET = "@"  # a link whose href is @name points at [page.targets.name]: a link when live, words when not
HTTPS = re.compile(r"https://[^\s\"'<>]+")
TEMPLATES = {"model": "{run}", "language": "{lang}"}  # deep-link templates a target may carry, and their slot

# Argument kinds: run (a run name or @best), lang, set, scope (a language or total), n (a whole number
# from 1), number, percent (a number with %), date (YYYY-MM-DD), day (a date, or revision: the run's
# pinned-revision date from the registry), which (min, max, median, or after followed by a day).
# A trailing ? makes the argument optional.
FACTS: dict[str, tuple[str, ...]] = {
    "rate": ("run", "lang"),
    "ci": ("run", "lang"),
    "per100": ("run", "lang"),
    "diff": ("run", "run", "lang"),
    "diff_ci": ("run", "run", "lang"),
    "name": ("run", "lang?"),
    "names": ("set", "lang"),
    "min": ("set", "lang"),
    "max": ("set", "lang"),
    "range": ("set", "lang"),
    "spread": ("set", "lang"),
    "lead": ("set", "lang"),
    "nth": ("set", "lang", "n"),
    "count": ("set", "lang"),
    "count_within": ("set", "lang", "number"),
    "count_above": ("set", "lang", "percent"),
    "count_below": ("set", "lang", "percent"),
    "clips": ("scope",),
    "episodes": ("scope",),
    "hours": ("scope",),
    "models": (),
    "open_models": (),
    "api_models": (),
    "experiments": (),
    "normaliser": (),
    "generated": (),
    "label": (),
    "dataset_version": (),
    "episode_ratio": ("run", "lang", "which", "day?"),
    "others": ("run", "lang"),
    "episodes_after": ("lang", "date"),
    "revision_date": ("run",),
    "count_after_revision": ("run", "lang"),
    "mismatched": (),
    "predates_all": (),
    "count_predates_all": (),
    "count_experimental": (),
    "published_range": ("lang",),
    "published_months": ("scope",),
    "channels": ("scope",),
    "run_dates": (),
    "programmes": ("lang",),
    "programme": ("lang", "n"),
    "programme_share": ("lang", "n"),
    "episode_share": ("lang",),
    "clip_min": (),
    "clip_max": (),
    "licenses": ("set",),
}
WHICH = ("min", "max", "median", "after")
TEXT_FACTS = (
    "ci",
    "diff_ci",
    "name",
    "names",
    "range",
    "normaliser",
    "generated",
    "label",
    "dataset_version",
    "revision_date",
    "predates_all",
    "published_range",
    "published_months",
    "channels",
    "run_dates",
    "licenses",
    "programme",
)
REVISION = "revision"  # in place of a date: the run's pinned-revision date
CHECKS: dict[str, tuple[str, ...]] = {
    "level": ("run", "run", "lang"),
    "separable": ("run", "run", "lang"),
    "lower": ("run", "run", "lang"),
    "lowest": ("run", "set", "lang"),
    "above": ("run", "lang", "percent"),
    "below": ("run", "lang", "percent"),
    "claims": ("run", "lang"),
    "unclaimed": ("run", "lang"),
    "experimental": ("run", "lang"),
    "level_best": ("set", "set", "lang"),
    "episode_ratio_below": ("run", "lang", "number"),
    "episode_ratio_above": ("run", "lang", "number"),
    "noncommercial": ("set",),
    "live": ("target",),  # [page.targets.<name>] is live: for words that are true only once it is public
}
OPERATORS = ("<", "<=", ">", ">=", "==")

COMMON = {"type", "id", "checks"}
ITEM_FIELDS = {"lead": "text", "text": "text", "checks": "list", "q": "text", "a": "text", "key": "str"}
BLOCKS: dict[str, dict[str, str]] = {
    "stats": {
        "languages": "langs!",
        "label": "text!",
        "group": "text!",
        "single": "text!",
        "short": "text",
        "short_single": "text",
        "caveat": "text",
        "footnote": "fn",
        "note": "notes",
        "annotation": "annotations",
    },
    "caveats": {"title": "text!", "item": "items!"},
    "sources": {"title": "text!", "languages": "langs!", "note": "text", "short": "text", "more": "text"},
    "findings": {"title": "text!", "item": "items!", "note": "text"},
    "heading": {"text": "text!", "id": "str!", "fold": "any"},  # fold = true: what follows, to the next heading, closes
    "prose": {"text": "text!"},
    "chart": {
        "chart": "str!",
        "id": "str!",
        "title": "text!",
        "subtitle": "text",
        "caption": "text",
        "languages": "langs",
        "language": "lang",
        "unclaimed": "str",
        "annotation": "annotations",
        "family": "families",
        "from": "run",
        "to": "run",
        "sort": "lang",  # a matrix's rows start sorted by this language (with script on)
    },
    "example": {
        "id": "str",
        "language": "lang!",
        "reference_type": "str!",
        "title": "text!",
        "spoken": "spoken",
        "reference_label": "text",
        "reference": "str!",
        "output": "outputs!",
        "clip": "any",
    },
    "table": {
        "speed_note": "text!",
        "experiments_title": "text!",
        "experiments_note": "text",
        "mismatch_title": "text",
        "mismatch_note": "text",
    },
    "method": {"item": "items!"},
    "faq": {"title": "text", "item": "items!"},
    "footnotes": {"title": "text"},
    "code": {"text": "str!"},
    "links": {"item": "links!"},
    "get": {"title": "text", "brief": "any"},  # [page] get: where the code, the data and the maintainer are
}
CHART_FIELDS = {
    "matrix": {"languages"},
    "bars": {"language", "unclaimed"},
    "pair": {"from", "to", "languages"},
}
# Placeholders a block fills itself, by (block type, field).
LOCALS = {
    ("stats", "label"): {"metric"},
    ("stats", "group"): {"count"},
    ("stats", "short"): {"model", "rest"},
    ("stats", "short_single"): {"model"},
}

_INLINE = re.compile(
    r"\{(?P<fact>[^{}\n]+)\}"
    r"|\*\*(?P<bold>.+?)\*\*"
    r"|`(?P<code>[^`\n]+)`"
    r"|\[\^(?P<note>[A-Za-z0-9_-]+)\]"
    r"|\[(?P<label>[^\]\n]+)\]\((?P<href>[^()\s]+)\)",
    re.S,
)
_SAFE_HREF = re.compile(r"(https?://|#|\.{0,2}/|[A-Za-z0-9_.-]+(?:[/?#]|$))")


@dataclass(frozen=True)
class Piece:
    """One run of inline text: plain text, a fact, bold or code text, a footnote reference or a link."""

    kind: str  # text | fact | bold | code | note | link
    value: str = ""
    children: tuple["Piece", ...] = ()
    href: str = ""


@dataclass(frozen=True)
class Copy:
    page: dict[str, Any]
    languages: dict[str, dict[str, str]]  # code -> name text, in page order
    models: dict[str, dict[str, Any]]  # run name -> label, maker
    footnotes: dict[str, dict[str, str]]
    blocks: tuple[dict[str, Any], ...]
    warnings: tuple[str, ...] = field(default=())


def where(block: dict[str, Any], index: int) -> str:
    """How an error names a block: its id, or its position and type."""
    return f"block {block['id']!r}" if block.get("id") else f"block {index + 1} ({block.get('type', '?')})"


def paragraphs(text: str) -> list[list[Piece]]:
    """A text field as paragraphs of inline pieces. A blank line starts a new paragraph."""
    return [pieces(part.strip()) for part in re.split(r"\n\s*\n", text) if part.strip()]


def pieces(text: str) -> list[Piece]:
    found: list[Piece] = []
    at = 0
    for match in _INLINE.finditer(text):
        if match.start() > at:
            found.append(Piece("text", text[at : match.start()]))
        if match["fact"] is not None:
            found.append(Piece("fact", match["fact"].strip()))
        elif match["bold"] is not None:
            found.append(Piece("bold", children=tuple(pieces(match["bold"]))))
        elif match["code"] is not None:
            found.append(Piece("code", match["code"]))
        elif match["note"] is not None:
            found.append(Piece("note", match["note"]))
        else:
            found.append(Piece("link", match["label"], href=match["href"]))
        at = match.end()
    if at < len(text):
        found.append(Piece("text", text[at:]))
    return found


def parse_args(kinds: tuple[str, ...], tokens: list[str]) -> list[Any]:
    """Arguments of a fact or check, by kind. Raises ValueError naming what is wrong."""
    required = [kind for kind in kinds if not kind.endswith("?")]
    if not len(required) <= len(tokens) <= len(kinds):
        want = " ".join(kinds) or "no arguments"
        raise ValueError(f"takes {want}, got {' '.join(tokens) or 'nothing'}")
    values = [_arg(kind.rstrip("?"), token) for kind, token in zip(kinds, tokens, strict=False)]
    if "which" in kinds and (values[kinds.index("which")] == "after") != (len(values) > kinds.index("which") + 1):
        raise ValueError("min, max and median take nothing more; after takes a date or revision: after YYYY-MM-DD")
    if BEST in tokens and not any(kind.rstrip("?") == "lang" for kind in kinds[: len(tokens)]):
        raise ValueError(f"{BEST} needs a language")
    return values


def _arg(kind: str, token: str) -> Any:
    if kind == "run":
        if token.startswith("@") and token != BEST:
            raise ValueError(f"{token} is not a run; a run is a run name or {BEST}")
        return token
    if kind == "lang":
        if token not in LANGUAGES:
            raise ValueError(f"{token} is not a language; use one of {', '.join(LANGUAGES)}")
        return token
    if kind == "set":
        if token not in SETS:
            raise ValueError(f"{token} is not a set; use one of {', '.join(SETS)}")
        return token
    if kind == "scope":
        if token not in (*LANGUAGES, "total"):
            raise ValueError(f"{token} is not a language or total")
        return token
    if kind == "n":
        if not token.isdigit() or int(token) < 1:
            raise ValueError(f"{token} is not a whole number from 1")
        return int(token)
    if kind == "day" and token == REVISION:
        return token
    if kind in ("date", "day"):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", token):
            raise ValueError(f"{token} is not a date; write YYYY-MM-DD")
        try:
            date.fromisoformat(token)
        except ValueError:
            raise ValueError(f"{token} is not a date") from None
        return token
    if kind == "target":
        return token
    if kind == "which":
        if token not in WHICH:
            raise ValueError(f"{token} is not one of {', '.join(WHICH)}")
        return token
    if kind == "percent":
        if not token.endswith("%"):
            raise ValueError(f"{token} needs a % sign")
        return _number(token[:-1])
    return _number(token)


def _number(token: str) -> float:
    try:
        return float(token)
    except ValueError:
        raise ValueError(f"{token} is not a number") from None


def parse_fact(text: str) -> tuple[str, list[Any]]:
    name, *tokens = text.split()
    if name not in FACTS:
        raise ValueError(f"unknown fact {name!r}")
    try:
        return name, parse_args(FACTS[name], tokens)
    except ValueError as exc:
        raise ValueError(f"fact {{{text}}}: {exc}") from None


def parse_check(text: str) -> tuple[str, Any]:
    """("compare", (left fact, operator, right fact or number)) or (check name, arguments)."""
    tokens = text.split()
    if not tokens:
        raise ValueError("empty check")
    operators = [index for index, token in enumerate(tokens) if token in OPERATORS]
    if operators:
        (at,) = operators[:1]
        left, op, right = tokens[:at], tokens[at], tokens[at + 1 :]
        try:
            fact_left = _numeric(" ".join(left))
            if len(right) == 1 and right[0] not in FACTS:
                fact_right: Any = _number(right[0].removesuffix("%"))
            else:
                fact_right = _numeric(" ".join(right))
        except ValueError as exc:
            raise ValueError(f"check {text!r}: {exc}") from None
        return "compare", (fact_left, op, fact_right)
    name = tokens[0]
    if name not in CHECKS:
        raise ValueError(f"unknown check {name!r} in {text!r}")
    try:
        return name, parse_args(CHECKS[name], tokens[1:])
    except ValueError as exc:
        raise ValueError(f"check {text!r}: {exc}") from None


def _numeric(text: str) -> tuple[str, list[Any]]:
    if not text:
        raise ValueError("a comparison needs a fact on each side")
    name, args = parse_fact(text)
    if name in TEXT_FACTS:
        raise ValueError(f"{name} is text, not a number")
    return name, args


def runs_named(kind: str, args: list[Any], kinds: tuple[str, ...]) -> list[str]:
    return [value for value, k in zip(args, kinds, strict=False) if k.rstrip("?") == "run" and value != BEST]


def load_copy(path: Path, registry: set[str] | None) -> Copy:
    """Parse and lint a copy file. `registry` is the set of known run names; None skips that check."""
    try:
        with path.open("rb") as file:
            raw = tomllib.load(file)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ContractError([f"{path}: {exc}"]) from None
    return lint(raw, registry, str(path))


def lint(raw: dict[str, Any], registry: set[str] | None, source: str = "copy") -> Copy:
    problems: list[str] = []
    warnings: list[str] = []
    linter = _Linter(raw, registry, problems)
    copy = linter.run()
    if problems:
        raise ContractError([f"{source}: {problem}" for problem in problems])
    referenced = linter.referenced
    warnings += [f"footnote {name!r} is never referenced" for name in copy.footnotes if name not in referenced]
    return Copy(copy.page, copy.languages, copy.models, copy.footnotes, copy.blocks, tuple(warnings))


class _Linter:
    def __init__(self, raw: dict[str, Any], registry: set[str] | None, problems: list[str]):
        self.raw, self.registry, self.problems = raw, registry, problems
        self.referenced: set[str] = set()
        self.footnotes: dict[str, dict[str, str]] = {}
        page = raw.get("page", {})
        self.targets: dict[str, Any] = page.get("targets", {}) if isinstance(page, dict) else {}

    def run(self) -> Copy:
        raw = self.raw
        unknown = set(raw) - {"page", "languages", "models", "footnotes", "block"}
        if unknown:
            self.problems.append(f"unknown table {', '.join(sorted(unknown))}")
        languages = raw.get("languages", {})
        for code, entry in languages.items():
            if code not in LANGUAGES:
                self.problems.append(f"[languages.{code}]: not a language; use one of {', '.join(LANGUAGES)}")
            self.text(f"[languages.{code}] name", entry.get("name"))
        if set(languages) != set(LANGUAGES):
            self.problems.append(f"[languages] must name each of {', '.join(LANGUAGES)}")
        models = raw.get("models", {})
        for name, entry in models.items():
            self.run_name(f"[models.{name}]", name)
            label = entry.get("label")
            if isinstance(label, dict):
                self.text(f"[models.{name}] label", label, notes=False)
            elif not isinstance(label, str):
                self.problems.append(f"[models.{name}]: needs a label: a string, or a table with zh and en")
            maker = entry.get("maker")
            if isinstance(maker, dict):
                self.text(f"[models.{name}] maker", maker, notes=False)
            elif maker is not None and not isinstance(maker, str):
                self.problems.append(f"[models.{name}]: maker is a string, or a table with zh and en")
        self.footnotes = raw.get("footnotes", {})
        for name, entry in self.footnotes.items():
            self.text(f"[footnotes.{name}]", entry, notes=False)
        page = raw.get("page", {})
        self.page(page)
        blocks = raw.get("block", [])
        ids = [block.get("id") for block in blocks if block.get("id")]
        for name in sorted({name for name in ids if ids.count(name) > 1}):
            self.problems.append(f"block id {name!r} is used more than once")
        for name in ids:
            if name in RESERVED_IDS:
                self.problems.append(f"block id {name!r} is reserved for the language switch (#{name})")
        for item in page.get("nav", []):
            href = item.get("href", "")
            if not (href.startswith("#") and href[1:] in ids):
                self.problems.append(f"[page] nav: {href!r} is not the id of a block")
        for index, block in enumerate(blocks):
            self.block(block, index)
        return Copy(page, languages, models, self.footnotes, tuple(blocks))

    def page(self, page: dict[str, Any]) -> None:
        for name in ("kicker", "title", "deck", "standing_note", "rendering_note"):
            self.text(f"[page] {name}", page.get(name))
        for name in ("about", "short", "byline", "experimental_note", "head_title", "description", "provenance"):
            if name in page:
                self.text(f"[page] {name}", page[name])
        if "targets" in page:
            self.targets_table(page["targets"])
        if "card" in page:
            self.card(page["card"])
        for index, item in enumerate(page.get("get", [])):  # each a destination: a target, or the maintainer's mail
            at = f"[page] get[{index + 1}]"
            if "heading" in item:  # a sub-heading printed above this row
                self.text(f"{at} heading", item["heading"], notes=False)
            self.item(at, {key: value for key, value in item.items() if key != "heading"}, "links")
            if item.get("key") not in (None, "email") or ("key" in item) == ("href" in item):
                self.problems.append(f"{at}: give an href (@target) or key = 'email'")
            elif "href" in item and not str(item["href"]).startswith(TARGET):
                self.problems.append(f"{at}: href must name a target, '@name'")
        ids = {block.get("id") for block in self.raw.get("block", [])}
        for index, item in enumerate(page.get("actions", [])):  # links under the deck; one with short is in the header
            at = f"[page] actions[{index + 1}]"
            self.text(at, {"zh": item.get("zh"), "en": item.get("en")})
            if "short" in item:
                self.text(f"{at} short", item["short"])
            href = str(item.get("href", ""))
            if href.startswith(TARGET):
                if href[1:] not in page.get("targets", {}):
                    self.problems.append(f"{at}: {href!r} is not a target in [page.targets]")
                elif "short" in item:
                    self.problems.append(f"{at}: an action that names a target cannot have a short label")
            elif not (href.startswith("#") and href[1:] in ids):
                self.problems.append(f"{at}: {href!r} is not the id of a block")
        self.checks("[page]", page.get("checks", []))
        if "contact" in page:
            self.contact(page["contact"])
        for index, tag in enumerate(page.get("tags", [])):
            self.text(f"[page] tags[{index}]", tag)
        for index, item in enumerate(page.get("nav", [])):
            self.text(f"[page] nav[{index}]", {"zh": item.get("zh"), "en": item.get("en")})
        known = {
            "kicker",
            "short",
            "tags",
            "title",
            "deck",
            "nav",
            "standing_note",
            "rendering_note",
            "about",
            "byline",
        }
        known |= {"experimental_note", "checks", "targets", "head_title", "description", "card", "get", "provenance"}
        known |= {"actions"}
        unknown = set(page) - known - {"contact"}
        if unknown:
            self.problems.append(f"[page]: unknown field {', '.join(sorted(unknown))}")

    def targets_table(self, targets: Any) -> None:
        """[page.targets.<name>] = { href, live }: where a link goes, and whether it is public yet. The one switch
        to flip when something opens. A live target needs an https address; one not live may have none yet."""
        if not isinstance(targets, dict):
            self.problems.append("[page] targets: must be a table of { href = …, live = … }")
            return
        for name, target in targets.items():
            label = f"[page.targets.{name}]"
            if not isinstance(target, dict):
                self.problems.append(f"{label}: must be {{ href = …, live = … }}")
                continue
            for key in set(target) - {"href", "live", "text", "unlisted", *TEMPLATES}:
                self.problems.append(f"{label}: unknown field {key!r}")
            for key, slot in TEMPLATES.items():  # an address in the target per model or language; empty is off
                template = target.get(key, "")
                if template and not (isinstance(template, str) and HTTPS.fullmatch(template) and slot in template):
                    self.problems.append(f"{label}: {key} {template!r} is not an https:// address with {slot}")
            if not isinstance(target.get("unlisted", False), bool) or not isinstance(target.get("text", ""), str):
                self.problems.append(f"{label}: unlisted is true or false, text a string")
            if not isinstance(target.get("live"), bool):
                self.problems.append(f"{label}: live must be true or false")
            href = target.get("href")
            if href is None:
                if target.get("live"):
                    self.problems.append(f"{label}: a live target needs an href")
            elif not isinstance(href, str) or not HTTPS.fullmatch(href):
                self.problems.append(f"{label}: href {href!r} is not an https:// address")

    def target(self, label: str, href: str) -> None:
        if href[len(TARGET) :] not in self.targets:
            self.problems.append(f"{label}: link target {href!r} is not in [page.targets]")

    def card(self, card: Any) -> None:
        """[page.card] = { top }: the name set down the link-preview image's right edge."""
        if not isinstance(card, dict):
            self.problems.append("[page] card: must be { top = { zh, en } }")
            return
        for key in set(card) - {"top"}:
            self.problems.append(f"[page] card: unknown field {key!r}")
        self.text("[page] card.top", card.get("top"), notes=False)

    def contact(self, contact: Any) -> None:
        """[page] contact = { name = { zh, en }, email }: the words before the address, and the address."""
        if not isinstance(contact, dict) or not {"name", "email"} <= set(contact) <= {"name", "email", "also"}:
            self.problems.append("[page] contact: must be { name = { zh = …, en = … }, email = …, also = '@target' }")
            return
        if "also" in contact:  # another way to reach the maintainer, a target such as a social account
            if not (isinstance(contact["also"], str) and contact["also"].startswith(TARGET)):
                self.problems.append("[page] contact.also: must name a target, '@name'")
            else:
                self.target("[page] contact.also", contact["also"])
        self.text("[page] contact.name", contact["name"])
        if not isinstance(contact["email"], str) or not EMAIL.fullmatch(contact["email"]):
            self.problems.append(f"[page] contact.email: {contact['email']!r} is not an email address")

    def block(self, block: dict[str, Any], index: int) -> None:
        name = where(block, index)
        kind = block.get("type")
        if kind not in BLOCKS:
            self.problems.append(f"{name}: unknown block type {kind!r}")
            return
        fields = BLOCKS[kind]
        if kind == "chart":
            chart = block.get("chart")
            if chart not in CHART_FIELDS:
                self.problems.append(f"{name}: unknown chart {chart!r}; use one of {', '.join(CHART_FIELDS)}")
                return
            for needed in CHART_FIELDS[chart]:
                if needed not in block:
                    self.problems.append(f"{name}: a {chart} chart needs {needed}")
            if chart == "bars" and block.get("unclaimed") not in ("plot", "list"):
                self.problems.append(f"{name}: unclaimed must be plot or list")
            if "family" in block and chart != "matrix":
                self.problems.append(f"{name}: family is for a matrix chart, whose picker offers the groups")
            if "sort" in block and (chart != "matrix" or block["sort"] not in block.get("languages", [])):
                self.problems.append(f"{name}: sort is for a matrix chart, and names one of its languages")
        if kind == "heading" and not isinstance(block.get("fold", False), bool):
            self.problems.append(f"{name}: fold is true or false")
        if kind == "sources" and ("short" in block) != ("more" in block):
            self.problems.append(
                f"{name}: short and more go together (the phone's sentence and its disclosure's label)"
            )
        if kind == "example" and "clip" in block:
            self.problems.append(
                f"{name}: names a clip. Real clips are for the gated build only; the public page shows illustrations"
            )
        for key in set(block) - COMMON - set(fields):
            self.problems.append(f"{name}: unknown field {key!r} for a {kind} block")
        for key, spec in fields.items():
            if spec.endswith("!") and key not in block:
                self.problems.append(f"{name}: needs {key}")
            if key in block:
                self.field(name, kind, key, spec.rstrip("!"), block[key])
        self.checks(name, block.get("checks", []))

    def field(self, name: str, kind: str, key: str, spec: str, value: Any) -> None:
        label = f"{name} {key}"
        if spec == "text":
            self.text(label, value, local=LOCALS.get((kind, key), set()))
        elif spec in ("str", "run"):
            if not isinstance(value, str):
                self.problems.append(f"{label}: must be a string")
            elif spec == "run":
                self.run_name(label, value)
        elif spec == "lang":
            if value not in LANGUAGES:
                self.problems.append(f"{label}: {value!r} is not a language")
        elif spec == "langs":
            if not value or any(code not in LANGUAGES for code in value):
                self.problems.append(f"{label}: must list languages among {', '.join(LANGUAGES)}")
        elif spec == "fn":
            self.note(label, value)
        elif spec == "notes":
            for code, text in value.items():
                self.text(f"{label}.{code}", text)
        elif spec == "items" or spec == "links":
            for position, item in enumerate(value):
                self.item(f"{label}[{position + 1}]", item, spec)
        elif spec == "annotations":
            for position, item in enumerate(value):
                self.run_name(f"{label}[{position + 1}] run", item.get("run", ""))
                self.note(f"{label}[{position + 1}] footnote", item.get("footnote"))
        elif spec == "families":  # the matrix picker's groups of models: a label and the runs it adds
            for position, item in enumerate(value):
                at = f"{label}[{position + 1}]"
                for key in set(item) - {"label", "runs"}:
                    self.problems.append(f"{at}: unknown field {key!r}")
                self.text(f"{at} label", item.get("label"), notes=False)
                runs = item.get("runs")
                if not runs or not isinstance(runs, list) or not all(isinstance(run, str) for run in runs):
                    self.problems.append(f"{at}: runs must list run names")
                    continue
                for run in runs:
                    self.run_name(f"{at} runs", run)
        elif spec == "spoken":
            self.text(f"{label} label", value.get("label"))
            if not isinstance(value.get("text"), str):
                self.problems.append(f"{label}: needs text")
        elif spec == "outputs":
            for position, item in enumerate(value):
                self.text(f"{label}[{position + 1}] label", item.get("label"))
                if not isinstance(item.get("text"), str):
                    self.problems.append(f"{label}[{position + 1}]: needs text")

    def item(self, label: str, item: dict[str, Any], spec: str) -> None:
        allowed = {"key", "label", "text", "href"} if spec == "links" else set(ITEM_FIELDS)
        for key in set(item) - allowed:
            self.problems.append(f"{label}: unknown field {key!r}")
        if spec == "links":
            self.text(f"{label} label", item.get("label"))
            if "text" in item:
                self.text(f"{label} text", item["text"])
            href = item.get("href", "")
            if isinstance(href, str) and href.startswith(TARGET):
                self.target(label, href)
            elif item.get("key") not in ("explorer", "email") and not _SAFE_HREF.match(href):
                self.problems.append(f"{label}: needs an href, or key = 'explorer'")
            return
        for key, value in item.items():
            if ITEM_FIELDS.get(key) == "text":
                self.text(f"{label} {key}", value)
        self.checks(label, item.get("checks", []))

    def checks(self, label: str, checks: Any) -> None:
        if not isinstance(checks, list):
            self.problems.append(f"{label}: checks must be a list")
            return
        for text in checks:
            try:
                kind, args = parse_check(text)
            except ValueError as exc:
                self.problems.append(f"{label}: {exc}")
                continue
            if kind == "compare":
                for side in (args[0], args[2]):
                    if isinstance(side, tuple):
                        self.fact_runs(label, *side)
            else:
                for run in runs_named(kind, args, CHECKS[kind]):
                    self.run_name(f"{label} check {text!r}", run)
                if kind == "live" and args[0] not in self.targets:
                    self.problems.append(f"{label}: check {text!r}: no target {args[0]!r} in [page.targets]")

    def text(self, label: str, value: Any, *, local: set[str] = frozenset(), notes: bool = True) -> None:
        if not (isinstance(value, dict) and isinstance(value.get("zh"), str) and isinstance(value.get("en"), str)):
            self.problems.append(f"{label}: must be {{ zh = ..., en = ... }}")
            return
        seen = {}
        for language in ("zh", "en"):
            seen[language] = self.inline(label, value[language], local, notes)
        if notes and seen["zh"] != seen["en"]:
            self.problems.append(
                f"{label}: zh and en cite different footnotes ({sorted(seen['zh'])} and {sorted(seen['en'])})"
            )

    def inline(self, label: str, text: str, local: set[str], notes: bool) -> set[str]:
        cited: set[str] = set()
        for paragraph in paragraphs(text):
            stack = list(paragraph)
            while stack:
                piece = stack.pop()
                stack += piece.children
                if piece.kind == "fact" and piece.value not in local:
                    try:
                        name, args = parse_fact(piece.value)
                    except ValueError as exc:
                        self.problems.append(f"{label}: {exc}")
                        continue
                    self.fact_runs(label, name, args)
                elif piece.kind == "note":
                    if not notes:
                        self.problems.append(f"{label}: a footnote cannot cite another footnote")
                    self.note(label, piece.value)
                    cited.add(piece.value)
                elif piece.kind == "link" and piece.href.startswith(TARGET):
                    self.target(label, piece.href)
                elif piece.kind == "link" and not _SAFE_HREF.match(piece.href):
                    self.problems.append(f"{label}: link {piece.href!r} is not an http(s), anchor or relative URL")
        return cited

    def fact_runs(self, label: str, name: str, args: list[Any]) -> None:
        for run in runs_named(name, args, FACTS[name]):
            self.run_name(label, run)

    def note(self, label: str, name: Any) -> None:
        if name not in self.footnotes:
            self.problems.append(f"{label}: unknown footnote {name!r}")
        else:
            self.referenced.add(name)

    def run_name(self, label: str, name: str) -> None:
        if self.registry is not None and name not in self.registry:
            self.problems.append(f"{label}: run {name!r} is not in the model registry")
