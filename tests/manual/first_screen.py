"""Manual first-screen check of a `twasr announce` page. Not collected by pytest; needs Playwright and Chrome.

    uv run --with playwright python tests/manual/first_screen.py PAGE.html [--json]

A reader who arrives from a shared link on a phone should see, before scrolling, what was tested (how many
models, speech recognition, four languages), on what data (television programmes) and the first score; the
strip under the tiles then says each caveat once: the reference captions are not checked by a person, Taigi
and Hakka are scored against Mandarin captions, and the results are a preview (owner's review of 2026-12-27).

For 390 x 844 and 360 x 800 touch phones, in Chinese and English, it finds the first visible occurrence of
each phrase a fact needs and prints where the fact ends: its bottom edge in px from the top of the page and
in screens. A fact ends inside the first screen when that bottom is within the viewport's height. The
phrases match the copy file's wording, so a rewrite of the hero may need them updated here. It prints fact
names and sizes only, never the page's text. It fails (exit 1) when a phrase cannot be found, or when one of
the FIRST facts in Chinese at 390 px ends below the first screen.
"""

import asyncio
import json
import sys
from pathlib import Path

# Each fact: the phrases a reader must have read, each a list of alternative wordings (the first one shown
# counts). The fact ends at the lowest of them.
FACTS = {
    "zh": {
        "tested": [["個語音辨識模型"], ["客語"]],
        "data": [["電視節目片段"]],
        "score": [["95% 區間"]],
        "unchecked": [["未經人工校對"]],
        "rendering": [["華語字幕"]],
        "preview": [["數字還會變"]],
    },
    "en": {
        "tested": [["speech recognition models"], ["Taigi and Hakka"]],
        "data": [["TV clips"]],
        "score": [["95% interval"]],
        "unchecked": [["not checked by a person", "not human-checked"]],
        "rendering": [["Mandarin captions"]],
        "preview": [["will change", "may change"]],
    },
}
FIRST = ("tested", "data", "score")  # on the first screen; the caveats follow in the strip under the tiles
PHONES = ((390, 844), (360, 800))

# Where to get the data and reproduce: the header's action must be in view without scrolling (the hero's is
# reported; in English it can fall below the first screen),
# each destination row and each link in it at least 44 px tall, and nothing wider than the screen.
GET = r"""() => {
  const vw = document.documentElement.clientWidth, vh = window.innerHeight;
  const shown = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const box = (sel) => { const e = [...document.querySelectorAll(sel)].find(shown); if (!e) return null;
    const r = e.getBoundingClientRect(); return {bottom: Math.round(r.bottom), right: Math.round(r.right),
      height: Math.round(r.height), inView: r.bottom <= vh && r.right <= vw}; };
  const rows = [...document.querySelectorAll('.get-list > li:not(.get-head)')].filter(shown)
    .map((e) => e.getBoundingClientRect().height);
  const links = [...document.querySelectorAll('.get-list a')].filter(shown)
    .map((e) => e.getBoundingClientRect().height);
  const over = [...document.querySelectorAll('.get-list, .get-list *, .hero-actions *, .bar-get')].filter(shown)
    .filter((e) => e.getBoundingClientRect().right > vw + 0.5).length;
  return {hero: box('.hero-actions a[href="#run"]'), header: box('.bar-get'),
          rows: rows.length, rowMin: rows.length ? Math.round(Math.min(...rows)) : null,
          links: links.length, linkMin: links.length ? Math.round(Math.min(...links)) : null,
          over, scrollWidth: document.documentElement.scrollWidth, vw};
}"""

FIND = r"""(phrases) => {
  const shown = (node) => {
    const e = node.parentElement; if (!e) return false;
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && e.closest('[hidden]') === null &&
      e.closest('details:not([open]) > :not(summary)') === null;
  };
  const out = {};
  for (const phrase of phrases) {
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    out[phrase] = null;
    for (let node = walk.nextNode(); node; node = walk.nextNode()) {
      const at = node.data.indexOf(phrase);
      if (at < 0 || !shown(node)) continue;
      const range = document.createRange();
      range.setStart(node, at); range.setEnd(node, at + phrase.length);
      const rects = [...range.getClientRects()].filter((r) => r.width > 0);
      if (!rects.length) continue;
      out[phrase] = Math.round(Math.max(...rects.map((r) => r.bottom)) + window.scrollY);
      break;
    }
  }
  return out;
}"""


async def measure(page_path: Path) -> list[dict]:
    from playwright.async_api import async_playwright

    url = page_path.resolve().as_uri()
    rows = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel="chrome")
        for width, height in PHONES:
            for lang, facts in FACTS.items():
                context = await browser.new_context(
                    viewport={"width": width, "height": height},
                    device_scale_factor=3,
                    is_mobile=True,
                    has_touch=True,
                )
                page = await context.new_page()
                await page.goto(f"{url}?lang={lang}")
                phrases = [phrase for needed in facts.values() for options in needed for phrase in options]
                found = await page.evaluate(FIND, phrases)
                for fact, needed in facts.items():
                    bottoms = [
                        min((found[p] for p in options if found[p] is not None), default=None) for options in needed
                    ]
                    end = None if None in bottoms else max(bottoms)
                    rows.append(
                        {
                            "width": width,
                            "height": height,
                            "lang": lang,
                            "fact": fact,
                            "ends_px": end,
                            "screens": None if end is None else round(end / height, 2),
                            "first_screen": end is not None and end <= height,
                            "missing": [index for index, bottom in enumerate(bottoms) if bottom is None],
                        }
                    )
                get = await page.evaluate(GET)
                get.update(width=width, height=height, lang=lang, fact="get")
                get["ok"] = bool(
                    get["header"]
                    and get["header"]["inView"]
                    and get["header"]["height"] >= 44
                    and (get["rowMin"] or 0) >= 44
                    and (get["linkMin"] or 0) >= 43.5
                    and not get["over"]
                    and get["scrollWidth"] <= get["vw"]
                )
                rows.append(get)
                await context.close()
        await browser.close()
    return rows


def main() -> int:
    args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    rows = asyncio.run(measure(Path(args[0])))
    if "--json" in sys.argv:
        print(json.dumps(rows, indent=1))
    else:
        for row in rows:
            if row["fact"] == "get":
                print(
                    f"{'ok ' if row['ok'] else '-- '}{row['width']}x{row['height']} {row['lang']} get data: "
                    "hero action "
                    f"{row['hero']}, header action {row['header']}, {row['rows']} rows >= {row['rowMin']} px, "
                    f"{row['links']} links >= {row['linkMin']} px, overflowing {row['over']}, "
                    f"scrollWidth {row['scrollWidth']}/{row['vw']}"
                )
                continue
            where = (
                "missing phrase " + ",".join(map(str, row["missing"]))
                if row["ends_px"] is None
                else (f"ends at {row['ends_px']} px ({row['screens']} screens)")
            )
            mark = "ok " if row["first_screen"] else "-- "
            print(f"{mark}{row['width']}x{row['height']} {row['lang']} {row['fact']:<10} {where}")
    failed = [row for row in rows if row["fact"] == "get" and not row["ok"]]
    failed += [
        row
        for row in rows
        if row["fact"] != "get"
        and (
            row["ends_px"] is None
            or (row["fact"] in FIRST and row["lang"] == "zh" and row["width"] == 390 and not row["first_screen"])
        )
    ]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
