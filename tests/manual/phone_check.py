"""Manual phone check of a `twasr announce` page. Not collected by pytest; needs Playwright and Chrome.

    uv run --with playwright python tests/manual/phone_check.py PAGE.html [--json]

For 360 and 390 px wide phones (touch, device pixel ratio 3), light and dark, Chinese and English, and for
a landscape phone (844 x 390) and a 20 px root font size, it reports:

- whether the page scrolls sideways (document scrollWidth against the viewport) and which elements stick
  out past the right edge, outside the frames that scroll sideways on purpose;
- the smallest font size of body text (paragraphs, list items, table cells) and of chart text;
- text cut off with an ellipsis or clipped by overflow;
- buttons, summaries, labels and stand-alone links smaller than 44 x 44 px (inline links in running text are exempt);
- the top bar's height, and how many screens a reader scrolls before the first finding and the first chart;
- how far the document runs past the footer's bottom edge, which should be nothing.

When the page has the overview's picker it repeats the phone cases with three families in the table and with
the picker open, and measures bar mode with 3, 6, 7 and every model on each phone and at 1280 px (no touch):
the narrowest bar column; whether every rotated name stays whole (at most two lines, none wrapped, none cut by
the frame) and how far its box is from the next name's, which must be at least GAP px so a line cannot be read
as the neighbour's; the smallest text in the panels; values that run into a neighbour's; in how many panels
the intervals fit under the values; how many bars are in view before the frame is scrolled; whether each tag
(未宣稱, 實驗性) is whole and inside its own column; the size of the makers' marks; and in how many panels the
line about a model that does not claim the language being below the lowest claimed rate shows, which must be
exactly the panels that show such a bar. Six models are the first three group buttons' runs; three are the
first three of those; seven add the next run. With six it also reports where the status line and the axis end
once the figure is scrolled to the top, which must be within the first screen. Then, in one phone, it checks
what the script does: the address read and written, unknown names ignored, a group added and removed, a
highlighted model joining the choice, the panels kept in build order with the sort hidden, a tap on a bar, its
mark or its name marking the model in every panel and the table, the chip leading to its row, going back, the
sideways count moving with the frame (skipped when nothing scrolls), the line about a lower model that does
not claim the language shown with such a bar and not without (on a page whose data has no such bar: absent
everywhere), copying the link, each view's words in Chinese and English (switched to, and arrived at: bar view
shows no sentence of the table's subtitle, caption or order line, table view none of bar view's order line,
ruler line or marks notice, and the status line and the notes under the figure show in both), and the full
table with its caption with script off. Small targets, a cut, wrapped or crowded name, a cut tag, a value
collision or a page that scrolls sideways fail it.

Measure in the touch emulation, as here. A Playwright full-page screenshot drops it while it captures, so the
touch-sized targets shrink and the image ends with an empty band the size of what they added.

It prints selectors, sizes and counts only, never the page's text.
"""

import asyncio
import json
import sys
from pathlib import Path

PROBE = r"""() => {
  const vw = document.documentElement.clientWidth, vh = window.innerHeight;
  const visible = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const classes = (e) => typeof e.className === 'string' && e.className
    ? '.' + e.className.trim().split(/\s+/).slice(0, 2).join('.') : '';
  const name = (e) => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + classes(e) +
    (e.tagName === 'A' && e.parentElement ? ' in .' + String(e.parentElement.className).split(' ')[0] : '');
  const clipped = (e) => {  // inside a visually hidden box, like the table's header row on a phone
    for (let x = e; x; x = x.parentElement) {
      const s = getComputedStyle(x);
      if (s.clipPath !== 'none' || (s.clip && s.clip !== 'auto')) return true;
    }
    return false;
  };
  const wide = [];
  document.querySelectorAll('body *').forEach((e) => {
    if (!visible(e)) return;
    const r = e.getBoundingClientRect();
    if (r.right > vw + 0.5 && !e.closest('.table-scroll, .code, .topbar nav, .sr-only, .vb-frame')) wide.push(name(e));
  });
  const textSize = (selector) => {
    let min = Infinity, where = null;
    document.querySelectorAll(selector).forEach((e) => {
      if (!visible(e) || e.closest('.sr-only, .fn-ref')) return;  // footnote marks are superscripts
      const own = [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
      if (!own) return;
      const size = parseFloat(getComputedStyle(e).fontSize);
      if (size < min) { min = size; where = name(e); }
    });
    return [min, where];
  };
  const body = textSize('.deck p, .prose p, .prose li, .box-items li, .finding-items li, .faq p, .method dd p');
  const chart = textSize('.chart *, .tiles *, .scores *, .sources *');
  const cut = [];
  document.querySelectorAll('body *').forEach((e) => {
    if (!visible(e)) return;
    const s = getComputedStyle(e);
    if (s.textOverflow === 'ellipsis' && e.scrollWidth > e.clientWidth + 1) cut.push(name(e));
  });
  const small = [];
  document.querySelectorAll('button, summary, a, label, [role=button]').forEach((e) => {
    if (!visible(e) || e.closest('.sr-only') || e.classList.contains('skip') || clipped(e)) return;
    // A target counts its ::after hit area, which the page uses to enlarge small marks and names.
    const r = e.getBoundingClientRect();
    const after = getComputedStyle(e, '::after');
    let w = r.width, h = r.height;
    if (after.content !== 'none' && after.position === 'absolute') {
      w = Math.max(w, parseFloat(after.width) || 0); h = Math.max(h, parseFloat(after.height) || 0);
    }
    const running = 'p, li, dd, td, .prose, figcaption, .t-short, .t-group';  // links inside running text
    const inline = e.tagName === 'A' && !e.classList.contains('to-row') && e.closest(running);
    if (inline) return;
    if (w < 43.5 || h < 43.5) small.push(name(e) + ' ' + Math.round(w) + 'x' + Math.round(h));
  });
  // A tag breaks only at a space or at a soft hyphen (between syllables, with the hyphen shown).
  let brokenWords = 0;
  document.querySelectorAll('.mx-cell .mx-tag, .vb-tags .tag').forEach((tag) => {
    if (!visible(tag)) return;
    const walker = document.createTreeWalker(tag, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!node.parentElement || !visible(node.parentElement)) continue;
      const text = node.textContent, range = document.createRange();
      let last = null;
      for (let i = 0; i < text.length; i++) {
        if (/\s|\u00ad/.test(text[i])) continue;
        range.setStart(node, i); range.setEnd(node, i + 1);
        // The letter's own box: after a soft hyphen a range also holds an empty box where the line broke.
        const boxes = [...range.getClientRects()].filter((box) => box.width > 0);
        if (!boxes.length) continue;
        const r = boxes[boxes.length - 1];
        if (last !== null && r.top > last + 2 && !/\s|\u00ad/.test(text[i - 1] || ' ')) brokenWords += 1;
        last = r.top;
      }
    }
  });
  const top = (selector) => { const e = document.querySelector(selector);
    return e ? +((e.getBoundingClientRect().top + window.scrollY) / vh).toFixed(2) : null; };
  const bar = document.querySelector('.topbar'), foot = document.querySelector('footer');
  return {
    viewport: vw, scrollWidth: document.documentElement.scrollWidth, sticksOut: [...new Set(wide)].slice(0, 12),
    bodyMinPx: body[0], bodyMinAt: body[1], chartMinPx: chart[0], chartMinAt: chart[1],
    ellipsised: [...new Set(cut)], brokenWords,
    smallTargets: [...new Set(small)].slice(0, 20), smallCount: small.length,
    barPx: bar ? Math.round(bar.getBoundingClientRect().height) : null,
    screensToFirstFinding: top('.findings .finding-items li'), screensToFirstChart: top('figure.chart'),
    pastFooterPx: foot ? Math.round(document.documentElement.scrollHeight - foot.getBoundingClientRect().bottom
      - window.scrollY) : null,
  };
}"""


FIRST_SCREEN = r"""() => {
  document.querySelector('figure.matrix').scrollIntoView();
  const area = document.querySelector('.mxb-panel .vb-area');
  return { statusPx: Math.round(document.querySelector('.mx-status').getBoundingClientRect().bottom),
    firstBarPx: area ? Math.round(area.getBoundingClientRect().bottom) : null };
}"""

# Bar mode, panel by panel: sizes and counts only.
BARS_PROBE = r"""() => {
  const out = { colPx: Infinity, names: 0, namesCut: 0, barsTextPx: Infinity, collisions: 0, ciIn: 0, panels: 0,
    inView: [], tags: 0, tagsCut: 0, markPx: [], below: 0, belowWrong: 0, nameGapPx: Infinity, valueGapPx: Infinity,
    tagGapPx: Infinity, whiskerOffPx: 0, onRule: 0, ruleThrough: 0, viewWrong: 0, lists: 0, listWrong: 0, gaps: 0,
    gapsWrong: 0, boldNames: 0, makers: 0, makersWrong: 0 };
  // The figures of a value, without the ground they stand on.
  const glyphs = (e) => {
    const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
  const opaque = (e) => { const c = getComputedStyle(e).backgroundColor;
    const a = c.match(/^rgba\(.*,\s*([\d.]+)\)$/) || c.match(/\/\s*([\d.]+)\s*\)$/);
    return c !== 'transparent' && (!a || +a[1] === 1); };
  const subset = document.querySelector('figure.matrix').classList.contains('is-subset');
  const inside = (r, f) => r.left >= f.left - 0.5 && r.right <= f.right + 0.5
    && r.top >= f.top - 0.5 && r.bottom <= f.bottom + 0.5;
  const px = (e) => parseFloat(getComputedStyle(e).fontSize);
  document.querySelectorAll('.mxb-panel').forEach((panel) => {
    out.panels += 1;
    const frame = panel.querySelector('.vb-frame');
    frame.scrollLeft = 0;
    const f = frame.getBoundingClientRect();
    // The frame's whole scrolled content, in the page's coordinates: a name is cut only if it leaves this.
    const content = { left: f.left, right: f.left + frame.scrollWidth, top: f.top, bottom: f.bottom };
    const cols = [...panel.querySelectorAll('.vb-col')].filter((c) => !c.hidden);
    if (panel.classList.contains('ci-in')) out.ciIn += 1;
    let seen = 0;
    cols.forEach((col, i) => {
      const r = col.getBoundingClientRect();
      out.colPx = Math.min(out.colPx, r.width);
      if (r.left >= f.left - 0.5 && r.right <= f.right + 0.5) seen += 1;
      const name = col.querySelector('.vb-name'), lines = [...name.querySelectorAll('.ln')];
      out.names += 1;
      const wrapped = lines.length > 2 || lines.some((ln) => ln.getClientRects().length !== 1);
      if (wrapped || !inside(name.getBoundingClientRect(), content)) out.namesCut += 1;
      // A tag (未宣稱, 實驗性) stands in its own column, whole: inside the column, no word broken across lines.
      const tag = col.querySelector('.vb-tags .tag');
      if (tag) { out.tags += 1;
        const t = tag.getBoundingClientRect();
        const own = { left: r.left, right: r.right, top: content.top, bottom: content.bottom };
        const words = tag.textContent.trim().split(/\s+/).length;
        const rows = Math.round(tag.clientHeight / parseFloat(getComputedStyle(tag).lineHeight));
        if (!inside(t, own) || px(tag) < 12 || rows > words) out.tagsCut += 1; }
      const mark = col.querySelector('.vb-mark').getBoundingClientRect();
      out.markPx.push(Math.round(mark.width) + 'x' + Math.round(mark.height));
      // The interval's line runs through the middle of its bar.
      const ci = col.querySelector('.vb-ci'), bar = col.querySelector('.vb-bar');
      if (ci && bar) { const a = ci.getBoundingClientRect(), b = bar.getBoundingClientRect();
        const off = Math.abs(a.left + a.width / 2 - b.left - b.width / 2);
        out.whiskerOffPx = Math.max(out.whiskerOffPx, +off.toFixed(2)); }
      // Bold means the selected model and nothing else.
      if (!col.classList.contains('is-picked') && +getComputedStyle(name).fontWeight >= 600) out.boldNames += 1;
      const next = cols[i + 1];
      if (next) {
        // Rotated names: at angle a the next one starts sin(a) of the column spacing further across the lines;
        // this name is offsetHeight thick that way. What is left is the gap between the two names' boxes.
        const sin = Math.abs(new DOMMatrix(getComputedStyle(name).transform).b);
        const n = next.getBoundingClientRect(), across = sin * (n.left + n.width / 2 - r.left - r.width / 2);
        out.nameGapPx = Math.min(out.nameGapPx, +(across - name.offsetHeight).toFixed(1));
        // Neighbouring values side by side: their figures at least 4 px apart, or one above the other.
        const val = '.vb-val b, .vb-val small', a = col.querySelectorAll(val), b = next.querySelectorAll(val);
        a.forEach((x) => b.forEach((y) => { const p = glyphs(x), q = glyphs(y);
          if (!p.width || !q.width || !x.getClientRects().length || !y.getClientRects().length) return;
          if (p.bottom <= q.top || p.top >= q.bottom) return;
          const apart = Math.max(q.left - p.right, p.left - q.right);
          out.valueGapPx = Math.min(out.valueGapPx, +apart.toFixed(1));
          if (apart < 4) out.collisions += 1; }));
        // Neighbouring tags (未宣稱, 實驗性) at least 3 px apart.
        const ta = col.querySelector('.vb-tags'), tb = next.querySelector('.vb-tags');
        if (ta && tb) { const p = ta.getBoundingClientRect(), q = tb.getBoundingClientRect();
          out.tagGapPx = Math.min(out.tagGapPx, +(q.left - p.right).toFixed(1)); }
      }
    });
    out.inView.push(seen + '/' + cols.length);
    // The sideways count names the bars a reader sees whole, from the axis to the frame's edge.
    const line = panel.querySelector('.vb-view');
    if (!line.hidden) {
      const from = panel.querySelector('.vb-y').getBoundingClientRect().right - 1, to = f.right + 1;
      const drawn = (c) => (c.querySelector('.vb-bar') || c.querySelector('.vb-val b')).getBoundingClientRect();
      const whole = cols.map((c, i) => [i + 1, drawn(c)])
        .filter(([, r]) => r.left >= from && r.right <= to).map(([i]) => i);
      const said = [line.querySelector('.vb-a').textContent, line.querySelector('.vb-b').textContent].map(Number);
      if (!whole.length || said[0] !== whole[0] || said[1] !== whole[whole.length - 1]) out.viewWrong += 1;
    }
    // The rates in words: shown with 7 bars or fewer whose intervals are not printed above them, item by item in
    // the panel's order; absent otherwise.
    const list = panel.querySelector('.vb-list'), listed = !!list && !!list.getClientRects().length;
    if (listed) out.lists += 1;
    const always = document.querySelector('figure.matrix').classList.contains('show-values');
    const auto = cols.length <= 7 && !panel.classList.contains('ci-in');
    if (listed !== (always || auto)) out.listWrong += 1;
    // Show values is offered only where the list does not show on its own, and is a 44 px target.
    const offer = panel.querySelector('.vb-vals');
    if (offer) {
      const seen = !!offer.getClientRects().length, box = offer.getBoundingClientRect();
      if (seen === auto || (seen && (box.height < 44 || box.width < 44))) out.listWrong += 1;
    }
    else if (listed && [...list.querySelectorAll('li')].filter((li) => !li.hidden).map((li) => li.dataset.run).join()
      !== cols.map((c) => c.dataset.run).join()) out.listWrong += 1;
    // The note on a leading group that skips a run: named with every model shown; for a choice, unnamed and only
    // when a shown bar outside the group stands left of one in it.
    const named = panel.querySelector('.note.when-all'), plain = panel.querySelector('.vb-gaps');
    if (named || plain) {
      let grey = false, skip = false;
      cols.forEach((c) => { if (c.classList.contains('is-lead')) skip = skip || grey;
        else if (!c.classList.contains('is-unclaimed') && !c.classList.contains('is-missing')) grey = true; });
      const says = (e) => !!e && !!e.getClientRects().length;
      if (says(named) || says(plain)) out.gaps += 1;
      if (subset ? says(named) || says(plain) !== skip : says(plain) || !says(named)) out.gapsWrong += 1;
    }
    // The 100% rule never runs through a value: a value it crosses is painted over it, on an opaque ground.
    const rule = panel.querySelector('.vb-area i.is-100');
    if (rule) {
      frame.scrollIntoView({ block: 'center' });
      cols.forEach((col) => col.querySelectorAll('.vb-val b, .vb-val small').forEach((x) => {
        if (!x.getClientRects().length) return;
        let t = x.getBoundingClientRect(), rr = rule.getBoundingClientRect();
        if (!(t.top < rr.bottom && t.bottom > rr.top)) return;
        const g = frame.getBoundingClientRect(), axis = panel.querySelector('.vb-y').getBoundingClientRect().right;
        if (t.left < axis || t.right > g.right) {
          frame.scrollLeft += t.left - axis - 20; t = x.getBoundingClientRect(); rr = rule.getBoundingClientRect(); }
        const y = rr.top + rr.height / 2;
        if (y < t.top + 0.5 || y > t.bottom - 0.5) return;  // grazing the ground's edge, clear of the figures
        out.onRule += 1;
        // At each point, the first thing painted from the top that is the rule or a value's ground: a value's.
        const over = [t.left + 3, t.left + t.width / 2, t.right - 3].every((xx) => {
          const top = document.elementsFromPoint(xx, y).find((e) => e === rule || (/^(B|SMALL)$/.test(e.tagName)
            && !!e.closest('.vb-val') && opaque(e)));
          return !!top && top !== rule; });
        if (!over) out.ruleThrough += 1;
      }));
      frame.scrollLeft = 0;
    }
    const below = !panel.querySelector('.mxb-below').hidden;
    if (below) out.below += 1;
    if (below !== !!panel.querySelector('.vb-col[data-below]:not([hidden])')) out.belowWrong += 1;
    [...panel.querySelectorAll('*')].forEach((e) => {
      const own = [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
      const r = e.getBoundingClientRect();
      if (own && r.width && r.height) out.barsTextPx = Math.min(out.barsTextPx, px(e));
    });
  });
  out.markPx = [...new Set(out.markPx)];
  // The makers' key: each shown maker once, in the order the first panel shows them, a mark beside a name.
  const items = [...document.querySelectorAll('.mxb-makers li')], makerOf = {};
  items.forEach((li) => { makerOf[li.dataset.for] = li.dataset.maker; });
  const first = [...document.querySelector('.mxb-panel').querySelectorAll('.vb-col')].filter((c) => !c.hidden);
  const want = [...new Set(first.map((c) => makerOf[c.dataset.run]).filter(Boolean))];
  const got = items.filter((li) => li.getClientRects().length);
  out.makers = got.length;
  if (got.map((li) => li.dataset.maker).join('|') !== want.join('|')
    || got.some((li) => !li.querySelector('.vb-mark') || !li.textContent.trim())) out.makersWrong = 1;
  return out;
}"""

GAP = 6  # px between neighbouring rotated names' boxes; a name's own lines touch, so 6 px reads as a new name
FAMILIES = "() => [...document.querySelectorAll('.pk-g')].slice(0, 3).map((b) => b.dataset.runs.split(' ')).flat()"
RUNS = "() => [...document.querySelectorAll('.mx-pick input[type=checkbox]')].map((box) => box.value)"
BELOW_RUNS = "() => [...new Set([...document.querySelectorAll('.vb-col[data-below]')].map((col) => col.dataset.run))]"


async def measure(browser, url: str, width: int, height: int, theme: str, extra: str | None, state: str | None):
    phone = width < 1000
    context = await browser.new_context(
        viewport={"width": width, "height": height},
        device_scale_factor=3 if phone else 1,
        is_mobile=phone,
        has_touch=phone,
        color_scheme=theme,
    )
    page = await context.new_page()
    await page.goto(url)
    if extra == "root20":
        await page.add_style_tag(content="html { font-size: 20px !important; }")
    await page.wait_for_timeout(300)
    if state == "picker":
        await page.click(".mx-pick > summary")
        await page.wait_for_timeout(100)
    found = await page.evaluate(PROBE)
    if state and state.startswith("bars-"):
        found["bars"] = await page.evaluate(BARS_PROBE)
    if state == "bars-6":
        found.update(await page.evaluate(FIRST_SCREEN))
    await context.close()
    return found


async def run(page_path: Path) -> list[dict]:
    from playwright.async_api import async_playwright

    url = page_path.resolve().as_uri()
    phones = [(width, 844, theme, lang) for width in (360, 390) for theme in ("light", "dark") for lang in ("zh", "en")]
    cases = [(*phone, None, None) for phone in phones]
    cases += [
        (844, 390, "light", "zh", "landscape", None),
        (390, 844, "light", "zh", "root20", None),
        (360, 800, "light", "en", "root20", None),
    ]
    results = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel="chrome")
        page = await browser.new_page()
        await page.goto(url)
        three = await page.evaluate(FAMILIES)
        runs = await page.evaluate(RUNS)
        await page.close()
        queries = {}
        if three:
            chosen = "models=" + "~".join(three)
            seven = three + [run for run in runs if run not in three][:1]
            queries = {
                "bars-3": f"models={'~'.join(three[:3])}&view=bars",
                "bars-6": f"{chosen}&view=bars",
                "bars-7": f"models={'~'.join(seven)}&view=bars",
                "bars-17": "view=bars",
                "table-three": chosen,
                "picker": chosen,
            }
            cases += [(*phone, None, state) for state in queries for phone in phones]
            desks = [(1280, 900, theme, lang) for theme in ("light", "dark") for lang in ("zh", "en")]
            cases += [(*desk, None, state) for state in queries if state.startswith("bars-") for desk in desks]
        for width, height, theme, lang, extra, state in cases:
            query = "&".join(filter(None, [queries.get(state), "lang=en" if lang == "en" else ""]))
            found = await measure(browser, url + (f"?{query}" if query else ""), width, height, theme, extra, state)
            case = extra or state
            if state == "bars-17":
                case = f"bars-{len(runs)}"
            results.append({"width": width, "height": height, "theme": theme, "lang": lang, "case": case, **found})
        if three:
            results.append({"case": "behaviour", "checks": await behaviour(browser, url, three)})
        await browser.close()
    return results


SHOWN = "() => document.querySelector('figure.matrix .mx-k').textContent"
FOCUSED_BAR = """() => { const hit = document.activeElement;
  if (!hit || !hit.classList.contains('vb-hit')) return null;
  const panels = [...document.querySelectorAll('.mxb-panel')], style = getComputedStyle(hit);
  return { panel: panels.indexOf(hit.closest('.mxb-panel')), run: hit.closest('.vb-col').dataset.run,
    ring: style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) >= 2 && !!hit.getAttribute('aria-label')
      && !hit.closest('[aria-hidden="true"]') }; }"""
ADDRESS = "() => location.search + location.hash"
BARS = "() => !document.querySelector('.mxb').hidden"
BUILD_ORDER = """() => !document.querySelector('.mx-sort').getClientRects().length
  && [...document.querySelectorAll('.mxb-panel')].every((panel) => {
    const values = [...panel.querySelectorAll('.vb-col:not([hidden]) .vb-val b')].map((b) => parseFloat(b.textContent))
      .filter((v) => !isNaN(v));
    return values.every((v, i) => i === 0 || v >= values[i - 1]);
  })"""
PANELS_HOLD = """(n) => [...document.querySelectorAll('.mxb-panel')]
  .every((panel) => [...panel.querySelectorAll('.vb-col')].filter((col) => !col.hidden).length === n)"""
MARKED = """(run) => { const marked = (sel) => [...document.querySelectorAll(sel)];
  const cols = marked('.vb-col[data-run="' + run + '"]').filter((col) => !col.hidden);
  const chip = document.querySelector('.pick-chip');
  return cols.length === 4 && cols.every((col) => col.classList.contains('is-picked'))
    && marked('.is-picked.vb-col').length === 4 && document.getElementById('m-' + run).classList.contains('is-picked')
    && !!chip && !chip.hidden && chip.querySelector('.pick-maker').textContent.trim().length > 2
    && [...document.querySelectorAll('.vb-say')].some((line) => !line.hidden); }"""
COUNT_MOVES = """() => { const panel = document.querySelector('.mxb-panel'), frame = panel.querySelector('.vb-frame');
  if (frame.scrollWidth <= frame.clientWidth + 1) return null;
  const line = panel.querySelector('.vb-view'), n = line.querySelector('.vb-n').textContent;
  const before = line.querySelector('.vb-a').textContent;
  frame.scrollLeft = frame.scrollWidth; frame.dispatchEvent(new Event('scroll'));
  const after = line.querySelector('.vb-b').textContent;
  return !line.hidden && before === '1' && after === n
    && document.documentElement.scrollWidth === document.documentElement.clientWidth; }"""
BELOW_SHOWN = (
    """() => [...document.querySelectorAll('.mxb-panel')].filter((p) => !p.querySelector('.mxb-below').hidden).length"""
)
COPIED = """() => !document.querySelector('.mx-copied').hidden || (!document.querySelector('.mx-link').hidden
  && document.querySelector('.mx-link input').value.indexOf(location.pathname) >= 0)"""
# The address Copy link hands over, caught at the clipboard.
CATCH = """() => { window.copiedAddress = null; navigator.clipboard.writeText = (text) => {
  window.copiedAddress = text; return Promise.resolve(); }; }"""
UNKNOWN = """() => { const line = document.querySelector('.mx-unknown');
  const lang = document.documentElement.dataset.lang;
  return line.hidden ? null : line.querySelector('.l-' + lang + ' .mx-unk-n').textContent; }"""
# Each panel's Show values button that a reader can see: its aria-pressed, and its words agree with it.
VALUES_BUTTONS = """() => [...document.querySelectorAll('.mxb-panel .vb-vals')].filter((b) => b.getClientRects().length)
  .map((b) => { const on = b.getAttribute('aria-pressed') === 'true';
    const says = b.querySelector((on ? '.vb-vals-off' : '.vb-vals-on')).getClientRects().length > 0;
    return says ? b.getAttribute('aria-pressed') : 'mismatch'; })"""
LISTS = """() => [...document.querySelectorAll('.mxb-panel')].map((panel) => {
  const list = panel.querySelector('.vb-list');
  if (!list.getClientRects().length) return 0;
  const runs = [...list.querySelectorAll('li')].filter((li) => !li.hidden).map((li) => li.dataset.run).join();
  const bars = [...panel.querySelectorAll('.vb-col')].filter((c) => !c.hidden).map((c) => c.dataset.run).join();
  return runs === bars ? 1 : -1;
})"""
ROW_OPEN = """(id) => { const row = document.getElementById(id);
  return !row.hidden && row.open && !!row.getClientRects().length; }"""
NO_SCRIPT = """() => [...document.querySelectorAll('details.mx-row')].every((row) => row.getClientRects().length)
  && [...document.querySelectorAll('figure.matrix .chart-sub, figure.matrix figcaption > .caption')]
    .every((el) => el.getClientRects().length)
  && !document.querySelector('.mx-ctl').getClientRects().length
  && !document.querySelector('.mxb').getClientRects().length"""
# The figure's words by view: what describes the table (the copy's subtitle and caption, the order line), what
# only bar view says (its order line, the ruler line, the marks notice), and what holds in both (the status line
# and the notes under the figure). SENTENCES gives the shown ones in the page's language, split at 。；; and ". ".
TABLE_ONLY = "figure.matrix .chart-sub, figure.matrix figcaption > .caption, figure.matrix .mx-order"
BARS_ONLY = "figure.matrix .mx-bars-order, figure.matrix .mxb-ruler, figure.matrix .marks-note"
BOTH_VIEWS = "figure.matrix figcaption > .mx-shown, figure.matrix figcaption > .note"
SENTENCES = r"""(selector) => [...document.querySelectorAll(selector)].filter((el) => el.getClientRects().length)
  .flatMap((el) => el.innerText.split(/[。；;]|\.(?:\s|$)/)).map((s) => s.trim()).filter((s) => s.length > 3)"""
FIGURE_TEXT = "() => document.querySelector('figure.matrix').innerText"


async def behaviour(browser, url: str, three: list[str]) -> list[tuple[str, bool | None]]:
    """What the overview's script does, each as a named yes or no, or None when the page cannot show it."""
    checks = []
    one, other = three[0], three[-1]

    async def phone(query: str, script: bool = True):
        context = await browser.new_context(
            viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, java_script_enabled=script
        )
        page = await context.new_page()
        await page.goto(url + query)
        await page.wait_for_timeout(300)
        return context, page

    context, page = await phone(f"?models={'~'.join(three)}&view=bars")
    opened = await page.evaluate(BARS) and await page.evaluate(SHOWN) == str(len(set(three)))
    checks.append(
        ("models and view=bars open bar mode on those models", opened and await page.evaluate(PANELS_HOLD, len(three)))
    )
    checks.append(("bar mode hides the sort and keeps each panel lowest first", await page.evaluate(BUILD_ORDER)))
    await page.click(f'.mxb-panel .vb-col[data-run="{one}"] .vb-bar')
    await page.wait_for_timeout(200)
    marked = await page.evaluate(MARKED, one)
    checks.append(("a tap on a bar marks it in every panel and the table; the chip names its maker", marked))
    await page.click(f'.mxb-panel:nth-child(2) .vb-col[data-run="{other}"] .vb-mark')
    await page.wait_for_timeout(200)
    mark = await page.evaluate(MARKED, other)
    await page.click(f'.mxb-panel:nth-child(3) .vb-col[data-run="{one}"] .vb-name')
    await page.wait_for_timeout(200)
    checks.append(("a tap on a mark or a name does the same", mark and await page.evaluate(MARKED, one)))
    await page.click(".pick-chip .pick-name")
    await page.wait_for_timeout(200)
    address = await page.evaluate(ADDRESS)
    kept = await page.evaluate(SHOWN) == str(len(set(three)))
    landed = await page.evaluate(ROW_OPEN, f"m-{one}") and address.endswith(f"#m-{one}") and kept
    checks.append(("the chip leads to the model's row in the table and keeps the choice", landed))
    await page.go_back()
    await page.wait_for_timeout(200)
    checks.append(
        ("going back returns to bar mode", "view=bars" in await page.evaluate(ADDRESS) and await page.evaluate(BARS))
    )
    await page.click(".mx-copy")
    await page.wait_for_timeout(200)
    checks.append(("copy link copies the address or shows it selected", await page.evaluate(COPIED)))
    await context.close()

    # A shared link carries the language, and opens on the same models, view, selected model and language.
    context, page = await phone(f"?models={'~'.join(three)}&view=bars")
    await page.evaluate("() => document.querySelector('[data-set-lang=\"en\"]').click()")
    await page.evaluate(
        "(run) => document.querySelector('.mxb-panel .vb-col[data-run=\"' + run + '\"] .vb-hit').click()", one
    )
    await page.evaluate(CATCH)
    await page.click(".mx-copy")
    await page.wait_for_timeout(200)
    address = await page.evaluate("() => window.copiedAddress")
    await context.close()
    context, page = await phone(address[address.index("?") :] if address and "?" in address else "?")
    restored = (
        bool(address)
        and "lang=en" in address
        and await page.evaluate("() => document.documentElement.dataset.lang") == "en"
        and await page.evaluate(BARS)
        and await page.evaluate(SHOWN) == str(len(set(three)))
        and await page.evaluate(MARKED, one)
    )
    checks.append(
        ("copy link writes the language; the link restores models, view, selected model and language", restored)
    )
    await context.close()

    # Show values: under each panel's bars, one state for all four; the rates in words under every panel at any
    # number shown, kept in the address. Any panel's button turns it off again.
    context, page = await phone("?view=bars")
    before, buttons = await page.evaluate(LISTS), await page.evaluate(VALUES_BUTTONS)
    await page.click(".mxb-panel:nth-child(1) .vb-vals")
    await page.wait_for_timeout(200)
    after, kept, pressed = (
        await page.evaluate(LISTS),
        "values=1" in await page.evaluate(ADDRESS),
        await page.evaluate(VALUES_BUTTONS),
    )
    await page.click(".mxb-panel:nth-child(3) .vb-vals")
    await page.wait_for_timeout(200)
    off, unpressed = await page.evaluate(LISTS), await page.evaluate(VALUES_BUTTONS)
    await context.close()
    context, page = await phone("?view=bars&values=1")
    again = await page.evaluate(LISTS)
    await context.close()
    checks.append(
        (
            "show values under any panel lists every shown bar under all four, the address keeps it, and any panel's "
            "button hides them again",
            0 in before
            and buttons == ["false"] * 4
            and after == [1, 1, 1, 1]
            and kept
            and pressed == ["true"] * 4
            and off == before
            and unpressed == ["false"] * 4
            and again == [1, 1, 1, 1],
        )
    )

    # The keyboard: Tab reaches a bar in each of the four panels, its focus is drawn, and Enter selects it as a
    # tap does.
    context, page = await phone(f"?models={'~'.join(three)}&view=bars")
    await page.evaluate("() => document.querySelector('.mx-view button').focus()")
    done, drawn, ok = set(), True, True
    for _ in range(200):
        await page.keyboard.press("Tab")
        where = await page.evaluate(FOCUSED_BAR)
        if not where or where["panel"] in done:
            continue
        done.add(where["panel"])
        drawn &= where["ring"]
        await page.keyboard.press("Enter")
        await page.wait_for_timeout(150)
        ok &= await page.evaluate(MARKED, where["run"])
        if len(done) == 4:
            break
    checks.append(
        ("Tab reaches a bar in all four panels, its focus shows, and Enter selects it", len(done) == 4 and drawn and ok)
    )
    await context.close()

    context, page = await phone(f"?models=nobody~{one}~ghost&lang=en#fig-all")
    kept = await page.evaluate(SHOWN) == "1" and await page.evaluate(ADDRESS) == f"?models={one}&lang=en#fig-all"
    said = await page.evaluate(UNKNOWN) == "2"
    checks.append(
        ("unknown names are left out and the status line counts them; the rest of the link applies", kept and said)
    )
    await page.click(".mx-all")
    checks.append(("show all removes the parameter", await page.evaluate(ADDRESS) == "?lang=en#fig-all"))
    await page.click(".mx-pick > summary")
    await page.click(".pk-g")
    pressed = await page.locator(".pk-g").first.get_attribute("aria-pressed")
    await page.click(".pk-g")
    checks.append(
        (
            "a group adds its models, then removes them",
            pressed == "true" and "models" not in await page.evaluate(ADDRESS),
        )
    )
    for box in await page.query_selector_all(".mx-pick input[type=checkbox]"):
        await box.check()
    checks.append(("ticking every model removes the parameter", "models" not in await page.evaluate(ADDRESS)))
    await page.click(".pk-done")
    checks.append(("done closes the picker", not await page.evaluate("() => document.querySelector('.mx-pick').open")))
    await context.close()

    context, page = await phone("?view=bars")
    checks.append(("the sideways count follows the frame; the page does not move", await page.evaluate(COUNT_MOVES)))
    below = await page.evaluate(BELOW_RUNS)
    await context.close()
    if below:
        context, page = await phone(f"?models={'~'.join(below)}&view=bars")
        shown = await page.evaluate(BELOW_SHOWN)
        await context.close()
        claimed = [run for run in three if run not in below][:3]
        context, page = await phone(f"?models={'~'.join(claimed)}&view=bars")
        hidden = await page.evaluate(BELOW_SHOWN) == 0
        await context.close()
        checks.append(("the lower-unclaimed line shows with such a bar and not without", shown > 0 and hidden))
    else:  # this page's data has no such bar: the line must be absent everywhere
        context, page = await phone("?view=bars")
        absent = await page.evaluate(BELOW_SHOWN) == 0
        await context.close()
        checks.append(("no bar here is below its line, and the lower-unclaimed line is absent", absent))

    for lang in ("", "&lang=en"):  # each view says only what is on screen, in Chinese and in English
        query = f"?models={'~'.join(three)}{lang}"
        context, page = await phone(query)
        table, held = await page.evaluate(SENTENCES, TABLE_ONLY), await page.evaluate(SENTENCES, BOTH_VIEWS)
        unseen = not await page.evaluate(SENTENCES, BARS_ONLY)
        await page.click('.mx-view [data-view="bars"]')
        await page.wait_for_timeout(200)
        text, bars = await page.evaluate(FIGURE_TEXT), await page.evaluate(SENTENCES, BARS_ONLY)
        in_bars = bool(table and bars) and not [s for s in table if s in text] and all(s in text for s in held)
        await page.click('.mx-view [data-view="table"]')
        await page.wait_for_timeout(200)
        text = await page.evaluate(FIGURE_TEXT)
        in_table = unseen and not [s for s in bars if s in text] and all(s in text for s in table + held)
        await context.close()
        context, page = await phone(query + "&view=bars")  # arriving in bar view, not switching to it
        text = await page.evaluate(FIGURE_TEXT)
        arrived = not [s for s in table if s in text] and await page.evaluate(SENTENCES, BARS_ONLY) == bars
        await context.close()
        checks.append(
            (
                f"bar view shows none of the table's sentences, table view none of bar view's, and the status line "
                f"and notes show in both ({'en' if lang else 'zh'})",
                in_bars and in_table and arrived,
            )
        )

    context, page = await phone(f"?models={one}#m-{other}")
    joined = await page.evaluate(SHOWN) == "2" and await page.evaluate(ROW_OPEN, f"m-{other}")
    checks.append(("a highlighted model outside the choice joins it, and its row is open", joined))
    await context.close()

    context, page = await phone(f"?models={one}&view=bars", script=False)
    checks.append(
        (
            "without script the complete score table and its caption show and the controls do not",
            await page.evaluate(NO_SCRIPT),
        )
    )
    await context.close()
    return checks


def main() -> int:
    args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    try:
        results = asyncio.run(run(Path(args[0])))
    except ImportError:
        print("needs Playwright: uv run --with playwright python tests/manual/phone_check.py PAGE.html")
        return 2
    failed = False
    for row in results:
        if row["case"] == "behaviour":
            for name, passed in row["checks"]:
                failed |= passed is False
                print(f"behaviour: {'skipped' if passed is None else 'ok' if passed else 'FAILED'}: {name}")
            continue
        problems = []
        if row["scrollWidth"] > row["viewport"]:
            problems.append(f"scrolls sideways ({row['scrollWidth']} > {row['viewport']})")
        if row["sticksOut"]:
            problems.append("sticks out: " + ", ".join(row["sticksOut"]))
        if row["bodyMinPx"] < 16 and row["case"] != "root20":
            problems.append(f"body text {row['bodyMinPx']} px at {row['bodyMinAt']}")
        if row["chartMinPx"] < 12:
            problems.append(f"chart text {row['chartMinPx']} px at {row['chartMinAt']}")
        bars = row.get("bars")
        if bars:
            if bars["namesCut"] or bars["tagsCut"]:
                problems.append(f"{bars['namesCut']} names and {bars['tagsCut']} tags cut or wrapped")
            if bars["nameGapPx"] < GAP:  # names clearly further apart than a name's own lines
                problems.append(f"rotated names only {bars['nameGapPx']} px apart (under {GAP})")
            if bars["collisions"]:
                problems.append(f"{bars['collisions']} values closer than 4 px to a neighbour's")
            if bars["tagGapPx"] < 3:
                problems.append(f"neighbouring tags only {bars['tagGapPx']} px apart (under 3)")
            if bars["whiskerOffPx"] > 0.5:
                problems.append(f"an interval {bars['whiskerOffPx']} px off its bar's centre")
            if bars["ruleThrough"]:
                problems.append(f"the 100% rule runs through {bars['ruleThrough']} values")
            if bars["viewWrong"]:
                problems.append(f"the sideways count is wrong in {bars['viewWrong']} panels")
            if bars["listWrong"]:
                problems.append(f"the rates in words are wrong in {bars['listWrong']} panels")
            if bars["gapsWrong"]:
                problems.append(f"the note on a skipped run is wrong in {bars['gapsWrong']} panels")
            if bars["boldNames"]:
                problems.append(f"{bars['boldNames']} names bold that are not the selected model")
            if bars["makersWrong"]:
                problems.append("the makers' key is not each shown maker once, in order, with a name")
            if bars["barsTextPx"] < 12:
                problems.append(f"text in the panels at {bars['barsTextPx']} px")
            if bars["belowWrong"]:
                problems.append(f"the lower-unclaimed line is wrong in {bars['belowWrong']} panels")
        if row["pastFooterPx"] and row["pastFooterPx"] > 1:
            problems.append(f"the page runs {row['pastFooterPx']} px past the footer")
        if row["ellipsised"]:
            problems.append("ellipsis: " + ", ".join(row["ellipsised"]))
        if row["brokenWords"]:
            problems.append(f"{row['brokenWords']} tags broken inside a word")
        if row["smallCount"] and row["width"] < 1000:
            problems.append(f"{row['smallCount']} targets under 44 px")
        if row.get("firstBarPx") is not None and max(row["firstBarPx"], row["statusPx"]) > row["height"]:
            problems.append(f"the first bar ends at {row['firstBarPx']} px, past the first screen")
        failed |= bool(problems)
        row["problems"] = problems
        if "--json" in sys.argv:
            print(json.dumps(row, ensure_ascii=False))
        else:
            label = f"{row['width']}x{row['height']} {row['theme']} {row['lang']}" + (
                f" {row['case']}" if row["case"] else ""
            )
            screen = (
                f", status line ends at {row['statusPx']} px and the first bar at {row['firstBarPx']} px"
                if row.get("firstBarPx") is not None
                else ""
            )
            print(
                f"{label}: scrollWidth {row['scrollWidth']}/{row['viewport']}, bar {row['barPx']} px, "
                f"body >= {row['bodyMinPx']} px, chart >= {row['chartMinPx']} px, "
                f"first finding at {row['screensToFirstFinding']} screens, "
                f"first chart at {row['screensToFirstChart']}, "
                f"small targets {row['smallCount']}, past the footer {round(row['pastFooterPx'] or 0)} px{screen}"
            )
            if bars:
                print(
                    f"    bars: column >= {bars['colPx']:.0f} px, names whole {bars['names'] - bars['namesCut']}"
                    f"/{bars['names']} (clear of the next by >= {bars['nameGapPx']} px), panel text >= "
                    f"{bars['barsTextPx']} px, value collisions {bars['collisions']}, "
                    f"intervals printed in {bars['ciIn']}/{bars['panels']} panels, in view before scrolling "
                    f"{' '.join(bars['inView'])}, tags whole and in their column {bars['tags'] - bars['tagsCut']}"
                    f"/{bars['tags']}, marks {','.join(bars['markPx'])} px, lower-unclaimed line in "
                    f"{bars['below']} panels"
                )
                print(
                    f"    values >= {bars['valueGapPx']} px apart, tags >= {bars['tagGapPx']} px apart, intervals "
                    f"<= {bars['whiskerOffPx']} px off centre, values on the 100% rule {bars['onRule']} (run through "
                    f"{bars['ruleThrough']}), rates in words in {bars['lists']} panels, skipped-run note in "
                    f"{bars['gaps']} panels, makers in the key {bars['makers']}, bold names {bars['boldNames']}"
                )
            for problem in problems:
                print("   ", problem)
            if row["smallTargets"]:
                print("    small:", "; ".join(row["smallTargets"][:8]))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
