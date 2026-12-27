"""The results page as something to share: link targets and their switch, the head's link-preview tags and
--url, the card, the results-viewer hook, and the committed copy's words about the dataset, speed and the hero."""

import re
from pathlib import Path

import pytest

from tests.test_announce import CLAIMS, COPY, build, world, write_copy  # noqa: F401  (world is a fixture)
from twasr.announce import DEFAULT_COPY, _registry_extras
from twasr.announce.copy import load_copy
from twasr.contract import ContractError
from twasr.report import REGISTRY

ROOT = Path(__file__).resolve().parents[1]

PAGE_FIELDS = """
head_title = { zh = "合成評測：{models} 個模型", en = "Synthetic: {models} models" }
description = { zh = "{models} 個模型的描述。", en = "A description of {models} models." }
card.top = { zh = "合成評測", en = "Synthetic" }
contact = { name = { zh = "聯絡", en = "Contact" }, email = "someone@example.org", also = "@social" }
actions = [{ href = "#table", zh = "看表", en = "See the table", short = { zh = "表", en = "Table" } }]
[[page.get]]
href = "@code"
label = { zh = "程式碼", en = "Code" }
[[page.get]]
href = "@board"
label = { zh = "排行榜", en = "Board" }
[[page.get]]
href = "@social"
heading = { zh = "聯絡維護者", en = "Maintainer contact" }
label = { zh = "提問", en = "Ask" }
[[page.get]]
key = "email"
label = { zh = "寫信", en = "Write" }
"""
TARGETS = """
[page.targets.code]
href = "https://example.org/code"
live = true
[page.targets.board]
href = "https://example.org/board"
live = false
[page.targets.later]
live = false
[page.targets.social]
href = "https://social.example.org/@someone"
text = "@someone"
live = true
[page.targets.viewer]
href = "https://viewer.example.org/"
live = {viewer}
unlisted = true
model = "{model}"
language = "{language}"
"""
LINKS = """
[[block]]
type = "prose"
id = "where"
text.zh = "程式碼在 [這裡](@code)，排行榜在 [那裡](@board)，報告在 [別處](@later)。"
text.en = "Code is [here](@code), the board [there](@board), the report [elsewhere](@later)."
[[block]]
type = "links"
[[block.item]]
href = "@board"
label = { zh = "排行榜", en = "Leaderboard" }
[[block.item]]
href = "@viewer"
label = { zh = "逐段辨識對照", en = "Clip-by-clip comparison" }
"""


def copy_text(viewer: str = "false", model: str = "", language: str = "", extra: str = "") -> str:
    head, tail = COPY.split("[languages.zh-TW]", 1)
    targets = TARGETS.replace("{viewer}", viewer).replace("{model}", model).replace("{language}", language)
    return head + PAGE_FIELDS + "[languages.zh-TW]" + tail + targets + LINKS + extra


def page_for(world, tmp_path, name="copy.toml", **options):  # noqa: F811
    copy = write_copy(tmp_path / name, text=copy_text(**{k: options.pop(k) for k in list(options) if k in KEYS}))
    return build(world, copy, explorer_href="data.html", **options)


KEYS = ("viewer", "model", "language", "extra")


def lint(text: str):
    path = Path(__import__("tempfile").mkdtemp()) / "copy.toml"
    path.write_text(text, encoding="utf-8")
    return load_copy(path, set(CLAIMS))


def test_a_live_target_is_a_link_and_one_not_live_is_words_with_where_it_will_be(world, tmp_path):  # noqa: F811
    html = page_for(world, tmp_path).html
    assert '<a href="https://example.org/code" rel="noopener noreferrer">這裡</a>' in html
    assert 'href="https://example.org/board"' not in html  # never a link while not live
    assert "那裡（尚未公開，將放在 example.org/<wbr>board）" in html
    assert "there (not public yet; it will be at example.org/<wbr>board)" in html
    assert "別處（尚未公開）" in html and "elsewhere (not public yet)" in html
    assert "排行榜（尚未公開，將放在" in html  # a links block item follows the same switch


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (("[這裡](@code)", "[這裡](@nowhere)"), "not in \\[page.targets\\]"),
        (('href = "https://example.org/code"', 'href = "http://example.org/code"'), "not an https:// address"),
        (("[page.targets.later]\nlive = false", "[page.targets.later]\nlive = true"), "a live target needs an href"),
        (("[page.targets.later]\nlive = false", '[page.targets.later]\nlive = "no"'), "live must be true or false"),
        (('model = ""', 'model = "https://viewer.example.org/m"'), "model .* with \\{run\\}"),
    ],
)
def test_the_lint_refuses_a_target_that_is_unknown_not_https_or_malformed(change, message):
    text = copy_text()
    assert change[0] in text
    with pytest.raises(ContractError, match=message):
        lint(text.replace(change[0], change[1]))


def test_a_check_on_a_target_stops_the_build_while_it_is_not_live(world, tmp_path):  # noqa: F811
    with pytest.raises(ContractError, match="unknown|no target"):
        lint(copy_text(extra='[[block]]\ntype = "prose"\ntext = { zh = "甲", en = "A" }\nchecks = ["live nothing"]\n'))
    extra = (
        '[[block]]\ntype = "prose"\ntext = { zh = "排行榜開了", en = "The board is open" }\nchecks = ["live board"]\n'
    )
    with pytest.raises(ContractError, match="live board"):
        page_for(world, tmp_path, extra=extra)
    extra = extra.replace("live board", "live code")
    assert "排行榜開了" in page_for(world, tmp_path, name="ok.toml", extra=extra).html


def test_without_url_the_head_has_no_canonical_no_og_url_no_image_and_the_build_warns(world, tmp_path):  # noqa: F811
    page = page_for(world, tmp_path)
    head = page.html.split("</head>", 1)[0]
    assert re.search(r"<title>合成評測：\d+ 個模型</title>", head)
    assert re.search(r'<meta name="description" content="\d+ 個模型的描述。">', head)
    assert '<meta property="og:locale" content="zh_TW">' in head and "og:locale:alternate" not in head
    assert '<meta name="twitter:card" content="summary_large_image">' in head
    assert 'rel="canonical"' not in head and "og:url" not in head and "og:image" not in head
    assert any("link previews will have no image" in warning for warning in page.warnings)


def test_with_url_the_head_has_canonical_og_url_and_an_absolute_image_with_its_size(world, tmp_path):  # noqa: F811
    page = page_for(world, tmp_path, url="https://results.example.org/preview/")
    head = page.html.split("</head>", 1)[0]
    assert '<link rel="canonical" href="https://results.example.org/preview/">' in head
    assert '<meta property="og:url" content="https://results.example.org/preview/">' in head
    image = "https://results.example.org/preview/" + page.card.replace(".html", ".png")
    assert re.fullmatch(r"card-\d{8}\.html", page.card)
    assert f'<meta property="og:image" content="{image}">' in head
    assert '<meta property="og:image:width" content="1200">' in head
    assert '<meta property="og:image:height" content="630">' in head
    assert re.search(
        r'<meta property="og:image:alt" content="合成評測：實測 \d+ 個語音辨識模型，[^"。]*。">',
        head,
    )
    assert f'<meta name="twitter:image" content="{image}">' in head
    assert not any("link previews" in warning for warning in page.warnings)


def test_a_url_that_is_not_https_is_refused(world, tmp_path):  # noqa: F811
    with pytest.raises(ContractError, match="https"):
        page_for(world, tmp_path, url="http://results.example.org/")


def test_the_viewer_links_appear_only_when_live_and_only_where_a_template_is_given(world, tmp_path):  # noqa: F811
    words = ("逐段辨識對照", "看這個模型實際寫出了什麼", "看每個模型在這個語言實際寫出了什麼")
    off = page_for(world, tmp_path, name="off.toml", model="https://viewer.example.org/m/{run}").html
    assert not any(word in off for word in words) and "viewer.example.org" not in off  # unlisted: no words at all
    empty = page_for(world, tmp_path, name="empty.toml", viewer="true").html
    assert '<a href="https://viewer.example.org/" rel="noopener noreferrer">逐段辨識對照</a>' in empty
    assert words[1] not in empty and words[2] not in empty and not re.search(r'href="[^"]*[{}]', empty)
    full = page_for(
        world,
        tmp_path,
        name="full.toml",
        viewer="true",
        model="https://viewer.example.org/m/{run}",
        language="https://viewer.example.org/l/{lang}",
    ).html
    assert 'href="https://viewer.example.org/m/alpha"' in full
    assert 'href="https://viewer.example.org/l/zh-TW"' in full and 'href="https://viewer.example.org/l/nan-TW"' in full


def test_the_handle_and_address_appear_only_where_declared_and_never_on_the_card(world, tmp_path):  # noqa: F811
    page = page_for(world, tmp_path)
    rest = page.html.replace("https://social.example.org/@someone", "").replace("@someone", "")
    rest = rest.replace("mailto:someone@example.org", "").replace("someone@example.org", "")
    assert "someone" not in rest
    assert page.html.count('href="https://social.example.org/@someone"') == 2  # the footer contact, zh and en
    assert "someone" not in page.beside[page.card]


def test_the_rows_the_header_action_and_the_footer_follow_the_copy_and_the_switch(world, tmp_path):  # noqa: F811
    html = page_for(world, tmp_path).html
    body = html.split('<main id="main">', 1)[1].split("</main>", 1)[0]
    assert body.count('class="get-row"') == 0  # no get block in the synthetic page's blocks
    footer = html.split('<footer class="foot">', 1)[1]
    assert (
        'href="https://example.org/code" rel="noopener noreferrer">程式碼</a>' in footer
    )  # the destinations repeated in the footer
    assert "排行榜（尚未公開，將放在" in footer and 'href="https://example.org/board"' not in html
    assert 'href="https://social.example.org/@someone"' in footer and 'href="mailto:someone@example.org"' in footer
    assert '<a class="bar-get" href="#table">' in html  # the action with a short label is in the header
    with_get = page_for(world, tmp_path, name="get.toml", extra='[[block]]\ntype = "get"\nid = "where-to"\n').html
    assert '<a class="get-row" href="https://example.org/code" rel="noopener noreferrer">' in with_get
    assert '<a class="get-row" href="mailto:someone@example.org">' in with_get
    assert 'class="get-head"' in with_get


def test_the_committed_copy_says_what_holds_today():
    raw = (ROOT / DEFAULT_COPY).read_text(encoding="utf-8")
    copy = load_copy(ROOT / DEFAULT_COPY, set(_registry_extras(REGISTRY)))
    targets = copy.page["targets"]
    assert {name for name, target in targets.items() if target["live"]} == {
        "repository",
        "dataset",
        "threads",
        "viewer",
    }
    assert targets["viewer"].get("unlisted") is True
    viewer = targets["viewer"]  # deep links as the viewer's builder gave them; nowhere else
    assert (
        viewer["model"] == viewer["href"] + "#clips/all/{run}"
        and viewer["language"] == viewer["href"] + "#clips/{lang}"
    )
    assert all(not t.get("model") and not t.get("language") for name, t in targets.items() if name != "viewer")
    table = next(block for block in copy.blocks if block["type"] == "table")
    assert table["speed_note"] == {"zh": "速度沒有量測。", "en": "Speed has not been measured."}
    assert "需申請，自動核准，僅限研究用途。" in raw and "automatically approved; research use only" in raw
    assert raw.count("miblue119") == 3  # the handle: contact.email, and the Threads target's href and text
    assert "排行榜投稿尚未開放" in raw
    title, deck = copy.page["title"]["zh"], copy.page["deck"]["zh"]
    assert "{models} 個語音辨識模型" in title and "華語、英語、台語、客語" in title
    for words in ("{open_models}", "{api_models}", "電視節目片段"):
        assert words in deck
    # Owner's review of 2026-12-27: the tiles come first, then one strip that says each caveat once.
    kinds = [block["type"] for block in copy.blocks]
    assert kinds[:2] == ["stats", "caveats"] and "findings" not in kinds
    strip = "".join(item["lead"]["zh"] + item["text"]["zh"] for item in copy.blocks[1]["item"])
    for words in ("未經人工校對", "華語字幕", "數字還會變", "37", "86"):
        assert words in strip
    sources = next(block for block in copy.blocks if block["type"] == "sources")
    assert "{run_dates}" in sources["note"]["zh"] and "{api_models}" in sources["note"]["zh"]
    # No count of leaders is typed anywhere: the tiles count them from the data.
    assert not any(check.startswith("count @level") for check in copy.page.get("checks", []))


def test_the_page_says_nothing_about_taking_content_down():
    """Owner's decision of 2026-12-26: the results page gives a plain source credit and carries no removal
    wording. A rights holder's contact is on the dataset card and in dataset/README.md. The statistics page
    beside it is checked as built, script included, in tests/test_report.py."""
    sources = [Path("docs/announce/preview.toml"), *Path("src/twasr/announce").glob("*.toml")]
    sources += [Path("src/twasr/announce") / name for name in ("render.py", "page.js", "page.html")]
    for source in sources:
        text = source.read_text(encoding="utf-8").lower()
        for word in ("下架", "takedown", "take down", "removal"):
            assert word not in text, f"{source}: {word}"
    copy = Path("docs/announce/preview.toml").read_text(encoding="utf-8")
    assert (
        copy.count("節目內容版權屬各電視台所有") >= 2
        and copy.count("Programme content © the respective broadcasters") >= 2
    )


# Links ----------------------------------------------------------------------------------------------------------


def link_rules():
    import importlib.util

    spec = importlib.util.spec_from_file_location("links", ROOT / "tests" / "manual" / "links.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_committed_copy_points_at_the_organisations_repository_dataset_and_the_maintainers_threads():
    rules = link_rules()
    targets = load_copy(ROOT / DEFAULT_COPY, set(_registry_extras(REGISTRY))).page["targets"]
    assert (
        targets["repository"]["href"]
        == rules.REPOSITORY
        == "https://github.com/open-taiwan-speech/Taiwan-ASR-Benchmark"
    )
    assert targets["dataset"]["href"] == rules.DATASET
    assert rules.DATASET == "https://huggingface.co/datasets/open-taiwan-speech/taiwan-asr-benchmark"
    assert targets["threads"]["href"] == rules.THREADS == "https://www.threads.com/@miblue119"
    for name in ("leaderboard", "results", "report"):  # not open: no link a reader could follow
        assert not targets[name]["live"]
    assert targets["viewer"]["live"]  # the public clip-by-clip viewer is open
    assert targets["viewer"]["href"] == "https://twasr-results.pages.dev/"  # one setting
    # Every address the copy file and the page's own code can put on the page keeps the rules too.
    sources = [
        ROOT / DEFAULT_COPY,
        *(ROOT / "src/twasr/announce").glob("*.py"),
        *(ROOT / "src/twasr/announce").glob("page.*"),
    ]
    for source in sources:
        for address in re.findall(r"https://[^\s\"'<>)`]+", source.read_text(encoding="utf-8")):
            page = f'<a href="{address}" rel="noopener noreferrer">x</a>'
            assert rules.problems(page, viewer=targets["viewer"]["href"], root=ROOT) == [], f"{source.name}: {address}"


def test_every_link_of_a_built_page_keeps_the_rules(world, tmp_path):  # noqa: F811
    rules = link_rules()
    built = page_for(world, tmp_path, url="https://results.example.org/preview/").html
    mine = {
        "repository": "https://example.org/code",
        "dataset": "https://example.org/data",
        "threads": "https://example.org/t",
    }
    assert rules.problems(built, url="https://results.example.org/preview/", **mine) == []
    assert len(rules.links(built)) > 20
    bad = {
        '<a href="#nowhere">x</a>': "anchor without a target",
        '<a href="https://example.org/x">x</a>': "without rel noopener",
        '<a href="http://example.org/x" rel="noopener">x</a>': "not https",
        '<a href="other.html">x</a>': "not a file published beside the page",
        '<a href="https://github.com/someone/fork" rel="noopener">x</a>': "outside the project's repository",
        f'<a href="{rules.REPOSITORY}/pull/12" rel="noopener">x</a>': "not a file or folder on a branch",
        f'<a href="{rules.REPOSITORY}/issues/3" rel="noopener">x</a>': "not a file or folder on a branch",
        f'<a href="{rules.REPOSITORY}/blob/feat/x/README.md" rel="noopener">x</a>': "branch other than main",
        f'<a href="{rules.REPOSITORY}/blob/main/docs/no-such-file.md" rel="noopener">x</a>': "does not exist on main",
        '<a href="https://huggingface.co/spaces/open-taiwan-speech/x" rel="noopener">x</a>': "Hugging Face Space",
        '<a href="https://huggingface.co/datasets/org/other" rel="noopener">x</a>': "other than the benchmark's",
        '<a href="https://www.threads.com/@someone" rel="noopener">x</a>': "not the maintainer's",
        '<a href="https://old.twasr-preview.pages.dev/" rel="noopener">x</a>': "not the page's own",
    }
    for markup, problem in bad.items():
        found = rules.problems(markup, url="https://results.example.org/preview/", root=ROOT)
        assert len(found) == 1 and problem in found[0], (markup, found)
    good = f'<a href="{rules.REPOSITORY}/blob/main/docs/scoring.md" rel="noopener">x</a>'
    good += f'<a href="{rules.REPOSITORY}" rel="noopener">y</a>'
    assert rules.problems(good, root=ROOT) == []


def test_a_link_into_the_viewer_must_name_a_run_and_a_language_the_viewer_holds(world, tmp_path):  # noqa: F811
    rules = link_rules()
    viewer = "https://viewer.example.org/"
    templates = {"model": viewer + "#clips/all/{run}", "language": viewer + "#clips/{lang}"}
    built = page_for(world, tmp_path, viewer="true", **templates).html
    into = [href for _, href, _ in rules.links(built) if href.startswith(viewer) and href != viewer]
    runs = {href.rsplit("/", 1)[1] for href in into if "#clips/all/" in href}
    languages = {href.rsplit("/", 1)[1] for href in into if "#clips/all/" not in href}
    assert runs and languages  # the page prints both kinds of link
    index = {"runs": [{"name": name} for name in runs], "groups": [{"language": code} for code in languages]}
    assert rules.viewer_problems(built, viewer, index) == []
    fewer = {"runs": index["runs"][1:], "groups": index["groups"][1:]}
    found = rules.viewer_problems(built, viewer, fewer)
    assert any("run the viewer does not hold" in line for line in found)
    assert any("language the viewer does not hold" in line for line in found)
    for fragment in ("#clip/x", "#clips/all", "#elsewhere"):
        odd = f'<a href="{viewer}{fragment}" rel="noopener">x</a>'
        assert "does not document" in rules.viewer_problems(odd, viewer, index)[0]


def test_a_rehearsal_names_the_final_address_as_canonical_and_keeps_its_own_in_the_preview_tags(world, tmp_path):  # noqa: F811
    here, final = "https://rehearsal.example.org/", "https://results.example.org/"
    page = page_for(world, tmp_path, url=here, canonical=final)
    head = page.html.split("</head>", 1)[0]
    assert f'<link rel="canonical" href="{final}">' in head and head.count('rel="canonical"') == 1
    assert f'<meta property="og:url" content="{here}">' in head
    image = here + page.card.replace(".html", ".png")
    assert f'<meta property="og:image" content="{image}">' in head
    assert f'<meta name="twitter:image" content="{image}">' in head
    assert '<meta name="robots" content="noindex, nofollow">' in head
    with pytest.raises(ContractError, match="--canonical needs --url"):
        page_for(world, tmp_path, canonical=final)
    with pytest.raises(ContractError, match="https"):
        page_for(world, tmp_path, url=here, canonical="http://results.example.org/")


def test_the_committed_copy_offers_the_viewer_under_the_headline():
    copy = load_copy(ROOT / DEFAULT_COPY, set(_registry_extras(REGISTRY)))
    assert [item["href"] for item in copy.page["actions"]].count("@viewer") == 1  # shown while the target is live
