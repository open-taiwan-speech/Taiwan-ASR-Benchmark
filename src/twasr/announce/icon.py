"""The project icon for the results page, read at build time from assets/icon/ (make_icon.py writes it).

The favicon is the small mark, four bars in the icon's colours on its navy square, since the island blurs into a
sliver at 16 px. It is inlined as data URIs (the SVG, and a 32 px PNG for browsers without SVG favicons), so the
page stays one self-contained file. iOS takes no data URI for its home-screen icon, so the 180 px navy PNG is written
beside the page as apple-touch-icon.png. The link-preview card draws its island from icon-transparent.svg. An
installed package carries the folder in twasr/_shipped/icon (pyproject.toml puts it there); a source checkout
reads assets/icon in place. A missing file stops the build.
"""

import base64
from dataclasses import dataclass
from pathlib import Path

from twasr.contract import ContractError
from twasr.data import shipped

FOLDER = "assets/icon"
FILES = {"svg": "icon-small.svg", "png32": "icon-small-32.png", "touch": "icon-navy-180.png"}
TOUCH = "apple-touch-icon.png"  # the file name beside the page


@dataclass(frozen=True)
class Icons:
    svg: bytes
    png32: bytes
    touch: bytes

    def inline(self) -> str:
        """The two icon links that are data URIs: all a page needs when it may be served at any path."""
        svg = base64.b64encode(self.svg).decode()
        png = base64.b64encode(self.png32).decode()
        return (
            f'<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,{svg}">\n'
            f'<link rel="icon" type="image/png" sizes="32x32" href="data:image/png;base64,{png}">'
        )

    def head(self) -> str:
        """The head's icon links: two data URIs and the touch icon beside the page. No link fetches anything."""
        return f'{self.inline()}\n<link rel="apple-touch-icon" sizes="180x180" href="{TOUCH}">'


def icon_files(*names: str, folder: Path | None = None) -> dict[str, bytes]:
    """The named files of assets/icon, from the checkout or the installed package; a missing one stops the build."""
    folder = folder or shipped(FOLDER)
    if folder is None:
        raise ContractError([f"the project icon is missing: no {FOLDER} folder in the checkout or the package"])
    missing = [name for name in names if not (folder / name).is_file()]
    if missing:
        raise ContractError([f"the project icon is missing: {', '.join(missing)} not in {folder}"])
    return {name: (folder / name).read_bytes() for name in names}


def load_icons(folder: Path | None = None) -> Icons:
    found = icon_files(*FILES.values(), folder=folder)
    return Icons(**{key: found[name] for key, name in FILES.items()})
