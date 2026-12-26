"""Makers' marks under the overview's vertical bars and in its picker: files in the package, nothing fetched.

`maker-marks/manifest.json` records each mark as it was delivered, by a short key: its file (.svg or .png, in
the same folder), its type, its size in bytes, the letters of its fallback tile, where it came from
(`source_url`, `source_page`, `source_kind`) and the day it was `fetched`. `maker-marks/marks.toml` names the
key for each maker, by the maker's name exactly as the copy file writes it in English:

    "MediaTek Research" = "mediatek-research"

A maker with a line is drawn with its mark: the file's bytes as they are, as a data: URI in one CSS class every
bar of that maker uses, so nothing in the file (an SVG's own style rule, say) reaches the page; in the same
square, with the same inset, on the same light plate in both themes. A maker without a line gets a neutral
tile with its initials, and the build says so. A line naming a key the manifest lacks, or a file that is
missing, not the size the manifest records, not the image it claims to be, or that links outside itself or
holds a script, stops the build: no page ships a broken image. What each maker publishes about its marks is
recorded in `maker-marks/SOURCES.md`.
"""

import base64
import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from twasr.contract import ContractError

MARKS = Path(__file__).parent / "maker-marks"
FILE = re.compile(r"^[a-z0-9][a-z0-9-]*\.(svg|png)$")
TILE = re.compile(r"^[A-Z0-9]{1,2}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LIMIT = 64 * 1024
# Drawn as an image, an SVG cannot fetch or run anything; these are refused anyway, so the file says so itself.
FORBIDDEN = re.compile(
    r"<\s*(script|foreignObject|iframe|object|embed)\b"
    r"|\son[a-z]+\s*="
    r"|(?:href|src)\s*=\s*[\"'](?!#|data:)"
    r"|url\(\s*[\"']?(?!#|data:)"
    r"|@import|javascript:",
    re.I,
)


@dataclass(frozen=True)
class Mark:
    cls: str  # the CSS class that draws it
    rule: str  # that class's rule: the file as a data: URI


def load_marks(folder: Path = MARKS) -> dict[str, Mark]:
    """The marks in `folder`, by maker name as the copy file writes it in English; none without a mapping."""
    mapping = folder / "marks.toml"
    if not mapping.is_file():
        return {}
    try:
        makers = tomllib.loads(mapping.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ContractError([f"{mapping}: not valid TOML ({exc})"]) from None
    try:
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ContractError([f"{folder / 'manifest.json'}: not readable JSON ({exc})"]) from None
    problems: list[str] = []
    marks: dict[str, Mark] = {}
    for index, (name, key) in enumerate(makers.items()):
        at = f"{mapping.name} [{name!r}]"
        if not isinstance(key, str) or not isinstance(manifest.get(key), dict):
            problems.append(f"{at}: names {key!r}, which manifest.json lacks")
            continue
        found = _mark(folder, f"manifest.json [{key!r}]", manifest[key], f"mk-{index}", problems)
        if found:
            marks[name] = found
    if problems:
        raise ContractError(problems)
    return marks


def _mark(folder: Path, at: str, entry: dict, cls: str, problems: list[str]) -> Mark | None:
    before = len(problems)
    file = entry.get("file")
    kind = FILE.match(file) if isinstance(file, str) else None
    if not kind or not (folder / file).is_file():
        problems.append(f"{at}: file {file!r} is not an .svg or .png in {folder.name}/ (lower case, digits, -)")
    elif entry.get("type") != kind[1]:
        problems.append(f"{at}: type is {entry.get('type')!r}, but {file} is {kind[1]}")
    if not isinstance(entry.get("tile"), str) or not TILE.match(entry["tile"]):
        problems.append(f"{at}: tile is one or two capitals or digits")
    if not isinstance(entry.get("source_url"), str) or not entry["source_url"].startswith("https://"):
        problems.append(f"{at}: source_url is an https:// address")
    if not isinstance(entry.get("fetched"), str) or not DATE.match(entry["fetched"]):
        problems.append(f"{at}: fetched is the day it was taken, YYYY-MM-DD")
    if len(problems) > before:
        return None
    data = (folder / file).read_bytes()
    if len(data) != entry.get("bytes"):
        problems.append(f"{at}: {file} is {len(data)} bytes, not the {entry.get('bytes')} the manifest records")
    elif len(data) > LIMIT:
        problems.append(f"{at}: {file} is over {LIMIT // 1024} KiB")
    elif kind[1] == "png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        problems.append(f"{at}: {file} is not a PNG")
    elif kind[1] == "svg":
        text = data.decode("utf-8", "replace")
        root = re.search(r"<svg\b([^>]*)>", text)
        if not root or not re.search(r"\bviewBox\s*=", root[1]) or "</svg>" not in text:
            problems.append(f"{at}: {file} is not an <svg> with a viewBox")
        elif FORBIDDEN.search(text):
            problems.append(f"{at}: {file} links outside itself or holds a script")
    if len(problems) > before:
        return None
    if kind[1] == "png":
        uri = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
    else:  # every <, >, quote and space escaped: the bytes reach the image, never the page's markup
        uri = "data:image/svg+xml," + quote(data.decode("utf-8"), safe="!$&'()*+,-./:;=?@_~")
    return Mark(cls, f'.{cls}{{background-image:url("{uri}")}}')
