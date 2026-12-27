"""HTML for `twasr announce`: one self-contained page in Chinese and English, built from a Board and a copy file.

Both languages are in the file; CSS shows the one named by `data-lang` on <html>. Charts are HTML and
CSS laid out at build time, so they read with JavaScript off and print. The script switches language
and theme, sorts the table and the matrix, marks the current section and carries a selected model
across the page; none of it is needed to read a number.
"""

import html
import math
import re
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

from twasr import __version__
from twasr.announce.board import Board, Entry, FactError, Score, Value, gap, interval, join, percent
from twasr.announce.card import HEIGHT, WIDTH, CardData, alt_text, card_page, image_name
from twasr.announce.copy import Copy, Piece, paragraphs, pieces, where
from twasr.announce.example import ExampleError, illustration, render_example
from twasr.announce.icon import load_icons
from twasr.announce.marks import MARKS, Mark, load_marks
from twasr.contract import ContractError
from twasr.score import LANGUAGES as RULES

ASSETS = Path(__file__).parent
PAGE_LANGUAGES = ("zh", "en")
COLON = {"zh": "：", "en": ": "}
HAN = ("zh-TW", "nan-TW", "hak-TW")
RENDERED = ("nan-TW", "hak-TW")  # references are Mandarin renderings
TILE_NAMES = 3  # a tile lists at most this many names of its leading group
AXIS_CAP = 125.0  # bars charts: the axis ends at most here, in percent; a longer bar is cut with a mark
OVER = 1.0  # matrix: a rate above this stops at the strip's 100% mark, with a › after it
ACCESS_ORDER = ("open-weights", "api")  # runs are listed open weights first, then APIs, each by name
LONG_CHART = 8  # a bars chart with more rows than this repeats its tick labels above the first row
SCRIPT_BINS = (0.9, 0.1)  # Traditional share at or above: 繁體; at or below: 簡體; between: 混用
UI: dict[str, tuple[str, str]] = {
    "draft": ("草稿：版面與內容尚未完成", "Draft: layout and content unfinished"),
    "skip": ("跳到內容", "Skip to content"),
    "language": ("語言", "Language"),
    "theme": ("配色", "Theme"),
    "light": ("淺色", "Light"),
    "dark": ("深色", "Dark"),
    "system": ("跟隨系統", "System"),
    "best": ("錯誤率最低", "Lowest error"),
    "level": ("分不出高下", "Cannot be told apart"),
    "unclaimed": ("未宣稱支援", "Language not claimed"),
    "experimental": ("實驗性", "Experimental"),
    "ci": ("95% 區間", "95% interval"),
    "lower_better": ("← 越低越好", "← lower is better"),
    "unclaimed_group": ("未宣稱支援（仍然測了，僅供參考）", "Not claimed (tested anyway, for reference only)"),
    "legend_lead": (
        "領先群：最低，以及與它分不出高下的模型",
        "Leading group: the lowest and every model that cannot be told apart from it",
    ),
    "legend_other": ("其他宣稱支援的模型", "Other models that claim the language"),
    "legend_unclaimed": ("未宣稱支援", "Does not claim the language"),
    "model": ("模型", "Model"),
    "open-weights": ("開放權重", "Open weights"),
    "api": ("商用 API", "Commercial API"),
    "private": ("未公開", "Private"),
    "script": ("輸出字體", "Output script"),
    "Hant": ("繁體", "Traditional"),
    "Hans": ("簡體", "Simplified"),
    "mixed": ("混用", "Mixed"),
    "speed": ("速度 RTFx", "Speed RTFx"),
    "scroll": ("左右滑動看其他欄 →", "Scroll sideways for more columns →"),
    "sort": ("點欄位名稱排序", "Click a column to sort"),
    "none_sent": ("不指定", "none"),
    "rate": ("錯誤率", "Error rate"),
    "group": ("組別", "Group"),
    "claimed": ("宣稱支援", "Claimed"),
    "more": ("等 {total} 個", "and {rest} more"),
    "clipped": ("長條超出軸線：截斷，數值照實標示", "Bar beyond the axis: cut, value printed in full"),
    "clipped_ci": (
        "區間超出軸線：畫到軸線為止，箭頭表示還有，數值照實標示",
        "Interval beyond the axis: drawn to the edge, the arrow means it goes on; figures printed in full",
    ),
    "verdict": ("成對比較", "Paired comparison"),
    "tint": (
        "底色：該欄的領先群（錯誤率最低，以及與它分不出高下的模型）。",
        "Tint: the column's leading group (the lowest error rate and every model that cannot be told apart from it).",
    ),
    "unclaimed_note": (
        "未宣稱支援：模型沒有宣稱支援該語言，數字僅供參考，不列入領先群。",
        "Language not claimed: the model does not claim the language; "
        "the number is for reference and never in the leading group.",
    ),
    "experimental_note": (
        "實驗性：開發者把對該語言的支援標為實驗性，或文件沒有明列送出的語言代碼；仍列入比較。",
        "Experimental: the makers label their support for the language experimental, "
        "or their documentation does not list the language code sent; still compared.",
    ),
    "how_to_read": ("這張表怎麼讀", "How to read this table"),
    "fold_open": ("展開完整分數表（{n} 個模型）", "Show the complete score table ({n} models)"),
    "fold_close": ("收合完整分數表（{n} 個模型）", "Hide the complete score table ({n} models)"),
    "sent_note": (
        "每格最下方是送給模型的語言代碼；「不指定」表示沒有送。",
        "The last line of each cell is the language code sent to the model; 'none' means none was sent.",
    ),
    "script_note": (
        "輸出字體依華語、台語、客語輸出中繁體字所占比例：90% 以上為繁體，10% 以下為簡體，其間為混用。簡體不扣分。",
        "Output script is set by the share of Traditional characters in the Mandarin, Taigi and Hakka output: "
        "90% or more is Traditional, 10% or less Simplified, mixed between. Simplified output is not penalised.",
    ),
    "over_100": (
        "超過 100%：要改的字比字幕的字還多，例如模型不斷重複同一句。",
        "Above 100%: more edits than the caption has characters, as when a model repeats one sentence.",
    ),
    "dot_over": ("超過 100%：點停在 100% 處，右邊加 ›", "Above 100%: the dot stops at 100%, with › after it"),
    "gaps_table": (
        "領先群不一定相連：有的欄裡，錯誤率較低的模型沒有底色，因為它與該欄最低的模型成對比較時分得出高下。"
        "比的是同一批片段上逐集的差距，不是兩個區間是否重疊。",
        "A leading group need not be contiguous: in some columns a model with a lower error rate has no tint, "
        "because the paired comparison tells it apart from the column's lowest. That comparison uses the "
        "episode-by-episode differences on the same clips, not whether two intervals overlap.",
    ),
    "training": ("訓練資料", "Training data"),
    "released": ("發布日期", "Released"),
    "weights": ("權重", "weights"),
    "revised": ("權重定版", "Weights last changed"),
    "released_note": (
        "發布日期：模型公開發布的日期。沒有公開發布日期的開放權重模型，改列「權重」與權重檔最後更新的日期"
        "（台灣時間），那不是發布日期；兩者都沒有的標示 —。",
        "Released: the date the model was made public. An open-weight model with no stated release date shows "
        "'weights' and the date its weight files last changed (Taiwan time) instead, which is not a release date; "
        "— means neither is known.",
    ),
    "code_sent": ("代碼", "code"),
    "training_note": (
        "訓練資料：依模型文件記載；「未公開」不代表用過這些節目，只表示無法排除。",
        "Training data: as the model's documentation states it. "
        "'Not disclosed' does not mean the broadcasts were used, only that it cannot be ruled out.",
    ),
    "basis_title": ("各模型訓練資料的依據", "What each label rests on"),
    "mismatch_title": ("訓練語音與本評測不同類", "Trained on a different kind of speech"),
    "mismatch_basis_title": ("另列的模型訓練了什麼語音", "What the models listed apart were trained on"),
    "basis_lead": (
        "以下是模型登錄檔記載的依據，原文為英文。",
        "The basis each label rests on, as the model registry records it.",
    ),
    "footer": ("由 twasr {version} 產生，計分 {normaliser}。", "Made by twasr {version}, scoring {normaliser}."),
    "src_language": ("語言", "Language"),
    "src_source": ("節目與頻道", "Programmes and channels"),
    "src_size": ("集數 · 片段 · 時數", "Episodes · clips · hours"),
    "src_dates": ("上架日期", "Upload dates"),
    "src_programme": ("節目", "Programme"),
    "src_programmes": ("節目", "Programmes"),
    "src_channel": ("頻道", "Channel"),
    "src_channels": ("頻道", "Channels"),
    "src_uploaded": ("上架", "Uploaded"),
    "unclaimed_short": ("未宣稱", "not claimed"),
    "lead_short": ("領先群", "leading group"),
    "maker": ("開發者", "Maker"),
    "release_unstated": ("未公布發布日期", "release date not stated"),
    "release_said": ("{month} 發布", "released {month}"),
    "release_title": ("發布日期 {date}", "Released {date}"),
    "release_about": ("約 {month}", "about {month}"),
    "release_about_title": (
        "開發者未公布發布日期；依 Hugging Face 上的公開紀錄估計",
        "The maker states no release date; estimated from the public record on Hugging Face",
    ),
    "release_note": (
        "開發者後面的年月是模型公開發布的月份；「約」是依 Hugging Face 公開紀錄估計。",
        "The month after each maker is when the model was made public; “about” is estimated from Hugging Face.",
    ),
    "kind": ("類型", "Type"),
    "model_id": ("模型 ID", "Model ID"),
    "source": ("來源", "Source"),
    "sent": ("送出的語言代碼", "Language code sent"),
    "see_in": ("在圖中看", "See it in the charts"),
    "sort_by": ("排序", "Sort"),
    "order_base": ("依類型與名稱排列，不是排名。", "By type and name, not ranked. "),
    "order_nojs": ("各語言誰最低，見下面的圖。", "For who is lowest, see each language's chart below."),
    "order_sorted": ("依{lang} 由低到高", "By {lang}, lowest first"),
    "by_name": ("名稱", "Name"),
    "matrix_alt": (
        "每一列可以展開看詳細資料；下方的完整分數表是同樣數字的表格版本。",
        "Each row opens to its details; the complete score table below holds the same numbers as a table.",
    ),
    # The overview's picker and its bar mode. {k}, the number of models shown, is a span the script fills.
    "shown_all": ("顯示全部 {n} 個模型", "Showing all {n} models"),
    "shown_some": ("只顯示 {n} 個模型中的 {k} 個", "Showing {k} of {n} models"),
    "panel_all": ("全部 {n} 個模型", "All {n} models"),
    "show_all": ("全部顯示", "Show all"),
    "pick": ("選擇要比較的模型", "Choose models to compare"),
    "pick_change": ("改變要比較的模型", "Change the models compared"),
    "pick_groups": ("一次加一組，再按一次移除", "Add a whole group; tap it again to remove it"),
    "pick_one": ("或逐一勾選", "Or tick them one by one"),
    "pick_done": ("完成，看結果", "Done, show results"),
    "pick_none": ("一個都不勾，就顯示全部。", "Tick none to show them all."),
    "apart_experiments": ("{n} 個實驗設定", "{n} experiment{s}"),
    "apart_mismatch": ("{n} 個訓練語音不同類的模型", "{n} model{s} trained on a different kind of speech"),
    "apart_where": ("不在這裡比較，列在", " {are} not compared here; see "),
    "apart_table": ("完整分數表", "the complete score table"),
    "view": ("檢視方式", "View"),
    "view_table": ("表格", "Table"),
    "view_bars": ("長條圖", "Bars"),
    "bars_language": ("長條圖顯示的語言", "Language shown in the bars"),
    "bars_all": ("四種一起看", "All four"),
    "copy_link": ("複製連結", "Copy link"),
    "unknown_ids": (
        "連結裡有 {n} 個模型代號無法辨識，已略過；連結的其他設定照常套用。",
        "{n} model ids in the link were not recognised and were left out; the rest of the link applies.",
    ),
    "show_values": ("顯示數值清單", "Show values"),
    "hide_values": ("隱藏數值清單", "Hide values"),
    "copied": ("連結已複製", "Link copied"),
    "copy_field": ("這一頁的連結", "Link to this view"),
    "noscript": (
        "這個連結可能指定了要比較的模型或長條圖；兩者都需要 JavaScript，所以這裡顯示全部模型的表格。",
        "This link may ask for some of the models or for bars; both need JavaScript, so the table of every model "
        "is shown.",
    ),
    "lower": ("越低越好", "lower is better"),
    # What a crop of one part (a bar panel, an opened row) must carry with its figures, in words.
    "caveat_captions": ("電視台字幕，未經人工校對", "Broadcaster captions; not human-verified"),
    "caveat_rendered": ("對照華語字幕，非逐字轉寫準確度", "Against Mandarin captions; not transcription accuracy"),
    "lowest_all": ("全部 {n} 個宣稱支援的模型中最低：", "Lowest of all {n} models that claim it: "),
    "not_chosen": ("（未在所選之中）", " (not among those chosen)"),
    "none_lead": ("所選的模型都不在領先群", "None of the chosen models is in the leading group"),
    "below_ref": (
        "圖中有未宣稱支援的模型低於此線，僅供參考，不列入領先群",
        "A model shown here that does not claim the language is below this line; it is for reference and is "
        "not in the leading group",
    ),
    "bars_order": (
        "每種語言依錯誤率由低到高排列，最左邊最低，不論是否宣稱支援；斜線長條是未宣稱支援的模型。"
        "位置不代表名次，因為相鄰的模型常常分不出高下，請看區間。",
        "Sorted low to high, lowest on the left, claimed or not; hatched bars do not claim the language. "
        "A position is not a rank, because neighbours often cannot be told apart; see the intervals.",
    ),
    # A panel's head spells its metric out once.
    "metric_cer": ("字元錯誤率（CER）", "character error rate (CER)"),
    "metric_wer": ("詞錯誤率（WER）", "word error rate (WER)"),
    # The list under a panel when the intervals do not fit above the bars, and the makers' key under the panels.
    "vb_list": ("數值與 95% 區間", "Rates and 95% intervals"),
    "makers_key": ("開發者：", "Makers: "),
    "gaps_bars": (
        "領先群不一定相連：圖中有不在領先群的長條比領先群裡的短，因為它與最低的模型成對比較時分得出高下。"
        "比的是同一批片段上逐集的差距，不是長條長短，也不是兩個區間是否重疊。",
        "The leading group need not be contiguous: a bar shown here that is outside the group is shorter than one "
        "in it, because a paired comparison tells it apart from the lowest. That comparison uses the "
        "episode-by-episode differences on the same clips, not bar lengths, nor whether two intervals overlap.",
    ),
    "vb_hint": (
        "點一個長條：四種語言都會標出這個模型，並在這裡列出它的數值與 95% 區間。",
        "Tap a bar to mark that model in every language and see its rate and 95% interval here.",
    ),
    "vb_view": ("畫面內是第 {a}–{b} 個，共 {n} 個；左右滑動看其他 ›", "Bars {a}–{b} of {n} in view; swipe for more ›"),
    # Bar mode's legend says what each colour means, in the words the rest of the page uses for the paired
    # comparison, and keys the dotted line.
    "legend_lead_all": (
        "領先群：最低，以及成對比較時與它分不出高下的模型；在全部宣稱支援的模型中計算",
        "Leading group: the lowest and every model that cannot be told apart from it in a paired comparison, "
        "among all that claim it",
    ),
    "legend_other_short": (
        "其他宣稱支援的模型：比最低的高，而且分得出高下",
        "Others that claim it: higher than the lowest, and can be told apart from it",
    ),
    "legend_unclaimed_short": ("未宣稱支援", "Not claimed"),
    "legend_ref": (
        "虛線：全部宣稱支援的模型中最低的錯誤率",
        "Dotted line: lowest rate of all that claim it",
    ),
    "ruler": (
        "每種語言的尺是固定的，不隨挑選改變；長條長短不能跨語言比較。",
        "Each language keeps a fixed ruler, whatever is chosen; bar lengths cannot be compared across languages.",
    ),
    "no_result": ("這個語言沒有結果", "No result in this language"),
    "marks_note": (
        "各商標與名稱屬於其所有人，僅用來標示模型的開發者，不代表其背書或合作關係；商標所有人如有意見，請{contact}。",
        "Marks and names belong to their owners. They are shown only to identify who made each model and imply "
        "no endorsement or affiliation; the owner of a mark can write to the {contact}.",
    ),
    "marks_contact": ("聯絡維護者", "maintainer contact"),
    "pending": ("尚未公開", "not public yet"),
    "viewer_model": ("看這個模型實際寫出了什麼", "See what this model actually wrote"),
    "viewer_language": ("看每個模型在這個語言實際寫出了什麼", "See what each model actually wrote in this language"),
    "pending_at": ("尚未公開，將放在 {address}", "not public yet; it will be at {address}"),
}
ROBOTS = "noindex, nofollow"  # the robots meta tag and the X-Robots-Tag header, until the page may be indexed
HEADERS = "_headers"  # the static host's header file beside the page (Cloudflare Pages)


def folded(blocks: tuple[dict[str, Any], ...], html: list[str]) -> list[str]:
    """Each heading with fold = true and the blocks after it, up to the next heading, as one disclosure: the
    heading is its summary. It is open in the HTML, so a page read with script off shows everything; the
    script closes it, and opens it again for a link or an address that points inside."""
    out, inside = [], False
    for block, part in zip(blocks, html, strict=True):
        if block["type"] == "heading":
            if inside:
                out.append("</div></details>")
                inside = False
            if block.get("fold"):
                out.append(f'<details class="sect" open><summary>{part}</summary><div class="sect-body">')
                inside = True
                continue
        out.append(part)
    if inside:
        out.append("</div></details>")
    return out


def headers(index: bool, card: str) -> str:
    """_headers: the X-Robots-Tag header that matches the page's robots meta tag, and none when it may be indexed.

    The header is taken off the link-preview image (`card`, its file name) again: that file exists to be fetched by
    the services a link is pasted into, and no page that may be indexed points at it."""
    if index:
        return "# twasr announce --index: the page may be indexed, so no X-Robots-Tag header.\n"
    return f"/*\n  X-Robots-Tag: {ROBOTS}\n\n/{card}\n  ! X-Robots-Tag\n"


NOT_FOUND = "404.html"  # a static host serves it, with status 404, for any path that has no file
ROBOTS_TXT = "robots.txt"  # only beside a page that may be indexed
ALLOW_ALL = "User-agent: *\nAllow: /\n"
_NOT_FOUND_TOKENS = ("plane", "ink", "ink-2", "rule", "seq")


def not_found(site: tuple[str, str], home: str) -> str:
    """The page for an address that has nothing: the results page's colours and type, Chinese then English, a
    link back to `home`. It always asks not to be indexed, and it runs no script and fetches nothing."""
    css = (ASSETS / "page.css").read_text(encoding="utf-8")
    themes = []
    for selector in (r":root", r':root\[data-theme="dark"\]'):
        block = re.search(selector + r"\s*\{([^}]*)\}", css)
        found = dict(re.findall(r"--([a-z0-9-]+):\s*([^;]+);", block[1])) if block else {}
        if missing := [name for name in _NOT_FOUND_TOKENS if name not in found]:
            raise ContractError([f"page.css: no --{missing[0]} colour for a theme, so no {NOT_FOUND}"])
        themes.append(" ".join(f"--{name}: {found[name]};" for name in _NOT_FOUND_TOKENS))
    sans = re.search(r"--sans:\s*([^;]+);", css)
    if not sans:
        raise ContractError([f"page.css: no --sans font list, so no {NOT_FOUND}"])
    page = (ASSETS / "not-found.html").read_text(encoding="utf-8")
    for token, value in (
        ("{{ROBOTS}}", ROBOTS),
        ("{{ICONS}}", load_icons().inline()),
        ("{{LIGHT}}", themes[0]),
        ("{{DARK}}", themes[1]),
        ("{{SANS}}", " ".join(sans[1].split())),
        ("{{SITE_ZH}}", esc(site[0])),
        ("{{SITE_EN}}", esc(site[1])),
        ("{{HOME}}", esc(home)),
    ):
        page = page.replace(token, value)
    return page


def theme_colors() -> tuple[str, str]:
    """The page's background (--plane) in the light theme and in the dark one, as page.css sets them."""
    css = (ASSETS / "page.css").read_text(encoding="utf-8")
    light = re.search(r":root\s*\{[^}]*?--plane:\s*(#[0-9a-fA-F]{3,8})", css)
    dark = re.search(r':root\[data-theme="dark"\]\s*\{[^}]*?--plane:\s*(#[0-9a-fA-F]{3,8})', css)
    if not (light and dark):
        raise ContractError(["page.css: no --plane colour for the light or the dark theme, so no theme-color"])
    return light[1], dark[1]


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def ui(key: str, **values: str) -> str:
    """A fixed interface string in both languages, as spans."""
    zh, en = (text.format(**values) for text in UI[key])
    return both(esc(zh), esc(en))


def counted(key: str, **values: str) -> str:
    """A fixed string whose {k}, the number of models the overview shows, is a span the script fills."""
    return slotted(key, {"k": "mx-k"}, **values)


def slotted(key: str, slots: dict[str, str], **values: str) -> str:
    """A fixed string whose named places are empty spans, by class, that the script fills with a count."""
    marks = {name: f"\0{index}\0" for index, name in enumerate(slots)}
    texts = []
    for text in UI[key]:
        out = esc(text.format(**marks, **values))
        for index, cls in enumerate(slots.values()):
            out = out.replace(f"\0{index}\0", f'<b class="{cls}"></b>')
        texts.append(out)
    return both(*texts)


# Training-data cells: one vocabulary for every model, from the registry's flag. The basis carries the nuance.
TRAINING = {
    "clean": ("已公開", "Disclosed"),
    "low": ("已公開", "Disclosed"),
    "unknown": ("未公開", "Not disclosed"),
    "possible": ("未公開（網路影音）", "Not disclosed (web-scale audio)"),
    "high": ("未公開（提及同類字幕）", "Not disclosed (card mentions subtitles of this kind)"),
}


def when_html(released: str | None, lead: str = " · ", about: str | None = None) -> str:
    """When a model was made public, for the line under its name: the year and month, with the date as recorded
    in its title; a model with no stated release date says so. It is a side note, never an order."""
    if released:
        zh, en = (esc(text.format(date=released)) for text in UI["release_title"])
        month = f'<span title="{zh}" class="l-zh">{esc(released[:7])}</span>'
        month += f'<span title="{en}" class="l-en">{esc(released[:7])}</span>'
        return f'<span class="when">{lead}{month}</span>'
    if about:  # no stated date: an estimated month, marked as one
        zh, en = (esc(text.format(month=about)) for text in UI["release_about"])
        title_zh, title_en = (esc(text) for text in UI["release_about_title"])
        month = f'<span title="{title_zh}" class="l-zh">{zh}</span>'
        month += f'<span title="{title_en}" class="l-en" lang="en">{en}</span>'
        return f'<span class="when">{lead}{month}</span>'
    return f'<span class="when">{lead}{ui("release_unstated")}</span>'


def maker_html(maker: str | dict[str, str]) -> str:
    """A maker's name or a model's label: one string, or a zh and en pair when it differs by page language."""
    if isinstance(maker, dict):
        return both(esc(maker["zh"]), esc(maker["en"]))
    return esc(maker)


def both(zh: str, en: str, tag: str = "span", cls: str = "") -> str:
    if zh == en and tag == "span" and "<" not in zh:
        return zh
    extra = f" {cls}" if cls else ""
    return f'<{tag} class="l-zh{extra}">{zh}</{tag}><{tag} class="l-en{extra}" lang="en">{en}</{tag}>'


@dataclass(frozen=True)
class Marked:
    """A local value that is HTML already in each language, such as a name with its footnote mark."""

    zh: str
    en: str


@dataclass(frozen=True)
class Options:
    explorer_href: str | None = None
    draft: bool = False
    speed: bool = False  # whether any run has a speed record
    marks: Path = MARKS  # the folder of maker marks and their mapping file
    url: str | None = None  # the page's public address: a canonical link and absolute link-preview tags
    index: bool = False  # search engines may index the page: no robots meta tag (only with url)
    canonical: str | None = None  # the canonical link's address when the page is served elsewhere for now


class Renderer:
    def __init__(self, copy: Copy, board: Board, options: Options):
        self.copy, self.board, self.options = copy, board, options
        self.numbers: dict[str, int] = {}
        self.first_ref: dict[tuple[str, str], str] = {}
        self.refs = 0
        self.languages = list(copy.languages)
        self.marks = load_marks(options.marks)
        self.used_marks: dict[str, Mark] = {}  # the makers' own marks drawn, each defined once
        self.unmapped: set[str] = set()
        matrices = [block for block in copy.blocks if block["type"] == "chart" and block["chart"] == "matrix"]
        self.matrix_runs = {
            entry.name for block in matrices for code in block["languages"] for entry in board.members("@all", code)
        }
        # The first bars chart of each language: its id, and whether it plots the runs that do not claim it.
        self.bar_charts: dict[str, tuple[str, bool]] = {}
        for block in copy.blocks:
            if block["type"] == "chart" and block["chart"] == "bars":
                self.bar_charts.setdefault(block["language"], (block["id"], block["unclaimed"] == "plot"))

    # Text -------------------------------------------------------------------------------------

    def cite(self, note: str, lang: str) -> str:
        number = self.numbers.setdefault(note, len(self.numbers) + 1)
        self.refs += 1
        ref = f"r{self.refs}"
        self.first_ref.setdefault((note, lang), ref)
        label = "註" if lang == "zh" else "Note"
        return (
            f'\u2060<sup class="fn-ref"><a href="#fn-{esc(note)}-{lang}" id="{ref}" '
            f'aria-label="{label} {number}">{number}</a></sup>'
        )

    def inline(self, items: list[Piece], lang: str, local: dict[str, Value | Marked]) -> str:
        out = []
        for piece in items:
            if piece.kind == "text":
                out.append(esc(piece.value))
            elif piece.kind == "fact":
                value = local[piece.value] if piece.value in local else self.board.fact(piece.value)
                if isinstance(value, Marked):  # already HTML
                    out.append(value.zh if lang == "zh" else value.en)
                else:
                    out.append(_unbroken(value.zh if lang == "zh" else value.en))
            elif piece.kind == "bold":
                out.append(f"<strong>{self.inline(list(piece.children), lang, local)}</strong>")
            elif piece.kind == "code":
                out.append(f"<code>{esc(piece.value)}</code>")
            elif piece.kind == "note":
                out.append(self.cite(piece.value, lang))
            else:
                out.append(self.link(piece.href, esc(piece.value), lang))
        return "".join(out)

    def link(self, href: str, label: str, lang: str) -> str:
        """A link, or for a target in [page.targets] that is not live, its label and where it will be."""
        if not href.startswith("@"):
            return f'<a href="{esc(href)}"{_rel(href)}>{label}</a>'
        target = self.copy.page["targets"][href[1:]]
        if target["live"]:
            return f'<a href="{esc(target["href"])}"{_rel(target["href"])}>{label}</a>'
        address = target.get("href")
        index = PAGE_LANGUAGES.index(lang)
        if address:
            words = esc(UI["pending_at"][index]).replace("{address}", model_id_html(address.removeprefix("https://")))
        else:
            words = esc(UI["pending"][index])
        return f"{label}{'（' if lang == 'zh' else ' ('}{words}{'）' if lang == 'zh' else ')'}"

    def viewer(self, key: str, **values: str) -> str | None:
        """An address in the results viewer: the target itself (key "href"), or its model or language template
        filled in. None while the viewer is not live or the template is empty, so the page shows no such link."""
        target = self.copy.page.get("targets", {}).get("viewer")
        if not target or not target["live"] or not target.get(key):
            return None
        address = target[key]
        for name, value in values.items():
            address = address.replace("{" + name + "}", value)
        return address

    def action_href(self, href: str) -> str | None:
        """Where an action under the deck leads: a block of this page, or a target's address while it is live."""
        if not href.startswith("@"):
            return href
        target = self.copy.page["targets"][href[1:]]
        return target["href"] if target["live"] else None

    def viewer_link(self, key: str, label: str, cls: str, **values: str) -> str:
        address = self.viewer(key, **values)
        return f'<p class="{cls}"><a href="{esc(address)}"{_rel(address)}>{ui(label)}</a></p>' if address else ""

    def line(self, text: dict[str, str], local: dict[str, Value | Marked] | None = None) -> str:
        """A short text field (a title or label) in both languages, as spans."""
        rendered = [self.inline(pieces(text[lang]), lang, local or {}) for lang in PAGE_LANGUAGES]
        return both(*rendered)

    def prose(self, text: dict[str, str], local: dict[str, Value] | None = None) -> str:
        """A text field as paragraphs in both languages."""
        rendered = [
            "".join(f"<p>{self.inline(paragraph, lang, local or {})}</p>" for paragraph in paragraphs(text[lang]))
            for lang in PAGE_LANGUAGES
        ]
        return both(*rendered, tag="div")

    def plain(self, text: dict[str, str]) -> tuple[str, str]:
        """A text field rendered without markup, for attributes and the page title."""
        out = []
        for lang in PAGE_LANGUAGES:
            parts = []
            for piece in pieces(text[lang]):
                if piece.kind == "fact":
                    value = self.board.fact(piece.value)
                    parts.append(value.zh if lang == "zh" else value.en)
                elif piece.kind != "note":
                    parts.append(piece.value)
            out.append("".join(parts))
        return out[0], out[1]

    def language_name(self, code: str) -> dict[str, str]:
        return self.copy.languages[code]["name"]

    def metric(self, code: str) -> str:
        return RULES[code].metric.upper()

    def notes(self, codes: list[str]) -> str:
        """What every score rests on, as one line under a chart: the Mandarin captions when it shows Taigi or
        Hakka, then the standing note."""
        page = self.copy.page
        parts = [page["rendering_note"]] if set(codes) & set(RENDERED) else []
        line = " · ".join(self.line(text) for text in [*parts, page["standing_note"]])
        return f'<p class="note">{line}</p>'

    # Page -------------------------------------------------------------------------------------

    def page(self) -> str:
        try:  # [page] checks guard what the page-wide fields say, such as the note on experimental cells
            self.run_checks(self.copy.page)
        except FactError as exc:
            raise ContractError([f"[page]: {exc}"]) from None
        blocks = []
        deferred: list[tuple[int, dict[str, Any]]] = []
        for index, block in enumerate(self.copy.blocks):
            try:
                self.run_checks(block)
                if block["type"] == "footnotes":
                    deferred.append((len(blocks), block))
                    blocks.append("")
                    continue
                blocks.append(self.block(block))
            except FactError as exc:
                raise ContractError([f"{where(block, index)}: {exc}"]) from None
        hero = self.hero()
        for position, block in deferred:
            blocks[position] = self.footnotes(block)
        blocks = folded(self.copy.blocks, blocks)
        unreferenced = [name for name in self.copy.footnotes if name not in self.numbers]
        for name in unreferenced:
            self.board.warn(f"footnote {name!r} is never printed: no block that was rendered cites it")
        title_zh, title_en = self.plain(self.copy.page.get("head_title") or self.copy.page["title"])
        template = (ASSETS / "page.html").read_text(encoding="utf-8")
        values = {
            "{{META}}": self.head(),
            "{{TITLE}}": esc(title_zh),
            "{{TITLE_ZH}}": esc(title_zh),
            "{{TITLE_EN}}": esc(title_en),
            "{{CSP}}": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:",
            "/*{{CSS}}*/": (ASSETS / "page.css").read_text(encoding="utf-8")
            + (ASSETS / "share.css").read_text(encoding="utf-8")
            + "".join(f"\n{mark.rule}" for mark in self.used_marks.values()),
            "/*{{JS}}*/": (ASSETS / "page.js").read_text(encoding="utf-8"),
            "{{DRAFT}}": f'<div class="draft" role="note">{esc(" / ".join(UI["draft"]))}</div>'
            if self.options.draft
            else "",
            "{{BAR}}": self.bar(),
            "{{HERO}}": hero,
            "{{BLOCKS}}": "\n".join(blocks),
            "{{BYLINE}}": self.byline(),
            "{{FOOTER}}": ui("footer", version=__version__, normaliser=self.board.normaliser),
            "{{MARKS}}": self.marks_note(),
        }
        for token, value in values.items():
            template = template.replace(token, value)
        return template

    def head(self) -> str:
        """The description, canonical address and link-preview tags (Open Graph, Twitter card), in Chinese.

        Without --url the page has no canonical address, no og:url and no image tag, since a preview image needs
        an absolute address; the build warns."""
        page = self.copy.page
        title = self.plain(page.get("head_title") or page["title"])[0]
        description = self.plain(page["description"])[0] if page.get("description") else None
        url = self.options.url
        tags = [("name", "description", description)] if description else []
        tags += [
            ("property", "og:type", "website"),
            ("property", "og:site_name", self.plain(page.get("short") or page["kicker"])[0]),
            ("property", "og:title", title),
            ("property", "og:description", description),
            ("property", "og:locale", "zh_TW"),
            ("name", "twitter:card", "summary_large_image"),
            ("name", "twitter:title", title),
            ("name", "twitter:description", description),
        ]
        links = ""
        if not self.options.index:
            tags.insert(0, ("name", "robots", ROBOTS))
        if url:
            image = urljoin(url, image_name(self.board.generated))
            alt = alt_text(self.card_data)
            links = f'<link rel="canonical" href="{esc(self.options.canonical or url)}">\n'
            tags += [
                ("property", "og:url", url),
                ("property", "og:image", image),
                ("property", "og:image:type", "image/png"),
                ("property", "og:image:width", str(WIDTH)),
                ("property", "og:image:height", str(HEIGHT)),
                ("property", "og:image:alt", alt),
                ("name", "twitter:image", image),
                ("name", "twitter:image:alt", alt),
            ]
        else:
            self.board.warn(
                "no --url: the page has no canonical address and link previews will have no image "
                "(og:image needs the page's absolute address)"
            )
        meta = "\n".join(f'<meta {kind}="{name}" content="{esc(value)}">' for kind, name, value in tags if value)
        light, dark = theme_colors()
        colors = (
            f'<meta name="theme-color" media="(prefers-color-scheme: light)" content="{light}">\n'
            f'<meta name="theme-color" media="(prefers-color-scheme: dark)" content="{dark}">'
        )
        return f"{links}{meta}\n{load_icons().head()}\n{colors}"

    @cached_property
    def card_data(self) -> CardData:
        """What the link-preview card says: the {models} fact, the language names and [page] card, in Chinese."""
        page = self.copy.page
        card = page.get("card") or {}
        top = self.plain(card.get("top") or page.get("short") or page["kicker"])[0]
        names = tuple(entry["name"]["zh"] for entry in self.copy.languages.values())
        return CardData(int(self.board.fact("models").num), names, top)

    def not_found(self) -> str:
        """The page for an unknown path. Its link is the page's address, or the site's root when none was given,
        since it is served at any path and a relative link would not hold."""
        page = self.copy.page
        return not_found(self.plain(page.get("short") or page["kicker"]), self.options.url or "/")

    def card(self) -> str:
        """The link-preview card's page, from the Board the page comes from; card.py renders it to the PNG."""
        return card_page(self.card_data)

    def byline(self) -> str:
        """The footer's first line: who made the page, and the maintainer's address when the copy gives one."""
        about = self.copy.page.get("about")
        if not about and not self.copy.page.get("contact"):
            return ""
        texts = []
        for lang in PAGE_LANGUAGES:
            text = self.inline(pieces(about[lang]), lang, {}) if about else ""
            contact = self.contact(lang)
            texts.append(text + (" " if text and contact and lang == "en" else "") + contact)
        anchor = ' id="maintainer"' if self.copy.page.get("contact") else ""  # what the marks note links to
        brief = self.destinations(brief=True, contact=False)
        return f'<p class="byline"{anchor}>{both(*texts)}</p>' + (
            f'<ul class="get-brief">{brief}</ul>' if brief else ""
        )

    def contact(self, lang: str) -> str:
        """The maintainer's address with the copy's words before it, or nothing when the copy gives none."""
        contact = self.copy.page.get("contact")
        if not contact:
            return ""
        label = self.inline(pieces(contact["name"][lang]), lang, {})
        return f'<span class="contact">{label}{COLON[lang]}{self.ways(lang)}</span>'

    def ways(self, lang: str) -> str:
        """The maintainer's address, and the contact's other way (a target) when the copy gives one."""
        contact = self.copy.page["contact"]
        address = esc(contact["email"])
        out = f'<a href="mailto:{address}">{address}</a>'
        if contact.get("also"):
            target = self.copy.page["targets"][contact["also"][1:]]
            shown = esc(target.get("text") or target.get("href", "").removeprefix("https://"))
            out += ("、" if lang == "zh" else " · ") + self.link(contact["also"], shown, lang)
        return out

    def bar(self) -> str:
        """The top bar: title, section links and the switches. On a phone it is one row that sticks: the short
        title, the links in a row that scrolls sideways, and two small buttons (language, theme)."""
        page = self.copy.page
        kicker = self.line(page.get("short") or page["kicker"])
        nav = "".join(f'<li><a href="{esc(item["href"])}">{self.line(item)}</a></li>' for item in page.get("nav", []))
        language = (
            f'<div class="switch" role="group" aria-label="{esc(" / ".join(UI["language"]))}">'
            '<button type="button" data-set-lang="zh" lang="zh-Hant-TW">中文</button>'
            '<button type="button" data-set-lang="en" lang="en">English</button></div>'
        )
        themes = "".join(
            f'<button type="button" data-set-theme="{name}">{ui(name)}</button>' for name in ("light", "dark", "system")
        )
        theme = f'<div class="switch" role="group" aria-label="{esc(" / ".join(UI["theme"]))}">{themes}</div>'
        mini = (
            '<div class="mini"><button type="button" class="l-zh" data-set-lang="en" lang="en" '
            'aria-label="English">EN</button><button type="button" class="l-en" data-set-lang="zh" lang="zh-Hant-TW" '
            'aria-label="中文">中</button>'
            f'<button type="button" data-next-theme aria-label="{esc(" / ".join(UI["theme"]))}">'
            '<span class="theme-icon" aria-hidden="true"></span></button></div>'
        )
        get = "".join(  # an action with a short label stays in the header, in view on a phone too
            f'<a class="bar-get" href="{esc(item["href"])}"><span class="bar-long">{self.line(item)}</span>'
            f'<span class="bar-short" aria-hidden="true">{self.line(item["short"])}</span></a>'
            for item in page.get("actions", [])
            if item.get("short")
        )
        return (
            f'<header class="topbar"><div class="bar-in"><a class="brand" href="#top">{kicker}</a>'
            f'<nav aria-label="Sections"><ul>{nav}</ul></nav>{get}'
            f'<div class="switches">{language}{theme}</div>{mini}</div></header>'
        )

    def hero(self) -> str:
        page = self.copy.page
        tags = "".join(f'<li class="tag">{self.line(tag)}</li>' for tag in page.get("tags", []))
        # Who made the page, under the deck: the copy's line, then the same address the footer gives.
        made = ""
        if page.get("byline"):
            texts = []
            for lang in PAGE_LANGUAGES:
                contact = self.contact(lang)
                who = f'<span class="by-who">{self.inline(pieces(page["byline"][lang]), lang, {})}</span>'
                texts.append(who + (f'<span class="by-sep" aria-hidden="true"> · </span>{contact}' if contact else ""))
            made = f'<p class="hero-by">{both(*texts)}</p>'
        # With a provenance line (publisher, dates, versions, a link to the method) it replaces the tags and the
        # byline; the deck explains what a preview is before anything else says 預覽.
        if page.get("provenance"):
            parts = []  # each " · " part stays whole on its line
            for lang in PAGE_LANGUAGES:
                spans = (
                    f'<span class="prov-part">{self.inline(pieces(part), lang, {})}</span>'
                    for part in page["provenance"][lang].split(" · ")
                )
                parts.append(" · ".join(spans))
            made = f'<p class="hero-prov">{both(*parts)}</p>'
            tags = ""
        actions = "".join(  # an action that names a target shows only while the target is live
            f'<li><a href="{esc(href)}"{_rel(href)}>{self.line(item)}</a></li>'
            for item in page.get("actions", [])
            if (href := self.action_href(item["href"]))
        )
        return (
            f'<header class="hero" id="top"><p class="kicker">{self.line(page["kicker"])}</p>'
            f"<h1>{both(*map(_clauses, self.plain(page['title'])))}</h1>"
            f'<div class="deck">{self.prose(page["deck"])}</div>'
            + (f'<div class="hero-by"><ul class="tags">{tags}</ul></div>' if tags else "")
            + made
            + (f'<ul class="hero-actions">{actions}</ul>' if actions else "")
            + "</header>"
        )

    def run_checks(self, block: dict[str, Any]) -> None:
        checks = list(block.get("checks", []))
        for item in block.get("item", []):
            checks += item.get("checks", [])
        for check in checks:
            name, *args = check.split()
            if name == "live":  # words that are true only once a [page.targets] entry is public
                if not self.copy.page["targets"][args[0]]["live"]:
                    raise FactError(f"check failed: {check} (the target is not live in [page.targets])")
            elif not self.board.check(check):
                raise FactError(f"check failed: {check}")

    def block(self, block: dict[str, Any]) -> str:
        kind = block["type"]
        if kind == "chart":
            render = {"bars": self.bars, "matrix": self.matrix, "pair": self.pair}[block["chart"]]
        else:
            render = {
                "stats": self.stats,
                "caveats": self.caveats,
                "sources": self.sources,
                "findings": self.findings,
                "heading": self.heading,
                "prose": self.prose_block,
                "example": self.example,
                "table": self.table,
                "method": self.method,
                "faq": self.faq,
                "code": self.code,
                "links": self.links,
                "get": self.get,
            }[kind]
        html = render(block)
        if kind == "chart" and block["chart"] == "bars":  # each language's section links to it in the viewer
            html += self.viewer_link("language", "viewer_language", "links", lang=block["language"])
        return html

    # Text blocks ------------------------------------------------------------------------------

    def heading(self, block: dict[str, Any]) -> str:
        return f'<h2 id="{esc(block["id"])}">{self.line(block["text"])}</h2>'

    def prose_block(self, block: dict[str, Any]) -> str:
        return f'<div class="prose">{self.prose(block["text"])}</div>'

    def items(self, block: dict[str, Any], cls: str) -> str:
        rows = "".join(
            f'<li><strong class="lead">{self.line(item["lead"])}</strong> {self.line(item["text"])}</li>'
            for item in block["item"]
        )
        return f'<ul class="{cls}">{rows}</ul>'

    def caveats(self, block: dict[str, Any]) -> str:
        return (
            f'<aside class="caveats wide" aria-labelledby="caveats-title"><h2 class="box-title" id="caveats-title">'
            f"{self.line(block['title'])}</h2>{self.items(block, 'box-items')}</aside>"
        )

    def sources(self, block: dict[str, Any]) -> str:
        """What was tested, one row per language: programmes and channels, size, and when the episodes went up.
        Everything is read from the payload and the dataset metadata; no episode title or video id is shown."""
        rows = []
        heads = ("src_language", "src_source", "src_size", "src_dates")
        names = {key: f'data-zh="{esc(UI[key][0])}" data-en="{esc(UI[key][1])}"' for key in heads}
        for code in block["languages"]:
            if code not in self.board.data:
                self.board.warn(f"sources: no run was scored in {code}, so its row is left out")
                continue
            clips, episodes, hours = self.board.data[code]
            programmes, channels = self.board.sources.get(code, ((), ()))
            note = self.copy_note(code) if code in RENDERED else None
            mark = f'<small class="src-mark">{self.line(note)}</small>' if note else ""

            def unit(name: str) -> str:  # a name moves to the next line whole rather than break at a hyphen
                return f'<span class="nm">{esc(name)}</span>'

            source = "".join(
                f'<span class="{cls}"><span class="src-k">{both(f"{UI[key][0]}：", f"{UI[key][1]}: ")}</span>'
                f"{both('、'.join(map(unit, names)), ', '.join(map(unit, names)))}</span>"
                for cls, key, names in (
                    ("src-shows", "src_programmes" if len(programmes) > 1 else "src_programme", programmes),
                    ("src-ch", "src_channels" if len(channels) > 1 else "src_channel", channels),
                )
                if names
            )
            size = both(  # a number never parts from its unit
                f"{episodes}\u00a0集 · {clips}\u00a0段 · {hours:.1f}\u00a0小時",
                f"{episodes}\u00a0episode{'s' * (episodes != 1)} · {clips}\u00a0clip{'s' * (clips != 1)} · "
                f"{hours:.1f}\u00a0h",
            )
            try:
                dates = self.board.compute("published_range", [code])
                when = (
                    f'<span class="src-k src-phone" aria-hidden="true">{ui("src_uploaded")} </span>'
                    f"{both(esc(dates.zh), esc(dates.en))}"
                )
            except FactError as exc:
                self.board.warn(f"sources: {exc}")
                when = "—"
            rows.append(
                f'<tr role="row"><th scope="row" role="rowheader" class="src-lang">'
                f"{self.line(self.language_name(code))}{mark}</th>"
                f'<td role="cell" class="src-from" {names["src_source"]}>{source or "—"}</td>'
                f'<td role="cell" class="src-size" {names["src_size"]}>{size}</td>'
                f'<td role="cell" class="src-dates" {names["src_dates"]}>{when}</td></tr>'
            )
        if not rows:
            return ""
        head = "".join(f'<th scope="col" role="columnheader">{ui(key)}</th>' for key in heads)
        note = f'<p class="src-note">{self.line(block["note"])}</p>' if block.get("note") else ""
        table = (
            f'<table class="src-table" role="table"><thead role="rowgroup"><tr role="row">{head}</tr></thead>'
            f'<tbody role="rowgroup">{"".join(rows)}</tbody></table>'
        )
        # A phone shows one sentence of totals and keeps the rows in a closed disclosure; wider screens show the
        # rows. Two copies switched by width, since a details element cannot be open by width without script.
        compact = ""
        if block.get("short"):
            try:
                sentence = self.line(block["short"])
            except FactError as exc:
                self.board.warn(f"sources: {exc}, so a phone shows the rows instead of the sentence")
            else:
                compact = (
                    f'<div class="src-compact"><p class="src-short">{sentence}</p><details class="src-more">'
                    f"<summary>{self.line(block['more'])}</summary>{table}</details></div>"
                )
        return (
            f'<section class="sources wide{" has-compact" if compact else ""}" aria-labelledby="sources-title">'
            f'<h2 class="box-title" id="sources-title">{self.line(block["title"])}</h2>'
            f'<div class="src-full">{table}{note}</div>{compact}</section>'
        )

    def findings(self, block: dict[str, Any]) -> str:
        ident = f' id="{esc(block["id"])}"' if block.get("id") else ""
        note = f'<p class="finding-note">{self.line(block["note"])}</p>' if block.get("note") else ""
        return (
            f'<section class="findings"{ident}><h2>{self.line(block["title"])}</h2>'
            f"{self.items(block, 'finding-items')}{note}</section>"
        )

    def method(self, block: dict[str, Any]) -> str:
        rows = "".join(
            f'<div class="method-item"><dt>{self.line(item["lead"])}</dt><dd>{self.prose(item["text"])}</dd></div>'
            for item in block["item"]
        )
        return f'<dl class="method">{rows}</dl>'

    def faq(self, block: dict[str, Any]) -> str:
        rows = "".join(
            f'<div class="faq-item"><h3>{self.line(item["q"])}</h3>{self.prose(item["a"])}</div>'
            for item in block["item"]
        )
        title = f'<h2 class="faq-title">{self.line(block["title"])}</h2>' if block.get("title") else ""
        return f'<section class="faq">{title}{rows}</section>'

    def code(self, block: dict[str, Any]) -> str:
        return f'<pre class="code"><code>{esc(block["text"])}</code></pre>'

    def links(self, block: dict[str, Any]) -> str:
        rows = []
        for item in block["item"]:
            href = self.options.explorer_href if item.get("key") == "explorer" else item.get("href")
            if not href:
                continue
            target = self.copy.page.get("targets", {}).get(href[1:]) if href.startswith("@") else None
            if target and not target["live"] and target.get("unlisted"):
                continue  # not shown at all until it opens
            text = f'<span class="link-text">{self.line(item["text"])}</span>' if "text" in item else ""
            label = both(
                *(self.link(href, self.inline(pieces(item["label"][lang]), lang, {}), lang) for lang in PAGE_LANGUAGES)
            )
            rows.append(f"<li>{label}{text}</li>")
        return f'<ul class="links">{"".join(rows)}</ul>' if rows else ""

    def get(self, block: dict[str, Any]) -> str:
        """Where the code, the dataset and the maintainer are, from [page] get: a full-width row per destination,
        or with brief = true one short line each. A target that is not live is words, per the switch."""
        rows = self.destinations(brief=bool(block.get("brief")))
        if block.get("brief"):
            return f'<ul class="get-brief">{rows}</ul>'
        ident = f' id="{esc(block["id"])}"' if block.get("id") else ""
        title = f"<h2>{self.line(block['title'])}</h2>" if block.get("title") else ""
        return f'<section class="get"{ident}>{title}<ul class="get-list">{rows}</ul></section>'

    def destinations(self, *, brief: bool, contact: bool = True) -> str:
        """[page] get as list items: each a link (a target, or the maintainer's mail with key = "email") with
        the address under it and its helper line. `contact=False` leaves out the maintainer's rows, which the
        footer's byline already gives."""
        page = self.copy.page
        also = (page.get("contact") or {}).get("also")
        rows = []
        for item in page.get("get", []):
            mine = item.get("key") == "email" or item.get("href") == also
            if mine and not contact:
                continue
            if item.get("heading") and not brief:
                rows.append(f'<li class="get-head" role="presentation">{self.line(item["heading"])}</li>')
            if item.get("key") == "email":
                address = page["contact"]["email"]
                href, shown, live = f"mailto:{address}", address, True
            else:
                target = page["targets"][item["href"][1:]]
                href, live = target.get("href", ""), target["live"]
                shown = target.get("text") or href.removeprefix("https://")
            texts = []
            for lang in PAGE_LANGUAGES:
                label = self.inline(pieces(item["label"][lang]), lang, {})
                note = self.inline(pieces(item["text"][lang]), lang, {}) if "text" in item else ""
                if brief:
                    link = (
                        f'<a href="{esc(href)}"{_rel(href)}>{label}</a>'
                        if live
                        else self.link(item["href"], label, lang)
                    )
                    texts.append(link + (f' <span class="get-note">{note}</span>' if note else ""))
                    continue
                addr = f'<span class="get-addr">{model_id_html(shown)}</span>' if shown else ""
                if live:
                    head = (
                        f'<a class="get-row" href="{esc(href)}"{_rel(href)}>'
                        f'<span class="get-label">{label}</span>{addr}</a>'
                    )
                else:  # never a link: the label, and that it is not public yet
                    words = self.link(item["href"], label, lang)
                    head = f'<span class="get-row"><span class="get-label">{words}</span></span>'
                texts.append(head + (f'<span class="get-note">{note}</span>' if note else ""))
            rows.append(f"<li>{both(*texts)}</li>")
        return "".join(rows)

    def footnotes(self, block: dict[str, Any]) -> str:
        ordered = sorted(self.numbers, key=self.numbers.get)
        lists = []
        for lang in PAGE_LANGUAGES:
            rows = []
            for name in ordered:
                text = self.inline(pieces(self.copy.footnotes[name][lang]), lang, {})
                back = self.first_ref.get((name, lang))
                link = f' <a class="back" href="#{back}" aria-label="{BACK[lang]}">↩</a>' if back else ""
                rows.append(f'<li id="fn-{esc(name)}-{lang}">{text}{link}</li>')
            lists.append(f'<ol class="footnotes">{"".join(rows)}</ol>')
        title = f"<h2>{self.line(block['title'])}</h2>" if block.get("title") else ""
        return f'<section class="notes-block">{title}{both(*lists, tag="div")}</section>'

    # Tiles ------------------------------------------------------------------------------------

    def stats(self, block: dict[str, Any]) -> str:
        tiles = []
        notes = {item["run"]: item["footnote"] for item in block.get("annotation", [])}

        def named(entry: Entry) -> str:
            mark = self.cite_both(notes[entry.name]) if entry.name in notes else ""
            return f"<li>{both(_words(entry.label_in('zh')), _words(entry.label_in('en')))}{mark}</li>"

        for code in block["languages"]:
            best = self.board.best(code)
            if best is None:
                self.board.warn(f"stats: no run claims {code}, so its tile is left out")
                continue
            score = best.scores[code]
            group = self.board.leading(code)
            local = {"metric": Value(self.metric(code), self.metric(code))}
            note = block.get("note", {}).get(code)
            lines = [block["caveat"]] if block.get("caveat") else []  # what every score rests on, in the tile
            caveats = "".join(
                f'<p class="t-caveat">{self.line(text)}</p>' for text in [*lines, *([note] if note else [])]
            )
            tags = []
            if score.claim == "experimental":
                tags.append(f'<span class="tag tag-exp">{ui("experimental")}</span>')
            pills = f'<p class="t-tags">{"".join(tags)}</p>' if tags else ""
            ci = f'<p class="t-ci">{ui("ci")} {_unbroken(interval(*score.ci))}</p>' if score.ci else ""
            cite = self.cite_both(block["footnote"]) if block.get("footnote") else ""
            # On a phone one sentence replaces the names: the lowest by name, with its footnote mark on the
            # name, and the rest of the leading group by count, or that the lowest stands alone.
            lowest = Marked(*(self.marked(best, notes, lang) for lang in PAGE_LANGUAGES))
            short = ""
            if len(group) > 1 and block.get("short"):
                rest = str(len(group) - 1)
                counted = {"model": lowest, "rest": Value(rest, rest)}
                short = f'<p class="t-short">{self.line(block["short"], counted)}{cite}</p>'
            elif len(group) == 1 and block.get("short_single"):
                short = f'<p class="t-short">{self.line(block["short_single"], {"model": lowest})}</p>'
            if len(group) > 1:
                values = {"count": Value(str(len(group)), str(len(group)))}
                names = "".join(named(entry) for entry in group[:TILE_NAMES])
                if len(group) > TILE_NAMES:
                    more = ui("more", total=str(len(group)), rest=str(len(group) - TILE_NAMES))
                    names += f'<li class="more">{more}</li>'
                who = (
                    f'<p class="t-group">{self.line(block["group"], values)}{cite}</p><ul class="t-names">{names}</ul>'
                )
            else:
                who = f'<ul class="t-names">{named(best)}</ul><p class="t-group">{self.line(block["single"])}</p>'
            tiles.append(
                f'<div class="tile"><p class="t-lang">{self.line(self.language_name(code))}</p>'
                f'<p class="t-metric">{self.line(block["label"], local)}</p>'
                f'<p class="t-num">{esc(percent(score.rate))}</p>{ci}{caveats}{pills}{short}'
                f'<div class="t-who{" has-short" if short else ""}">{who}</div></div>'
            )
        return f'<div class="tiles wide">{"".join(tiles)}</div>'

    def marked(self, entry: Entry, notes: dict[str, str], lang: str) -> str:
        """A run's name in one language, with its footnote mark when the block annotates it."""
        mark = self.cite(notes[entry.name], lang) if entry.name in notes else ""
        return _unbroken(entry.label_in(lang)) + mark

    def cite_both(self, note: str) -> str:
        return both(self.cite(note, "zh"), self.cite(note, "en"))

    # Bars -------------------------------------------------------------------------------------

    def bars(self, block: dict[str, Any]) -> str:
        code = block["language"]
        claimed = self.board.members("@claimed", code)
        unclaimed = self.board.members("@unclaimed", code)
        if not claimed and not unclaimed:
            self.board.warn(f"{block['id']}: no run was scored in {code}, so the chart is left out")
            return ""
        leading = {entry.name for entry in self.board.leading(code)}
        plotted = claimed + (unclaimed if block["unclaimed"] == "plot" else [])
        maximum, step = self.ruler(code, block["unclaimed"] == "plot")
        notes = {item["run"]: item["footnote"] for item in block.get("annotation", [])}

        def row(entry: Entry) -> str:
            kind, tags = self.bar_marks(entry, code, leading)
            cite = self.cite_both(notes[entry.name]) if entry.name in notes else ""
            anchor = f"{block['id']}-{entry.name}"
            return self.bar_row(entry, code, maximum, kind, tags, cite=cite, anchor=anchor)

        rows = [row(entry) for entry in claimed]
        shown = claimed + unclaimed
        listed = ""
        if unclaimed and block["unclaimed"] == "plot":
            rows.append(f'<div class="divider">{ui("unclaimed_group")}</div>')
            rows += [row(entry) for entry in unclaimed]
        elif unclaimed:
            name = self.language_name(code)
            values = {
                lang: [f"{entry.label_in(lang)} {percent(entry.scores[code].rate)}" for entry in unclaimed]
                for lang in PAGE_LANGUAGES
            }
            zh = f"未宣稱支援{name['zh']}、不列入比較：" + "、".join(values["zh"])
            en = f"Not claimed for {name['en']}, not compared: " + ", ".join(values["en"])
            listed = f'<p class="unlisted">{both(esc(zh), esc(en))}</p>'
        hundred = f";--h:{_pc(1, maximum)}" if maximum > 100 else ""
        legend = self.legend(
            ("swatch-lead", ui("legend_lead")),
            ("swatch-other", ui("legend_other")) if any(entry.name not in leading for entry in claimed) else None,
            ("swatch-unclaimed", ui("legend_unclaimed")) if unclaimed and block["unclaimed"] == "plot" else None,
            ("swatch-ci", ui("ci")) if any(entry.scores[code].ci for entry in plotted) else None,
            *cut_marks([entry.scores[code] for entry in plotted], maximum),
        )
        legend += f'<p class="note when-note">{ui("release_note")}</p>'
        table = self.alt_table(self.alt_rows(code, shown, leading), language=False)
        notes = self.gaps_note(code) + self.chart_notes([entry.scores[code] for entry in shown])
        top_axis = self.axis_top(maximum, step, full=len(rows) > LONG_CHART)
        return (
            f'<figure class="chart bars wide{" has-100" if hundred else ""}" id="{esc(block["id"])}" '
            f'style="--step:{_pc(step / 100, maximum)}{hundred}">{self.chart_head(block)}{legend}'
            f'<div class="plot-area" aria-hidden="true">{top_axis}{"".join(rows)}{self.axis_row(maximum, step)}</div>'
            f"{listed}{table}<figcaption>{self.caption(block)}{notes}{self.notes([code])}</figcaption></figure>"
        )

    def ruler(self, code: str, unclaimed: bool) -> tuple[float, float]:
        """A language's bars axis, its end and step: tidy, over the claimed runs and, when they are plotted, the
        unclaimed ones; never over a selection. The language's chart and the overview's bar mode both use it."""
        plotted = self.board.members("@claimed", code) + (self.board.members("@unclaimed", code) if unclaimed else [])
        plotted = plotted or self.board.members("@all", code)
        return axis(max(max(e.scores[code].rate, (e.scores[code].ci or (0, 0))[1]) for e in plotted) * 100)

    def bar_marks(self, entry: Entry, code: str, leading: set[str]) -> tuple[str, str]:
        """A bar's class and tags: not claimed, or in the leading group (the lowest, or level with it); and
        experimental. Computed over every run of the language, never a selection."""
        score, best = entry.scores[code], self.board.best(code)
        if not score.claimed:
            kind, tags = "is-unclaimed", [f'<span class="tag tag-unclaimed">{ui("unclaimed")}</span>']
        elif entry.name in leading:
            key = "best" if best and entry.name == best.name else "level"
            kind, tags = "is-lead", [f'<span class="tag tag-lead">{ui(key)}</span>']
        else:
            kind, tags = "", []
        if score.claim == "experimental":
            tags.append(f'<span class="tag tag-exp">{ui("experimental")}</span>')
        return kind, "".join(tags)

    def gaps_note(self, code: str) -> str:
        """When the leading group skips a run, say why, so a short grey bar is not read as a mistake."""
        skipped = self.board.skipped(code)
        if not skipped:
            return ""
        group = self.board.leading(code)
        names = join([entry.labels for entry in skipped])
        last, best = group[-1].labels, group[0].labels
        many = len(skipped) > 1
        zh = (
            f"領先群不一定相連：{names.zh} 的長條比領先群裡的 {last.zh} 短，但與最低的 {best.zh} 成對比較時分得出高下。"
            "比的是同一批片段上逐集的差距，不是長條長短，也不是兩個區間是否重疊。"
        )
        en = (
            f"The leading group need not be contiguous: {names.en} {'have' if many else 'has'} a shorter bar than "
            f"{last.en}, which is in the group, but {'are' if many else 'is'} told apart from the lowest, {best.en}, "
            "in a paired comparison. That comparison uses the episode-by-episode differences on the same clips, "
            "not bar lengths, nor whether two intervals overlap."
        )
        return f'<p class="note">{both(esc(zh), esc(en))}</p>'

    def chart_notes(self, scores: list[Score]) -> str:
        """Notes a chart needs because of what it shows: a value above 100%, a tag marked experimental."""
        notes = []
        if any(score.rate > 1 for score in scores):
            notes.append(f'<p class="note">{ui("over_100")}</p>')
        if any(score.claim == "experimental" for score in scores):
            notes.append(f'<p class="note">{self.experimental_note()}</p>')
        return "".join(notes)

    def experimental_note(self) -> str:
        """What the 'experimental' tag means: the copy's note naming each such cell, else a generic one."""
        note = self.copy.page.get("experimental_note")
        return self.line(note) if note else ui("experimental_note")

    def ordered(self, entries: tuple[Entry, ...] | list[Entry]) -> list[Entry]:
        """The one order every list of runs uses: open weights, then commercial APIs, then the rest, each by name."""

        def key(entry: Entry) -> tuple[int, str, str]:
            group = ACCESS_ORDER.index(entry.access) if entry.access in ACCESS_ORDER else len(ACCESS_ORDER)
            return group, entry.label_in("en").casefold(), entry.name

        return sorted(entries, key=key)

    # Matrix -----------------------------------------------------------------------------------

    def matrix(self, block: dict[str, Any]) -> str:
        """Every compared run in a row of its own, one cell per language, so each mark is named by its row.

        A cell prints the value and puts a dot on a strip that is the same 0-100% scale in every cell; a value
        above 100% stops at the 100% mark with a › after it (hatching means only "not claimed" on this page).
        A row is a native <details>: it opens to the
        run's details with script off; the script adds sorting and carries the selection across the page.
        Rows follow the table's order, which is not a ranking.
        """
        codes = []
        for code in block["languages"]:
            if self.board.members("@all", code):
                codes.append(code)
            else:
                self.board.warn(f"{block['id']}: no run was scored in {code}, so its column is left out")
        leading = {code: {entry.name for entry in self.board.leading(code)} for code in codes}
        named = {entry.name for code in codes for entry in self.board.members("@all", code)}
        entries = [entry for entry in self.ordered(self.board.entries) if entry.name in named]
        over = any(entry.scores[code].rate > OVER for entry in entries for code in codes if code in entry.scores)
        hollow = any(not entry.scores[code].claimed for entry in entries for code in codes if code in entry.scores)
        heads = "".join(
            f'<span class="mx-h">{self.column_name(code)}<span class="mx-scale"><i>0</i><i>100%</i></span></span>'
            for code in codes
        )
        rows, group = [], None
        for index, entry in enumerate(entries):
            if entry.access != group:
                group = entry.access
                rows.append(f'<p class="mx-group" data-group="{esc(group or "")}">{access_name(group)}</p>')
            rows.append(self.matrix_row(entry, codes, leading, index))
        sort = "".join(
            f'<button type="button" data-sort="{code}" aria-pressed="false" '
            f'data-zh="{esc(self.language_name(code)["zh"])} {esc(self.metric(code))}" '
            f'data-en="{esc(self.language_name(code)["en"])} {esc(self.metric(code))}">'
            f"{self.line(self.language_name(code))}</button>"
            for code in codes
        )
        # What the order is, beside the control that changes it; the script swaps in the sorted wording.
        order = (
            f'<p class="mx-order" aria-live="polite" data-zh="{esc(UI["order_sorted"][0])}" '
            f'data-en="{esc(UI["order_sorted"][1])}"><span class="mx-order-default">{ui("order_base")}'
            f'<span class="mx-order-nojs">{ui("order_nojs")}</span>'
            '</span><span class="mx-order-sorted" hidden></span></p>'
        )
        legend = self.legend(
            ("swatch-mx swatch-mx-lead", ui("legend_lead")),
            ("swatch-mx swatch-mx-other", ui("legend_other")),
            ("swatch-mx swatch-mx-un", ui("legend_unclaimed")) if hollow else None,
            ("swatch-over", ui("dot_over")) if over else None,
        )
        legend += f'<p class="note when-note">{ui("release_note")}</p>'
        starred = [code for code in codes if code in RENDERED and self.copy_note(code)]
        if starred:
            note = self.copy_note(starred[0])
            names = [self.language_name(code) for code in starred]
            zh, en = "、".join(name["zh"] for name in names), ", ".join(name["en"] for name in names)
            star = both(f"* {esc(zh)}：", f"* {esc(en)}: ")
            legend = legend.replace("</ul>", f'<li class="mx-star-note">{star}{self.line(note)}</li></ul>')
        total = str(len(entries))
        # Said in words wherever a crop can fall: the status line, the sticky column head, the caption and
        # each bar panel. The figure's is-subset class picks the wording; the script fills the count.
        shown = (
            f'<span class="when-all">{ui("shown_all", n=total)}</span>'
            f'<span class="when-subset">{counted("shown_some", n=total)}</span>'
        )
        # The copy's subtitle and caption describe the table (rows, the common strip, a row that opens): table
        # view and no script show them; bar view hides them and says its own lines. The status line and the
        # notes under it hold in both views.
        return (
            f'<figure class="chart matrix wide" id="{esc(block["id"])}" style="--n:{len(codes)}"'
            + (f' data-sort-first="{esc(block["sort"])}"' if block.get("sort") in codes else "")
            + ">"
            f"{self.chart_head(block, 'when-table')}"
            f'<noscript><p class="mx-noscript">{ui("noscript")}</p></noscript>'
            f"{self.matrix_controls(block, entries, shown)}"
            f'<div class="mx-sort" role="group" aria-label="{esc(" / ".join(UI["sort_by"]))}" hidden>'
            f'<span class="mx-sort-label">{ui("sort_by")}</span>'
            f'<button type="button" data-sort="" aria-pressed="true">{ui("by_name")}</button>{sort}</div>{order}'
            f'<p class="sr-only">{ui("matrix_alt")}</p>'
            f'<div class="mx-tab">{legend}<div class="mx-head" aria-hidden="true">'
            f'<p class="mx-head-n when-subset">{counted("shown_some", n=total)}</p>'
            f'<span class="mx-h mx-h-name">{ui("model")}</span>{heads}</div>'
            f'<div class="mx-rows">{"".join(rows)}</div></div>'
            f"{self.matrix_bars(entries, codes, leading)}"
            f'<figcaption><p class="mx-shown">{shown} · {ui("lower")}</p>'
            f"{self.caption(block, 'when-table')}{self.chart_notes_for(entries, codes)}{self.notes(codes)}"
            f"</figcaption></figure>"
        )

    def matrix_controls(self, block: dict[str, Any], entries: list[Entry], shown: str) -> str:
        """What the overview shows, the picker, the two modes and the link to this view. Hidden in the HTML:
        the script shows them, so without script the block is the full table."""
        names = [entry.name for entry in entries]
        groups, sets = [], []
        for family in block.get("family", []):  # the copy's families first, then the two types
            stray = [run for run in family["runs"] if run not in names]
            if stray:
                raise FactError(
                    f"family {self.plain(family['label'])[1]!r}: {', '.join(stray)} not in the matrix "
                    "(an experiment, a run listed apart, or not scored)"
                )
            groups.append((self.line(family["label"]), [run for run in names if run in family["runs"]]))

        def tick(entry: Entry) -> str:  # the mark beside the maker's printed name: the key from mark to name
            maker = (
                f' <span class="pk-maker">{self.mark_html(entry.maker, alone=False)}'
                f'<span class="pk-mk-n">{maker_html(entry.maker)}</span></span>'
                if entry.maker
                else ""
            )
            return (
                f'<label class="pk-row"><input type="checkbox" value="{esc(entry.name)}">'
                f'<span class="pk-name">{words(entry.label)}{maker}</span></label>'
            )

        for access in dict.fromkeys(entry.access for entry in entries):  # grouped as the matrix is
            members = [entry for entry in entries if entry.access == access]
            groups.append((access_name(access), [entry.name for entry in members]))
            ticks = "".join(tick(entry) for entry in members)
            sets.append(f'<fieldset class="pk-set"><legend>{access_name(access)}</legend>{ticks}</fieldset>')
        buttons = "".join(
            f'<button type="button" class="pk-g" data-runs="{esc(" ".join(runs))}" aria-pressed="false">'
            f'<span class="pk-tick" aria-hidden="true"></span>{label}<span class="pk-n">{len(runs)}</span></button>'
            for label, runs in groups
        )
        label = esc(" / ".join(UI["view"]))
        return (
            '<div class="mx-ctl" hidden><div class="mx-status">'
            f'<p class="mx-count" role="status">{shown}</p>'
            f'<button type="button" class="mx-all when-subset">{ui("show_all")}</button>'
            f'<p class="mx-unknown" hidden>{slotted("unknown_ids", {"n": "mx-unk-n"})}</p></div>'
            f'<details class="mx-pick"><summary><span class="when-all">{ui("pick")}</span>'
            f'<span class="when-subset">{ui("pick_change")}</span></summary><div class="pk-body">'
            f'<p class="pk-lbl">{ui("pick_groups")}</p><div class="pk-groups">{buttons}</div>'
            f'<p class="pk-lbl">{ui("pick_one")}</p>{"".join(sets)}<p class="pk-lbl">{ui("pick_none")}</p>'
            f'<button type="button" class="pk-done">{ui("pick_done")}</button>{self.apart_line()}</div></details>'
            f'<div class="mx-tools"><div class="mx-view" role="group" aria-label="{label}">'
            f'<button type="button" data-view="table" aria-pressed="true">{ui("view_table")}</button>'
            f'<button type="button" data-view="bars" aria-pressed="false">{ui("view_bars")}</button></div>'
            f'<button type="button" class="mx-copy">{ui("copy_link")}</button>'
            f'<span class="mx-copied" role="status" hidden>{ui("copied")}</span></div>'
            f'<p class="mx-bars-order">{ui("bars_order")}</p>'
            f'<label class="mx-link" hidden><span>{ui("copy_field")}</span><input type="text" readonly></label></div>'
        )

    def apart_line(self) -> str:
        """Under the picker: how many runs it does not offer, and where they are. Counts from the data."""
        experiments = sum(entry.experiment for entry in self.board.entries)
        apart = sum(bool(entry.mismatch) and not entry.experiment for entry in self.board.entries)
        counts = [(key, n) for key, n in (("apart_experiments", experiments), ("apart_mismatch", apart)) if n]
        if not counts:
            return ""
        anchor = self.table_anchor()
        are = "is" if len(counts) == 1 and counts[0][1] == 1 else "are"
        texts = []
        for index, (joiner, start, end) in enumerate((("與 ", "另有 ", "。"), (" and ", "", "."))):
            named = joiner.join(UI[key][index].format(n=n, s="s" * (n != 1)) for key, n in counts)
            table = esc(UI["apart_table"][index])
            link = f'<a href="#{esc(anchor)}">{table}</a>' if anchor else table
            texts.append(f"{start}{esc(named)}{esc(UI['apart_where'][index].format(are=are))}{link}{end}")
        return f'<p class="pk-apart">{both(*texts)}</p>'

    def table_anchor(self) -> str | None:
        """Where a link to the full table points: the heading above the table block, else the block itself."""
        heading = None
        for block in self.copy.blocks:
            if block["type"] == "heading":
                heading = block["id"]
            elif block["type"] == "table":
                return heading or block.get("id")
        return None

    def matrix_bars(self, entries: list[Entry], codes: list[str], leading: dict[str, set[str]]) -> str:
        """The overview's bar mode: a panel of vertical bars per language, every matrix run in each, lowest on
        the left whether it claims the language or not, hidden until the script shows it and hides the runs not
        chosen. Order, ruler, leading group and the lowest claimed rate are fixed here, over every run; the
        script only hides bars, counts them and lays the names out."""
        total = str(len(entries))
        edition = " · ".join(self.line(tag) for tag in self.copy.page.get("tags", []))
        panels = "".join(self.bar_panel(code, entries, leading[code], total, edition) for code in codes)
        unclaimed = any(not entry.scores[code].claimed for entry in entries for code in codes if code in entry.scores)
        legend = self.legend(
            ("swatch-lead", ui("legend_lead_all")),
            ("swatch-other", ui("legend_other_short")),
            ("swatch-ref", ui("legend_ref")) if any(self.board.best(code) for code in codes) else None,
            ("swatch-unclaimed", ui("legend_unclaimed_short")) if unclaimed else None,
            ("swatch-vci", ui("ci")),
        )
        legend += f'<p class="note when-note">{ui("release_note")}</p>'
        # One language at a time, or all of them: the script shows the panel chosen and keeps it in the address.
        switch = "".join(
            f'<button type="button" data-panel="{esc(code)}" aria-pressed="false">'
            f"{self.line(self.language_name(code))}</button>"
            for code in codes
        )
        switch = (
            f'<div class="mxb-langs" role="group" aria-label="{esc(" / ".join(UI["bars_language"]))}">{switch}'
            f'<button type="button" data-panel="all" aria-pressed="false">{ui("bars_all")}</button></div>'
        )
        return (
            f'<div class="mxb" hidden>{switch}{legend}<div class="mxb-panels">{panels}</div>'
            f"{self.makers_key(self.bar_order(codes[0], entries))}{self.marks_note()}"
            f'<p class="mxb-ruler">{ui("ruler")}</p></div>'
        )

    @staticmethod
    def bar_order(code: str, entries: list[Entry]) -> list[Entry]:
        """A panel's order: lowest rate on the left, claimed or not, then the runs with no result."""
        scored = sorted(
            (entry for entry in entries if code in entry.scores),
            key=lambda entry: (entry.scores[code].rate, entry.label_in("en").casefold(), entry.name),
        )
        return scored + [entry for entry in entries if code not in entry.scores]

    def makers_key(self, order: list[Entry]) -> str:
        """Under the panels: each maker's mark with its name in words, once per maker, in the order makers first
        appear reading the first panel from the left. An item per run, so the script can show, for the runs
        chosen, the first of each maker's and hide the rest; as built, every run is shown."""
        items, seen = [], set()
        for entry in order:
            if not entry.maker:
                continue
            en = entry.maker["en"] if isinstance(entry.maker, dict) else entry.maker
            hidden = " hidden" if en in seen else ""
            seen.add(en)
            items.append(
                f'<li data-for="{esc(entry.name)}" data-maker="{esc(en)}"{hidden}>'
                f"{self.mark_html(entry.maker, alone=False)}<span>{maker_html(entry.maker)}</span></li>"
            )
        if not items:
            return ""
        return f'<div class="mxb-makers"><p>{ui("makers_key")}</p><ul>{"".join(items)}</ul></div>'

    def bar_panel(self, code: str, entries: list[Entry], leading: set[str], total: str, edition: str) -> str:
        """One language in bar mode: its head, the lowest rate of every run that claims it, the bars from the
        lowest rate on the left (a run with no result last), the rates and intervals in words for when they do not
        fit above the bars, and a footer that names what is shown, for a crop. The ruler is its language chart's,
        and the legend names a cut bar or interval only on a panel with one."""
        chart = self.bar_charts.get(code)
        maximum, step = self.ruler(code, chart[1] if chart else True)
        best = self.board.best(code)
        order = self.bar_order(code, entries)
        floor = best.scores[code].rate if best else None
        columns = "".join(self.bar_column(entry, code, maximum, leading, floor) for entry in order)
        ticks = _ticks(maximum, step)
        labels = "".join(f'<span style="bottom:{_pc(value / 100, maximum)}">{_tick(value)}</span>' for value in ticks)
        lines = "".join(
            f'<i{" class=is-100" if value == 100 and maximum > 100 else ""} style="bottom:{_pc(value / 100, maximum)}">'
            "</i>"
            for value in ticks[1:]
        )
        lowest = ref = ""
        if best:
            claimed = str(len(self.board.members("@claimed", code)))
            lowest = (
                # The dotted line's key is in front of the sentence that names its rate, so a crop keeps both.
                f'<p class="mxb-low"><span class="swatch swatch-ref" aria-hidden="true"></span>'
                f"{ui('lowest_all', n=claimed)}{words(best.label)} "
                f"{esc(percent(best.scores[code].rate))}"
                f'<span class="mxb-absent" hidden>{ui("not_chosen")}</span>'
                f'<span class="mxb-below" hidden><span aria-hidden="true"> · </span>{ui("below_ref")}</span>'
                f'<span class="mxb-nolead" hidden><span aria-hidden="true"> · </span>{ui("none_lead")}</span></p>'
            )
            ref = f'<b class="vb-ref" style="bottom:{_pc(best.scores[code].rate, maximum)}"></b>'
        scores = [entry.scores[code] for entry in entries if code in entry.scores]
        kinds = ("swatch-vclip", "swatch-vci-cut")  # the vertical drawings of the charts' cut bar and interval
        cuts = [(cls, item[1]) for cls, item in zip(kinds, cut_marks(scores, maximum), strict=True) if item]
        rendered = code in RENDERED  # distance from a Mandarin caption: said under the head and in the footer
        rendering = f'<p class="mxb-rn">{self.line(self.copy.page["rendering_note"])}</p>' if rendered else ""
        foot = [
            f'<span class="when-subset">{counted("shown_some", n=total)}</span>'
            f'<span class="when-all">{ui("panel_all", n=total)}</span>',
            ui("lower"),
            edition,
            ui("caveat_captions"),
            ui("caveat_rendered") if rendered else "",
        ]
        view = slotted("vb_view", {"a": "vb-a", "b": "vb-b", "n": "vb-n"})
        items = "".join(self.bar_item(entry, code, leading) for entry in order)
        # The rates and intervals in words, for when they do not fit above the bars: the script shows the list
        # with 7 bars or fewer and hides it otherwise; it only hides the items of the runs not chosen.
        listed = f'<div class="vb-list" hidden><p>{ui("vb_list")}</p><ol>{items}</ol></div>'
        gaps = self.gaps_note(code)
        if gaps:  # all shown: the note names the runs; a choice: unnamed, and only where a shown bar shows it
            gaps = gaps.replace('<p class="note">', '<p class="note when-all">', 1)
            gaps += f'<p class="note when-subset vb-gaps" hidden>{ui("gaps_bars")}</p>'
        return (
            f'<div class="mxb-panel" data-best="{esc(best.name if best else "")}" data-panel="{esc(code)}">'
            f'<h3 class="mxb-h"><span class="mxb-lang">{self.line(self.language_name(code))}</span> '
            f"{ui('metric_' + RULES[code].metric)} · {ui('lower')}</h3>"
            f"{rendering}{lowest}{self.legend(*cuts) if cuts else ''}"
            # The frame holds the bars' buttons, so it is not hidden from assistive technology; the ruler is.
            f'<div class="vb-frame"><div class="vb-plot">'
            f'<div class="vb-area" aria-hidden="true">{lines}{ref}</div><div class="vb-y" aria-hidden="true">{labels}'
            f"</div>{columns}</div></div>"
            f'<p class="vb-view" hidden>{view}</p>{self.values_button()}{listed}{self.bar_readout()}{gaps}'
            f"{self.viewer_link('language', 'viewer_language', 'mxb-clips', lang=code)}"
            f'<p class="mxb-foot">{" · ".join(part for part in foot if part)}</p></div>'
        )

    @staticmethod
    def values_button() -> str:
        """Under a panel's bars: shows or hides the rates in words under every panel at once (one state, kept in
        the address as values=1). The script hides it where the list shows on its own."""
        return (
            '<p class="vb-vals-p" hidden><button type="button" class="vb-vals" aria-pressed="false">'
            f'<span class="vb-vals-on">{ui("show_values")}</span><span class="vb-vals-off">{ui("hide_values")}</span>'
            "</button></p>"
        )

    def bar_item(self, entry: Entry, code: str, leading: set[str]) -> str:
        """A bar in words, for the list under its panel: the swatch of its bar, the name, the rate, the interval
        in brackets, and its tags; a run with no result says so."""
        score = entry.scores.get(code)
        name = (
            f'<span class="vb-li-n">{words(entry.label)}</span>{when_html(entry.released, about=entry.released_about)}'
        )
        if score is None:
            return f'<li data-run="{esc(entry.name)}">{name} —{both("，", ", ")}{ui("no_result")}</li>'
        kind, _ = self.bar_marks(entry, code, leading)
        swatch = {"is-lead": "swatch-lead", "is-unclaimed": "swatch-unclaimed"}.get(kind, "swatch-other")
        span = interval(*score.ci) if score.ci else ""
        ci = both(f"（{esc(span)}）", f" ({esc(span)})") if span else ""
        tags = [] if score.claimed else [ui("unclaimed_short")]
        if score.claim == "experimental":
            tags.append(ui("experimental"))
        tagged = "".join(f'<span class="vb-li-t"> · {tag}</span>' for tag in tags)
        return (
            f'<li data-run="{esc(entry.name)}"><span class="swatch {swatch}" aria-hidden="true"></span>'
            f"{name} <b>{esc(percent(score.rate))}</b>{ci}{tagged}</li>"
        )

    def bar_column(self, entry: Entry, code: str, maximum: float, leading: set[str], floor: float | None) -> str:
        """One vertical bar: the value above it (and the interval under the value when it fits), a bracket for
        the interval beside it, and under the axis the maker's mark, its tag upright in its own column, and the
        name, which reads up to the bar.

        Its colour and tags are its language chart's: the leading group over the runs that claim it, hatching
        and 未宣稱 for a run that does not, 實驗性 for an experimental claim. A run that does not claim the
        language and is below the lowest claimed rate carries data-below, so the panel can say so."""
        label = entry.label
        names = f' data-zh="{esc(entry.label_in("zh"))}" data-en="{esc(entry.label_in("en"))}"'
        mark = self.mark_html(entry.maker)
        score = entry.scores.get(code)
        if score is None:
            return (
                f'<div class="vb-col is-missing" data-run="{esc(entry.name)}"{names}>{self.bar_button(entry, code, "")}'
                f'<span class="vb-val"><b>—</b></span>{mark}{vb_label(label)}</button></div>'
            )
        kind, _ = self.bar_marks(entry, code, leading)
        tags = "" if score.claimed else f'<span class="tag tag-unclaimed">{ui("unclaimed_short")}</span>'
        if score.claim == "experimental":
            tags += f'<span class="tag tag-exp">{ui("experimental")}</span>'
        low, high = score.ci or (score.rate, score.rate)
        cap = maximum / 100
        style = (
            f"--v:{_pc(score.rate, maximum)};--lo:{_pc(low, maximum)};--hi:{_pc(high, maximum)};"
            f"--top:{_pc(max(score.rate, high), maximum)}"
        )
        bracket = f'<span class="vb-ci{" cut" if high > cap else ""}"></span>' if score.ci and low < cap else ""
        ci = f"<small>{esc(interval(*score.ci, unit=''))}</small>" if score.ci else ""
        below = " data-below" if not score.claimed and floor is not None and score.rate < floor else ""
        tagged = f'<span class="vb-tags">{tags}</span>' if tags else ""
        return (
            f'<div class="{f"vb-col {kind}".strip()}" data-run="{esc(entry.name)}"{names}{below} style="{style}">'
            f'{self.bar_button(entry, code, kind)}<span class="vb-bar{" cut" if score.rate > cap else ""}"></span>'
            f'{bracket}<span class="vb-val"><b>{esc(percent(score.rate))}</b>{ci}</span>{mark}{tagged}'
            f"{vb_label(label)}</button></div>"
        )

    @staticmethod
    def bar_button(entry: Entry, code: str, kind: str) -> str:
        """The opening tag of a bar's button, which holds its whole drawing: a keyboard or a switch selects the
        model with it as a tap does. Its name says in words what the drawing shows: the model, its maker, the rate
        and interval in this language, and whether it is in the leading group, claims the language or is an
        experiment. Both languages are built; the script names it in the page's."""
        score = entry.scores.get(code)
        said = []
        for index, lang in enumerate(("zh", "en")):
            sep = "，" if lang == "zh" else ", "
            parts = [entry.label_in(lang)]
            if entry.maker:
                parts.append(
                    entry.maker.get(lang, entry.maker.get("en", "")) if isinstance(entry.maker, dict) else entry.maker
                )
            if entry.released:
                parts.append(UI["release_said"][index].format(month=entry.released[:7]))
            elif entry.released_about:
                parts.append(UI["release_about"][index].format(month=entry.released_about))
            else:
                parts.append(UI["release_unstated"][index])
            if score is None:
                parts.append(UI["no_result"][index])
            else:
                parts.append(percent(score.rate))
                if score.ci:
                    parts.append(f"{UI['ci'][index]} {interval(*score.ci)}")
                if kind == "is-lead":
                    parts.append(UI["lead_short"][index])
                if not score.claimed:
                    parts.append(UI["unclaimed_short"][index])
                if score.claim == "experimental":
                    parts.append(UI["experimental"][index])
            said.append(sep.join(part for part in parts if part))
        return (
            f'<button type="button" class="vb-hit" aria-label="{esc(said[0])}" data-label-zh="{esc(said[0])}" '
            f'data-label-en="{esc(said[1])}">'
        )

    def bar_readout(self) -> str:
        """The line under a panel's head that names the highlighted model's rate and interval in this language,
        filled by the script from the bar's own printed values; until a bar is tapped, how to use it."""
        say = [
            f'▸ <span class="vb-say-n"></span><span class="vb-say-mk"> · <span class="vb-say-m"></span></span>'
            f'{sep}<b class="vb-say-v"></b>'
            f'<span class="vb-say-ci">{comma}{esc(UI["ci"][index])} <span class="vb-say-i"></span></span>'
            f'<span class="vb-say-none">{comma}{esc(UI["no_result"][index])}</span>'
            for index, (sep, comma) in enumerate((("：", "，"), (": ", ", ")))
        ]
        return (
            f'<p class="vb-read"><span class="vb-hint">{ui("vb_hint")}</span>'
            f'<span class="vb-say" hidden>{both(*say)}</span></p>'
        )

    def mark_html(self, maker: str | dict[str, str] | None, *, alone: bool = True) -> str:
        """A maker's mark in its square on the light plate: its file when the mapping has a line for the maker,
        else a neutral tile with its initials, and the build warns. Standing alone it is named for assistive
        technology; beside the printed name it is hidden from it."""
        if not maker:
            return '<span class="vb-mark" aria-hidden="true"></span>'
        zh, en = (maker["zh"], maker["en"]) if isinstance(maker, dict) else (maker, maker)
        name = esc(en if zh == en else f"{zh} / {en}")
        named = f' role="img" aria-label="{name}" title="{name}"' if alone else ' aria-hidden="true"'
        mark = self.marks.get(en)
        if mark:
            self.used_marks[en] = mark
            return f'<span class="vb-mark {mark.cls}"{named}></span>'
        if en not in self.unmapped:
            self.unmapped.add(en)
            self.board.warn(f"maker {en!r} has no line in maker-marks/marks.toml; its tile shows {initials(en)}")
        return f'<span class="vb-mark is-tile"{named}>{esc(initials(en))}</span>'

    def marks_note(self) -> str:
        """Whose the marks are and that they imply no endorsement, with who a mark's owner can write to: only when a
        maker's own mark is on the page. It links to the footer's contact; it adds no address."""
        if not self.used_marks:
            return ""
        texts = []
        for index in range(2):
            who = esc(UI["marks_contact"][index])
            link = f'<a href="#maintainer">{who}</a>' if self.copy.page.get("contact") else who
            texts.append(esc(UI["marks_note"][index]).replace("{contact}", link))
        return f'<p class="marks-note">{both(*texts)}</p>'

    def column_name(self, code: str) -> str:
        """A language column's name and metric, with the Mandarin-rendering mark for Taigi and Hakka.

        On a phone the mark shrinks to a star after the metric, explained above the matrix, so the sticky
        header stays two lines tall."""
        note = self.copy_note(code) if code in RENDERED else None
        mark = f'<small class="mx-note">{self.line(note)}</small>' if note else ""
        star = '<span class="mx-star" aria-hidden="true">*</span>' if note else ""
        return (
            f'<span class="mx-hl"><span class="mx-ln">{self.line(self.language_name(code))}</span> '
            f'<span class="mx-m">{self.metric(code)}{star}</span></span>{mark}'
        )

    def chart_notes_for(self, entries: list[Entry], codes: list[str]) -> str:
        return self.chart_notes([entry.scores[code] for entry in entries for code in codes if code in entry.scores])

    def matrix_row(self, entry: Entry, codes: list[str], leading: dict[str, set[str]], index: int) -> str:
        cells = "".join(self.matrix_cell(entry, code, entry.name in leading[code]) for code in codes)
        made = maker_html(entry.maker) if entry.maker else ""
        when = when_html(entry.released, " · " if made else "", entry.released_about)
        maker = f' <span class="mx-maker">{made}{when}</span>'
        run = esc(entry.name)
        return (
            f'<details class="mx-row" id="m-{run}" name="model" data-run="{run}" data-i="{index}" '
            f'data-group="{esc(entry.access or "")}">'
            f'<summary><span class="mx-line"><span class="mx-who"><span class="mx-chev" aria-hidden="true"></span>'
            f'<span class="mx-id"><span class="name mx-name">{words(entry.label)}</span>{maker}</span></span>'
            f"{cells}</span></summary>{self.matrix_detail(entry, codes, leading)}</details>"
        )

    def matrix_cell(self, entry: Entry, code: str, lead: bool) -> str:
        score = entry.scores.get(code)
        # Read aloud, a row is "model maker, Mandarin CER 12.8%, English WER 21.5% not claimed, …".
        name = f'<span class="sr-only">, {self.line(self.language_name(code))} {self.metric(code)} </span>'
        if score is None:
            return f'<span class="mx-cell is-missing" data-sort-{code}="">{name}<b class="mx-v">—</b></span>'
        if not score.claimed:
            kind, words = "is-unclaimed", f'<span class="mx-tag">{ui("unclaimed_short")}</span>'
        elif lead:  # shown by the tint, the bold value and the accent dot; said for a screen reader
            kind, words = "is-lead", f'<span class="sr-only">{ui("lead_short")}</span>'
        else:
            kind, words = "is-other", ""
        if score.claim == "experimental":
            # A phone's cell is narrower than "Experimental" at the smallest size: it may break, with a hyphen,
            # only between its syllables.
            zh, en = UI["experimental"]
            en = esc(en).replace("Experimental", "Experi&shy;mental")
            words += f'<span class="mx-tag">{both(esc(zh), en)}</span>'
        above = score.rate > OVER
        strip = (
            f'<span class="mx-strip{" over" if above else ""}" aria-hidden="true">'
            f'<i class="mx-dot" style="--x:{min(score.rate, OVER):.4f}"></i></span>'
        )
        return (
            f'<span class="mx-cell {kind}" data-v="{score.rate * 100:.4f}">{name}'
            f'<b class="mx-v">{esc(percent(score.rate))}</b> {strip}{" " if words else ""}{words}</span>'
        )

    def matrix_detail(self, entry: Entry, codes: list[str], leading: dict[str, set[str]]) -> str:
        """The run's details, from the same Entry the table reads: per language, then the facts about the model."""
        blocks = []
        for code in codes:
            score = entry.scores.get(code)
            head = f'<p class="mx-lh">{self.column_name(code)}</p>'
            if score is None:
                blocks.append(f'<div class="mx-l">{head}<p class="mx-lv">—</p></div>')
                continue
            status = (
                ui("unclaimed")
                if not score.claimed
                else ui("lead_short")
                if entry.name in leading[code]
                else ui("claimed")
            )
            if score.claim == "experimental":
                status += f' <span class="tag tag-exp">{ui("experimental")}</span>'
            ci = f'<p class="mx-lc">{ui("ci")} {_unbroken(interval(*score.ci))}</p>' if score.ci else ""
            rendered = f'<p class="mx-lc">{ui("caveat_rendered")}</p>' if code in RENDERED else ""
            blocks.append(
                f'<div class="mx-l">{head}<p class="mx-lv"><b>{esc(percent(score.rate))}</b> '
                f'<span class="mx-ls">{status}</span></p>{ci}{rendered}'
                f'<p class="mx-lc">{ui("sent")} {sent_html(score)}</p></div>'
            )
        # Dates: the release date and the weights' date each on its own line, — only when neither is known.
        dates = [(ui("released"), esc(entry.released))] if entry.released else []
        dates += [(ui("revised"), esc(entry.revision_date))] if entry.revision_date else []
        facts = [
            (ui("kind"), access_name(entry.access)),
            (ui("maker"), maker_html(entry.maker) if entry.maker else "—"),
            *(dates or [(ui("released"), "—")]),
            (ui("training"), self.training(entry)),
            (ui("script"), script_label(script_share(entry))),
            (ui("model_id"), f"<code>{model_id_html(entry.model_id)}</code>" if entry.model_id else "—"),
        ]
        if entry.source_url:
            shown = esc(re.sub(r"^https://", "", entry.source_url))
            link = f'<a href="{esc(entry.source_url)}" rel="noopener noreferrer">{shown}</a>'
            facts.append((ui("source"), link))
        facts_html = "".join(f"<div><dt>{term}</dt><dd>{value}</dd></div>" for term, value in facts)
        jumps = []
        for code in codes:
            chart = self.bar_charts.get(code)
            score = entry.scores.get(code)
            if chart and score and (score.claimed or chart[1]):
                target = esc(f"{chart[0]}-{entry.name}")
                name = self.line(self.language_name(code))
                jumps.append(f'<a href="#{target}">{name}</a>')
        jump = f'<p class="mx-jump"><span>{ui("see_in")}</span>{"".join(jumps)}</p>' if jumps else ""
        viewer = self.viewer_link("model", "viewer_model", "mx-jump", run=entry.name)
        return (
            f'<div class="mx-detail"><div class="mx-langs">{"".join(blocks)}</div>'
            f'<p class="mx-caveat">{ui("caveat_captions")}</p>'
            f'<dl class="mx-facts">{facts_html}</dl>{jump}{viewer}</div>'
        )

    def pair(self, block: dict[str, Any]) -> str:
        """Two runs across languages: a pair of bars per language and the paired verdict in words."""
        first, second = self.board.entry(block["from"]), self.board.entry(block["to"])
        for entry in (first, second):
            if entry.mismatch or entry.experiment:
                raise FactError(f"{entry.name} is listed apart from the comparison, so it is in no chart")
        codes = [code for code in block["languages"] if code in first.scores and code in second.scores]
        for code in set(block["languages"]) - set(codes):
            self.board.warn(f"{block['id']}: {code} is not scored for both runs, so its row is left out")
        top = max(max(e.scores[c].rate, (e.scores[c].ci or (0, 0))[1]) for c in codes for e in (first, second))
        maximum, step = axis(top * 100)
        groups, alt = [], []
        unclaimed = False
        for code in codes:
            before, after = first.scores[code].rate, second.scores[code].rate
            distance = gap(after, before).zh
            if self.board.level(first, second, code):
                verdict = ui("level")
            elif after < before:
                verdict = both(f"低 {distance} 個百分點", f"{distance} points lower")
            else:
                verdict = both(f"高 {distance} 個百分點", f"{distance} points higher")
            note = self.copy_note(code)
            tag = f' <span class="tag tag-note">{self.line(note)}</span>' if note and code in RENDERED else ""
            bars = "".join(
                self.bar_row(entry, code, maximum, role, self.claim_tags(entry.scores[code]), maker=False)
                for role, entry in (("from", first), ("to", second))
            )
            unclaimed |= not first.scores[code].claimed or not second.scores[code].claimed
            groups.append(
                f'<div class="pair-group"><div class="pair-head">'
                f'<span class="name">{self.line(self.language_name(code))} '
                f'{self.metric(code)}</span>{tag}<span class="verdict">{verdict}</span></div>{bars}</div>'
            )
            alt.append(self.alt_rows(code, [first, second], set(), verdict=verdict))
        legend = self.legend(
            ("swatch-from", maker_html(first.label)),
            ("swatch-to", maker_html(second.label)),
            ("swatch-unclaimed", ui("legend_unclaimed")) if unclaimed else None,
            ("swatch-ci", ui("ci")),
            *cut_marks([entry.scores[code] for code in codes for entry in (first, second)], maximum),
        )
        hundred = f";--h:{_pc(1, maximum)}" if maximum > 100 else ""
        notes = self.chart_notes([entry.scores[code] for code in codes for entry in (first, second)])
        top_axis = self.axis_top(maximum, step, full=2 * len(codes) > LONG_CHART)
        return (
            f'<figure class="chart bars pair wide{" has-100" if hundred else ""}" id="{esc(block["id"])}" '
            f'style="--step:{_pc(step / 100, maximum)}{hundred}">{self.chart_head(block)}{legend}'
            f'<div class="plot-area" aria-hidden="true">{top_axis}{"".join(groups)}{self.axis_row(maximum, step)}</div>'
            f"{self.alt_table(''.join(alt), language=True, verdict=True)}<figcaption>{self.caption(block)}"
            f"{notes}{self.notes(codes)}</figcaption></figure>"
        )

    def claim_tags(self, score: Score) -> str:
        tags = "" if score.claimed else f'<span class="tag tag-unclaimed">{ui("unclaimed")}</span>'
        if score.claim == "experimental":
            tags += f'<span class="tag tag-exp">{ui("experimental")}</span>'
        return tags

    def bar_row(
        self,
        entry: Entry,
        code: str,
        maximum: float,
        kind: str,
        tags: str,
        *,
        cite: str = "",
        maker: bool = True,
        anchor: str | None = None,
    ) -> str:
        """One row: the label with its tags (and the maker under it), the bar, and the value column.

        The name links to the run's row in the matrix when the page has one; the plot is hidden from
        screen readers, which read the matrix and the chart's table instead, so the link takes no focus.
        """
        score = entry.scores[code]
        kind = f"{kind} is-unclaimed" if not score.claimed and "is-unclaimed" not in kind else kind
        made = maker_html(entry.maker) if entry.maker else ""
        second = (
            f'<span class="maker">{made}{when_html(entry.released, " · " if made else "", entry.released_about)}</span>'
            if maker
            else ""
        )
        low, high = score.ci or (score.rate, score.rate)
        cap = maximum / 100
        style = f"--v:{_pc(score.rate, maximum)};--lo:{_pc(low, maximum)};--hi:{_pc(high, maximum)}"
        whisker = f'<span class="whisker{" cut" if high > cap else ""}"></span>' if score.ci and low < cap else ""
        ci = f"<small>{esc(interval(*score.ci, unit=''))}</small>" if score.ci else ""
        label = maker_html(entry.label)
        if entry.name in self.matrix_runs:
            label = f'<a class="to-row" href="#m-{esc(entry.name)}" tabindex="-1">{label}</a>'
        ident = f' id="{esc(anchor)}"' if anchor else ""
        return (
            f'<div class="bar-row {kind}" data-run="{esc(entry.name)}"><div class="who"{ident}><span class="label">'
            f'<span class="name nb">{label}{cite}</span>{tags}</span>{second}</div>'  # the mark stays on the name'
            f'<div class="plot" style="{style}"><span class="bar{" cut" if score.rate > cap else ""}"></span>'
            f'{whisker}</div><div class="vals"><b>{esc(percent(score.rate))}</b>{ci}</div></div>'
        )

    def axis_top(self, maximum: float, step: float, *, full: bool) -> str:
        """Every tick label again above the first row of a long chart; a short chart has its axis below only."""
        if not full:
            return ""
        ticks = "".join(
            f'<span{" class=minor" if index % 2 else ""} style="left:{_pc(value / 100, maximum)}">{_tick(value)}</span>'
            for index, value in enumerate(_ticks(maximum, step))
        )
        return f'<div class="axis axis-top"><div class="ticks">{ticks}</div></div>'

    def axis_row(self, maximum: float, step: float) -> str:
        ticks = "".join(
            f'<span{" class=minor" if index % 2 else ""} style="left:{_pc(value / 100, maximum)}">{_tick(value)}</span>'
            for index, value in enumerate(_ticks(maximum, step))
        )
        return f'<div class="axis"><div class="ticks">{ticks}</div><p class="direction">{ui("lower_better")}</p></div>'

    def example(self, block: dict[str, Any]) -> str:
        spoken = block.get("spoken")
        try:
            model = illustration(
                block["language"],
                block["reference_type"],
                block["reference"],
                [(self.plain_text(item["label"]), item["text"]) for item in block["output"]],
                title=self.plain_text(block["title"]),
                reference_label=self.plain_text(block["reference_label"]) if "reference_label" in block else None,
                spoken=(self.plain_text(spoken["label"]), spoken["text"]) if spoken else None,
                ident=block.get("id"),
            )
        except (ExampleError, ValueError) as exc:
            raise FactError(str(exc)) from None
        return render_example(model)

    def plain_text(self, text: dict[str, str]) -> dict[str, str]:
        return dict(zip(PAGE_LANGUAGES, self.plain(text), strict=True))

    def chart_head(self, block: dict[str, Any], cls: str = "") -> str:
        """The title, and the subtitle with the class given (the matrix's says when-table)."""
        extra = f" {cls}" if cls else ""
        sub = f'<p class="chart-sub{extra}">{self.line(block["subtitle"])}</p>' if block.get("subtitle") else ""
        return f'<p class="chart-title">{self.line(block["title"])}</p>{sub}'

    def caption(self, block: dict[str, Any], cls: str = "") -> str:
        extra = f" {cls}" if cls else ""
        return f'<div class="caption{extra}">{self.prose(block["caption"])}</div>' if block.get("caption") else ""

    def legend(self, *items: tuple[str, str] | None) -> str:
        cells = "".join(f'<li><span class="swatch {item[0]}"></span>{item[1]}</li>' for item in items if item)
        return f'<ul class="legend">{cells}</ul>'

    def alt_rows(
        self, code: str, entries: list[Entry], leading: set[str], *, verdict: str = "", language: bool = True
    ) -> str:
        """Rows of a chart's text alternative: each run's value, interval and group."""
        rows = []
        name = f"<td>{self.line(self.language_name(code))} {self.metric(code)}</td>" if language else ""
        for entry in entries:
            score = entry.scores[code]
            ci = interval(*score.ci) if score.ci else "—"
            if not score.claimed:
                group = ui("unclaimed")
            elif entry.name in leading:
                group = ui("legend_lead")
            else:
                group = ui("claimed")
            cells = f"<td>{esc(percent(score.rate))}</td><td>{esc(ci)}</td><td>{group}</td>"
            rows.append(
                f'<tr>{name}<th scope="row">{maker_html(entry.label)}</th>{cells}'
                f"{f'<td>{verdict}</td>' if verdict else ''}</tr>"
            )
        return "".join(rows)

    def alt_table(self, rows: str, *, language: bool, verdict: bool = False) -> str:
        """A chart's numbers as a table for screen readers, built from the same data as the chart."""
        heads = (
            [ui("language")] * language + [ui("model"), ui("rate"), ui("ci"), ui("group")] + [ui("verdict")] * verdict
        )
        head = "".join(f'<th scope="col">{cell}</th>' for cell in heads)
        return f'<div class="sr-only"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'

    # Table ------------------------------------------------------------------------------------

    def table(self, block: dict[str, Any]) -> str:
        """Every run in one table: languages first, then speed, release date, training data and script.

        Blocks: the compared runs; runs trained on a different kind of speech, never tinted; experiments.
        Sorting is per block and adds no rank. On a phone each row is a card and each cell carries its
        column's name (data-zh, data-en), so nothing is dropped.
        """
        board, codes = self.board, self.languages
        leading = {code: {entry.name for entry in board.leading(code)} for code in codes}
        entries = self.ordered(board.entries)
        main = [entry for entry in entries if not entry.experiment and not entry.mismatch]
        apart = [entry for entry in entries if not entry.experiment and entry.mismatch]
        experiments = [entry for entry in entries if entry.experiment]
        speed = self.options.speed

        def sortable(label: str, column: int, extra: str = "", cls: str = "num") -> str:
            return (
                f'<th scope="col" role="columnheader" class="{cls}" aria-sort="none">'
                f'<button type="button" class="sort" data-col="{column}">{label}</button>{extra}</th>'
            )

        heads = [f'<th scope="col" role="columnheader" class="model">{ui("model")}</th>']
        for code in codes:
            note = self.copy_note(code) if code in RENDERED else None
            extra = f'<span class="th-note">{self.line(note)}</span>' if note else ""
            heads.append(sortable(f"{self.line(self.language_name(code))} {self.metric(code)}", len(heads), extra))
        if speed:
            heads.append(sortable(ui("speed"), len(heads)))
        heads.append(sortable(ui("released"), len(heads), cls="num date"))
        heads.append(f'<th scope="col" role="columnheader" class="training">{ui("training")}</th>')
        heads.append(f'<th scope="col" role="columnheader" class="script">{ui("script")}</th>')
        columns = len(heads)
        names = {
            code: " ".join(
                f'data-{lang}="{esc(self.language_name(code)[lang])} {self.metric(code)}"' for lang in PAGE_LANGUAGES
            )
            for code in codes
        }

        def named(key: str) -> str:
            return " ".join(f'data-{lang}="{esc(text)}"' for lang, text in zip(PAGE_LANGUAGES, UI[key], strict=True))

        def row(entry: Entry) -> str:
            name = maker_html(entry.label)
            if entry.source_url:
                name = f'<a href="{esc(entry.source_url)}" rel="noopener noreferrer">{name}</a>'
            kind = access_name(entry.access)
            maker = f"{maker_html(entry.maker)} " if entry.maker else ""
            model_id = f'<code class="sub mid">{model_id_html(entry.model_id)}</code>' if entry.model_id else ""
            cells = [
                f'<th scope="row" role="rowheader" class="model"><span class="name">{name}</span>'
                f'<span class="sub">{maker}<span class="tag tag-kind">{kind}</span></span>{model_id}</th>'
            ]
            compared = not entry.experiment and not entry.mismatch
            for code in codes:
                cells.append(self.cell(entry, code, entry.name in leading[code] and compared, names[code]))
            if speed:
                cells.append(self.speed_cell(entry, named("speed")))
            # The release date; else the weights' date, labelled so it is never read as a release; else —.
            day = entry.released or entry.revision_date
            value = day.replace("-", "").ljust(8, "0") if day else ""
            label = "" if entry.released else f"{ui('weights')} "
            shown = f"<span>{label}{esc(day)}</span>" if day else "—"  # one piece in a card's flex line
            cells.append(f'<td role="cell" class="num date" data-v="{value}" {named("released")}>{shown}</td>')
            cells.append(f'<td role="cell" class="training" {named("training")}>{self.training(entry)}</td>')
            cells.append(self.script_cell(entry, named("script")))
            return f'<tr role="row" data-run="{esc(entry.name)}">{"".join(cells)}</tr>'

        def group(cls: str, title: str, note: str, entries_: list[Entry]) -> str:
            note = f'<span class="group-note">{note}</span>' if note else ""
            caption = (
                f'<tr role="row" class="group-row"><th scope="colgroup" role="rowheader" colspan="{columns}">'
                f'<span class="group-title">{title}</span>{note}</th></tr>'
            )
            return f'<tbody role="rowgroup" class="{cls}">{caption}{"".join(row(entry) for entry in entries_)}</tbody>'

        body = "".join(row(entry) for entry in main)
        extra = ""
        if apart:
            title = self.line(block["mismatch_title"]) if "mismatch_title" in block else ui("mismatch_title")
            note = self.line(block["mismatch_note"]) if "mismatch_note" in block else ""
            extra += group("apart", title, note, apart)
        if experiments:
            extra += group("experiments", self.line(block["experiments_title"]), "", experiments)
        experimental = any(score.claim == "experimental" for entry in entries for score in entry.scores.values())
        dated = any(not entry.released and entry.revision_date for entry in entries)
        note = block.get("experiments_note")
        after_table = f'<p class="note experiments-note">{self.line(note)}</p>' if experiments and note else ""
        legend = [
            f'<p class="note"><span class="swatch swatch-tint"></span>{ui("tint")}</p>',
            f'<p class="note">{ui("gaps_table")}</p>' if any(board.skipped(code) for code in codes) else "",
            f'<p class="note">{ui("unclaimed_note")}</p>',
            f'<p class="note">{self.experimental_note()}</p>' if experimental else "",
            f'<p class="note">{ui("released_note")}</p>' if dated else "",
            f'<p class="note">{ui("training_note")}</p>',
            f'<p class="note">{ui("script_note")}</p>',
        ]
        speed_note = "" if speed else f'<p class="note">{self.line(block["speed_note"])}</p>'
        ident = f' id="{esc(block["id"])}"' if block.get("id") else ""
        # On a phone the cards fold behind one checkbox, closed by default, which works with script off; wider
        # screens and print always show the table. One copy of the table: the checkbox only hides it.
        fold = f"{esc(block.get('id') or 'table')}-fold"
        models = str(len(main) + len(apart))
        return (
            f'<div class="table-block wide"{ident}>'
            f'<input type="checkbox" class="fold-input" id="{fold}">'
            f'<label class="fold-label" for="{fold}"><span class="fold-open">{ui("fold_open", n=models)}</span>'
            f'<span class="fold-close">{ui("fold_close", n=models)}</span></label><div class="fold-body">'
            f'<p class="hint"><span class="sent-hint">{ui("sent_note")}</span>'
            f'<span class="sort-hint">{ui("sort")}</span><span class="scroll-hint">{ui("scroll")}</span></p>'
            f'<div class="table-scroll" tabindex="0" role="region" aria-label="{esc(" / ".join(UI["model"]))}">'
            f'<table role="table" class="scores"><thead role="rowgroup"><tr role="row">{"".join(heads)}</tr></thead>'
            f'<tbody role="rowgroup" class="main">{body}</tbody>{extra}</table></div></div>'
            # How to read the table sits in a disclosure, open in the HTML and closed by the script (as a folded
            # section is); what every score rests on stays in view under it.
            f'<div class="table-notes">{after_table}<details class="how" open><summary>{ui("how_to_read")}</summary>'
            f"{''.join(legend)}{self.bases(main + apart + experiments)}{self.apart_bases(apart)}</details>"
            f"{speed_note}{self.notes(codes)}</div></div>"
        )

    def training(self, entry: Entry) -> str:
        """The training-data cell: the same short label for every model with the same registry flag."""
        flag = (entry.contamination or {}).get("flag")
        if flag is None:
            return "—"
        if flag not in TRAINING:
            self.board.warn(
                f"{entry.name}: training-data flag {flag!r} is not one of {', '.join(TRAINING)}; shown as —"
            )
            return "—"
        return both(*map(esc, TRAINING[flag]))

    def bases(self, entries: list[Entry]) -> str:
        """Closed by default: every model's label and the registry's basis for it, verbatim and in English."""
        items = []
        for entry in entries:
            basis = (entry.contamination or {}).get("basis")
            if not basis:
                continue
            items.append(
                f"<li><b>{maker_html(entry.label)}</b> · {self.training(entry)}："
                f'<span class="basis" lang="en">{esc(basis)}</span></li>'
            )
        if not items:
            return ""
        return (
            f'<details class="note bases"><summary>{ui("basis_title")}</summary>'
            f"<p>{ui('basis_lead')}</p><ul>{''.join(items)}</ul></details>"
        )

    def apart_bases(self, entries: list[Entry]) -> str:
        """Closed by default: why each run is listed apart, the registry's [domain_mismatch] basis verbatim."""
        if not entries:
            return ""
        items = "".join(
            f"<li><b>{maker_html(entry.label)}</b>："
            f'<span class="basis" lang="en">{esc(entry.mismatch or "")}</span></li>'
            for entry in entries
        )
        return (
            f'<details class="note bases"><summary>{ui("mismatch_basis_title")}</summary>'
            f"<p>{ui('basis_lead')}</p><ul>{items}</ul></details>"
        )

    def copy_note(self, code: str) -> dict[str, str] | None:
        for block in self.copy.blocks:
            if block["type"] == "stats" and code in block.get("note", {}):
                return block["note"][code]
        return None

    def cell(self, entry: Entry, code: str, lead: bool, names: str = "") -> str:
        score = entry.scores.get(code)
        if score is None:
            return f'<td role="cell" class="num score missing" data-v="" {names}>—</td>'
        value = esc(percent(score.rate))
        value = f"<b>{value}</b>" if lead and score.claimed else value
        ci = f'<span class="ci">{esc(interval(*score.ci, unit=""))}</span>' if score.ci else ""
        sent = f'<span class="sent-c">{ui("code_sent")} {sent_html(score)}</span>' if score.sent else sent_html(score)
        prefix = f'<span class="unc">{ui("unclaimed")}</span>' if not score.claimed else ""
        tag = f' <span class="tag tag-exp">{ui("experimental")}</span>' if score.claim == "experimental" else ""
        classes = (
            "num score" + (" is-lead" if lead and score.claimed else "") + ("" if score.claimed else " is-unclaimed")
        )
        return (
            f'<td role="cell" class="{classes}" data-v="{score.rate * 100:.4f}" {names}>'
            f'<span class="v">{value}</span>{ci}'
            f'<span class="sent">{prefix}{sent}{tag}</span></td>'
        )

    def script_cell(self, entry: Entry, names: str = "") -> str:
        share = script_share(entry)
        if share is None:
            return f'<td role="cell" class="script" {names}>—</td>'
        return f'<td role="cell" class="script" title="{share:.0%}" {names}>{script_label(share)}</td>'

    def speed_cell(self, entry: Entry, names: str = "") -> str:
        speed = entry.speed
        if not speed:
            return f'<td role="cell" class="num speed" data-v="" {names}>—</td>'
        detail = " · ".join(str(part) for part in (f"batch {speed.get('batch_size')}", speed.get("device")) if part)
        return (
            f'<td role="cell" class="num speed" data-v="{speed["rtfx"]:.4f}" {names}>'
            f'<span class="v">{speed["rtfx"]:.1f}</span>'
            f'<span class="ci">{esc(detail)}</span></td>'
        )


BACK = {"zh": "回到內文", "en": "Back to text"}


def sent_html(score: Score) -> str:
    """The language code sent to the model, or 'none'."""
    return f"<code>{esc(score.sent)}</code>" if score.sent else f'<span class="none">{ui("none_sent")}</span>'


def cut_marks(scores: list[Score], maximum: float) -> list[tuple[str, str] | None]:
    """Legend entries for what the axis cuts, each only when the chart has one: a bar, an interval."""
    cap = maximum / 100
    bar = any(score.rate > cap for score in scores)
    whisker = any(score.ci and score.ci[0] < cap < score.ci[1] for score in scores)
    return [("swatch-clip", ui("clipped")) if bar else None, ("swatch-ci-cut", ui("clipped_ci")) if whisker else None]


def model_id_html(model_id: str) -> str:
    """A model id that may wrap only after a / or a -, never inside a word: org/<wbr>Model-<wbr>v1."""
    return re.sub(r"([/-])", r"\1<wbr>", esc(model_id))


def script_share(entry: Entry) -> float | None:
    """The share of Traditional characters in the run's Mandarin, Taigi and Hakka output; None without Han output."""
    traditional = sum(entry.scores[code].traditional or 0 for code in HAN if code in entry.scores)
    simplified = sum(entry.scores[code].simplified or 0 for code in HAN if code in entry.scores)
    return traditional / (traditional + simplified) if traditional + simplified else None


def script_label(share: float | None) -> str:
    if share is None:
        return "—"
    return ui("Hant" if share >= SCRIPT_BINS[0] else "Hans" if share <= SCRIPT_BINS[1] else "mixed")


def _words(name: str) -> str:
    """A name that wraps only at its spaces: "Whisper large-v3" never splits at the hyphen."""
    return " ".join(f'<span class="w">{esc(word)}</span>' for word in name.split())


def words(label: str | dict[str, str]) -> str:
    """A model's label that wraps only at its spaces, in each page language when it differs by language."""
    if isinstance(label, dict):
        return both(_words(label["zh"]), _words(label["en"]))
    return _words(label)


def two_lines(name: str) -> list[str]:
    """A name in at most two lines, broken at the space that best balances them; a short name stays whole."""
    parts = name.split()
    if len(name) <= 14 or len(parts) < 2:
        return [name]
    cut = min(range(1, len(parts)), key=lambda at: max(len(" ".join(parts[:at])), len(" ".join(parts[at:]))))
    return [" ".join(parts[:cut]), " ".join(parts[cut:])]


def vb_label(label: str | dict[str, str]) -> str:
    """A bar's name under the axis, in at most two lines that each stay whole."""

    def lines(name: str) -> str:
        return "".join(f'<span class="ln">{esc(line)}</span>' for line in two_lines(name))

    text = both(lines(label["zh"]), lines(label["en"])) if isinstance(label, dict) else lines(label)
    return f'<span class="vb-name">{text}</span>'


def initials(name: str) -> str:
    """Up to two capitals from a maker's name, for a tile the mapping file has no letters for."""
    letters = [word[0].upper() for word in re.findall(r"[^\W_]+", name)]
    return "".join(letters[:2]) or "·"


def access_name(access: str | None) -> str:
    """A run's type, open weights or commercial API, in both languages."""
    return ui(access) if access in UI else esc(access or "—")


def _rel(href: str) -> str:
    """The rel attribute of a link that leaves the page: the other site gets no handle on this one."""
    return ' rel="noopener noreferrer"' if href.startswith(("https://", "http://")) else ""


def _clauses(title: str) -> str:
    """A title in clauses that each stay on one line where it fits, so a line breaks at a comma or a colon, not
    mid-clause. A clause that ends in Latin punctuation keeps the space after it."""
    parts = [part for part in re.split(r"(?<=[，,；;：:、])\s*", title) if part]
    return "".join(
        f'<span class="clause">{esc(part)}</span>' + (" " if part[-1] in ",;:" and part is not parts[-1] else "")
        for part in parts
    )


def _unbroken(text: str) -> str:
    """A short computed value, kept on one line so a number never splits from its unit or range."""
    if len(text) <= 16 and " " not in text.strip():
        return f'<span class="nb">{esc(text)}</span>'
    return esc(text)


def axis(top: float) -> tuple[float, float]:
    """A tidy axis maximum and gridline step, in percent, for data reaching `top` percent."""
    if top > AXIS_CAP:
        return AXIS_CAP, 25.0
    for step in (1, 2, 2.5, 5, 10, 20, 25):
        if top / step <= 6:
            break
    return max(step, math.ceil(top / step - 1e-9) * step), step


def _ticks(maximum: float, step: float) -> list[float]:
    return [index * step for index in range(int(round(maximum / step)) + 1)]


def _tick(value: float) -> str:
    return f"{value:g}%"


def _pc(rate: float, maximum: float) -> str:
    return f"{min(rate * 100 / maximum, 1) * 100:.3f}%"
