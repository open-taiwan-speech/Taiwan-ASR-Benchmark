"""Render the link-preview card `twasr announce` writes beside the page to the PNG its og:image names. Needs
Playwright and Chrome, which twasr does not depend on:

    uv run --with playwright python -m twasr.announce.card_png SITE/card-YYYYMMDD.html [--views DIR]

Writes card-YYYYMMDD.png beside the card's page, 1200 x 630, tagged sRGB. It fails when an element leaves the card,
an element of the centre square leaves it (some chat apps, LINE among them, crop the card to that square), or text a
reader must read is under card.SMALLEST px. --views DIR also writes the card as a chat app shows it, 300 px wide on
a phone's screen, and its centre square, to look at.
"""

import argparse
import asyncio
import base64
import struct
import sys
import zlib
from pathlib import Path

from twasr.announce.card import HEIGHT, NAMED, SMALLEST, SQUARE, WIDTH

SHOWN = 300  # px wide, as a chat app shows the card

CHECK = """([width, height, left, right, smallest]) => {
  const name = (e) => e.tagName.toLowerCase() + (e.className && typeof e.className === 'string'
    ? '.' + e.className.trim().split(/\\s+/).join('.') : '');
  const boxes = (e) => {  // the element's box, and its own text's extent (text can overflow a block)
    const found = [e.getBoundingClientRect()];
    for (const node of e.childNodes) {
      if (node.nodeType === 3 && node.textContent.trim()) {
        const range = document.createRange(); range.selectNodeContents(node); found.push(range.getBoundingClientRect());
      }
    }
    return found.filter((r) => r.width > 0 && r.height > 0);
  };
  const out = new Set(), crop = new Set(), small = [];
  for (const e of document.querySelectorAll('.card *')) {
    if (e.closest('.bleed')) continue;  // art that runs off the edge on purpose
    for (const r of boxes(e)) {
      if (r.left < -0.5 || r.top < -0.5 || r.right > width + 0.5 || r.bottom > height + 0.5) out.add(name(e));
      if (e.closest('.keep') && (r.left < left - 0.5 || r.right > right + 0.5)) crop.add(name(e));
    }
  }
  const sizes = [...document.querySelectorAll('.must')].map((e) => [name(e), parseFloat(getComputedStyle(e).fontSize)]);
  for (const [n, size] of sizes) if (size < smallest) small.push(`${n} ${size}px`);
  const doc = document.documentElement;
  return {out: [...out], crop: [...crop], small, least: Math.min(...sizes.map((s) => s[1])),
    scroll: [doc.scrollWidth, doc.scrollHeight]};
}"""


async def render(card: Path, views: Path | None) -> list[str]:
    """The card page to the PNG beside it, 1200 x 630; with views, also the card 300 px wide and its centre square.
    Returns the problems the check finds, one line each."""
    if not NAMED.fullmatch(card.name):
        raise SystemExit(f"{card}: not a card page twasr announce wrote (card-YYYYMMDD.html), so no image name")
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        raise SystemExit(
            "needs Playwright and Chrome: uv run --with playwright python -m twasr.announce.card_png"
        ) from None
    out = card.with_suffix(".png")
    problems = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel="chrome")
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.set_content(card.read_text(encoding="utf-8"))
        await page.evaluate("document.fonts.ready")
        found = await page.evaluate(CHECK, [WIDTH, HEIGHT, SQUARE, SQUARE + HEIGHT, SMALLEST])
        out.write_bytes(srgb(await page.screenshot()))
        for kind, says in (("out", "leaves the card"), ("crop", "leaves the centre square"), ("small", "under")):
            if found[kind]:
                problems.append(f"{out.name}: {says}: {', '.join(found[kind])}")
        if found["scroll"] != [WIDTH, HEIGHT]:
            problems.append(f"{out.name}: the document is {found['scroll'][0]} x {found['scroll'][1]}")
        least = found["least"]
        print(
            f"{out}: {WIDTH} x {HEIGHT}, smallest required text {least:.0f} px ({least * SHOWN / WIDTH:.1f} px shown)"
        )
        if views:
            views.mkdir(parents=True, exist_ok=True)
            square = views / f"{out.stem}.square.png"
            await page.screenshot(path=str(square), clip={"x": SQUARE, "y": 0, "width": HEIGHT, "height": HEIGHT})
            size = {"width": SHOWN, "height": round(HEIGHT * SHOWN / WIDTH)}
            small = await browser.new_page(viewport=size, device_scale_factor=3)  # a phone's pixels
            data = base64.b64encode(out.read_bytes()).decode()
            await small.set_content(f'<body style="margin:0"><img src="data:image/png;base64,{data}" width="{SHOWN}">')
            shown = views / f"{out.stem}.{SHOWN}.png"
            await small.screenshot(path=str(shown))
            print(f"{shown}: as a chat app shows it; {square}: the centre square")
        await browser.close()
    return problems


def srgb(png: bytes) -> bytes:
    """The PNG with an sRGB chunk after its header: Chrome draws in sRGB but leaves the file untagged."""
    header = 8 + 4 + 4 + 13 + 4  # signature, then IHDR's length, type, data and CRC
    body = b"sRGB" + b"\x00"  # rendering intent: perceptual
    chunk = struct.pack(">I", 1) + body + struct.pack(">I", zlib.crc32(body))
    return png[:header] + chunk + png[header:]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m twasr.announce.card_png", description=__doc__.split("\n\n")[0])
    parser.add_argument("card", type=Path, help="the card-YYYYMMDD.html twasr announce wrote beside the page")
    parser.add_argument("--views", type=Path, metavar="DIR", help="also write the 300 px view and the centre square")
    args = parser.parse_args(argv)
    problems = asyncio.run(render(args.card, args.views))
    for problem in problems:
        print(f"problem: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
