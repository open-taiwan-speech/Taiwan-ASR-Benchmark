"""Generate the Taiwan-island sound-bar icon as SVG plus PNG previews.

Usage: python assets/icon/make_icon.py   (rewrites icon-*.svg and icon-*.png next to this file)
Needs Pillow for the PNG previews only. icon-small.svg and icon-small-32.png are the favicon's simpler mark.
"""

import argparse
import math
from pathlib import Path

# Main-island coastline, clockwise from the north tip, as (longitude, latitude).
COAST = [
    (121.54, 25.30),
    (121.66, 25.22),
    (121.80, 25.14),
    (121.93, 25.11),
    (122.00, 25.01),
    (121.90, 24.93),
    (121.83, 24.80),
    (121.87, 24.59),
    (121.80, 24.32),
    (121.66, 24.08),
    (121.62, 23.90),
    (121.56, 23.60),
    (121.49, 23.32),
    (121.38, 23.10),
    (121.24, 22.86),
    (121.14, 22.72),
    (121.02, 22.52),
    (120.91, 22.30),
    (120.88, 22.08),
    (120.86, 21.90),
    (120.79, 21.93),
    (120.72, 21.95),
    (120.70, 22.10),
    (120.63, 22.28),
    (120.57, 22.40),
    (120.44, 22.46),
    (120.30, 22.57),
    (120.22, 22.75),
    (120.13, 22.96),
    (120.04, 23.10),
    (120.09, 23.28),
    (120.13, 23.45),
    (120.15, 23.65),
    (120.22, 23.82),
    (120.34, 23.98),
    (120.43, 24.13),
    (120.52, 24.30),
    (120.65, 24.47),
    (120.78, 24.63),
    (120.90, 24.80),
    (120.98, 24.96),
    (121.10, 25.07),
    (121.25, 25.12),
    (121.40, 25.19),
]

PALETTE = ["#19A68C", "#2F6FED", "#F0614F", "#F5B23A"]  # one colour per language
NAVY = "#0B2545"
SIZE = 512
ISLAND_HEIGHT = 400


def chaikin(points, rounds=2):
    for _ in range(rounds):
        smoothed = []
        for i, (x0, y0) in enumerate(points):
            x1, y1 = points[(i + 1) % len(points)]
            smoothed.append((0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1))
            smoothed.append((0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1))
        points = smoothed
    return points


def project(coast):
    """Equirectangular projection centred on the island, scaled into the canvas."""
    k = math.cos(math.radians(23.6))
    pts = [(lon * k, -lat) for lon, lat in coast]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    scale = ISLAND_HEIGHT / (max(ys) - min(ys))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    return [((x - cx) * scale + SIZE / 2, (y - cy) * scale + SIZE / 2) for x, y in pts]


def stripes(poly, count, gap_ratio):
    xs = [p[0] for p in poly]
    left, right = min(xs), max(xs)
    width = (right - left) / (count - gap_ratio)  # first and last stripe touch the coast
    step = width
    width *= 1 - gap_ratio
    return [(left + step * i, width, PALETTE[min(i * len(PALETTE) // count, len(PALETTE) - 1)]) for i in range(count)]


def tails(stripe_list, heights=(64, 28)):
    """Short rounded bars continuing the rhythm past both coasts, so the stripes read as sound."""
    step = stripe_list[1][0] - stripe_list[0][0]
    (first_x, width, first_c), (last_x, _, last_c) = stripe_list[0], stripe_list[-1]
    out = []
    for k, h in enumerate(heights, start=1):
        out.append((first_x - step * k, SIZE / 2 - h / 2, width, h, first_c))
        out.append((last_x + step * k, SIZE / 2 - h / 2, width, h, last_c))
    return out


def svg(poly, stripe_list, tail_list, background):
    outline = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in poly) + " Z"
    rects = "\n".join(
        f'    <rect x="{x:.1f}" y="0" width="{w:.1f}" height="{SIZE}" fill="{c}"/>' for x, w, c in stripe_list
    )
    extra = "".join(
        f'  <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{w / 2:.1f}" fill="{c}"/>\n'
        for x, y, w, h, c in tail_list
    )
    bg = f'  <rect width="{SIZE}" height="{SIZE}" fill="{background}"/>\n' if background else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}" role="img" '
        f'aria-label="Taiwan ASR Benchmark">\n'
        f'  <clipPath id="island"><path d="{outline}"/></clipPath>\n'
        f'{bg}  <g clip-path="url(#island)">\n{rects}\n  </g>\n{extra}</svg>\n'
    )


def png(poly, stripe_list, tail_list, background, px, path):
    from PIL import Image, ImageChops, ImageDraw

    ss = 8 if px <= 64 else 4
    big, s = px * ss, px * ss / SIZE
    striped = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(striped)
    for x, w, c in stripe_list:
        draw.rectangle([x * s, 0, (x + w) * s, big], fill=c)
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).polygon([(x * s, y * s) for x, y in poly], fill=255)
    canvas = Image.new("RGBA", (big, big), background or (0, 0, 0, 0))
    canvas.paste(striped, (0, 0), ImageChops.multiply(mask, striped.getchannel("A")))
    draw = ImageDraw.Draw(canvas)
    for x, y, w, h, c in tail_list:
        draw.rounded_rectangle([x * s, y * s, (x + w) * s, (y + h) * s], radius=w * s / 2, fill=c)
    canvas.resize((px, px), Image.LANCZOS).save(path)


# The small mark, for the 16 and 32 px favicon, where the island's outline and stripes blur into a sliver: four
# bars in the stripes' colours on the navy square, as (x, height) on a 16-unit grid, each 2 units wide and centred,
# so every edge falls on a pixel at 16 and at 32 px.
SMALL = 16
SMALL_BARS = [(1, 8), (5, 12), (9, 10), (13, 6)]


def small_svg():
    rects = "".join(
        f'  <rect x="{x}" y="{(SMALL - h) // 2}" width="2" height="{h}" fill="{c}"/>\n'
        for (x, h), c in zip(SMALL_BARS, PALETTE, strict=True)
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SMALL} {SMALL}" role="img" '
        f'aria-label="Taiwan ASR Benchmark">\n  <rect width="{SMALL}" height="{SMALL}" fill="{NAVY}"/>\n{rects}</svg>\n'
    )


def small_png(px, path):
    from PIL import Image, ImageDraw

    s = px // SMALL  # whole pixels per unit, so no edge is smoothed
    canvas = Image.new("RGBA", (px, px), NAVY)
    draw = ImageDraw.Draw(canvas)
    for (x, h), c in zip(SMALL_BARS, PALETTE, strict=True):
        y = (SMALL - h) // 2
        draw.rectangle([x * s, y * s, (x + 2) * s - 1, (y + h) * s - 1], fill=c)
    canvas.save(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bars", type=int, default=8)
    parser.add_argument("--gap", type=float, default=0.3, help="gap as a fraction of the stripe pitch")
    parser.add_argument("--tails", action="store_true", help="add short sound bars outside both coasts")
    parser.add_argument("--out", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    poly = chaikin(project(COAST))
    stripe_list = stripes(poly, args.bars, args.gap)
    tail_list = tails(stripe_list) if args.tails else []
    for name, background in (("navy", NAVY), ("transparent", None)):
        stem = f"icon-{name}"
        (args.out / f"{stem}.svg").write_text(svg(poly, stripe_list, tail_list, background))
        for px in (1024, 512, 180, 32):
            png(poly, stripe_list, tail_list, background, px, args.out / f"{stem}-{px}.png")
    (args.out / "icon-small.svg").write_text(small_svg())
    small_png(32, args.out / "icon-small-32.png")


if __name__ == "__main__":
    main()
