"""The results page's icon: the project icon from assets/icon/, inlined as data URIs, an apple-touch-icon file
beside the page, and theme colours that match the page's own background, so the icon cannot go missing."""

import base64
import re
import struct
from pathlib import Path

import pytest

from tests.test_announce import COPY, build, world, write_copy  # noqa: F401  (world is a fixture)
from twasr.announce.icon import FILES, TOUCH, load_icons
from twasr.cli import main
from twasr.contract import ContractError

ROOT = Path(__file__).resolve().parents[1]
ICON = ROOT / "assets" / "icon"


@pytest.fixture(scope="module")
def head(world, tmp_path_factory):  # noqa: F811
    copy = write_copy(tmp_path_factory.mktemp("icon") / "copy.toml", text=COPY)
    return build(world, copy).html.split("</head>", 1)[0]


def png_size(data: bytes) -> tuple[int, int]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR"
    return struct.unpack(">II", data[16:24])


def test_the_head_inlines_the_small_mark_as_svg_and_a_32_px_png(head):
    svg = re.search(r'<link rel="icon" type="image/svg\+xml" href="data:image/svg\+xml;base64,([^"]+)">', head)
    png = re.search(r'<link rel="icon" type="image/png" sizes="32x32" href="data:image/png;base64,([^"]+)">', head)
    assert svg and base64.b64decode(svg[1]) == (ICON / "icon-small.svg").read_bytes()
    assert png and base64.b64decode(png[1]) == (ICON / "icon-small-32.png").read_bytes()
    assert png_size(base64.b64decode(png[1])) == (32, 32)


def test_the_head_points_at_the_touch_icon_beside_the_page_and_no_icon_link_leaves_the_page(head):
    assert f'<link rel="apple-touch-icon" sizes="180x180" href="{TOUCH}">' in head
    for link in re.findall(r'<link rel="(?:icon|apple-touch-icon)"[^>]*>', head):
        href = re.search(r'href="([^"]*)"', link)[1]
        assert href.startswith("data:") or href == TOUCH  # no scheme, host or path outside the page's folder
    csp = re.search(r'Content-Security-Policy" content="([^"]+)"', head)[1]
    assert "img-src data:" in csp


def test_the_theme_colours_are_the_page_backgrounds_of_each_theme(head):
    css = (ROOT / "src" / "twasr" / "announce" / "page.css").read_text(encoding="utf-8")
    light = re.search(r":root\s*\{[^}]*?--plane:\s*(#\w+)", css)[1]
    dark = re.search(r':root\[data-theme="dark"\]\s*\{[^}]*?--plane:\s*(#\w+)', css)[1]
    assert f'<meta name="theme-color" media="(prefers-color-scheme: light)" content="{light}">' in head
    assert f'<meta name="theme-color" media="(prefers-color-scheme: dark)" content="{dark}">' in head
    assert light != dark


def test_the_command_writes_the_180_px_touch_icon_beside_the_page(world, tmp_path):  # noqa: F811
    copy = write_copy(tmp_path / "copy.toml", text=COPY)
    out = tmp_path / "site" / "index.html"
    args = ["announce", *map(str, world["results"]), "--dataset", str(world["data"]), "--copy", str(copy)]
    assert main([*args, "--registry", str(world["registry"]), "-o", str(out)]) == 0
    written = (out.parent / TOUCH).read_bytes()
    assert written == (ICON / "icon-navy-180.png").read_bytes()
    assert png_size(written) == (180, 180)


def test_a_missing_icon_stops_the_build_with_a_message_naming_it(tmp_path):
    for name in FILES.values():
        (tmp_path / name).write_bytes((ICON / name).read_bytes())
    assert load_icons(tmp_path).touch == (ICON / "icon-navy-180.png").read_bytes()
    (tmp_path / FILES["touch"]).unlink()
    with pytest.raises(ContractError, match="icon-navy-180.png"):
        load_icons(tmp_path)


def test_the_wheel_ships_the_icon_folder():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"assets/icon" = "twasr/_shipped/icon"' in pyproject


def test_the_small_mark_is_bars_on_the_navy_square_and_the_touch_icon_keeps_the_island():
    small = (ICON / "icon-small.svg").read_text(encoding="utf-8")
    assert 'viewBox="0 0 16 16"' in small and 'fill="#0B2545"' in small
    assert "<path" not in small and "clip" not in small  # no island outline at 16 px
    bars = re.findall(r'<rect x="(\d+)" y="(\d+)" width="(\d+)" height="(\d+)" fill="(#\w+)"/>', small)
    assert len(bars) == 4 and all(int(width) >= 2 for _, _, width, _, _ in bars)  # whole pixels at 16 px
    assert {colour for *_, colour in bars} == {"#19A68C", "#2F6FED", "#F0614F", "#F5B23A"}  # the stripes' colours
    assert FILES["touch"] == "icon-navy-180.png"  # the full icon where there is room for it
