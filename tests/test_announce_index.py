"""Search indexing behind one switch: every build asks search engines not to index the page, in a robots meta tag
and in the _headers file beside it, from one value; only --index, which needs --url, lifts both."""

import re

import pytest

from tests.test_announce import COPY, build, world, write_copy  # noqa: F401  (world is a fixture)
from twasr.announce.render import HEADERS
from twasr.cli import main
from twasr.contract import ContractError

URL = "https://results.example.org/"


def robots_meta(html: str) -> str | None:
    found = re.search(r'<meta name="robots" content="([^"]+)">', html.split("</head>", 1)[0])
    return found[1] if found else None


def robots_header(headers: str) -> str | None:
    found = re.search(r"^\s+X-Robots-Tag: (.+)$", headers, re.M)
    return found[1] if found else None


def test_by_default_the_page_and_its_header_file_say_noindex_with_one_value(world, tmp_path):  # noqa: F811
    for url in (None, URL):
        page = build(world, write_copy(tmp_path / "copy.toml", text=COPY), url=url)
        headers = page.beside[HEADERS]
        assert robots_meta(page.html) == robots_header(headers) == "noindex, nofollow"
        assert headers.startswith("/*\n")  # every path beside the page, the viewer included


def test_index_with_url_drops_the_tag_and_the_header_and_keeps_the_canonical_link(world, tmp_path):  # noqa: F811
    page = build(world, write_copy(tmp_path / "copy.toml", text=COPY), url=URL, index=True)
    assert robots_meta(page.html) is None and "noindex" not in page.html.split("</head>", 1)[0]
    assert robots_header(page.beside[HEADERS]) is None and "noindex" not in page.beside[HEADERS]
    assert f'<link rel="canonical" href="{URL}">' in page.html


def test_index_without_url_is_refused(world, tmp_path):  # noqa: F811
    with pytest.raises(ContractError, match="--index needs --url"):
        build(world, write_copy(tmp_path / "copy.toml", text=COPY), index=True)


def test_the_command_writes_the_header_file_beside_the_page_in_both_states(world, tmp_path, capsys):  # noqa: F811
    copy = write_copy(tmp_path / "copy.toml", text=COPY)
    args = ["announce", *map(str, world["results"]), "--dataset", str(world["data"]), "--copy", str(copy)]
    args += ["--registry", str(world["registry"])]
    out = tmp_path / "site" / "index.html"
    assert main([*args, "-o", str(out)]) == 0
    assert robots_header((out.parent / HEADERS).read_text(encoding="utf-8")) == "noindex, nofollow"
    assert main([*args, "--url", URL, "--index", "-o", str(out)]) == 0  # the same folder: the header file is replaced
    assert robots_header((out.parent / HEADERS).read_text(encoding="utf-8")) is None
    assert robots_meta(out.read_text(encoding="utf-8")) is None
    assert main([*args, "--index", "-o", str(out)]) != 0
    assert "--index needs --url" in capsys.readouterr().err


def test_the_robots_header_covers_every_file_but_the_link_preview_image(world, tmp_path):  # noqa: F811
    page = build(world, write_copy(tmp_path / "copy.toml", text=COPY), url=URL)
    image = page.card.replace(".html", ".png")
    assert page.beside[HEADERS] == f"/*\n  X-Robots-Tag: noindex, nofollow\n\n/{image}\n  ! X-Robots-Tag\n"


def test_the_page_for_an_unknown_path_is_never_indexed_links_home_and_fetches_nothing(world, tmp_path):  # noqa: F811
    copy = write_copy(tmp_path / "copy.toml", text=COPY)
    for options, home in (({}, "/"), ({"url": URL}, URL), ({"url": URL, "index": True}, URL)):
        missing = build(world, copy, **options).beside["404.html"]
        assert robots_meta(missing) == "noindex, nofollow"  # even beside a page that may be indexed
        assert missing.count(f'<a href="{home}">') == 2  # once in Chinese, once in English
        assert "找不到這個頁面" in missing and "Page not found" in missing
        assert "<script" not in missing and "{{" not in missing
        assert not re.search(r'(?:src|href)="(?!data:|/"|https://results\.example\.org/")', missing)
        assert "default-src 'none'" in missing


def test_only_a_page_that_may_be_indexed_has_a_robots_txt_and_it_allows_everything(world, tmp_path):  # noqa: F811
    copy = write_copy(tmp_path / "copy.toml", text=COPY)
    assert "robots.txt" not in build(world, copy, url=URL).beside
    robots = build(world, copy, url=URL, index=True).beside["robots.txt"]
    assert robots == "User-agent: *\nAllow: /\n" and "Disallow" not in robots
