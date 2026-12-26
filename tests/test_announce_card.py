"""The link-preview card of `twasr announce`: its only numbers are the page's facts, its words are the copy's, its
island is the package's icon, it names no model and fetches nothing, and one function names its image. Synthetic
runs only; the PNG render needs Chrome and is not run here."""

import asyncio
import re
from pathlib import Path

import pytest

from tests.test_announce import build, world, write_copy  # noqa: F401  (world is a fixture)
from tests.test_announce_share import page_for
from twasr.announce import icon, load_board
from twasr.announce.card import NAMED, OUTLINE, image_name, island_svg, page_name
from twasr.announce.card_png import render
from twasr.contract import ContractError

ICON = Path(__file__).resolve().parents[1] / "assets" / "icon"
URL = "https://results.example.org/preview/"


@pytest.fixture(scope="module")
def built(world, tmp_path_factory):  # noqa: F811
    page = page_for(world, tmp_path_factory.mktemp("card"), url=URL)
    copy = write_copy(tmp_path_factory.mktemp("copy") / "copy.toml")
    _, board, parsed = load_board(world["results"], world["data"], copy=copy, registry=world["registry"])
    return page, page.beside[page.card], board, parsed


def text_of(document: str) -> str:
    body = document.split("<body", 1)[1]
    body = re.sub(r"<svg.*?</svg>", " ", body, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))


def test_the_card_shows_the_count_the_languages_and_the_name_and_no_other_number(built):
    page, card, board, parsed = built
    models = int(board.fact("models").num)
    shown = text_of(card)
    assert re.search(rf"實測 {models} 個語音辨識模型|實測 {models} 個語音 辨識模型", shown)
    for entry in parsed.languages.values():
        assert entry["name"]["zh"] in shown
    assert "合成評測" in shown  # [page] card.top
    numbers = re.findall(r"\d+", shown)
    assert numbers and set(numbers) == {str(models)}  # the count, and nothing else: no score, no rate, no date
    assert "%" not in shown and "i-notes" not in card  # and no caveat line: the card shows no score


def test_no_card_names_a_model_or_a_maker_or_the_contact(built):
    _, card, _, _ = built
    for name in ("Alpha Model", "Beta Model", "Gamma Model", "Maker A", "Maker B", "乙方", "variant", "變體"):
        assert name not in card
    assert "someone" not in card and "example.org" not in card


def test_the_card_fetches_nothing(built):
    _, card, _, _ = built
    assert "default-src 'none'" in card
    assert not re.search(r"""\s(src|href)\s*=|url\(\s*['"]?(?!#)|@import""", card)  # url(#coast): the clip path


def test_one_function_names_the_image_from_the_generated_date_and_the_head_uses_it(built):
    assert image_name("2026-12-26") == "card-20261226.png" and page_name("2026-12-26") == "card-20261226.html"
    assert NAMED.fullmatch(page_name("2026-12-26")) and not NAMED.fullmatch("card.html")
    with pytest.raises(ContractError, match="YYYY-MM-DD"):
        image_name("26 December")
    page, _, board, _ = built
    head = page.html.split("</head>", 1)[0]
    assert page.card == page_name(board.generated)
    for tag in ('property="og:image"', 'name="twitter:image"'):
        assert f'<meta {tag} content="{URL}{image_name(board.generated)}">' in head


def test_the_renderer_renders_only_a_card_page_the_build_named(tmp_path):
    stray = tmp_path / "card.html"
    stray.write_text("<!DOCTYPE html>", encoding="utf-8")
    with pytest.raises(SystemExit, match="not a card page"):
        asyncio.run(render(stray, None))


def test_the_island_is_drawn_from_the_packages_icon_and_a_missing_icon_stops_the_build(monkeypatch):
    outline = re.search(r'<path d="([^"]+)"', (ICON / OUTLINE).read_text(encoding="utf-8"))[1]
    assert f'<path d="{outline}"/>' in island_svg(400)
    monkeypatch.setattr(icon, "shipped", lambda folder: None)
    with pytest.raises(ContractError, match="the project icon is missing"):
        island_svg(400)


def test_the_copy_may_give_the_card_only_its_name(world, tmp_path):  # noqa: F811
    extra = '[page.card]\ntop = { zh = "名", en = "Name" }\nlines = [{ zh = "一", en = "one" }]\n'
    with pytest.raises(ContractError, match="card: unknown field 'lines'"):
        build(world, write_copy(tmp_path / "copy.toml", extra))
