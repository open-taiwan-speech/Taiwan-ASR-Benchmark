"""twasr announce: the readable results page. Synthetic runs only, no GPU, network or real data.

Four runs on a small dataset in all four languages, scored with `twasr score`:
- alpha: no errors in Mandarin, Hakka and English; 3 of 12 characters wrong in every Taigi clip (25%).
- beta (an API): one character wrong in every Mandarin clip (8.3%), so it is separable from alpha.
- gamma: seven characters wrong in one Mandarin clip only (9.7%), so the paired test cannot separate it
  from alpha; it does not claim Taigi, where it makes no errors at all.
- exp: an experiment variant with no Mandarin errors.
The Mandarin leading group is therefore alpha and gamma, with beta between them.
"""

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from twasr.announce import _registry_extras, _videos, build_announcement, make_board, provenance, render
from twasr.announce.board import Board, Entry, FactError, Score, Value, gap, percent, rate_value
from twasr.announce.copy import load_copy, parse_fact
from twasr.announce.example import ExampleError, ExampleModel, Op, Output, counts, illustration, render_example
from twasr.announce.render import ASSETS, Options, Renderer, cut_marks, model_id_html
from twasr.cli import main
from twasr.contract import ContractError
from twasr.report import REGISTRY, build_payload, load_runs, read_registry, read_segments
from twasr.score import Utterance, score

REF = "天天大雨天天大雨天天大雨"  # 12 characters, the same in Traditional and Simplified
EN = "zebra quartz zebra quartz"
EPISODES = 6
PREFIX = {"zh-TW": "z", "nan-TW": "n", "hak-TW": "h", "en": "e"}
PROGRAMME = "合成節目名稱"
CHANNEL = "合成頻道"
SECOND = "Second Show"  # the other English programme, on its own channel
RUN_DATES = {"alpha": "2026-12-20", "beta": "2026-12-22", "gamma": "2026-12-22", "exp": "2026-12-22"}
ADDRESS = "maintainer@example.org"
EXPERIMENT = "Experiment, not the reference recipe. A synthetic variant."
TITLE = {"zh": "例", "en": "Example"}


def clip(code: str, n: int) -> str:
    return f"synclip-{PREFIX[code]}{n:04d}"


def video(code: str, n: int) -> str:
    return f"synvideo-{PREFIX[code]}-{n}"


def wrong(k: int) -> str:
    return "雪" * k + REF[k:]


def write_dataset(path: Path) -> Path:
    for code in PREFIX:
        folder = path / code
        (folder / "audio").mkdir(parents=True)
        lines = []
        for n in range(EPISODES):
            record = {
                "id": clip(code, n),
                "file_name": f"audio/{clip(code, n)}.flac",
                "text": EN if code == "en" else REF,
                "text_raw": EN if code == "en" else REF,
                "language": code,
                "reference_type": "mandarin_rendering" if code in ("nan-TW", "hak-TW") else "verbatim",
                "source_video_id": video(code, n),
                "duration": 600.0,
                "start": 12.0,
                "programme": SECOND if code == "en" and n % 3 == 2 else PROGRAMME,
                "channel": "Second Channel" if code == "en" and n % 3 == 2 else CHANNEL,
                "publish_date": f"2026-{n + 3:02d}-1{n}",
                "episode": f"Synthetic episode title {n}",
                "rights_holder": "另一權利人 (Other Holder)"
                if code == "hak-TW"
                else "合成權利人 (Synthetic Holder, SH)",
            }
            (folder / record["file_name"]).write_bytes(b"fLaC")
            lines.append(json.dumps(record, ensure_ascii=False))
        (folder / "metadata.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


PREDICTIONS = {
    "alpha": {"zh-TW": lambda n: REF, "nan-TW": lambda n: wrong(3), "hak-TW": lambda n: REF, "en": lambda n: EN},
    "beta": {
        "zh-TW": lambda n: wrong(1),
        "nan-TW": lambda n: wrong(4),
        "hak-TW": lambda n: wrong(2),
        "en": lambda n: EN,
    },
    "gamma": {"zh-TW": lambda n: wrong(7) if n == 0 else REF, "nan-TW": lambda n: REF, "en": lambda n: EN},
    "exp": {"zh-TW": lambda n: REF},
}
ACCESS = {"alpha": "open-weights", "beta": "api", "gamma": "open-weights", "exp": "open-weights"}
CLAIMS = {
    "alpha": {"zh-TW": "supported", "nan-TW": "supported", "hak-TW": "experimental", "en": "supported"},
    "beta": {"zh-TW": "supported", "nan-TW": "supported", "hak-TW": "supported", "en": "supported"},
    "gamma": {"zh-TW": "supported", "nan-TW": "unsupported", "en": "supported"},
    "exp": {"zh-TW": "supported"},
}


# Release date, revision date and source page: valid for alpha; a month and a bad link for beta; for gamma, no
# release date but the weights' date.
PROVENANCE = {
    "alpha": [
        "[provenance]",
        'released = "2024-05-01"',
        'revision_date = "2024-06-01T20:00:00Z"',
        'source_url = "https://example.org/alpha"',
    ],
    "beta": ["[provenance]", 'released = "2024-03"', 'source_url = "https://example.org/beta"'],
    "gamma": [
        "[provenance]",
        'released = "unknown"',
        'revision_date = "2024-01-02T20:00:00Z"',  # 2024-01-03 in UTC+8
        'source_url = "http://example.org/gamma"',
    ],
}
# A registry basis may use any word; the page's own text never calls a model contaminated.
GAMMA_BASIS = "Trained on web-scale audio; possible contamination with broadcasts of this kind."


def write_registry(path: Path) -> Path:
    path.mkdir()
    for name, claims in CLAIMS.items():
        lines = [f'name = "{name}"', f'model_id = "org/{name}"', f'access = "{ACCESS[name]}"']
        lines.append(f"caveats = [{json.dumps(EXPERIMENT)}]" if name == "exp" else "caveats = []")
        for code, support in claims.items():
            lines += [f"[languages.{code}]", f'support = "{support}"', f'model_language = "{code[:2]}"']
        lines += PROVENANCE.get(name, [])
        if name == "gamma":
            lines += ["[contamination]", 'flag = "possible"', f"basis = {json.dumps(GAMMA_BASIS)}"]
        (path / f"{name}.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    root = tmp_path_factory.mktemp("announce")
    data = write_dataset(root / "data")
    registry = write_registry(root / "models")
    results = []
    for name, languages in PREDICTIONS.items():
        run = root / f"run-{name}"
        run.mkdir()
        lines = [
            json.dumps({"id": clip(code, n), "text": text(n)}, ensure_ascii=False)
            for code, text in languages.items()
            for n in range(EPISODES)
        ]
        (run / "predictions.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        run_json = {"engine": name, "model_id": f"org/{name}", "model_revision": "r1", "access": ACCESS[name]}
        run_json["date"] = RUN_DATES[name]
        (run / "run.json").write_text(json.dumps({**run_json, "uses_language_hint": True}), encoding="utf-8")
        out = root / f"scored-{name}"
        assert main(["score", str(run), "--dataset", str(data), "-o", str(out)]) == 0
        results.append(out)
    return {"root": root, "data": data, "registry": registry, "results": results}


COPY = """
[page]
kicker = { zh = "合成評測", en = "Synthetic benchmark" }
tags = [{ zh = "{generated}", en = "{generated}" }]
title = { zh = "標題一，標題二", en = "First clause, second clause" }
deck = { zh = "{models} 個模型。", en = "{models} models." }
nav = [{ href = "#table", zh = "表", en = "Table" }]
standing_note = { zh = "常設註記甲。", en = "Standing note one." }
rendering_note = { zh = "常設註記乙。", en = "Standing note two." }
about = { zh = "關於本頁。", en = "About this page." }

[languages.zh-TW]
name = { zh = "華語", en = "Mandarin" }
[languages.en]
name = { zh = "英語", en = "English" }
[languages.nan-TW]
name = { zh = "台語", en = "Taigi" }
[languages.hak-TW]
name = { zh = "客語", en = "Hakka" }

[models.alpha]
label = "Alpha Model"
maker = "Maker A"
[models.beta]
label = "Beta Model"
maker = { zh = "乙方", en = "Maker B" }
[models.gamma]
label = "Gamma Model"
[models.exp]
label = { zh = "甲模型 · 變體", en = "Alpha Model · variant" }

[footnotes.tied]
zh = "分不出高下的定義。"
en = "What cannot be told apart means."

[[block]]
type = "stats"
id = "headline"
languages = ["zh-TW", "en", "nan-TW", "hak-TW"]
label = { zh = "最低 {metric}", en = "Lowest {metric}" }
group = { zh = "領先群 {count} 個", en = "Leading group of {count}" }
single = { zh = "明顯較低", en = "Clearly lower" }
short = { zh = "{model}，另有 {rest} 個分不出", en = "{model} and {rest} more" }
short_single = { zh = "{model}，只有它", en = "{model}, alone" }
footnote = "tied"

[[block]]
type = "sources"
title = { zh = "測了什麼", en = "What was tested" }
languages = ["zh-TW", "en", "nan-TW", "hak-TW"]
note = { zh = "字幕未經人工校對。模型於 {run_dates} 執行。", en = "Captions not checked. Run on {run_dates}." }
short.zh = "**測了什麼：**{episodes total} 集，{published_months total} 上架；來源是{channels total}。"
short.en = "**Tested:** {episodes total} episodes, uploaded {published_months total}; from {channels total}."
more = { zh = "各語言", en = "By language" }

[[block]]
type = "prose"
id = "claim"
text.zh = "最低是 {name @best zh-TW}，{rate @best zh-TW}。[^tied]"
text.en = "The lowest is {name @best zh-TW} at {rate @best zh-TW}.[^tied]"
checks = ["lowest alpha @claimed zh-TW", "level alpha gamma zh-TW"]

[[block]]
type = "chart"
chart = "matrix"
id = "fig-all"
languages = ["zh-TW", "en", "nan-TW", "hak-TW"]
title = { zh = "四種語言", en = "Four languages" }
caption = { zh = "順序不是排名。", en = "The order is not a ranking." }

[[block]]
type = "chart"
chart = "bars"
id = "fig-zh"
language = "zh-TW"
unclaimed = "plot"
title = { zh = "華語 CER", en = "Mandarin CER" }

[[block]]
type = "chart"
chart = "bars"
id = "fig-nan"
language = "nan-TW"
unclaimed = "plot"
title = { zh = "台語 CER", en = "Taigi CER" }

[[block]]
type = "table"
id = "table"
speed_note = { zh = "沒有速度資料。", en = "No speed data." }
experiments_title = { zh = "實驗設定", en = "Experiments" }
experiments_note = { zh = "變體的說明。", en = "What the variant is." }
mismatch_note = { zh = "{mismatched} 個模型另列。", en = "{mismatched} listed apart." }

[[block]]
type = "footnotes"
title = { zh = "註", en = "Notes" }
"""


def write_copy(path: Path, extra: str = "", text: str = COPY) -> Path:
    path.write_text(text + extra, encoding="utf-8")
    return path


def write_copy_text(text: str) -> Path:
    import tempfile

    return write_copy(Path(tempfile.mkdtemp()) / "copy.toml", text=text)


def build(world, copy: Path | None, **options):
    return build_announcement(
        world["results"], world["data"], copy=copy, registry=world["registry"], label="synthetic", **options
    )


@pytest.fixture(scope="module")
def page(world, tmp_path_factory):
    copy = write_copy(tmp_path_factory.mktemp("copy") / "copy.toml")
    return build(world, copy, explorer_href="data.html")


@pytest.fixture(scope="module")
def board(world, tmp_path_factory):
    copy = load_copy(write_copy(tmp_path_factory.mktemp("copy") / "copy.toml"), set(CLAIMS))
    models = read_registry(world["registry"])
    payload = build_payload(
        load_runs(world["results"]),
        read_segments(world["data"]),
        models,
        {},
        Path("."),
        label="synthetic",
        mode="shareable",
    )
    hours = {code: EPISODES * 600.0 for code in PREFIX}
    return make_board(payload, _registry_extras(world["registry"]), copy, hours, {}, _videos(world["data"]))


# Facts ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fact", "zh", "en"),
    [
        ("rate alpha zh-TW", "0.0%", None),
        ("rate @best zh-TW", "0.0%", None),
        ("rate beta zh-TW", "8.3%", None),
        ("rate gamma zh-TW", "9.7%", None),
        ("per100 beta zh-TW", "8", None),
        ("ci beta zh-TW", "8.3–8.3%", None),
        ("diff gamma beta zh-TW", "1.4", None),
        ("diff_ci alpha beta zh-TW", "−8.3\u00a0到\u00a0−8.3", "−8.3\u00a0to\u00a0−8.3"),  # never broken
        ("diff_ci beta alpha zh-TW", "+8.3\u00a0到\u00a0+8.3", "+8.3\u00a0to\u00a0+8.3"),
        ("name alpha", "Alpha Model", None),
        ("name @best nan-TW", "Alpha Model", None),
        ("names @claimed zh-TW", "Alpha Model、Beta Model 與 Gamma Model", "Alpha Model, Beta Model and Gamma Model"),
        ("names @level zh-TW", "Gamma Model", None),
        ("names @api zh-TW", "Beta Model", None),
        ("names @open zh-TW", "Alpha Model 與 Gamma Model", "Alpha Model and Gamma Model"),
        ("names @unclaimed nan-TW", "Gamma Model", None),
        ("min @claimed zh-TW", "0.0%", None),
        ("max @claimed zh-TW", "9.7%", None),
        ("range @claimed zh-TW", "0.0–9.7%", None),
        ("spread @claimed zh-TW", "9.7", None),
        ("lead @claimed zh-TW", "8.3", None),
        ("nth @claimed zh-TW 2", "8.3%", None),
        ("count @all zh-TW", "3", None),
        ("count @all nan-TW", "3", None),
        ("count @claimed nan-TW", "2", None),
        ("count_within @claimed zh-TW 9", "2", None),
        ("count_above @claimed zh-TW 9%", "1", None),
        ("count_below @claimed zh-TW 9%", "2", None),
        ("clips zh-TW", "6", None),
        ("clips total", "24", None),
        ("episodes total", "24", None),
        ("hours zh-TW", "1.0", None),
        ("hours total", "4.0", None),
        ("models", "3", None),
        ("experiments", "1", None),
        ("count_experimental", "1", None),  # alpha's Hakka
        ("label", "synthetic", None),
    ],
)
def test_every_fact_renders_its_number(board, fact, zh, en):
    value = board.fact(fact)
    assert (value.zh, value.en) == (zh, en or zh)


def test_the_normaliser_fact_is_the_payloads(board):
    assert board.fact("normaliser").zh.startswith("twasr-norm-")


@pytest.mark.parametrize(
    ("fact", "problem"),
    [
        ("rate nobody zh-TW", "unknown run"),
        ("rate gamma hak-TW", "no score in hak-TW"),
        ("nth @claimed zh-TW 9", "not 9"),
        ("lead @api zh-TW", "one run"),
    ],
)
def test_a_fact_the_runs_cannot_give_is_an_error(board, fact, problem):
    with pytest.raises(FactError, match=problem):
        board.fact(fact)


# Checks ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("check", "holds"),
    [
        ("level alpha gamma zh-TW", True),
        ("level alpha beta zh-TW", False),
        ("separable alpha beta zh-TW", True),
        ("separable alpha gamma zh-TW", False),
        ("lower alpha beta zh-TW", True),
        ("lower beta alpha zh-TW", False),
        ("lower alpha gamma zh-TW", False),
        ("lowest alpha @claimed zh-TW", True),
        ("lowest gamma @all nan-TW", True),
        ("lowest gamma @claimed nan-TW", False),
        ("lowest beta @api zh-TW", True),
        ("above beta zh-TW 8%", True),
        ("above beta zh-TW 9%", False),
        ("below beta zh-TW 9%", True),
        ("below beta zh-TW 8%", False),
        ("claims alpha hak-TW", True),
        ("claims gamma nan-TW", False),
        ("unclaimed gamma nan-TW", True),
        ("unclaimed alpha zh-TW", False),
        ("experimental alpha hak-TW", True),
        ("experimental alpha zh-TW", False),
        ("level_best @open @api zh-TW", False),
        ("level_best @open @claimed zh-TW", True),
        ("spread @claimed zh-TW < 10", True),
        ("spread @claimed zh-TW >= 10", False),
        ("count_above @claimed zh-TW 9% == 1", True),
        ("lead @claimed zh-TW > 8", True),
        ("rate beta zh-TW <= rate gamma zh-TW", True),
        ("rate gamma zh-TW < rate beta zh-TW", False),
        ("spread @claimed nan-TW >= spread @claimed zh-TW", False),
    ],
)
def test_each_check_holds_or_fails_as_it_should(board, check, holds):
    assert board.check(check) is holds


def test_the_leading_group_skips_a_separable_run_between_its_members(board):
    assert [entry.name for entry in board.leading("zh-TW")] == ["alpha", "gamma"]
    assert [entry.name for entry in board.members("@claimed", "zh-TW")] == ["alpha", "beta", "gamma"]


def test_a_failing_check_stops_the_build_and_names_its_block(world, tmp_path):
    copy = write_copy(
        tmp_path / "copy.toml", text=COPY.replace("level alpha gamma zh-TW", "separable alpha gamma zh-TW")
    )
    with pytest.raises(ContractError, match=r"block 'claim'.*check failed: separable alpha gamma zh-TW"):
        build(world, copy)


def test_the_cli_writes_the_page_and_exits_non_zero_on_a_failed_check(world, tmp_path, capsys):
    good, bad = tmp_path / "good.toml", tmp_path / "bad.toml"
    write_copy(good)
    write_copy(bad, text=COPY.replace("lowest alpha @claimed zh-TW", "lowest beta @claimed zh-TW"))
    common = [*map(str, world["results"]), "--dataset", str(world["data"]), "--registry", str(world["registry"])]
    out = tmp_path / "site" / "index.html"
    assert main(["announce", *common, "--copy", str(good), "-o", str(out)]) == 0
    assert out.is_file() and f": {out}" in capsys.readouterr().out
    failed = tmp_path / "failed.html"
    assert main(["announce", *common, "--copy", str(bad), "-o", str(failed)]) != 0
    assert not failed.exists()
    assert "lowest beta @claimed zh-TW" in capsys.readouterr().err


# The copy file --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (("{rate @best zh-TW}", "{rate_of @best zh-TW}"), "rate_of"),
        (("{name @best zh-TW}", "{name nobody}"), "nobody"),
        (('type = "prose"', 'type = "poem"'), "unknown block type 'poem'"),
        (('。[^tied]"', '。[^missing]"'), "unknown footnote 'missing'"),
        (('chart = "bars"\nid = "fig-nan"', 'chart = "pie"\nid = "fig-nan"'), "unknown chart 'pie'"),
        (('"level alpha gamma zh-TW"', '"level alpha zh-TW"'), "level"),
        (('id = "claim"', 'id = "en"'), "reserved"),
        (('maker = "Maker A"', "maker = 3"), "maker is a string"),
        (('id = "fig-nan"', 'id = "fig-nan"\nsort = "nan-TW"'), "sort is for a matrix chart"),
        (('id = "fig-all"', 'id = "fig-all"\nsort = "xx"'), "sort is for a matrix chart"),
    ],
)
def test_the_copy_file_is_linted_before_any_data_is_read(tmp_path, change, problem):
    copy = write_copy(tmp_path / "copy.toml", text=COPY.replace(*change))
    with pytest.raises(ContractError, match=re.escape(problem)):
        load_copy(copy, set(CLAIMS))


def test_an_unreferenced_footnote_is_a_warning(tmp_path):
    copy = write_copy(tmp_path / "copy.toml", '\n[footnotes.spare]\nzh = "多餘。"\nen = "Spare."\n')
    assert load_copy(copy, set(CLAIMS)).warnings == ("footnote 'spare' is never referenced",)


def test_an_example_naming_a_real_clip_is_refused(tmp_path):
    block = """
[[block]]
type = "example"
language = "zh-TW"
reference_type = "verbatim"
title = { zh = "例", en = "Example" }
reference = "天天大雨"
clip = "anything"
[[block.output]]
label = { zh = "甲", en = "A" }
text = "天天大雪"
"""
    with pytest.raises(ContractError, match="Real clips are for the gated build only"):
        load_copy(write_copy(tmp_path / "copy.toml", block), set(CLAIMS))


def test_the_committed_preview_copy_parses_and_names_only_registered_runs():
    names = {path.stem for path in Path(REGISTRY).glob("*.toml")}
    copy = load_copy(Path("docs/announce/preview.toml"), names)
    assert copy.blocks and set(copy.models) <= names


# What the page shows --------------------------------------------------------------------------


def section(html: str, block_id: str) -> str:
    """The HTML of one figure or block, by its id."""
    start = html.index(f'id="{block_id}"')
    return html[start : html.index("</figure>", start)]


def test_experiments_are_only_in_the_tables_second_block(page):
    html = page.html
    experiments = re.search(r'<tbody role="rowgroup" class="experiments">(.*?)</tbody>', html, re.S)[1]
    assert "Alpha Model · variant" in experiments
    outside = html.replace(experiments, "")
    assert "Alpha Model · variant" not in outside


def test_an_unclaimed_run_is_tagged_in_bars_and_never_leads(page, board):
    assert "gamma" not in [entry.name for entry in board.leading("nan-TW")]
    figure = section(page.html, "fig-nan")
    rows = re.findall(r'<div class="bar-row ([^"]*)" data-run="[^"]+">(.*?)<div class="vals">', figure, re.S)
    (gamma,) = [classes for classes, row in rows if "Gamma Model" in row]
    assert "is-unclaimed" in gamma and "is-lead" not in gamma
    (row,) = [row for _, row in rows if "Gamma Model" in row]
    assert "tag-unclaimed" in row
    assert figure.index('class="divider"') < figure.index("Gamma Model")
    # In the table its Taigi cell, the lowest number in the column, is marked unclaimed and not emphasised.
    table_row = re.search(
        r'<th scope="row" role="rowheader" class="model"><span class="name">Gamma Model.*?</tr>', page.html
    )[0]
    (nan_cell,) = [cell for cell in re.findall(r"<td [^>]*>", table_row) if "is-unclaimed" in cell]
    assert 'data-v="0.0000"' in nan_cell and "is-lead" not in nan_cell


def test_the_leading_group_is_drawn_where_its_members_fall(page):
    figure = section(page.html, "fig-zh")
    order = re.findall(
        r'<div class="bar-row ([^"]*)" data-run="[^"]+">.*?<span class="name nb"><a [^>]*>([^<]+)</a></span>',
        figure,
        re.S,
    )
    assert [(name, "is-lead" in classes) for classes, name in order] == [
        ("Alpha Model", True),
        ("Beta Model", False),
        ("Gamma Model", True),
    ]


def test_a_maker_named_in_both_languages_is_shown_in_each(page):
    assert '<span class="l-zh">乙方</span><span class="l-en" lang="en">Maker B</span>' in section(page.html, "fig-zh")
    assert ">Maker A<" in section(page.html, "fig-zh")


def test_a_run_the_copy_file_does_not_name_is_shown_by_its_run_name_and_reported(world, tmp_path, page):
    start = COPY.index("[models.gamma]")
    unnamed = COPY[:start] + COPY[COPY.index("[models.exp]") :]
    built = build(world, write_copy(tmp_path / "copy.toml", text=unnamed))
    assert "gamma: no [models] entry in the copy file, so it is shown by its run name" in built.warnings
    assert 'data-run="gamma"' in built.html and "Gamma Model" not in built.html
    assert not [warning for warning in page.warnings if "no [models] entry" in warning]
    # A copy file that names no model at all is the generic one: every run goes by its run name, and nothing is said.
    assert not [warning for warning in build(world, None).warnings if "no [models] entry" in warning]


def test_the_standing_notes_print_under_every_chart_and_the_table(page):
    html = page.html
    for block_id in ("fig-zh", "fig-nan"):
        assert "常設註記甲。" in section(html, block_id)
    assert "常設註記乙。" in section(html, "fig-nan")
    table = html[html.index('class="scores"') :]
    assert "常設註記甲。" in table


def test_the_page_holds_no_clip_text_path_or_external_request(page, world):
    html = page.html
    for code in PREFIX:
        for n in range(EPISODES):
            assert clip(code, n) not in html and video(code, n) not in html
    for text in (REF, EN, wrong(1), wrong(3), "Synthetic episode title"):
        assert text not in html
    # Programme and channel names are public metadata, printed once, in the block that says what was tested.
    outside = html.replace(sources_block(html), "")
    for name in (PROGRAMME, CHANNEL, SECOND):
        assert name in sources_block(html) and name not in outside
    assert str(world["root"]) not in html and "/tmp" not in html
    # An outside URL appears only as a link someone has to click: never in src, url(), @import or fetch.
    # A base64 data URI (the inlined favicon) is no request, and its alphabet holds "//": it is left out here.
    inline = re.sub(r'="data:[a-z+/]+;base64,[A-Za-z0-9+/=]+"', '=""', html)
    for found in re.finditer(r"(https?:)?//[A-Za-z0-9]", inline):
        assert inline[: found.start()].endswith('href="'), inline[found.start() - 40 : found.end() + 20]
    assert not re.search(r"""\ssrc\s*=|@import|url\(\s*['"]?[a-z]+:|fetch\(|XMLHttpRequest""", html)
    assert "Content-Security-Policy" in html and "default-src 'none'" in html


def test_the_renderer_refuses_a_payload_that_could_hold_transcripts(board, tmp_path):
    copy = load_copy(write_copy(tmp_path / "copy.toml"), set(CLAIMS))
    for payload in ({"mode": "private"}, {"mode": "shareable", "clips": {}}):
        with pytest.raises(ContractError, match="only a shareable payload"):
            render(payload, board, copy, Options(None, False, False))


def test_the_generic_page_builds_without_a_copy_file(world, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    common = [*map(str, world["results"]), "--dataset", str(world["data"]), "--registry", str(world["registry"])]
    assert main(["announce", *common, "--label", "My runs", "-o", "out.html"]) == 0
    assert "the generic copy" in capsys.readouterr().out
    html = (tmp_path / "out.html").read_text(encoding="utf-8")
    assert "My runs" in html and "Alpha Model" not in html and "alpha" in html


def test_draft_marks_the_page_and_speed_adds_a_column(world, tmp_path):
    speed = tmp_path / "speed.public.json"
    record = {
        "format": "twasr-speed-1",
        "run": {"engine": "alpha"},
        "rtfx": 123.4,
        "setup": {"batch_size": 8, "device": "gpu"},
    }
    speed.write_text(json.dumps(record), encoding="utf-8")
    page = build(world, write_copy(tmp_path / "copy.toml"), draft=True, speed=[speed])
    assert "Draft: layout and content unfinished" in page.html
    assert ">123.4<" in page.html


# The example ----------------------------------------------------------------------------------


def test_an_illustration_counts_what_the_scorer_counts_and_marks_each_edit():
    reference, output = "天天大雨今天", "天天小雨天啊啊"
    model = illustration(
        "zh-TW", "verbatim", reference, [({"zh": "甲", "en": "A"}, output)], title={"zh": "例", "en": "Example"}
    )
    (row,) = score([Utterance("x", "zh-TW", reference, output, "illustration", "verbatim")]).utterances
    s, d, i, n = counts(model.outputs[0])
    expected = [token.op for token in row.alignment]
    assert (s, d, i) == (expected.count("substitution"), expected.count("deletion"), expected.count("insertion"))
    assert (s, d, i, n) == (row.substitutions, row.deletions, row.insertions, row.reference_length)
    html = render_example(model)
    assert html.count('class="op op-s"') == s + 1  # one more in the legend
    assert html.count('class="op op-i"') == i + 1 if i else html.count('class="op op-i"') == 0
    assert f"CER {(s + d + i) / n * 100:.1f}%" in html
    assert "示意，不是評測資料" in html and "<audio" not in html


def test_an_illustration_that_does_not_map_onto_the_scored_tokens_is_an_error():
    with pytest.raises(ExampleError):
        illustration("en", "verbatim", "I do not know", [({"zh": "甲", "en": "A"}, "I don't know")], title=TITLE)


def test_a_clip_shaped_example_renders_its_audio():
    output = Output({"zh": "甲", "en": "A"}, (Op("=", "天", "天"), Op("S", "雨", "雪")))
    model = ExampleModel(
        {"zh": "例", "en": "Example"}, "zh-TW", "天雨", (output,), audio="clip.flac", illustration=False
    )
    html = render_example(model)
    assert '<audio controls preload="none" src="clip.flac">' in html
    assert "節目片段" in html and "示意" not in html


# Training data and provenance -----------------------------------------------------------------


def table_rows(html: str) -> dict[str, str]:
    """Each table row by the model's English label."""
    rows = re.findall(
        r'<tr role="row" data-run="[^"]+"><th scope="row" role="rowheader" class="model">.*?</tr>', html, re.S
    )
    labels = {}
    for row in rows:
        text = re.search(r'<span class="name">(.*?)</span><span class="sub">', row)[1]
        english = re.search(r'<span class="l-en" lang="en">(.*?)</span>', text)
        labels[re.sub(r"<[^>]+>", "", english[1] if english else text)] = row
    return labels


def test_every_row_says_what_is_known_of_its_training_data_in_the_same_words(page):
    rows = table_rows(page.html)
    assert set(rows) == {"Alpha Model", "Beta Model", "Gamma Model", "Alpha Model · variant"}
    for label, row in rows.items():
        (cell,) = re.findall(r'<td role="cell" class="training"[^>]*>(.*?)</td>', row)
        assert cell == ('<span class="l-zh">未公開（網路影音）</span>' if label == "Gamma Model" else "—")[:0] + cell
        assert ("未公開（網路影音）" in cell) == (label == "Gamma Model")
        assert (cell == "—") == (label != "Gamma Model")
    details = re.search(r'<details class="note bases">(.*?)</details>', page.html, re.S)[1]
    assert f'<span class="basis" lang="en">{GAMMA_BASIS}</span>' in details
    assert "‡" not in page.html


def test_the_page_never_calls_a_model_contaminated_outside_a_quoted_basis(page):
    outside = re.sub(r'<span class="basis" lang="en">.*?</span>', "", page.html)
    assert "contaminat" not in outside.lower() and "污染" not in outside


def test_release_dates_and_source_links_come_from_the_registry(page):
    rows = table_rows(page.html)
    assert '<a href="https://example.org/alpha" rel="noopener noreferrer">Alpha Model</a>' in rows["Alpha Model"]
    assert (
        '<td role="cell" class="num date" data-v="20240501" data-zh="發布日期" data-en="Released">'
        "<span>2024-05-01</span></td>" in rows["Alpha Model"]
    )
    assert (
        '<td role="cell" class="num date" data-v="20240300" data-zh="發布日期" data-en="Released">'
        "<span>2024-03</span></td>" in rows["Beta Model"]
    )  # a month, as given
    assert '<a href="https://example.org/beta"' in rows["Beta Model"]
    # No release date but the weights' date: labelled, so it is never read as a release; nothing at all: —.
    weights = '<span class="l-zh">權重</span><span class="l-en" lang="en">weights</span>'
    assert (
        '<td role="cell" class="num date" data-v="20240103" data-zh="發布日期" data-en="Released">'
        f"<span>{weights} 2024-01-03</span></td>" in rows["Gamma Model"]
    )
    assert (
        '<td role="cell" class="num date" data-v="" data-zh="發布日期" data-en="Released">—</td>'
        in rows["Alpha Model · variant"]
    )
    assert "發布日期：模型公開發布的日期。" in page.html.split('class="table-notes"')[1]  # what "weights" means
    for label in ("Gamma Model", "Alpha Model · variant"):
        assert "<a " not in rows[label]
    assert any(w.startswith("gamma: provenance source_url 'http://example.org/gamma'") for w in page.warnings)
    assert 'href="http' not in section(page.html, "fig-zh")  # chart rows link only to the matrix, not out


@pytest.mark.parametrize(
    ("table", "known", "problem"),
    [
        (
            {"released": "2026-03-15", "revision_date": "2026-12-07T16:10:27Z", "source_url": "https://h.co/m"},
            {"released": "2026-03-15", "revision_date": "2026-12-08", "source_url": "https://h.co/m"},
            None,
        ),
        (  # an API: a month only, no revision date
            {"released": "2026-03", "source_url": "https://v.co/api"},
            {"released": "2026-03", "source_url": "https://v.co/api"},
            None,
        ),
        ({"released": "unknown", "revision_date": "unknown"}, {}, None),
        (None, {}, None),
        ({"released": "2026-13-01"}, {}, "released '2026-13-01'"),
        ({"released": "March 2026"}, {}, "released 'March 2026'"),
        ({"revision_date": "2026-12-07"}, {}, "revision_date '2026-12-07' is not a UTC timestamp"),
        ({"source_url": "http://h.co/m"}, {}, "source_url 'http://h.co/m'"),
        ({"source_url": "javascript:alert(1)"}, {}, "source_url"),
    ],
)
def test_provenance_reads_full_dates_months_and_unknown_and_drops_what_does_not_parse(table, known, problem):
    values, problems = provenance({}, {"provenance": table} if table is not None else {})
    assert values == {"released": None, "released_about": None, "revision_date": None, "source_url": None, **known}
    if problem:
        assert any(problem in found for found in problems)
    else:
        assert problems == []


def test_provenance_in_the_payload_wins_over_the_registry_file():
    run = {"provenance": {"released": "2025-01-02"}}
    values, _ = provenance(run, {"provenance": {"released": "2020-01-01"}})
    assert values["released"] == "2025-01-02"
    assert provenance({"provenance": None}, {"provenance": {"released": "2020-01-01"}})[0]["released"] is None


# Episode ratios -------------------------------------------------------------------------------


def ratio_board(published=None) -> Board:
    """Three episodes, four runs and an experiment, with the error counts of each episode out of 10."""

    def entry(index, name, claim, counts, experiment=False, revision=None):
        episodes = {f"ep{n}": (errors, 10) for n, errors in enumerate(counts, 1)}
        score = Score(sum(counts) / 30, None, "cer", claim, None, None, None)
        return Entry(
            index,
            name,
            name,
            None,
            None,
            "open-weights",
            experiment,
            None,
            {"zh-TW": score},
            episodes={"zh-TW": episodes},
            revision_date=revision,
        )

    entries = (
        entry(0, "a", "supported", (2, 3, 1), revision="2026-12-15"),
        entry(1, "b", "supported", (4, 6, 4)),
        entry(2, "c", "unsupported", (6, 2, 2)),
        entry(3, "d", "supported", (8, 6, 2)),
        entry(4, "x", "supported", (0, 0, 0), experiment=True),
    )
    dates = published or {"ep1": "2026-11-01", "ep2": "2026-12-10", "ep3": "2026-12-20"}
    return Board(entries, {}, {}, "norm", "2026-12-26", None, published={"zh-TW": dates})


@pytest.mark.parametrize(
    ("fact", "text"),
    [
        # a against the median of b, c and d (unclaimed c counts, experiment x does not):
        # ep1 .2 / median(.4, .6, .8) = 0.33, ep2 .3 / median(.6, .2, .6) = 0.50, ep3 .1 / median(.4, .2, .2) = 0.50
        ("episode_ratio a zh-TW min", "0.33"),
        ("episode_ratio a zh-TW max", "0.50"),
        ("episode_ratio a zh-TW median", "0.50"),
        ("episode_ratio a zh-TW after 2026-12-15", "0.50"),
        ("episode_ratio a zh-TW after revision", "0.50"),
        # several episodes after the date: their range
        ("episode_ratio a zh-TW after 2026-10-01", "0.33–0.50"),
        ("count_after_revision a zh-TW", "1"),
        ("others a zh-TW", "3"),
        ("episodes_after zh-TW 2026-12-01", "2"),
        ("revision_date a", "2026-12-15"),
    ],
)
def test_episode_ratios_compare_a_run_with_the_median_of_the_others_episode_by_episode(fact, text):
    assert ratio_board().fact(fact).zh == text


@pytest.mark.parametrize(
    ("fact", "problem"),
    [
        ("episode_ratio a zh-TW after 2026-12-25", "no zh-TW episode of a was published after 2026-12-25"),
        ("episode_ratio b zh-TW after revision", "b has no revision date"),
        ("revision_date b", "b has no revision date"),
    ],
)
def test_an_episode_ratio_after_a_date_needs_an_episode_and_a_date(fact, problem):
    with pytest.raises(FactError, match=problem):
        ratio_board().fact(fact)


def test_after_a_date_is_unknown_when_an_episode_has_no_date():
    board = ratio_board({"ep1": "2026-11-01", "ep2": None, "ep3": "2026-12-20"})
    with pytest.raises(FactError, match="no publication date"):
        board.fact("episodes_after zh-TW 2026-12-15")


@pytest.mark.parametrize(
    ("check", "holds"),
    [
        ("episode_ratio_below a zh-TW 0.6", True),
        ("episode_ratio_below a zh-TW 0.5", False),
        ("episode_ratio_above a zh-TW 0.3", True),
        ("episode_ratio_above a zh-TW 0.4", False),
        ("episodes_after zh-TW 2026-12-15 == 1", True),
        ("episode_ratio a zh-TW median < 0.6", True),
    ],
)
def test_episode_ratio_checks(check, holds):
    assert ratio_board().check(check) is holds


@pytest.mark.parametrize(
    "fact",
    ["episode_ratio a zh-TW after", "episode_ratio a zh-TW min 2026-01-01", "episodes_after zh-TW 2026-13-01"],
)
def test_episode_ratio_grammar_is_checked_without_data(fact):
    with pytest.raises(ValueError):
        parse_fact(fact)


# What readers misread ----------------------------------------------------------------------------


def test_a_printed_difference_is_the_difference_of_the_two_printed_rates():
    # 97.649% prints as 97.6% and 9.151% as 9.2%: the gap is 88.4 points, not the unrounded 88.5.
    assert gap(0.97649, 0.09151).zh == "88.4"
    assert gap(0.09151, 0.97649).num == 88.4
    assert rate_value(0.24249).num == 24.2


def test_no_fact_prints_one_hundred_minus_a_rate():
    with pytest.raises(ValueError, match="complement"):
        parse_fact("complement alpha zh-TW")


def test_a_leading_group_that_skips_a_run_says_so_under_the_chart_and_the_table(page, board):
    assert [entry.name for entry in board.skipped("zh-TW")] == ["beta"]
    figure = section(page.html, "fig-zh")
    assert "領先群不一定相連：Beta Model 的長條比領先群裡的 Gamma Model 短" in figure
    assert "Beta Model has a shorter bar than Gamma Model, which is in the group" in figure
    assert "領先群不一定相連" not in section(page.html, "fig-nan")
    assert "A leading group need not be contiguous" in page.html.split('class="table-notes"')[1]


def test_a_chart_explains_a_value_above_100_percent_and_an_experimental_tag():
    renderer = Renderer(SimpleNamespace(languages={}, blocks=(), page={}), None, Options())
    plain = Score(0.5, None, "cer", "supported", None, None, None)
    over = Score(1.912, None, "cer", "unsupported", None, None, None)
    trial = Score(0.4, None, "cer", "experimental", None, None, None)
    assert renderer.chart_notes([plain]) == ""
    assert "超過 100%：要改的字比字幕的字還多" in renderer.chart_notes([plain, over])
    assert "實驗性：" in renderer.chart_notes([trial]) and "超過 100%" not in renderer.chart_notes([trial])


def test_tiles_name_the_group_without_a_range_and_put_pills_under_the_number(page):
    tiles = page.html.split('<div class="tiles wide">')[1].split("</div></div>")[0]
    assert "–" not in tiles.split('class="t-group"')[1].split("</p>")[0]
    copy_problem = "{range}"
    with pytest.raises(ContractError, match="range"):
        load_copy(
            write_copy_text(COPY.replace("領先群 {count} 個", "領先群 {count} 個（" + copy_problem + "）")), set(CLAIMS)
        )


def test_a_tile_with_a_group_says_it_in_one_short_sentence_for_a_phone(page, board):
    tiles = page.html.split('<div class="tiles wide">')[1].split('<section class="sources')[0]
    tiles = re.sub(r'<span class="nb">(\d+)</span>', r"\1", tiles)
    shorts = re.findall(r'<p class="t-short">(.*?)</p>', tiles, re.S)
    codes = ("zh-TW", "en", "nan-TW", "hak-TW")
    grouped = [code for code in codes if len(board.leading(code)) > 1]
    assert 0 < len(grouped) < 4 and len(shorts) == 4 == tiles.count('class="t-who has-short"')
    for code, short in zip(codes, shorts, strict=True):
        best, rest = board.best(code), len(board.leading(code)) - 1
        assert best.labels.zh in short and best.labels.en in short
        if code in grouped:
            assert f"另有 {rest} 個分不出" in short and f"and {rest} more" in short
        else:  # the lowest stands alone
            assert "，只有它" in short and ", alone" in short and "另有" not in short


def test_a_tile_sentence_keeps_the_footnote_mark_on_the_name(world, board):
    single = next(code for code in ("zh-TW", "en", "nan-TW", "hak-TW") if len(board.leading(code)) == 1)
    best = board.best(single).name
    copy = COPY.replace(
        'footnote = "tied"\n', f'footnote = "tied"\nannotation = [{{ run = "{best}", footnote = "tied" }}]\n', 1
    )
    tiles = build(world, write_copy_text(copy)).html.split('<div class="tiles wide">')[1].split("<section")[0]
    sentence = next(short for short in re.findall(r'<p class="t-short">(.*?)</p>', tiles) if "只有它" in short)
    label = re.escape(board.best(single).labels.zh)
    assert re.search(label + r'(</span>)?\u2060<sup class="fn-ref">[^，]*?</sup>，只有它', sentence)


def test_a_label_in_both_languages_reaches_the_table_and_its_facts(page, board):
    assert (
        '<span class="l-zh">甲模型 · 變體</span><span class="l-en" lang="en">Alpha Model · variant</span>' in page.html
    )
    value = board.fact("name exp")
    assert (value.zh, value.en) == ("甲模型 · 變體", "Alpha Model · variant")
    notes = page.html.split('class="table-notes"')[1]
    assert notes.startswith('><p class="note experiments-note"><span class="l-zh">變體的說明。</span>')


def visible(html: str) -> str:
    """The page without its style sheet and script, where @media and the like live."""
    return re.sub(r"<(style|script)>.*?</\1>", "", html, flags=re.S)


def footer(html: str) -> str:
    return html[html.index('<footer class="foot">') : html.index("</footer>")]


def test_the_about_line_and_the_contact_address_are_in_the_footer(world, tmp_path):
    copy = write_copy(
        tmp_path / "copy.toml",
        text=COPY.replace(
            'about = { zh = "關於本頁。", en = "About this page." }',
            'about = { zh = "關於本頁。", en = "About this page." }\n'
            f'contact = {{ name = {{ zh = "維護者聯絡", en = "Maintainer contact" }}, email = "{ADDRESS}" }}',
        ),
    )
    html = build(world, copy).html
    contact = re.search(r'<span class="contact">.*?</span>', footer(html))[0]
    assert f'維護者聯絡：<a href="mailto:{ADDRESS}">{ADDRESS}</a>' in contact
    assert f'Maintainer contact: <a href="mailto:{ADDRESS}">{ADDRESS}</a>' in footer(html)
    assert '<p class="byline" id="maintainer"><span class="l-zh">關於本頁。<span class="contact">' in html
    assert '<span class="l-en" lang="en">About this page. <span class="contact">' in html
    # Only inside the contact elements, once per page language, as the link and its text.
    contacts = re.findall(r'<span class="contact">.*?</a></span>', html)
    assert len(contacts) == 2 and html.count(ADDRESS) == 4
    assert all(ADDRESS not in part for part in re.split(r'<span class="contact">.*?</a></span>', html))
    assert 'class="about"' not in html


def test_without_a_contact_the_page_holds_no_address(page, world, tmp_path, monkeypatch):
    assert "@" not in visible(page.html)
    assert '<p class="byline">' in footer(page.html) and "contact" not in footer(page.html)
    assert "@" not in visible(build(world, None).html)


@pytest.mark.parametrize(
    ("contact", "problem"),
    [
        ('{ name = { zh = "聯絡", en = "Contact" }, email = "not an address" }', "is not an email address"),
        ('{ email = "a@example.org" }', "must be { name"),
        ('"a@example.org"', "must be { name"),
    ],
)
def test_a_contact_must_name_itself_and_hold_one_address(tmp_path, contact, problem):
    text = COPY.replace('about = { zh = "關於本頁。", en = "About this page." }', f"contact = {contact}")
    with pytest.raises(ContractError, match=problem):
        load_copy(write_copy(tmp_path / "copy.toml", text=text), set(CLAIMS))


# What was tested ------------------------------------------------------------------------------------


def sources_block(html: str) -> str:
    start = html.index('<section class="sources')
    return html[start : html.index("</section>", start)]


def test_what_was_tested_has_a_row_per_language_from_the_data(page, board):
    block = sources_block(page.html).split('<div class="src-compact">')[0]
    rows = re.findall(r'<tr role="row"><th scope="row" role="rowheader" class="src-lang">(.*?)</tr>', block, re.S)
    assert len(rows) == 4
    assert [re.search(r'<span class="l-en" lang="en">(\w+)</span>', row)[1] for row in rows] == [
        "Mandarin",
        "English",
        "Taigi",
        "Hakka",
    ]
    english = rows[1]
    for code, row in zip(("zh-TW", "en", "nan-TW", "hak-TW"), rows, strict=True):
        clips, episodes, hours = board.data[code]
        assert f"{episodes}\u00a0集 · {clips}\u00a0段 · {hours:.1f}\u00a0小時" in row
        assert f"{episodes}\u00a0episodes · {clips}\u00a0clips · {hours:.1f}\u00a0h" in row
        assert board.fact(f"published_range {code}").zh in row
    # Programmes by clips, then their channels; the English row has two of each, each name kept whole.
    english = re.sub(r'<span class="nm">(.*?)</span>', r"\1", english)
    assert f"{PROGRAMME}、{SECOND}" in english and f"{PROGRAMME}, {SECOND}" in english
    assert f"{CHANNEL}、Second Channel" in english and "Channels: " in english and "Programmes: " in english
    assert f'<span class="nm">{SECOND}</span>' in rows[1]
    assert "Channel: " in rows[0] and "Programme: " in rows[0]
    assert "Run on 2026-12-20 to 2026-12-22." in block and "模型於 2026-12-20 至 2026-12-22 執行。" in block
    assert page.html.index('class="tiles') < page.html.index('class="sources') < page.html.index('id="fig-all"')


def test_the_phone_says_what_was_tested_in_one_sentence_and_keeps_the_rows_closed(page, board):
    block = sources_block(page.html)
    assert 'class="sources wide has-compact"' in block
    full, compact = block.split('<div class="src-full">')[1].split('<div class="src-compact">')
    sentence = re.search(r'<p class="src-short">(.*?)</p>', compact)[1]
    episodes, months, channels = (
        board.fact(fact) for fact in ("episodes total", "published_months total", "channels total")
    )
    assert f"{episodes.zh}</span> 集，{months.zh} 上架；來源是{channels.zh}。" in sentence
    assert f"uploaded {months.en}; from {channels.en}." in sentence and "<strong>" in sentence
    # The disclosure starts closed and holds the same rows the wide screen shows.
    assert '<details class="src-more"><summary>' in compact and "<details open" not in compact
    rows = re.findall(r'<tr role="row"><th scope="row".*?</tr>', full, re.S)
    assert len(rows) == 4 and rows == re.findall(r'<tr role="row"><th scope="row".*?</tr>', compact, re.S)
    assert "src-note" in full and "src-note" not in compact


def test_without_the_facts_a_phone_shows_the_rows(world):
    copy = COPY.replace("；來源是{channels total}。", "；{licenses @mismatch}。")
    page = build(world, write_copy_text(copy))
    assert 'class="sources wide has-compact"' not in page.html and 'class="src-compact"' not in page.html
    assert any("@mismatch is empty" in warning and "shows the rows" in warning for warning in page.warnings)


def test_the_phone_sentence_and_its_label_go_together(tmp_path):
    copy = write_copy(tmp_path / "copy.toml", text=COPY.replace('more = { zh = "各語言", en = "By language" }\n', ""))
    with pytest.raises(ContractError, match="short and more go together"):
        load_copy(copy, set(CLAIMS))


def test_months_and_channels_are_computed(board):
    assert board.fact("published_months total") == Value("2026-03 至 2026-08", "2026-03 to 2026-08")
    assert board.fact("published_months en") == Value("2026-03 至 2026-08", "2026-03 to 2026-08")
    assert board.fact("channels total") == Value(f"{CHANNEL} 與 Second Channel", f"{CHANNEL} and Second Channel")
    assert board.fact("channels zh-TW") == Value(CHANNEL, CHANNEL)


def test_months_and_channels_refuse_to_guess():
    entries = (Entry(0, "a", "A", None, None, "open-weights", False, None, {}, date="2026-12-20"),)
    board = Board(entries, {}, {"zh-TW": (1, 1, 0.1)}, "norm", "2026-12-26", None, published={"zh-TW": {"e": None}})
    with pytest.raises(FactError, match="some zh-TW episodes have no publication date"):
        board.fact("published_months total")
    with pytest.raises(FactError, match="names no channel for total"):
        board.fact("channels total")
    with pytest.raises(FactError, match="names no channel for zh-TW"):
        board.fact("channels zh-TW")


def test_published_range_and_run_dates_are_computed(board):
    assert board.fact("published_range zh-TW") == Value("2026-03-10 至 2026-08-15", "2026-03-10 to 2026-08-15")
    assert board.fact("run_dates") == Value("2026-12-20 至 2026-12-22", "2026-12-20 to 2026-12-22")


def test_run_dates_and_published_range_refuse_to_guess():
    entries = (
        Entry(0, "a", "A", None, None, "open-weights", False, None, {}, date="2026-12-20"),
        Entry(1, "b", "B", None, None, "open-weights", False, None, {}),
    )
    board = Board(entries, {}, {"zh-TW": (1, 1, 0.1)}, "norm", "2026-12-26", None, published={"zh-TW": {"e": None}})
    with pytest.raises(FactError, match="1 of 2 runs record no date"):
        board.fact("run_dates")
    with pytest.raises(FactError, match="some zh-TW episodes have no publication date"):
        board.fact("published_range zh-TW")
    one = Board(entries[:1], {}, {}, "norm", "2026-12-26", None)
    assert one.fact("run_dates") == Value("2026-12-20", "2026-12-20")


def test_on_a_phone_the_table_folds_behind_one_labelled_checkbox(page, board):
    block = page.html.split('<div class="table-block wide"')[1].split('<div class="table-notes">')[0]
    assert page.html.count('<table role="table" class="scores">') == 1  # one copy, only hidden
    fold = re.search(
        r'<input type="checkbox" class="fold-input" id="([^"]+)"><label class="fold-label" for="\1">', block
    )
    assert fold and block.index(fold[0]) < block.index('<div class="fold-body">') < block.index("<table")
    models = sum(not entry.experiment for entry in board.entries)
    assert f"展開完整分數表（{models} 個模型）" in block and f"Show the complete score table ({models} models)" in block
    assert f"收合完整分數表（{models} 個模型）" in block and f"Hide the complete score table ({models} models)" in block
    # The notes stay outside the fold, and print never folds.
    notes = page.html.split('<div class="table-block wide"')[1].split('<div class="table-notes">')[1]
    assert "fold-body" not in notes.split("</div></div>")[0]
    assert re.search(
        r"@media print \{[^}]*\.fold-label[^}]*\}\s*\.fold-body \{ display: block !important; \}", page.html
    )


def test_the_language_code_note_sits_above_the_table(page):
    table = page.html.split('<div class="table-block wide"')[1]
    assert table.index("每格最下方是送給模型的語言代碼") < table.index("<table")


# Runs trained on another kind of speech -----------------------------------------------------------


def apart_board(first="2026-10-01") -> Board:
    """a predates every episode; b was trained on read speech; x is an experiment."""

    def entry(index, name, counts, revision=None, mismatch=None, experiment=False):
        score = Score(sum(counts) / 20, None, "cer", "supported", None, None, None)
        episodes = {"ep1": (counts[0], 10), "ep2": (counts[1], 10)}
        return Entry(
            index,
            name,
            name,
            None,
            None,
            "open-weights",
            experiment,
            None,
            {"zh-TW": score},
            episodes={"zh-TW": episodes},
            revision_date=revision,
            mismatch=mismatch,
        )

    entries = (
        entry(0, "a", (3, 3), revision=first),
        entry(1, "b", (1, 1), revision="2026-01-01", mismatch="Read textbook speech."),
        entry(2, "c", (5, 6), revision="2026-11-15"),
        entry(3, "x", (0, 0), revision="2026-01-01", experiment=True),
    )
    return Board(
        entries, {}, {}, "norm", "2026-12-26", None, published={"zh-TW": {"ep1": "2026-11-01", "ep2": "2026-12-01"}}
    )


def test_a_run_trained_on_another_kind_of_speech_is_in_no_comparison():
    board = apart_board()
    for name in ("@all", "@claimed", "@open", "@level"):
        assert "b" not in [entry.name for entry in board.members(name, "zh-TW")]
    assert [entry.name for entry in board.members("@mismatch", "zh-TW")] == ["b"]
    assert board.fact("name @best zh-TW").en == "a"  # b's lower rate does not lead
    assert board.fact("mismatched").zh == "1"
    assert board.fact("models").zh == "3"  # still a model on the page
    assert int(board.fact("open_models").zh) + int(board.fact("api_models").zh) == 3  # and in one of the two counts
    assert board.fact("others a zh-TW").zh == "1"  # and not in the field a is compared with


def test_which_weights_predate_every_episode_is_computed_from_compared_runs_only():
    board = apart_board()
    assert board.fact("predates_all").en == "a"  # b and x predate too, but are not compared
    assert board.fact("count_predates_all").zh == "1"
    assert board.fact("count_after_revision c zh-TW").zh == "1"
    assert board.check("count_predates_all > 0")


def test_no_predating_run_is_an_error_for_the_names_and_zero_for_the_count():
    board = apart_board(first="2026-11-02")
    with pytest.raises(FactError, match="no run's weights predate every episode"):
        board.fact("predates_all")
    assert board.fact("count_predates_all").zh == "0"


def test_a_range_of_ratios_is_text_and_cannot_be_compared():
    board = apart_board()
    assert board.fact("episode_ratio a zh-TW after 2026-10-15").zh == "0.50–0.60"  # .3/.6 and .3/.5
    with pytest.raises(FactError, match="not a single number"):
        board.check("episode_ratio a zh-TW after 2026-10-15 < 2")


def test_the_table_lists_a_mismatched_run_apart_untinted_with_its_basis(world, tmp_path):
    import shutil

    registry = tmp_path / "models"
    shutil.copytree(world["registry"], registry)
    with (registry / "beta.toml").open("a", encoding="utf-8") as file:
        file.write('[domain_mismatch]\nbasis = "Fine-tuned on read textbook speech."\n')
    copy = write_copy(tmp_path / "copy.toml")
    html = build_announcement(world["results"], world["data"], copy=copy, registry=registry, label="synthetic").html
    apart = re.search(r'<tbody role="rowgroup" class="apart">(.*?)</tbody>', html, re.S)[1]
    assert "Beta Model" in apart and "is-lead" not in apart
    assert "訓練語音與本評測不同類" in apart and '<span class="nb">1</span> 個模型另列。' in apart
    main_rows = re.search(r'<tbody role="rowgroup" class="main">(.*?)</tbody>', html, re.S)[1]
    assert "Beta Model" not in main_rows
    for block in ("fig-zh", "fig-nan", "fig-all"):
        assert "Beta Model" not in section(html, block)
    assert 'id="m-beta"' not in html
    tiles = html[html.index('<div class="tiles') : html.index("</div></div>", html.index('<div class="tiles'))]
    assert "Beta Model" not in tiles
    assert html.index("另列的模型訓練了什麼語音") < html.index("Fine-tuned on read textbook speech.")


# The matrix -----------------------------------------------------------------------------------------


def matrix_rows(html: str) -> dict[str, str]:
    """Each matrix row's HTML by run name."""
    figure = section(html, "fig-all")
    return dict(re.findall(r'<details class="mx-row" id="m-([^"]+)"[^>]*>(.*?)</details>', figure, re.S))


def test_every_charted_run_has_one_row_named_in_text_and_nothing_else_does(page, board):
    rows = matrix_rows(page.html)
    charted = {entry.name for code in PREFIX for entry in board.members("@all", code)}
    assert set(rows) == charted == {"alpha", "beta", "gamma"}  # the experiment has no row
    ids = re.findall(r'id="(m-[^"]+)"', page.html)
    assert len(ids) == len(set(ids)) == 3
    for name, row in rows.items():
        summary = row[: row.index("</summary>")]
        label = board.entry(name).label_in("en")
        shown = re.search(r'<span class="name mx-name">(.*?)</span></span>', summary)[1]
        assert re.sub(r"<[^>]+>", "", shown) == label


def test_a_matrix_cell_says_unclaimed_in_words_and_only_the_leading_group_is_marked(page, board):
    rows = matrix_rows(page.html)
    for name, row in rows.items():
        summary = row[: row.index("</summary>")]
        cells = re.findall(r'<span class="mx-cell ([^"]+)"', summary)
        assert len(cells) == 4
        for code, cell in zip(["zh-TW", "en", "nan-TW", "hak-TW"], cells, strict=True):
            score = board.entry(name).scores.get(code)
            if score is None:
                assert cell == "is-missing"
            elif not score.claimed:
                assert cell == "is-unclaimed"
            else:
                lead = name in {entry.name for entry in board.leading(code)}
                assert cell == ("is-lead" if lead else "is-other")
    gamma = rows["gamma"][: rows["gamma"].index("</summary>")]
    (taigi,) = re.findall(r'<span class="mx-cell is-unclaimed".*?<span class="mx-tag">(.*?)</span></span>', gamma)
    assert "未宣稱" in taigi and "not claimed" in taigi
    assert "實驗性" in rows["alpha"][: rows["alpha"].index("</summary>")]  # alpha's Hakka is experimental


def test_the_details_repeat_the_tables_numbers_and_need_no_script(page, board):
    rows, table = matrix_rows(page.html), page.html[page.html.index('<table role="table"') :]
    number = r"(\d+\.\d)"
    for name, row in rows.items():
        detail = row[row.index('<div class="mx-langs">') : row.index('<dl class="mx-facts">')]
        shown = re.findall(rf"<b>{number}%</b>|{number}–{number}%", detail)
        tr = re.search(rf'<tr role="row" data-run="{name}">(.*?)</tr>', table, re.S)[1]
        cells = re.findall(r'<td role="cell" class="num score[^"]*"[^>]*>(.*?)</td>', tr)
        listed = [found for cell in cells for found in re.findall(rf"{number}%|{number}–{number}", cell)]
        assert [tuple(filter(None, item)) for item in shown] == [tuple(filter(None, item)) for item in listed]
        # every value is in the markup, read with script off
        for result in board.entry(name).scores.values():
            assert f'<b class="mx-v">{percent(result.rate)}</b>' in row


def test_bar_names_lead_to_the_matrix_row_and_every_view_of_a_run_carries_its_name(page):
    figure = section(page.html, "fig-zh")
    assert '<a class="to-row" href="#m-alpha" tabindex="-1">Alpha Model</a>' in figure
    assert 'id="fig-zh-alpha"' in figure  # the detail's link target
    assert '<a href="#fig-zh-alpha">' in matrix_rows(page.html)["alpha"]
    for run in ("alpha", "beta", "gamma"):
        assert f'<tr role="row" data-run="{run}">' in page.html
        assert f'data-run="{run}"' in figure
    # the sort control and the selection chip belong to the script; the HTML hides the one and lacks the other
    assert '<div class="mx-sort" role="group"' in page.html and "pick-chip" not in page.html.split("<script>")[0]


def test_rows_follow_open_weights_then_apis_by_name_in_the_matrix_and_the_table(page):
    order = list(matrix_rows(page.html))
    assert order == ["alpha", "gamma", "beta"]  # alpha and gamma are open weights, beta an API
    main_rows = re.search(r'<tbody role="rowgroup" class="main">(.*?)</tbody>', page.html, re.S)[1]
    assert re.findall(r'data-run="([^"]+)"', main_rows) == order


def test_programme_counts_and_clip_lengths_are_facts(world, tmp_path):
    extra = """
[[block]]
type = "prose"
text = { zh = "節目 {programmes en} 與 {programmes zh-TW}；片段 {clip_min} 到 {clip_max} 秒。", en = "x" }
checks = ["programmes en == 2", "programmes zh-TW == 1", "clip_min >= 600", "clip_max <= 600"]
"""
    html = build(world, write_copy(tmp_path / "copy.toml", extra)).html
    text = re.sub(r"<[^>]+>", "", re.search(r"<p>節目 .*?</p>", html)[0])
    assert text == "節目 2 與 1；片段 600.0 到 600.0 秒。"
    with pytest.raises(ContractError, match="check failed: clip_max <= 599"):
        build(world, write_copy(tmp_path / "bad.toml", extra.replace("clip_max <= 600", "clip_max <= 599")))


def test_programmes_and_the_heaviest_episode_are_facts_by_share_of_the_scored_reference(board):
    # English: six one-clip episodes of the same length, two of them from the second programme.
    assert board.fact("programme en 1") == Value(PROGRAMME, PROGRAMME)
    assert board.fact("programme_share en 1").zh == "67%"
    assert board.fact("programme en 2") == Value(SECOND, SECOND)
    assert board.fact("programme_share en 2").num == pytest.approx(100 / 3)
    assert board.fact("episode_share en").en == "17%"
    assert board.check("programme_share en 1 > 60") and not board.check("programme_share en 2 > 40")
    with pytest.raises(FactError, match="no programme 3"):
        board.fact("programme en 3")


def test_licences_come_from_the_registry_and_noncommercial_is_checked():
    score = Score(0.5, None, "cer", "supported", None, None, None)
    entries = (
        Entry(
            0,
            "a",
            "A",
            None,
            None,
            "open-weights",
            False,
            None,
            {"nan-TW": score},
            mismatch="x",
            license="CC-BY-NC-4.0",
        ),
        Entry(
            1,
            "b",
            "B",
            None,
            None,
            "open-weights",
            False,
            None,
            {"hak-TW": score},
            mismatch="y",
            license="CC-BY-NC-4.0",
        ),
        Entry(2, "c", "C", None, None, "open-weights", False, None, {"nan-TW": score}, license="Apache-2.0"),
    )
    board = Board(entries, {}, {}, "norm", "2026-12-26", None)
    assert board.fact("licenses @mismatch") == Value("CC-BY-NC-4.0", "CC-BY-NC-4.0")
    assert board.check("noncommercial @mismatch") and not board.check("noncommercial @all")
    assert board.fact("licenses @all") == Value("Apache-2.0", "Apache-2.0")  # runs listed apart are in no other set
    unlicensed = Board((Entry(0, "d", "D", None, None, "api", False, None, {"en": score}),), {}, {}, "n", "d", None)
    with pytest.raises(FactError, match="d has no licence in the registry"):
        unlicensed.fact("licenses @all")


def test_the_matrix_says_its_order_beside_the_sort_control(page):
    figure = section(page.html, "fig-all")
    order = re.search(r'<p class="mx-order".*?</p>', figure, re.S)[0]
    assert figure.index('class="mx-sort"') < figure.index('class="mx-order"') < figure.index('class="mx-head"')
    assert "依類型與名稱排列，不是排名。" in order and "By type and name, not ranked." in order
    # Without script there is no sort control, so the sentence points at the charts.
    assert '<span class="mx-order-nojs">' in order and "見下面的圖。" in order
    assert 'data-zh="依{lang} 由低到高"' in order and 'aria-live="polite"' in order
    assert 'data-sort="nan-TW" aria-pressed="false" data-zh="台語 CER" data-en="Taigi CER"' in figure


def test_a_matrix_can_start_sorted_by_a_language(world, tmp_path):
    copy = write_copy(tmp_path / "copy.toml", text=COPY.replace('id = "fig-all"', 'id = "fig-all"\nsort = "nan-TW"'))
    figure = section(build(world, copy).html, "fig-all")
    assert 'data-sort-first="nan-TW"' in figure  # the script presses that language's sort button
    assert "data-sort-first" not in section(build(world, write_copy(tmp_path / "plain.toml")).html, "fig-all")


FOLDED = """
[[block]]
type = "heading"
id = "method"
text = { zh = "方法", en = "Method" }
fold = true

[[block]]
type = "prose"
text = { zh = "方法的說明。[^tied]", en = "How it was done.[^tied]" }

[[block]]
type = "heading"
id = "run"
text = { zh = "重現", en = "Reproduce" }

[[block]]
type = "prose"
text = { zh = "重現的步驟。", en = "The steps." }
"""


def test_a_folded_heading_holds_the_blocks_up_to_the_next_heading(world, tmp_path):
    html = build(world, write_copy(tmp_path / "copy.toml", FOLDED)).html
    start = html.index('<details class="sect" open><summary><h2 id="method">')
    end = html.index("</div></details>", start)
    assert "方法的說明。" in html[start:end] and "How it was done." in html[start:end]
    # Open in the HTML, so a page read with script off shows it; the next heading and what follows are outside.
    assert html.count('<details class="sect"') == 1 and end < html.index('<h2 id="run">') < html.index("重現的步驟。")
    assert html.index('id="fig-all"') < start  # nothing before the folded heading is wrapped
    script = (ASSETS / "page.js").read_text(encoding="utf-8")
    assert 'var FOLDS = "details.sect, details.how"' in script and "target.closest(FOLDS)" in script
    assert "sect.open = false" in script


def test_how_to_read_the_table_is_one_disclosure_and_what_scores_rest_on_stays_in_view(page):
    notes = page.html.split('<div class="table-notes">')[1].split("</footer>")[0]
    start = notes.index('<details class="how" open><summary>')
    assert "這張表怎麼讀" in notes[start:] and "How to read this table" in notes[start:]
    assert start < notes.index("底色：") < notes.index("未宣稱支援：模型沒有宣稱支援")
    before = notes[: notes.index("常設註記甲。")]  # the standing note, outside every disclosure
    assert before.count("<details") == before.count("</details>")


def test_a_heading_folds_only_with_true_or_false(tmp_path):
    copy = write_copy(tmp_path / "copy.toml", FOLDED.replace("fold = true", 'fold = "yes"'))
    with pytest.raises(ContractError, match="fold is true or false"):
        load_copy(copy, set(CLAIMS))


# Last reading pass ---------------------------------------------------------------------------------


ABOUT = 'about = { zh = "關於本頁。", en = "About this page." }'


def test_the_matrix_details_give_the_release_and_the_weights_date_each_on_its_own_line(page):
    rows = matrix_rows(page.html)
    dates = {
        run: re.findall(r'<div><dt><span class="l-zh">(發布日期|權重定版)</span>.*?<dd>(.*?)</dd>', rows[run])
        for run in ("alpha", "beta", "gamma")
    }
    assert dates == {
        "alpha": [("發布日期", "2024-05-01"), ("權重定版", "2024-06-02")],  # both known: both lines
        "beta": [("發布日期", "2024-03")],
        "gamma": [("權重定版", "2024-01-03")],  # no release date is never shown as one
    }


def test_a_page_check_guards_the_page_wide_text_and_stops_the_build(world, tmp_path):
    note = 'experimental_note = { zh = "實驗性：只有甲的客語。", en = "Experimental: only Alpha\'s Hakka." }'
    checks = 'checks = ["count_experimental == 1", "experimental alpha hak-TW"]'
    copy = write_copy(tmp_path / "copy.toml", text=COPY.replace(ABOUT, f"{ABOUT}\n{note}\n{checks}"))
    html = build(world, copy).html
    # The copy's note replaces the generic one wherever the tag is explained: under the charts and the table.
    assert html.count("實驗性：只有甲的客語。") == 2  # under the matrix and the table; no bars chart shows Hakka
    assert "開發者把對該語言的支援標為實驗性" not in html
    assert "實驗性：只有甲的客語。" in html.split('class="table-notes"')[1]
    stale = write_copy(
        tmp_path / "stale.toml", text=COPY.replace(ABOUT, f"{ABOUT}\n{note}\n{checks.replace('1', '2')}")
    )
    with pytest.raises(ContractError, match=r"\[page\]: check failed: count_experimental == 2"):
        build(world, stale)


def test_the_findings_end_with_a_line_for_what_their_counts_leave_out(world, tmp_path):
    findings = """
[[block]]
type = "findings"
id = "findings"
title = { zh = "重點", en = "Key results" }
note = { zh = "另有 {mismatched} 個模型另列。", en = "{mismatched} more models are listed apart." }
[[block.item]]
lead = { zh = "甲。", en = "A." }
text = { zh = "最低 {rate @best zh-TW}。", en = "Lowest {rate @best zh-TW}." }
"""
    html = build(world, write_copy(tmp_path / "copy.toml", extra=findings)).html
    block = html[html.index('<section class="findings"') : html.index("</section>", html.index('class="findings"'))]
    assert block.index("</ul>") < block.index('<p class="finding-note">')
    assert '<p class="finding-note"><span class="l-zh">另有 <span class="nb">0</span> 個模型另列。</span>' in block


def test_the_hero_says_who_made_the_page_with_the_footers_address(world, tmp_path):
    contact = f'contact = {{ name = {{ zh = "維護者聯絡", en = "Maintainer contact" }}, email = "{ADDRESS}" }}'
    byline = 'byline = { zh = "某專案的開放評測", en = "An open evaluation by a project" }'
    html = build(
        world, write_copy(tmp_path / "copy.toml", text=COPY.replace(ABOUT, f"{ABOUT}\n{contact}\n{byline}"))
    ).html
    hero = html[html.index('<header class="hero"') : html.index("</header>", html.index('<header class="hero"'))]
    assert hero.index('<div class="deck">') < hero.index('<p class="hero-by">')
    assert '<span class="by-who">某專案的開放評測</span><span class="by-sep" aria-hidden="true"> · </span>' in hero
    assert f'<span class="contact">維護者聯絡：<a href="mailto:{ADDRESS}">{ADDRESS}</a></span>' in hero
    assert html.count(ADDRESS) == 8  # hero and footer, each language, as the link and its text
    plain = build(world, write_copy(tmp_path / "plain.toml", text=COPY.replace(ABOUT, f"{ABOUT}\n{byline}"))).html
    assert '<span class="by-who">某專案的開放評測</span></p>' not in plain  # no contact, no separator
    assert "by-sep" not in visible(plain) and "@" not in visible(plain)


def test_a_sent_code_is_labelled_as_a_code_and_none_is_not(page):
    rows = table_rows(page.html)
    label = '<span class="l-zh">代碼</span><span class="l-en" lang="en">code</span>'
    code = f'<span class="sent-c">{label} <code>zh</code></span>'
    assert code in rows["Alpha Model"]
    renderer = Renderer(SimpleNamespace(languages={}, blocks=(), page={}), None, Options())
    bare = Entry(0, "x", "X", None, None, "api", False, None, {"en": Score(0.1, None, "wer", "supported", None, 1, 0)})
    cell = renderer.cell(bare, "en", False)
    assert "sent-c" not in cell and '<span class="none"><span class="l-zh">不指定</span>' in cell


def test_a_model_id_breaks_only_after_a_slash_or_a_hyphen(page):
    assert model_id_html("FireRedTeam/FireRedASR2-AED") == "FireRedTeam/<wbr>FireRedASR2-<wbr>AED"
    assert model_id_html("a&b") == "a&amp;b"
    assert '<code class="sub mid">org/<wbr>alpha</code>' in table_rows(page.html)["Alpha Model"]
    assert "<code>org/<wbr>alpha</code>" in matrix_rows(page.html)["alpha"]


def test_a_short_chart_has_its_axis_below_only_and_a_long_one_repeats_every_tick():
    renderer = Renderer(SimpleNamespace(languages={}, blocks=(), page={}), None, Options())
    assert renderer.axis_top(125.0, 25.0, full=False) == ""  # never a lone 100% over the first row
    top = renderer.axis_top(125.0, 25.0, full=True)
    assert re.findall(r">(\d+%)</span>", top) == ["0%", "25%", "50%", "75%", "100%", "125%"]


def test_the_legend_names_a_cut_only_when_the_chart_has_one_and_says_which():
    def score(rate, ci):
        return Score(rate, ci, "cer", "supported", None, None, None)

    keys = lambda scores: [item and item[0] for item in cut_marks(scores, 125.0)]  # noqa: E731
    assert keys([score(0.5, (0.4, 0.6))]) == [None, None]
    assert keys([score(1.1, (1.0, 1.26))]) == [None, "swatch-ci-cut"]  # the interval runs past the axis
    assert keys([score(1.3, (1.27, 1.4))]) == ["swatch-clip", None]  # the bar does; its interval is off the axis
    assert keys([score(1.3, (1.2, 1.4)), score(0.2, None)]) == ["swatch-clip", "swatch-ci-cut"]


def test_hatching_means_not_claimed_and_nothing_else():
    css = (ASSETS / "page.css").read_text(encoding="utf-8")
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if "repeating-linear-gradient(-45deg" in body:
            assert all("unclaimed" in selector for selector in selectors.split(",")), selectors.strip()
    over = re.search(r"\.mx-strip\.over::after[^{]*\{([^}]*)\}", css)[1]
    assert "gradient" not in over and "rotate(45deg)" in over  # a › sign, drawn inside the strip


def test_a_bars_chart_marks_the_runs_a_footnote_is_about(world, tmp_path):
    marks = """
[[block.annotation]]
run = "alpha"
footnote = "tied"
[[block.annotation]]
run = "beta"
footnote = "tied"
"""
    text = COPY.replace(
        'title = { zh = "台語 CER", en = "Taigi CER" }', 'title = { zh = "台語 CER", en = "Taigi CER" }' + marks
    )
    html = build(world, write_copy(tmp_path / "copy.toml", text=text)).html
    chart = section(html, "fig-nan")
    for run in ("alpha", "beta"):
        row = re.search(rf'<div class="bar-row[^"]*" data-run="{run}">.*?</div></div>', chart, re.S)[0]
        assert 'href="#fn-tied-zh"' in row and 'href="#fn-tied-en"' in row
    assert 'href="#fn-tied-zh"' not in re.search(r'data-run="gamma">.*?</div></div>', chart, re.S)[0]


# The overview's picker and bar mode ----------------------------------------------------------------


CAPTION = 'caption = { zh = "順序不是排名。", en = "The order is not a ranking." }'
FAMILY = """
[[block.family]]
label = { zh = "甲家", en = "A family" }
runs = ["alpha", "gamma"]
"""


def with_family(family: str = FAMILY) -> str:
    """The test copy with a family of runs on the matrix block, after the block's own fields."""
    return COPY.replace(CAPTION, CAPTION + family)


def picker(html: str) -> str:
    figure = section(html, "fig-all")
    return figure[figure.index('<div class="mx-ctl"') : figure.index('<div class="mx-sort"')]


def panels(html: str) -> dict[str, str]:
    """Each bar-mode panel's HTML, by its language's metric heading, in page order."""
    figure = section(html, "fig-all")
    found = re.findall(r'<div class="mxb-panel[^"]*" data-best="[^"]*"[^>]*>(.*?)<p class="mxb-foot">', figure, re.S)
    return dict(zip(["zh-TW", "en", "nan-TW", "hak-TW"], found, strict=True))


def bar_rows(html: str) -> dict[str, tuple[str, list[str]]]:
    """Each bar row's class and tag classes, by run."""
    rows = re.findall(r'<div class="bar-row ?([^"]*)" data-run="([^"]+)">(.*?)<div class="vals">', html, re.S)
    return {run: (kind, re.findall(r'<span class="tag (tag-[a-z]+)">', row)) for kind, run, row in rows}


def columns(panel: str) -> dict[str, tuple[str, list[str], str]]:
    """Each vertical bar's class, tag classes and printed value, by run, in the panel's order."""
    found = re.findall(r'<div class="vb-col ?([^"]*)" data-run="([^"]+)"[^>]*>(.*?)</div>', panel, re.S)
    return {
        run: (
            kind,
            re.findall(r'<span class="tag (tag-[a-z]+)">', body),
            re.search(r'class="vb-val"><b>([^<]*)</b>', body)[1],
        )
        for kind, run, body in found
    }


def mismatched(world, tmp_path, text: str = COPY) -> str:
    """The test page with beta listed apart, as trained on another kind of speech."""
    import shutil

    registry = tmp_path / "models"
    shutil.copytree(world["registry"], registry)
    with (registry / "beta.toml").open("a", encoding="utf-8") as file:
        file.write('[domain_mismatch]\nbasis = "Fine-tuned on read textbook speech."\n')
    copy = write_copy(tmp_path / "copy.toml", text=text)
    return build_announcement(world["results"], world["data"], copy=copy, registry=registry, label="x").html


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        (with_family(FAMILY.replace('"gamma"]', '"nobody"]')), "run 'nobody' is not in the model registry"),
        (with_family(FAMILY.replace('["alpha", "gamma"]', '"alpha"')), "family[1]: runs must list run names"),
        (with_family(FAMILY + 'colour = "red"\n'), "family[1]: unknown field 'colour'"),
        (
            COPY.replace(
                'title = { zh = "台語 CER", en = "Taigi CER" }',
                'title = { zh = "台語 CER", en = "Taigi CER" }' + FAMILY,
            ),
            "family is for a matrix chart",
        ),
    ],
)
def test_the_pickers_families_are_linted_with_the_copy_file(tmp_path, text, problem):
    with pytest.raises(ContractError, match=re.escape(problem)):
        load_copy(write_copy(tmp_path / "copy.toml", text=text), set(CLAIMS))


def test_a_family_naming_a_run_outside_the_matrix_stops_the_build(world, tmp_path):
    copy = write_copy(tmp_path / "copy.toml", text=with_family(FAMILY.replace('"gamma"]', '"exp"]')))
    with pytest.raises(ContractError, match=r"fig-all.*family 'A family': exp not in the matrix"):
        build(world, copy)


def test_the_picker_offers_every_matrix_run_by_family_then_type_and_needs_script(world, tmp_path):
    html = build(world, write_copy(tmp_path / "copy.toml", text=with_family())).html
    controls = picker(html)
    assert re.findall(r'<input type="checkbox" value="([^"]+)"', controls) == list(matrix_rows(html))
    groups = re.findall(r'<button type="button" class="pk-g" data-runs="([^"]+)"[^>]*>.*?</button>', controls)
    assert groups == ["alpha gamma", "alpha gamma", "beta"]  # the family from the copy, then open weights, then APIs
    assert "甲家" in controls and "開放權重" in controls and "商用 API" in controls
    assert "已選" not in controls  # that word belongs to the highlight; the picker compares and shows
    # Without script: the controls and bar mode are hidden in the HTML, and a line says why.
    figure = section(html, "fig-all")
    assert '<div class="mx-ctl" hidden>' in figure and '<div class="mxb" hidden>' in figure
    assert figure.index("<noscript>") < figure.index('<div class="mx-ctl"')
    assert "需要 JavaScript" in figure[figure.index("<noscript>") : figure.index("</noscript>")]


def test_the_picker_leaves_out_experiments_and_runs_listed_apart_and_says_where_they_are(world, page, tmp_path):
    controls = picker(page.html)
    assert "exp" not in re.findall(r'value="([^"]+)"', controls) and "Alpha Model · variant" not in controls
    apart = '另有 1 個實驗設定不在這裡比較，列在<a href="#table">完整分數表</a>。'
    assert (
        apart in controls
        and '1 experiment is not compared here; see <a href="#table">the complete score table</a>.' in controls
    )
    controls = picker(mismatched(world, tmp_path))
    assert re.findall(r'value="([^"]+)"', controls) == ["alpha", "gamma"]
    assert "另有 1 個實驗設定與 1 個訓練語音不同類的模型不在這裡比較" in controls
    assert "1 experiment and 1 model trained on a different kind of speech are not compared here" in controls


def test_the_matrix_subtitle_and_caption_describe_the_table_and_bar_view_hides_them(world, tmp_path):
    sub = 'subtitle = { zh = "每一列是一個模型。", en = "One row per model." }\n'
    text = COPY.replace(CAPTION, sub + CAPTION).replace(
        'title = { zh = "華語 CER", en = "Mandarin CER" }',
        'title = { zh = "華語 CER", en = "Mandarin CER" }\n' + sub + CAPTION,
    )
    html = build(world, write_copy(tmp_path / "copy.toml", text=text)).html
    figure = section(html, "fig-all")
    assert '<p class="chart-sub when-table"><span class="l-zh">每一列是一個模型。</span>' in figure
    caption = figure.index('<div class="caption when-table">')
    end = figure.index("</div></div>", caption)  # the caption's two language blocks, then its own end
    assert "順序不是排名。" in figure[caption:end] and "The order is not a ranking." in figure[caption:end]
    # What holds in both views stays outside it: the status line before, the notes after.
    assert figure.index('<p class="mx-shown">') < caption
    notes = figure[end:]
    assert "when-table" not in notes and notes.count('<p class="note">') >= 2
    # Only the matrix has two views; another chart's subtitle and caption are plain.
    chart = section(html, "fig-zh")
    assert '<p class="chart-sub">' in chart and '<div class="caption">' in chart and "when-table" not in chart
    css = (ASSETS / "page.css").read_text(encoding="utf-8")
    hidden = {
        selector.strip()
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S))
        if "display: none" in body
        for selector in selectors.split(",")
    }
    assert ".matrix.is-bars .when-table" in hidden
    assert not [selector for selector in hidden if selector.endswith(".when-table") and "is-bars" not in selector]


def test_bar_mode_has_a_panel_per_language_with_every_matrix_run_lowest_first_claimed_or_not(page):
    shown = set(matrix_rows(page.html))
    for code, panel in panels(page.html).items():
        found = columns(panel)
        assert set(found) == shown, code
        values = [float(value.rstrip("%")) for _, _, value in found.values() if value != "—"]
        assert values == sorted(values), code  # one ascending run, as built: the script does not reorder
        missing = [run for run, (kind, _, _) in found.items() if kind == "is-missing"]
        assert list(found)[len(found) - len(missing) :] == missing, code  # no result: last
    # Gamma does not claim Taigi and has its lowest rate: it is leftmost, hatched, tagged, and not in the lead.
    assert next(iter(columns(panels(page.html)["nan-TW"]).items())) == (
        "gamma",
        ("is-unclaimed", ["tag-unclaimed"], "0.0%"),
    )
    missing = re.search(
        r'<div class="vb-col is-missing" data-run="gamma"[^>]*>(.*?)</div>', panels(page.html)["hak-TW"]
    )
    assert missing and "<b>—</b>" in missing[1]


def test_a_panel_keeps_its_language_charts_ruler_and_marks(page):
    for code, block in (("zh-TW", "fig-zh"), ("nan-TW", "fig-nan")):
        chart, panel = section(page.html, block), panels(page.html)[code]
        ticks = re.findall(r">(\d+%)</span>", re.search(r'<div class="ticks">(.*?)</div>', chart)[1])
        assert re.findall(r">(\d+%)</span>", re.search(r'<div class="vb-y"[^>]*>(.*?)</div>', panel)[1]) == ticks, code
        chart_marks = {
            run: (kind, [tag for tag in tags if tag != "tag-lead"]) for run, (kind, tags) in bar_rows(chart).items()
        }
        assert {run: (kind, tags) for run, (kind, tags, _) in columns(panel).items()} == chart_marks, code
    assert columns(panels(page.html)["hak-TW"])["alpha"][:2] == ("is-lead", ["tag-exp"])
    # A tag stands in its own column, between the mark and the name, never inside the rotated name.
    gamma = re.search(r'<div class="vb-col is-unclaimed" data-run="gamma".*?</div>', panels(page.html)["nan-TW"], re.S)[
        0
    ]
    assert re.search(r'class="vb-mark[^"]*"[^>]*></span><span class="vb-tags"><span class="tag tag-unclaimed">', gamma)
    names = re.findall(
        r'<span class="vb-name">(.*?)</span></span>(?:</button></div>|$)', "".join(panels(page.html).values())
    )
    assert names and not [name for name in names if "tag" in name]
    for panel in panels(page.html).values():  # the zero is labelled; gridlines are drawn from the same ticks
        assert '<span style="bottom:0.000%">0%</span>' in panel


def test_a_bar_that_does_not_claim_the_language_and_is_under_the_lowest_claimed_line_is_marked(page):
    for code, panel in panels(page.html).items():
        below = re.findall(r'<div class="vb-col[^"]*" data-run="([^"]+)"[^>]*\bdata-below\b', panel)
        assert below == (["gamma"] if code == "nan-TW" else []), code
        sentence = re.search(r'<span class="mxb-below" hidden>(.*?)</span></span>', panel, re.S)[1]
        assert "圖中有未宣稱支援的模型低於此線，僅供參考，不列入領先群" in sentence
        assert "A model shown here that does not claim the language is below this line" in sentence


def test_a_panel_names_the_lowest_of_every_run_that_claims_it_from_the_build(page, board):
    figure = section(page.html, "fig-all")
    best = re.findall(r'<div class="mxb-panel[^"]*" data-best="([^"]*)"', figure)
    for (code, panel), name in zip(panels(page.html).items(), best, strict=True):
        entry = board.best(code)
        assert name == entry.name
        line = re.sub(r"<[^>]+>", "", re.search(r'<p class="mxb-low">(.*?)<span class="mxb-absent"', panel)[1])
        claimed = len(board.members("@claimed", code))
        assert line.startswith(f"全部 {claimed} 個宣稱支援的模型中最低：Lowest of all {claimed} models that claim it: ")
        assert line.endswith(f"{entry.label_in('en')} {percent(entry.scores[code].rate)}")
    # The footer names what is shown, the order of error rates, the date and that the captions are unchecked.
    foot = re.findall(r'<p class="mxb-foot">(.*?)</p>', figure)
    assert len(foot) == 4 and all("電視台字幕，未經人工校對" in line and "越低越好" in line for line in foot)


# A synthetic mark with its own style rule and class, as a published file may have: drawn as an image, neither
# may reach the page.
SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><defs><style>.cls-1{fill:#76b900;}</style>'
    '<linearGradient id="g"><stop offset="0" stop-color="#123456"/></linearGradient></defs>'
    '<rect class="cls-1" width="10" height="5"/><rect y="5" width="10" height="5" fill="url(#g)"/></svg>'
)
PNG = bytes.fromhex("89504e470d0a1a0a") + b"\x00" * 16
NOTE_ZH = "各商標與名稱屬於其所有人，僅用來標示模型的開發者，不代表其背書或合作關係；商標所有人如有意見，請"


def entry(file: str = "a.svg", data: bytes = SVG.encode(), **fields) -> dict:
    """A manifest entry as the survey delivers it."""
    return {
        "file": file,
        "type": file.rsplit(".", 1)[-1],
        "bytes": len(data),
        "tile": "MA",
        "source_url": "https://example.org/brand/a.svg",
        "source_page": "https://example.org/brand",
        "source_kind": "brand page",
        "fetched": "2026-12-26",
    } | fields


def marks(tmp_path, mapping: str = '"Maker A" = "a"\n', manifest: dict | None = None, files: dict | None = None):
    """A folder with a mapping file, a manifest and the marks it names."""
    folder = tmp_path / "marks"
    folder.mkdir(exist_ok=True)
    (folder / "marks.toml").write_text(mapping, encoding="utf-8")
    (folder / "manifest.json").write_text(
        json.dumps({"a": entry()} if manifest is None else manifest), encoding="utf-8"
    )
    for name, data in ({"a.svg": SVG.encode()} if files is None else files).items():
        (folder / name).write_bytes(data)
    return folder


def test_a_mapped_mark_is_defined_once_drawn_whole_and_reused_for_every_bar_of_its_maker(world, tmp_path):
    from urllib.parse import unquote

    page = build(world, write_copy(tmp_path / "copy.toml"), marks=marks(tmp_path))
    rules = re.findall(r'\.(mk-\d+)\{background-image:url\("(data:image/svg\+xml,[^"]+)"\)\}', page.html)
    assert [cls for cls, _ in rules] == ["mk-0"]
    assert unquote(rules[0][1]) == "data:image/svg+xml," + SVG  # the file's bytes as they are
    # Nothing of the file reaches the page's markup or style sheet: no second <style>, no cls-1 rule or class.
    outside = page.html.replace(rules[0][1], "")
    assert page.html.count("<style") == 1 and "cls-1" not in outside and "<svg" not in section(page.html, "fig-all")
    figure = section(page.html, "fig-all")
    alone = '<span class="vb-mark mk-0" role="img" aria-label="Maker A" title="Maker A"></span>'
    assert figure.count(alone) == 4  # under alpha's bar in each language
    beside = '<span class="vb-mark mk-0" aria-hidden="true"></span><span class="pk-mk-n">Maker A</span>'
    assert picker(page.html).count(beside) == 1  # in the picker the name is printed beside it
    assert "vb-mark" not in "".join(matrix_rows(page.html).values())  # not in the table's rows
    # A maker the mapping lacks gets a tile with its initials, and the build says so; no maker, an empty square.
    tile_b = '<span class="vb-mark is-tile" role="img" aria-label="乙方 / Maker B" title="乙方 / Maker B">MB</span>'
    assert figure.count(tile_b) == 4
    assert "maker 'Maker B' has no line in maker-marks/marks.toml; its tile shows MB" in page.warnings
    assert not [warning for warning in page.warnings if "'Maker A'" in warning]
    assert re.search(r'data-run="gamma"[^>]*>.*?<span class="vb-mark" aria-hidden="true"></span>', figure, re.S)


def test_without_a_mapping_every_maker_gets_its_initials_on_a_tile(world, tmp_path):
    page = build(world, write_copy(tmp_path / "copy.toml"), marks=marks(tmp_path, "", {}, {}))
    tile = '<span class="vb-mark is-tile" role="img" aria-label="Maker A" title="Maker A">MA</span>'
    assert section(page.html, "fig-all").count(tile) == 4
    assert "background-image:url(" not in page.html


def test_the_no_endorsement_line_prints_under_the_panels_and_in_the_footer_only_with_a_real_mark(world, tmp_path):
    contact = COPY.replace(
        'about = { zh = "關於本頁。", en = "About this page." }',
        'about = { zh = "關於本頁。", en = "About this page." }\n'
        f'contact = {{ name = {{ zh = "維護者聯絡", en = "Maintainer contact" }}, email = "{ADDRESS}" }}',
    )
    html = build(world, write_copy(tmp_path / "copy.toml", text=contact), marks=marks(tmp_path)).html
    note = re.findall(r'<p class="marks-note">(.*?)</p>', html)
    assert len(note) == 2  # directly under the bar panels, inside the figure, and in the footer
    figure = section(html, "fig-all")
    assert re.search(r'<div class="mxb-panels">.*</div><p class="marks-note">', figure, re.S)
    assert '<p class="marks-note">' in footer(html)
    assert NOTE_ZH + '<a href="#maintainer">聯絡維護者</a>。' in note[0]
    end = 'the owner of a mark can write to the <a href="#maintainer">maintainer contact</a>.'
    assert end in note[0]
    assert html.count(ADDRESS) == 4 and 'id="maintainer"' in footer(html)  # the note adds no address
    # Tiles only: no line. Without a contact in the copy, the words are not a link.
    tiles = build(world, write_copy(tmp_path / "copy.toml", text=contact), marks=marks(tmp_path, "", {}, {}))
    assert "marks-note" not in tiles.html.replace(".marks-note", "")
    plain = build(world, write_copy(tmp_path / "plain.toml"), marks=marks(tmp_path)).html
    assert NOTE_ZH + "聯絡維護者。" in plain and 'href="#maintainer"' not in plain


def test_a_png_mark_is_inlined_as_a_data_uri(world, tmp_path):
    folder = marks(tmp_path, manifest={"a": entry("a.png", PNG)}, files={"a.png": PNG})
    html = build(world, write_copy(tmp_path / "copy.toml"), marks=folder).html
    assert re.search(r'\.mk-0\{background-image:url\("data:image/png;base64,iVBORw0KGgo[^"]*"\)\}', html)


def bad(svg: str) -> tuple[dict, dict]:
    return {"a": entry(data=svg.encode())}, {"a.svg": svg.encode()}


@pytest.mark.parametrize(
    ("mapping", "manifest", "files", "problem"),
    [
        ('"Maker A" = "a"\n', None, {}, "file 'a.svg' is not an .svg or .png in marks/"),
        ('"Maker A" = "b"\n', None, None, "marks.toml ['Maker A']: names 'b', which manifest.json lacks"),
        (
            '"Maker A" = "a"\n',
            {"a": entry(bytes=1)},
            None,
            f"a.svg is {len(SVG.encode())} bytes, not the 1 the manifest records",
        ),
        ('"Maker A" = "a"\n', {"a": entry("A.svg")}, {"A.svg": SVG.encode()}, "file 'A.svg' is not an .svg"),
        ('"Maker A" = "a"\n', {"a": entry(type="png")}, None, "type is 'png', but a.svg is svg"),
        ('"Maker A" = "a"\n', *bad(SVG.replace("<rect", "<script>x()</script><rect", 1)), "holds a script"),
        ('"Maker A" = "a"\n', *bad(SVG.replace("<rect", '<rect onclick="x()"', 1)), "holds a script"),
        ('"Maker A" = "a"\n', *bad(SVG.replace('fill="url(#g)"', 'href="https://example.org/x"')), "links outside"),
        ('"Maker A" = "a"\n', *bad(SVG.replace("url(#g)", "url(https://example.org/g)")), "links outside"),
        ('"Maker A" = "a"\n', *bad(SVG.replace(' viewBox="0 0 10 10"', "")), "is not an <svg> with a viewBox"),
        ('"Maker A" = "a"\n', *bad(SVG * 250), "a.svg is over 64 KiB"),
        ('"Maker A" = "a"\n', {"a": entry("a.png", SVG.encode())}, {"a.png": SVG.encode()}, "a.png is not a PNG"),
        ('"Maker A" = "a"\n', {"a": entry(source_url="http://example.org")}, None, "source_url is an https://"),
        ('"Maker A" = "a"\n', {"a": entry(fetched="today")}, None, "fetched is the day it was taken"),
        ('"Maker A" = "a"\n', {"a": entry(tile="mak")}, None, "tile is one or two capitals or digits"),
        ("[oops", None, None, "not valid TOML"),
    ],
)
def test_a_mark_that_is_missing_broken_or_unrecorded_stops_the_build(
    world, tmp_path, mapping, manifest, files, problem
):
    with pytest.raises(ContractError, match=re.escape(problem)):
        build(world, write_copy(tmp_path / "copy.toml"), marks=marks(tmp_path, mapping, manifest, files))


def test_the_packaged_marks_load_and_each_is_recorded_with_its_source():
    from twasr.announce.marks import MARKS, load_marks

    loaded = load_marks(MARKS)
    manifest = json.loads((MARKS / "manifest.json").read_text(encoding="utf-8"))
    sources = (MARKS / "SOURCES.md").read_text(encoding="utf-8")
    assert loaded and len({mark.cls for mark in loaded.values()}) == len(loaded)
    for key, record in manifest.items():
        assert (MARKS / record["file"]).stat().st_size == record["bytes"], key
        assert record["file"] in sources, key  # what its maker publishes about it is recorded beside it


def test_the_address_names_the_choice_and_the_view_and_ignores_what_it_does_not_know(tmp_path):
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        pytest.skip("needs node")
    script = (ASSETS / "page.js").read_text(encoding="utf-8")
    functions = script[script.index("// choice:begin") : script.index("// choice:end")]
    runs = '["a", "b-1", "c"]'
    cases = f"""
{functions}
var runs = {runs};
console.log(JSON.stringify([
  readChoice("?models=c~nobody~a&view=bars", runs),
  readChoice("", runs),
  readChoice("?view=table&models=", runs),
  writeChoice("?lang=en", {{chosen: ["a", "b-1"], view: "bars"}}, runs),
  writeChoice("?models=a&view=bars&lang=en", {{chosen: ["a", "b-1", "c"], view: "table"}}, runs),
  writeChoice("?models=a", {{chosen: [], view: "table"}}, runs)
]));
"""
    out = subprocess.run([node, "-e", cases], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [
        {"chosen": ["a", "c"], "view": "bars"},  # unknown names dropped, the page's order kept
        {"chosen": [], "view": "table"},
        {"chosen": [], "view": "table"},
        "?lang=en&models=a~b-1&view=bars",
        "?lang=en",  # every run chosen is no choice; the table is the default
        "",
    ]


# Bar mode, read by people ----------------------------------------------------------------------------


def css_rules() -> list[tuple[list[str], str]]:
    """The page style sheet's rules, comments dropped: each rule's selectors and its body."""
    css = re.sub(r"/\*.*?\*/", "", (ASSETS / "page.css").read_text(encoding="utf-8"), flags=re.S)
    return [
        ([one.strip() for one in selectors.split(",")], body)
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
    ]


def test_bar_mode_says_what_each_colour_and_the_dotted_line_mean(page):
    figure = section(page.html, "fig-all")
    legend = figure[figure.index('<div class="mxb" hidden>') : figure.index('<div class="mxb-panels">')]
    keys = re.findall(r'<span class="swatch (swatch-[a-z]+)"', legend)
    assert keys == ["swatch-lead", "swatch-other", "swatch-ref", "swatch-unclaimed", "swatch-vci"]
    for text in (
        "領先群：最低，以及成對比較時與它分不出高下的模型；在全部宣稱支援的模型中計算",
        "Leading group: the lowest and every model that cannot be told apart from it in a paired comparison, "
        "among all that claim it",
        "其他宣稱支援的模型：比最低的高，而且分得出高下",
        "Others that claim it: higher than the lowest, and can be told apart from it",
        "虛線：全部宣稱支援的模型中最低的錯誤率",
        "Dotted line: lowest rate of all that claim it",
    ):
        assert text in legend
    order = re.search(r'<p class="mx-bars-order">(.*?)</p>', figure)[1]
    assert "由低到高排列，最左邊最低，不論是否宣稱支援" in order and "位置不代表名次" in order
    assert "Sorted low to high, lowest on the left, claimed or not" in order and "A position is not a rank" in order


def test_a_panel_head_spells_its_metric_out_once(page):
    for code, panel in panels(page.html).items():
        head = re.search(r'<h3 class="mxb-h">(.*?)</h3>', panel)
        words = (
            ("詞錯誤率（WER）", "word error rate (WER)")
            if code == "en"
            else ("字元錯誤率（CER）", "character error rate (CER)")
        )
        assert head and all(word in head[1] for word in words), code
        assert "越低越好" in head[1] and "lower is better" in head[1], code


def test_a_panel_lists_its_rates_in_words_in_the_bars_order_for_the_script_to_show(page, board):
    from twasr.announce.board import interval

    for code, panel in panels(page.html).items():
        listed = re.search(r'<div class="vb-list" hidden><p>(.*?)</p><ol>(.*?)</ol></div>', panel, re.S)
        assert listed and "數值與 95% 區間" in listed[1], code
        items = re.findall(r'<li data-run="([^"]+)">(.*?)</li>', listed[2], re.S)
        assert [run for run, _ in items] == list(columns(panel)), code  # the bars' order, built once
        for run, item in items:
            score = (
                next(entry for entry in board.members("@all", code) if entry.name == run).scores.get(code)
                if any(entry.name == run for entry in board.members("@all", code))
                else None
            )
            if score is None:
                assert "這個語言沒有結果" in item, (code, run)
                continue
            assert f"<b>{percent(score.rate)}</b>" in item, (code, run)
            assert (f"（{interval(*score.ci)}）" in item) == bool(score.ci), (code, run)
            assert ("未宣稱" in item) == (not score.claimed), (code, run)
    # Gamma does not claim Taigi: hatched swatch and tag; it has no Hakka result.
    nan = dict(re.findall(r'<li data-run="([^"]+)">(.*?)</li>', panels(page.html)["nan-TW"], re.S))
    assert "swatch-unclaimed" in nan["gamma"] and '<span class="vb-li-t"> · <span class="l-zh">未宣稱' in nan["gamma"]
    hak = dict(re.findall(r'<li data-run="([^"]+)">(.*?)</li>', panels(page.html)["hak-TW"], re.S))
    assert "這個語言沒有結果" in hak["gamma"] and "<b>" not in hak["gamma"]


def test_the_makers_key_names_each_maker_once_in_the_order_the_first_panel_shows_them(page):
    figure = section(page.html, "fig-all")
    key = re.search(r'<div class="mxb-makers"><p>(.*?)</p><ul>(.*?)</ul></div>', figure, re.S)
    assert key and "開發者：" in key[1] and "Makers:" in key[1]
    items = re.findall(r'<li data-for="([^"]+)" data-maker="([^"]+)"( hidden)?>(.*?)</li>', key[2], re.S)
    first = list(columns(panels(page.html)["zh-TW"]))
    with_maker = [run for run in first if run in {run for run, *_ in items}]
    assert [run for run, *_ in items] == with_maker  # one item per run with a maker, in the first panel's order
    shown = [(maker, body) for _, maker, hidden, body in items if not hidden]
    makers = [maker for _, maker, *_ in items]
    assert [maker for maker, _ in shown] == list(dict.fromkeys(makers))  # each maker once, at its first run
    assert all('aria-hidden="true"' in body and re.search(r"</span><span>.+</span>$", body) for _, body in shown)
    # Under the panels, before the no-endorsement line and the ruler's sentence.
    assert figure.index('<div class="mxb-panels">') < figure.index('<div class="mxb-makers">')
    assert figure.index('<div class="mxb-makers">') < figure.index('<p class="mxb-ruler">')


def test_a_panel_names_a_skipped_run_only_with_every_model_shown(page):
    zh, nan = panels(page.html)["zh-TW"], panels(page.html)["nan-TW"]
    named = re.search(r'<p class="note when-all">(.*?)</p>', zh, re.S)
    assert named and "Beta Model 的長條比領先群裡的 Gamma Model 短" in named[1]
    plain = re.search(r'<p class="note when-subset vb-gaps" hidden>(.*?)</p>', zh, re.S)
    assert plain and "圖中有不在領先群的長條比領先群裡的短" in plain[1]
    assert "Beta" not in plain[1] and "Gamma" not in plain[1]  # a choice may leave out the runs the named note names
    assert "vb-gaps" not in nan and 'when-all">' not in nan.split('<p class="mxb-foot">')[0].split("vb-list")[-1]


def test_only_the_selected_bar_has_a_bold_name_and_its_interval_is_centred_on_it():
    rules = css_rules()
    bold = [
        selector
        for selectors, body in rules
        if re.search(r"font-weight:\s*(700|bold)", body)
        for selector in selectors
        if ".vb-name" in selector
    ]
    assert bold == [".vb-col.is-picked .vb-name"]
    body = {selector: rule for selectors, rule in rules for selector in selectors}
    assert "left: calc(50% - var(--bw) / 2)" in body[".vb-bar"]
    assert "left: calc(50% - 5px)" in body[".vb-ci"] and "width: 10px" in body[".vb-ci"]


def test_the_tables_experimental_tag_breaks_only_between_syllables(page):
    cells = "".join(matrix_rows(page.html).values())
    assert '<span class="l-en" lang="en">Experi&shy;mental</span>' in cells
    assert "實驗性" in cells and "實驗&shy;" not in cells
    tag = " ".join(body for selectors, body in css_rules() if ".mx-cell .mx-tag" in selectors)
    assert "hyphens: manual" in tag and "anywhere" not in tag


# The dataset version --------------------------------------------------------------------------

VERSION = """
[[block]]
type = "prose"
id = "version"
text = { zh = "資料集版本 {dataset_version}。", en = "Dataset version {dataset_version}." }
"""


@pytest.fixture(scope="module")
def versioned(world, tmp_path_factory):
    """alpha, beta and gamma scored on a dataset whose build report says 0.3.0; beta also on one that says 0.2.0,
    once as it is and once with --include-excluded."""
    root = tmp_path_factory.mktemp("versions")
    scored = {}
    for version, names in (("0.3.0", ("alpha", "beta", "gamma")), ("0.2.0", ("beta",))):
        data = write_dataset(root / f"data-{version}")
        (data / "build_report.json").write_text(json.dumps({"dataset_version": version}), encoding="utf-8")
        scored[version] = data
        for name in names:
            for flags in ([], ["--include-excluded"]):
                out = root / f"scored-{name}-{version}{''.join(flags)}"
                assert (
                    main(["score", str(world["root"] / f"run-{name}"), "--dataset", str(data), "-o", str(out), *flags])
                    == 0
                )
                scored[name, version, bool(flags)] = out
    return scored


def build_version(world, versioned, results, tmp_path):
    copy = write_copy(tmp_path / "copy.toml", VERSION)
    return build_announcement(results, versioned["0.3.0"], copy=copy, registry=world["registry"], label="synthetic")


def test_the_dataset_version_is_the_one_every_run_was_scored_on(world, versioned, tmp_path):
    results = [versioned[name, "0.3.0", flag] for name in ("alpha", "beta", "gamma") for flag in (False, True)]
    plain = re.sub(r"<[^>]+>", "", build_version(world, versioned, results, tmp_path).html)
    assert "資料集版本 0.3.0。" in plain and "Dataset version 0.3.0." in plain


@pytest.mark.parametrize(
    ("beta", "problem"),
    [
        ([("0.2.0", False)], "0.2.0: beta; 0.3.0: alpha, gamma"),
        ([("0.3.0", False), ("0.2.0", True)], "0.2.0: beta; 0.3.0: alpha, beta, gamma"),  # one run, two scorings
    ],
)
def test_runs_scored_on_two_dataset_versions_stop_the_build_and_say_which(world, versioned, tmp_path, beta, problem):
    results = [versioned["alpha", "0.3.0", False], *(versioned["beta", *scoring] for scoring in beta)]
    results.append(versioned["gamma", "0.3.0", False])
    message = f"block 'version': the runs were scored on different dataset versions ({problem}); build from one version"
    with pytest.raises(ContractError, match=re.escape(message)):
        build_version(world, versioned, results, tmp_path)


def test_a_summary_with_no_dataset_version_makes_the_version_unknown_never_a_guess(world, versioned, tmp_path):
    # A summary records null when its dataset has no build report, as the synthetic world's has none.
    results = [world["results"][0], versioned["beta", "0.3.0", False], versioned["gamma", "0.3.0", False]]
    with pytest.raises(ContractError, match=r"block 'version': alpha: scored on a dataset that records no version"):
        build_version(world, versioned, results, tmp_path)
    with pytest.raises(ContractError, match="the dataset version is unknown"):
        build(world, write_copy(tmp_path / "copy.toml", VERSION))
    with pytest.raises(FactError, match="no run records a dataset version"):
        Board((), {}, {}, "norm", "2026-12-26", None).fact("dataset_version")
    assert build(world, write_copy(tmp_path / "plain.toml")).html  # a page that does not print it still builds


def test_the_dataset_version_is_text_that_checks_cannot_compare(tmp_path):
    extra = VERSION + 'checks = ["dataset_version == 3"]\n'
    with pytest.raises(ContractError, match="dataset_version is text, not a number"):
        load_copy(write_copy(tmp_path / "copy.toml", extra), set(CLAIMS))


def test_the_caption_timing_counts_match_the_source_registry():
    """The copy's 「字幕時間」 / "Caption timing" item types counts the build cannot compute: two videos corrected,
    one Taigi and one Hakka, and two with suspect timing left as captioned. dataset/sources.yaml is their home."""
    from dataset.registry import NO_SHIFT, REGISTRY_PATH, load_registry

    corrected = sorted(source.language.value for source in load_registry().sources if source.caption_timing != NO_SHIFT)
    assert corrected == ["hak-TW", "nan-TW"]
    assert REGISTRY_PATH.read_text(encoding="utf-8").count("Caption timing suspect") == 2
    copy = Path("docs/announce/preview.toml").read_text(encoding="utf-8")
    assert "兩部影片（台語、客語各一部）" in copy and "另外兩部時間可疑的影片" in copy
    assert "Two videos, one Taigi and one Hakka" in copy and "Two others with suspect timing" in copy


# Outside review: keyboard, contrast, crops ----------------------------------------------------------------------


def test_every_bar_is_a_native_button_named_in_words_inside_a_frame_assistive_technology_can_reach(page, board):
    entries = {entry.name: entry for entry in board.members("@all", "zh-TW")}
    for code, panel in panels(page.html).items():
        assert 'aria-hidden="true"><div class="vb-plot">' not in panel  # the frame is not hidden
        assert '<div class="vb-area" aria-hidden="true">' in panel and '<div class="vb-y" aria-hidden="true">' in panel
        buttons = re.findall(
            r'<div class="vb-col[^"]*" data-run="([^"]+)"[^>]*><button type="button" class="vb-hit" '
            r'aria-label="([^"]+)" data-label-zh="([^"]+)" data-label-en="([^"]+)">',
            panel,
        )
        assert [run for run, *_ in buttons] == list(columns(panel)), code  # one per bar, holding its drawing
        for run, label, zh, en in buttons:
            assert label == zh, (code, run)  # the page's default language; the script names it in the other
            entry = entries[run]
            assert zh.startswith(entry.label_in("zh")) and en.startswith(entry.label_in("en")), (code, run)
            score = entry.scores.get(code)
            if score is None:
                assert "這個語言沒有結果" in zh and "No result in this language" in en, (code, run)
                continue
            assert percent(score.rate) in zh and percent(score.rate) in en, (code, run)
            assert ("未宣稱" in zh) == (not score.claimed) and ("not claimed" in en) == (not score.claimed)
    gamma = re.search(r'data-run="gamma"[^>]*><button[^>]*data-label-en="([^"]+)"', panels(page.html)["nan-TW"])[1]
    assert "not claimed" in gamma and "95% interval" in gamma
    script = (ASSETS / "page.js").read_text(encoding="utf-8")
    assert '"aria-label", el.getAttribute(lang === "en" ? "data-label-en" : "data-label-zh")' in script
    focus = " ".join(body for selectors, body in css_rules() if ".vb-hit:focus-visible" in selectors)
    assert "outline: 3px solid var(--ink)" in focus


def test_table_intervals_have_their_own_colour_and_gridlines_stay_quiet():
    strip = " ".join(body for selectors, body in css_rules() if ".mx-strip::before" in selectors)
    assert "var(--ci-ink)" in strip and "var(--axis)" not in strip
    css = (ASSETS / "page.css").read_text(encoding="utf-8")
    assert re.findall(r"--ci-ink: (#[0-9a-f]{6});", css) == ["#726e67", "#96918a", "#96918a"]  # light, dark, system
    assert css.count("--axis: #c2bdb2;") == 1 and css.count("--axis: #4a4741;") == 2


def test_a_bar_panel_and_an_opened_row_each_carry_the_caveats_in_words(page, board):
    feet = re.findall(r'<p class="mxb-foot">(.*?)</p>', section(page.html, "fig-all"))
    for code, foot in zip(panels(page.html), feet, strict=True):
        assert "電視台字幕，未經人工校對" in foot and "Broadcaster captions; not human-verified" in foot, code
        rendered = (
            "對照華語字幕，非逐字轉寫準確度" in foot and "Against Mandarin captions; not transcription accuracy" in foot
        )
        assert rendered == (code in ("nan-TW", "hak-TW")), code
    entries = {entry.name: entry for entry in board.members("@all", "zh-TW")}
    for run, row in matrix_rows(page.html).items():
        detail = row[row.index('<div class="mx-detail">') :]
        assert '<p class="mx-caveat"><span class="l-zh">電視台字幕，未經人工校對</span>' in detail, run
        scored = sum(1 for code in ("nan-TW", "hak-TW") if code in entries[run].scores)
        assert detail.count("對照華語字幕，非逐字轉寫準確度") == scored, run  # under each Taigi and Hakka figure


def test_a_shared_link_carries_the_language_counts_unknown_ids_and_keeps_show_values():
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        pytest.skip("needs node")
    script = (ASSETS / "page.js").read_text(encoding="utf-8")
    functions = script[script.index("// choice:begin") : script.index("// choice:end")]
    cases = f"""
{functions}
var runs = ["a", "b-1", "c"];
console.log(JSON.stringify([
  unknownIds("?models=c~nobody~a~ghost&view=bars", runs),
  unknownIds("?models=", runs),
  unknownIds("?models=nobody", runs),
  readChoice("?models=nobody", runs).chosen,
  readValues("?view=bars&values=1"),
  readValues("?view=bars"),
  writeChoice("?lang=en", {{chosen: ["a"], view: "bars", values: true}}, runs),
  writeChoice("?view=bars&values=1", {{chosen: [], view: "bars", values: false}}, runs),
  withLang("?models=a~c&view=bars", "en"),
  withLang("?lang=en&models=a", "zh"),
  withLang("", "zh")
]));
"""
    out = subprocess.run([node, "-e", cases], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [
        2,  # two ids this page lacks; the others still apply
        0,
        1,
        [],  # nothing recognised: all models, as before
        True,
        False,
        "?lang=en&models=a&view=bars&values=1",
        "?view=bars",
        "?models=a~c&view=bars&lang=en",
        "?lang=zh&models=a",
        "?lang=zh",
    ]
    # Copy link hands over the address with the page's language, the choice, the view and the selected model.
    assert 'withLang(location.search, root.getAttribute("data-lang")) +\n        location.hash' in script


def test_the_status_line_can_count_unknown_ids_and_each_panel_has_a_show_values_button(page):
    controls = section(page.html, "fig-all")
    status = controls[controls.index('<div class="mx-status">') : controls.index('<details class="mx-pick">')]
    line = re.search(r'<p class="mx-unknown" hidden>(.*?)</p>', status)
    assert line and line[1].count('<b class="mx-unk-n"></b>') == 2  # a count the script fills, in each language
    assert "個模型代號無法辨識" in line[1] and "model ids in the link were not recognised" in line[1]
    tools = controls[controls.index('<div class="mx-tools">') : controls.index('<p class="mx-bars-order">')]
    assert "vals" not in tools  # not in the toolbar: it would cost the first screen a row on a phone
    for code, panel in panels(page.html).items():
        button = re.search(
            r'<p class="vb-vals-p" hidden><button type="button" class="vb-vals" aria-pressed="false">'
            r"(.*?)</button></p>",
            panel,
        )
        assert button and "顯示數值清單" in button[1] and "Show values" in button[1], code
        assert "隱藏數值清單" in button[1] and "Hide values" in button[1], code
        # Under the bars, before the list it shows.
        assert panel.index('class="vb-frame"') < panel.index('class="vb-vals-p"') < panel.index('class="vb-list"'), code
    hidden = {selector for selectors, body in css_rules() if "display: none" in body for selector in selectors}
    assert {".vb-vals-off", ".show-values .vb-vals-on"} <= hidden
    script = (ASSETS / "page.js").read_text(encoding="utf-8")
    assert 'panel.querySelector(".vb-list").hidden = !auto && !figure.classList.contains("show-values");' in script
    assert 'panel.querySelector(".vb-vals-p").hidden = auto;' in script


def test_bar_mode_has_a_switch_with_a_button_per_panel_and_one_for_all(page):
    switch = re.search(r'<div class="mxb-langs" role="group" aria-label="[^"]+">(.*?)</div>', page.html)
    assert switch
    named = re.findall(r'<button type="button" data-panel="([^"]+)" aria-pressed="false">', switch[1])
    held = re.findall(r'<div class="mxb-panel" data-best="[^"]*" data-panel="([^"]+)">', page.html)
    assert held and named == [*held, "all"]  # the script shows the first one unless the address names another


def test_the_release_month_follows_the_maker_and_a_model_with_no_stated_date_says_so():
    from twasr.announce.render import when_html

    known = when_html("2023-11-06")
    assert ">2023-11<" in known and 'title="發布日期 2023-11-06"' in known and 'title="Released 2023-11-06"' in known
    assert ">2025-12<" in when_html("2025-12")  # a month on record stays a month
    unstated = when_html(None, "")
    assert "未公布發布日期" in unstated and "release date not stated" in unstated and "·" not in unstated


def test_every_figure_that_prints_release_months_says_what_they_are(page):
    assert page.html.count('class="note when-note"') >= 2 and 'class="when"' in page.html
    assert "公開發布的月份" in page.html and "when the model was made public" in page.html
    # What the months are, and no conclusion drawn from one pair of versions (owner's review of 2026-12-27).
    assert "較新的模型錯誤率不一定較低" not in page.html and "newer model does not always" not in page.html


def test_an_estimated_month_is_read_only_for_an_unstated_date_and_is_marked_as_an_estimate():
    from twasr.announce.render import when_html

    unknown = {"released": "unknown", "released_about": "2026-04"}
    assert provenance({}, {"provenance": unknown})[0]["released_about"] == "2026-04"
    stated = {"released": "2026-05-01", "released_about": "2026-04"}
    assert provenance({}, {"provenance": stated})[0]["released_about"] is None
    shown = when_html(None, about="2026-04")
    assert "約 2026-04" in shown and "about 2026-04" in shown and "估計" in shown and "estimated" in shown
