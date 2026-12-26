"""The link-preview image (og:image) of a `twasr announce` page: the project's striped island, large, its bars
running on as sound, beside the model count and the languages, with the project's name down the right edge, in
Chinese, on the page's dark ground. Nothing else: the card shows no score, so it carries no caveat line (those are
in og:description and on the page's first screen), and no date, which would age the image.

`twasr announce` builds the card from the Board the page is built from and writes it beside the page as an HTML
file; card_png.py renders that file to the PNG the page's og:image names, beside it:

    uv run --with playwright python -m twasr.announce.card_png SITE/card-YYYYMMDD.html [--views DIR]

The name carries the page's generated date, so an app that keeps an image by its address (LINE has no refresh)
fetches the new card when the page is rebuilt on another day. image_name() is the one place that names it.

Chat apps show the image about 300 px wide, and some (LINE among them) crop it to the centre square. So the count,
the languages and part of the island sit in the centre 630 x 630; the wings hold only the island's tail and the
project's name; and no text a reader must read is under SMALLEST px, a quarter of which is what it is at 300 px
wide; card_png.py checks all three when it renders.
"""

import html
import re
from dataclasses import dataclass
from pathlib import Path

from twasr.announce.icon import icon_files
from twasr.contract import ContractError

WIDTH, HEIGHT = 1200, 630
SQUARE = (WIDTH - HEIGHT) // 2  # left edge of the centre square
SMALLEST = 40  # px of text a reader must read: 10 px when the card is shown 300 px wide
CSS = Path(__file__).with_name("card.css")
OUTLINE = "icon-transparent.svg"  # in assets/icon: the island and its stripes


@dataclass(frozen=True)
class CardData:
    """What the card says: its one number is a fact of the page's Board, its name is the copy file's."""

    models: int  # the page's {models}
    languages: tuple[str, ...]  # the language names, in page order
    top: str  # [page] card.top: the project's name, set down the right wing


def image_name(generated: str) -> str:
    """The card's file name, card-YYYYMMDD.png, from the page's generated date: og:image and twitter:image name it,
    the build writes the card's page under the same stem (page_name), and card_png.py writes the PNG beside that."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", generated):
        raise ContractError([f"the page's generated date {generated!r} is not YYYY-MM-DD, so the card has no name"])
    return f"card-{generated.replace('-', '')}.png"


def page_name(generated: str) -> str:
    """The card's page, card-YYYYMMDD.html, which card_png.py renders to image_name beside it."""
    return Path(image_name(generated)).with_suffix(".html").name


NAMED = re.compile(r"card-\d{8}\.html")  # what page_name gives; card_png.py renders nothing else


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def card_page(data: CardData) -> str:
    """The card as a 1200 x 630 page. It fetches nothing: the island is inline SVG and the style is inline."""
    languages = "".join(f'<li class="must">{esc(name)}</li>' for name in data.languages)
    body = (
        f'<div class="i-art bleed">{island_svg(540)}</div>'
        f'<div class="wing wing-r"><p class="brand-v">{esc(data.top)}</p></div>'
        f'<div class="sq keep"><div class="i-text"><p class="i-pre must">實測</p>'
        f'<p class="i-num must">{data.models}</p><p class="i-noun must">個語音<br>辨識模型</p>'
        f'<ul class="i-langs">{languages}</ul></div></div>'
    )
    return (
        '<!DOCTYPE html>\n<html lang="zh-Hant-TW">\n<head>\n<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width={WIDTH}">\n'
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">\n"
        f"<title>{esc(alt_text(data))}</title>\n<style>\n{CSS.read_text(encoding='utf-8')}</style>\n</head>\n"
        f'<body>\n<main class="card">{body}</main>\n</body>\n</html>\n'
    )


def alt_text(data: CardData) -> str:
    """og:image:alt: what the image shows, and nothing the image does not."""
    return f"{data.top}：實測 {data.models} 個語音辨識模型，{'、'.join(data.languages)}。"


def island_svg(height: float) -> str:
    """The icon's island and stripes (assets/icon), `height` px tall, with bars that carry its rhythm left to the
    card's edge, fading like a voice."""
    text = icon_files(OUTLINE)[OUTLINE].decode("utf-8")
    found = re.search(r'<path d="([^"]+)"', text)
    stripes = [
        (float(x), float(w), colour)
        for x, w, colour in re.findall(r'<rect x="([\d.]+)" y="0" width="([\d.]+)" height="512" fill="(#\w+)"/>', text)
    ]
    if not found or len(stripes) < 2:
        raise ContractError([f"{OUTLINE}: no island outline and stripes, as make_icon.py writes them"])
    outline = found[1]
    ys = [float(y) for y in re.findall(r"[\d.]+,([\d.]+)", outline)]
    xs = [float(x) for x in re.findall(r"([\d.]+),[\d.]+", outline)]
    top, bottom, right = min(ys), max(ys), max(xs)
    bars = "".join(f'<rect x="{x}" y="0" width="{w}" height="512" fill="{c}"/>' for x, w, c in stripes)
    pitch = stripes[1][0] - stripes[0][0]
    width, colour = stripes[0][1], stripes[0][2]
    envelope = (0.42, 0.62, 0.34, 0.5, 0.26, 0.38, 0.18, 0.27, 0.12, 0.17, 0.08, 0.1, 0.05)
    middle = (top + bottom) / 2 + 30
    tails = ""
    for k, share in enumerate(envelope, start=1):
        h = share * (bottom - top)
        x = stripes[0][0] - pitch * k
        tails += (
            f'<rect x="{x:.1f}" y="{middle - h / 2:.1f}" width="{width}" height="{h:.1f}" rx="{width / 2:.1f}" '
            f'fill="{colour}" opacity="{max(0.25, 1 - k * 0.06):.2f}"/>'
        )
    left = stripes[0][0] - pitch * len(envelope)
    scale = height / (bottom - top)
    return (
        f'<svg class="island" width="{(right - left) * scale:.0f}" height="{height:.0f}" '
        f'viewBox="{left:.1f} {top:.1f} {right - left:.1f} {bottom - top:.1f}" aria-hidden="true">'
        f'<clipPath id="coast"><path d="{outline}"/></clipPath>{tails}<g clip-path="url(#coast)">{bars}</g></svg>'
    )
