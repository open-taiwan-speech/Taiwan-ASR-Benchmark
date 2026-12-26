import base64
import gzip
import json
import re
from pathlib import Path
from urllib.parse import unquote

import pytest

from twasr.cli import main
from twasr.report import REGISTRY, build_report, read_registry
from twasr.results import compare_runs, read_scored

RUN_JSON = {
    "engine": "fake",
    "model_id": "org/fake",
    "model_revision": "r1",
    "access": "open-weights",
    "uses_language_hint": True,
}
# Characters that are the same in Traditional and Simplified, so the normalised text equals the raw text.
ZH = "天天大雨"
ZH_ONE_WRONG = "天天大雪"
EN = "zebra quartz"
LOOP = " ".join(["zebra"] * 14)
EPISODES = 6


def segment(clip_id, language, text, video, **extra):
    reference_type = "mandarin_rendering" if language in ("nan-TW", "hak-TW") else "verbatim"
    return {
        "id": clip_id,
        "file_name": f"audio/{clip_id}.flac",
        "text": text,
        "text_raw": text,
        "language": language,
        "reference_type": reference_type,
        "source_video_id": video,
        "duration": 5.0 + 4 * int(clip_id[1:]),
        "start": 12.0,
        "programme": "節目",
        **extra,
    }


def write_dataset(path, segments):
    for record in segments:
        folder = path / record["language"]
        (folder / "audio").mkdir(parents=True, exist_ok=True)
        (folder / record["file_name"]).write_bytes(b"fLaC")
        with (folder / "metadata.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
    return path


def write_run(path, predictions, run_json=RUN_JSON):
    path.mkdir(parents=True)
    lines = "".join(json.dumps({"id": i, "text": text}, ensure_ascii=False) + "\n" for i, text in predictions.items())
    (path / "predictions.jsonl").write_text(lines, encoding="utf-8")
    (path / "run.json").write_text(json.dumps(run_json), encoding="utf-8")
    return path


def zh_segments(**extra):
    return [segment(f"z{n}", "zh-TW", ZH, f"vid{n}", **extra) for n in range(EPISODES)]


@pytest.fixture
def data(tmp_path):
    return write_dataset(tmp_path / "data", [*zh_segments(), segment("e0", "en", EN, "vidE")])


def all_right():
    return {**{f"z{n}": ZH for n in range(EPISODES)}, "e0": EN}


def scored(tmp_path, name, data, predictions, *extra, engine=None):
    run = write_run(tmp_path / f"run-{name}", predictions, {**RUN_JSON, "engine": engine or name})
    out = tmp_path / f"scored-{name}"
    assert main(["score", str(run), "--dataset", str(data), "-o", str(out), *extra]) == 0
    return out


def report(*args):
    return main(["report", *map(str, args)])


def payload(path: Path) -> dict:
    """The data the page reads: the gzip-compressed JSON inlined in base64."""
    blob = re.search(r'<script id="twasr-data" type="application/octet-stream">([^<]*)</script>', path.read_text())
    return json.loads(gzip.decompress(base64.b64decode(blob[1])))


def run_named(page, name):
    (found,) = [run for run in page["runs"] if run["name"] == name]
    return found


def language(run, code):
    (found,) = [row for row in run["languages"] if row["language"] == code]
    return found


def test_private_report_holds_every_clip_aligned_with_audio_linked_from_the_report(tmp_path, capsys):
    data = write_dataset(tmp_path / "data set #1", [*zh_segments(), segment("e0", "en", EN, "vidE")])
    a = scored(tmp_path, "a", data, {**all_right(), "z0": ZH_ONE_WRONG})
    b = scored(tmp_path, "b", data, all_right())
    out = tmp_path / "reports" / "check.private.html"
    assert report(a, b, "--dataset", data, "-o", out) == 0
    page = payload(out)
    clips = page["clips"]
    assert page["mode"] == "private"
    assert clips["id"] == [*(f"z{n}" for n in range(EPISODES)), "e0"]
    assert clips["reference"][0] == ZH
    for relative, clip_id, folder in zip(clips["audio"], clips["id"], ["zh-TW"] * EPISODES + ["en"], strict=True):
        assert " " not in relative and "#" not in relative
        assert (out.parent / unquote(relative)).resolve() == (data / folder / "audio" / f"{clip_id}.flac").resolve()
        assert not Path(relative).is_absolute()
    # z0: "天天大雨" read as "天天大雪", one substitution after three matches.
    assert run_named(page, "a")["clips"]["a"][0] == ["===S", ["天", "天", "大", "雨", "雪"]]
    assert run_named(page, "b")["clips"]["s"][0] == 0
    html = out.read_text()
    assert "PRIVATE" in html and "私人報告" in html
    printed = capsys.readouterr()
    assert "PRIVATE report" in printed.out and "Never commit, upload or share it" in printed.out


def test_shareable_report_holds_no_text_no_clip_ids_and_no_audio_links(data, tmp_path):
    a = scored(tmp_path, "a", data, {**all_right(), "z0": ZH_ONE_WRONG, "e0": "zebra quarts"})
    b = scored(tmp_path, "b", data, all_right())
    out = tmp_path / "share.html"
    assert report(a, b, "--dataset", data, "--shareable", "--raw", tmp_path / "run-a", "-o", out) == 0
    page = payload(out)
    decoded = json.dumps(page, ensure_ascii=False)
    for text in (ZH, ZH_ONE_WRONG, "天天", "zebra", "quart", ".flac", "audio/"):
        assert text not in decoded
        assert text not in out.read_text()
    assert '"z0"' not in decoded and '"e0"' not in decoded
    assert "clips" not in page and all("clips" not in run for run in page["runs"])
    assert language(run_named(page, "a"), "zh-TW")["error_rate"] == pytest.approx(1 / 24)


def test_default_name_says_whether_the_report_is_private(data, tmp_path, monkeypatch, capsys):
    a = scored(tmp_path, "a", data, all_right())
    monkeypatch.chdir(tmp_path)
    assert report(a, "--dataset", data) == 0
    assert report(a, "--dataset", data, "--shareable") == 0
    assert (tmp_path / "twasr-report.private.html").exists()
    assert (tmp_path / "twasr-report.shareable.html").exists()
    capsys.readouterr()
    assert report(a, "--dataset", data, "-o", tmp_path / "report.html") == 0
    assert "does not say it is private" in capsys.readouterr().err


def test_the_page_makes_no_network_request(data, tmp_path):
    out = tmp_path / "r.private.html"
    assert report(scored(tmp_path, "a", data, all_right()), "--dataset", data, "-o", out) == 0
    html = out.read_text()
    assert "default-src 'none'" in html and "frame-src" not in html
    # The YouTube player is built only on a site without audio; this page's policy allows it no frame.
    urls = set(re.findall(r"https?://[^\s'\"`]+", html)) - {"http://www.w3.org/2000/svg"}
    assert all(url.startswith("https://www.youtube-nocookie.com/embed/${video}") for url in urls)
    assert not re.search(r"\b(fetch|XMLHttpRequest|import\(|WebSocket|sendBeacon)\b", html)


def test_pairs_carry_what_twasr_compare_reports(data, tmp_path):
    a = scored(tmp_path, "a", data, {**all_right(), **{f"z{n}": ZH_ONE_WRONG for n in range(EPISODES)}})
    b = scored(tmp_path, "b", data, all_right())
    out = tmp_path / "r.private.html"
    assert report(a, b, "--dataset", data, "-o", out) == 0
    (pair,) = payload(out)["pairs"]
    expected = {c.language: c for c in compare_runs(read_scored(a), read_scored(b)).comparisons}
    for row in pair["rows"]:
        c = expected[row["language"]]
        assert (row["difference"], row["p_value"], row["blocks"]) == (c.difference, c.p_value, c.blocks)
    zh = next(row for row in pair["rows"] if row["language"] == "zh-TW")
    assert zh["difference"] == pytest.approx(0.25)
    assert zh["p_value"] == pytest.approx(2 / 2**EPISODES)


def test_runs_scored_on_other_references_are_marked_and_not_compared(tmp_path):
    data = write_dataset(tmp_path / "data", zh_segments())
    changed = write_dataset(tmp_path / "changed", [*zh_segments()[1:], segment("z0", "zh-TW", ZH_ONE_WRONG, "vid0")])
    predictions = {f"z{n}": ZH for n in range(EPISODES)}
    a, b = scored(tmp_path, "a", data, predictions), scored(tmp_path, "b", data, predictions, engine="b")
    c = scored(tmp_path, "c", changed, predictions)
    out = tmp_path / "r.private.html"
    assert report(a, b, c, "--dataset", data, "-o", out) == 0
    page = payload(out)
    assert language(run_named(page, "a"), "zh-TW")["comparable"] is True
    marked = language(run_named(page, "c"), "zh-TW")
    assert (marked["comparable"], marked["dataset_ok"]) == (False, False)
    pair_ac = next(p for p in page["pairs"] if (p["a"], p["b"]) == (0, 2))
    assert pair_ac["rows"] == [] and pair_ac["error"] is None
    assert all(value is None for value in run_named(page, "c")["clips"]["s"])


def test_a_different_normaliser_is_marked_and_its_pairs_refused(data, tmp_path):
    a, b = scored(tmp_path, "a", data, all_right()), scored(tmp_path, "b", data, all_right())
    c = scored(tmp_path, "c", data, all_right())
    summary = json.loads((c / "summary.public.json").read_text())
    summary["normaliser_version"] = "twasr-norm-0.9"
    (c / "summary.public.json").write_text(json.dumps(summary))
    out = tmp_path / "r.private.html"
    assert report(a, b, c, "--dataset", data, "-o", out) == 0
    page = payload(out)
    assert page["normaliser_version"] != "twasr-norm-0.9"
    assert language(run_named(page, "c"), "zh-TW")["comparable"] is False
    assert "normalisers" in next(p for p in page["pairs"] if (p["a"], p["b"]) == (0, 2))["error"]


def test_default_and_include_excluded_scorings_of_one_run_merge(tmp_path):
    flagged = segment("z9", "zh-TW", ZH, "vid0", scored=False, flag="language_mismatch")
    data = write_dataset(tmp_path / "data", [*zh_segments(), flagged])
    run = write_run(tmp_path / "run", {**{f"z{n}": ZH for n in range(EPISODES)}, "z9": ZH_ONE_WRONG})
    for name, extra in (("default", []), ("all", ["--include-excluded"])):
        assert main(["score", str(run), "--dataset", str(data), "-o", str(tmp_path / name), *extra]) == 0
    out = tmp_path / "r.private.html"
    assert report(tmp_path / "default", tmp_path / "all", "--dataset", data, "-o", out) == 0
    page = payload(out)
    (merged,) = page["runs"]
    assert (merged["include_excluded"], merged["flagged_clips"]) == (False, True)
    assert language(merged, "zh-TW")["error_rate"] == 0
    flags = dict(zip(page["clips"]["id"], page["clips"]["flag"], strict=True))
    assert flags["z9"] == "language_mismatch" and flags["z0"] is None
    assert merged["clips"]["s"][page["clips"]["id"].index("z9")] == 1


def test_raw_output_is_shown_only_from_the_file_that_was_scored(data, tmp_path, capsys):
    raw_text = "天天，大雨！"
    a = scored(tmp_path, "a", data, {**all_right(), "z0": raw_text})
    stranger = write_run(tmp_path / "stranger", all_right())
    out = tmp_path / "r.private.html"
    capsys.readouterr()
    assert report(a, "--dataset", data, "--raw", tmp_path / "run-a", stranger / "predictions.jsonl", "-o", out) == 0
    (run,) = payload(out)["runs"]
    assert run["clips"]["raw"][0] == raw_text
    assert "not the predictions file any of these results was scored with" in capsys.readouterr().err


def test_language_support_comes_from_the_registry(data, tmp_path):
    registry = tmp_path / "models"
    registry.mkdir()
    (registry / "fake.toml").write_text(
        'name = "a"\nmodel_id = "org/fake"\n'
        '[languages.zh-TW]\nsupport = "supported"\nmodel_language = "zh"\n'
        '[languages.en]\nsupport = "unsupported"\nmodel_language = "en"\nnote = "no English"\n'
        '[contamination]\nflag = "high"\nbasis = "same broadcasts"\n'
    )
    out = tmp_path / "r.private.html"
    assert report(scored(tmp_path, "a", data, all_right()), "--dataset", data, "--registry", registry, "-o", out) == 0
    (run,) = payload(out)["runs"]
    assert run["support"]["en"] == {"support": "unsupported", "note": "no English", "model_language": "en"}
    assert run["contamination"]["flag"] == "high"
    assert run["codes"] == {"zh-TW": "zh", "nan-TW": None, "hak-TW": None, "en": "en"}


def test_preview_runs_are_labelled_from_their_notes(data, tmp_path):
    run = write_run(tmp_path / "run", all_right(), {**RUN_JSON, "notes": "PREVIEW run, not a benchmark result."})
    assert main(["score", str(run), "--dataset", str(data), "-o", str(tmp_path / "out")]) == 0
    out = tmp_path / "r.private.html"
    assert report(tmp_path / "out", "--dataset", data, "--label", "trial <b>", "-o", out) == 0
    page = payload(out)
    assert page["runs"][0]["preview"] is True and page["label"] == "trial <b>"
    assert "<title>" in out.read_text() and "trial &lt;b&gt;" in out.read_text()


def test_error_anatomy_adds_up_to_the_summary_and_finds_runaway_output(data, tmp_path):
    a = scored(tmp_path, "a", data, {**all_right(), "z0": ZH_ONE_WRONG, "e0": LOOP})
    out = tmp_path / "r.private.html"
    assert report(a, "--dataset", data, "-o", out) == 0
    (run,) = payload(out)["runs"]
    for row in run["languages"]:
        anatomy = row["anatomy"]
        errors = row["substitutions"] + row["deletions"] + row["insertions"]
        assert sum(tally[0] for tally in anatomy["episodes"].values()) == errors
        assert sum(tally[1] for tally in anatomy["lengths"]) == row["reference_length"]
        assert anatomy["curve"][0] == 0 and anatomy["curve"][-1] == pytest.approx(1 if errors else 0)
    zh, en = language(run, "zh-TW"), language(run, "en")
    assert zh["anatomy"]["runaway"] == 0 and en["anatomy"]["runaway"] == 1
    # Six episodes of one clip each, one with an error: half the errors sit in a sixth of the clips.
    assert zh["anatomy"]["half"] == pytest.approx(1 / EPISODES)
    assert zh["anatomy"]["episodes"]["vid0"] == [1, 4, 1]


def test_a_dataset_that_is_not_the_scored_one_is_flagged(data, tmp_path, capsys):
    a = scored(tmp_path, "a", data, all_right())
    other = write_dataset(tmp_path / "other", [*zh_segments()[1:], segment("z0", "zh-TW", ZH_ONE_WRONG, "vid0")])
    write_dataset(other, [segment("e0", "en", EN, "vidE")])
    out = tmp_path / "r.private.html"
    capsys.readouterr()
    assert report(a, "--dataset", other, "-o", out) == 0
    (run,) = payload(out)["runs"]
    assert language(run, "zh-TW")["dataset_ok"] is False and language(run, "en")["dataset_ok"] is True
    assert "zh-TW was scored on references --dataset does not hold" in capsys.readouterr().err


def test_a_run_with_failed_clips_is_marked_incomplete(data, tmp_path, capsys):
    run = write_run(tmp_path / "run", all_right())
    lines = (run / "predictions.jsonl").read_text(encoding="utf-8").splitlines()
    lines[1] = json.dumps({"id": "z1", "text": "", "error": "timeout"})
    (run / "predictions.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert main(["score", str(run), "--dataset", str(data), "-o", str(tmp_path / "out")]) == 0
    capsys.readouterr()
    out = tmp_path / "r.private.html"
    assert report(tmp_path / "out", "--dataset", data, "-o", out) == 0
    (page_run,) = payload(out)["runs"]
    assert page_run["complete"] is False and language(page_run, "zh-TW")["failed_predictions"] == 1
    assert "1 failed predictions in zh-TW" in capsys.readouterr().err


def test_a_registry_that_is_not_there_is_refused_and_none_at_all_is_a_warning(data, tmp_path, capsys):
    a = scored(tmp_path, "a", data, all_right())
    out = tmp_path / "r.private.html"
    assert report(a, "--dataset", data, "--registry", tmp_path / "no-such-folder", "-o", out) == 1
    assert "no-such-folder: no such registry folder" in capsys.readouterr().err
    built = build_report([a], data, out, registry=None)
    assert any("no model registry" in warning for warning in built.warnings)


def test_both_reports_carry_where_each_model_comes_from_and_when_it_was_released(data, tmp_path):
    registry = tmp_path / "models"
    registry.mkdir()
    (registry / "fake.toml").write_text(
        'name = "a"\nmodel_id = "org/fake"\n[contamination]\nflag = "unknown"\nbasis = "undisclosed"\n'
        '[provenance]\nsource_url = "https://huggingface.co/org/fake"\nreleased = "2026-01-29"\n'
        'released_source = "https://example.org/news"\nrevision_date = "2026-01-28T03:17:06Z"\n'
    )
    a = scored(tmp_path, "a", data, all_right())
    for mode in ([], ["--shareable"]):
        out = tmp_path / f"r{len(mode)}.html"
        assert report(a, "--dataset", data, "--registry", registry, *mode, "-o", out) == 0
        (run,) = payload(out)["runs"]
        assert run["provenance"]["released"] == "2026-01-29", mode
        assert run["provenance"]["revision_date"] == "2026-01-28T03:17:06Z", mode


def test_the_registry_marks_its_experiments():
    models = read_registry(REGISTRY)
    experiments = sorted({entry["name"] for entry in models.values() if entry["experiment"]})
    assert "breeze-asr-26-autodetect" in experiments and "taiwan-tongues-asr-ce-api" in experiments
    assert not models["breeze-asr-26"]["experiment"] and not models["taiwan-tongues-asr-ce"]["experiment"]


def test_aligned_han_text_shows_the_captions_characters_and_traditional_output():
    from twasr.normalize.han import normalize_han, script_counts, tokenize_han
    from twasr.report import _alignment, display_tokens, taiwan_text
    from twasr.score import Utterance, _score_utterance

    reference = "臺灣的著作，乾隆年間，2026年有3個人；妳們說頭髮。"
    output = "台湾的着作乾隆年间2026年有三个人你们说头发好"
    folded = tokenize_han(normalize_han(reference))
    shown = display_tokens(reference, folded)
    assert "".join(shown) == "臺灣的著作乾隆年間二零二六年有三個人妳們說頭髮"  # the caption's own characters
    assert tokenize_han(normalize_han("".join(shown))) == folded  # folding the display gives back what was scored
    hyp = tokenize_han(normalize_han(output))
    hyp_shown = display_tokens(output, hyp, taiwan=True)
    assert script_counts("".join(hyp_shown)).simplified == 0 and "".join(hyp_shown).startswith("臺灣")
    assert tokenize_han(normalize_han("".join(hyp_shown))) == hyp
    # s2tw writes 链 as 鍊, which folds to 炼; the display keeps a glyph that folds back to what was scored
    assert [normalize_han(char) for char in display_tokens("链", ["链"], taiwan=True)] == ["链"]
    # characters both scripts use are shown as Taiwan writes them when the output is in Simplified, so an
    # output that says what the caption says shows as plain matches; a Traditional output keeps its own
    same = _score_utterance(Utterance("s", "zh-TW", "然後他們在裡面", "然后他们在里面", "v", "verbatim"))
    assert _alignment(same, "然後他們在裡面", "然后他们在里面") == ["=======", list("然後他們在裡面")]
    assert taiwan_text("皇后在這裡吃面") == "皇后在這裡吃面" and taiwan_text("皇后在这里吃面") == "皇后在這裡吃麵"
    # the normaliser folds 么 to 幺 and 麼 to 么; the output's 么 is still shown as Taiwan writes it
    assert display_tokens("冇么", [normalize_han(char) for char in "冇么"], taiwan=True) == ["冇", "麼"]

    row = _score_utterance(Utterance("c", "zh-TW", reference, output, "v", "verbatim"))
    ops, tokens = _alignment(row, reference, output)
    plain_ops, plain_tokens = _alignment(row)
    # the scorer's alignment is untouched: the same errors, in the same places
    assert [ops.count(op) for op in "SDI"] == [row.substitutions, row.deletions, row.insertions]
    assert ops.replace(":", "=") == plain_ops.replace(":", "=") and len(tokens) == len(plain_tokens) + ops.count(":")
    assert ":" in ops  # 臺 in the caption against 台 in the output: a match shown in each side's characters
    english = _score_utterance(Utterance("e", "en", "Hello, World!", "hello world", "v", "verbatim"))
    assert _alignment(english, "Hello, World!", "hello world") == _alignment(english)


def test_home_href_puts_a_link_back_to_the_results_page_at_the_top(data, tmp_path):
    a = scored(tmp_path, "a", data, all_right())
    out = tmp_path / "share.html"
    assert report(a, "--dataset", data, "--shareable", "-o", out) == 0
    assert 'class="home"' not in out.read_text().split("<body>")[1]
    assert report(a, "--dataset", data, "--shareable", "--home-href", "index.html", "-o", out) == 0
    body = out.read_text().split("<body>")[1]
    assert '<p class="home"><a href="index.html">← 返回結果報告 Back to results report</a></p>' in body
    assert body.index('class="home"') < body.index('id="app"')


@pytest.mark.parametrize("href", ["javascript:alert(1)", "http://example.org/", 'x" onclick="y', "data:text/html,x"])
def test_home_href_refuses_anything_but_https_or_a_relative_path(data, tmp_path, href, capsys):
    a = scored(tmp_path, "a", data, all_right())
    assert report(a, "--dataset", data, "--shareable", "--home-href", href, "-o", tmp_path / "s.html") != 0
    assert "--home-href" in capsys.readouterr().err
    assert not (tmp_path / "s.html").exists()


def test_a_shareable_report_asks_not_to_be_indexed_unless_told_and_a_private_one_always_does(data, tmp_path, capsys):
    a = scored(tmp_path, "a", data, all_right())
    robots = '<meta name="robots" content="noindex, nofollow, noarchive">'
    out = tmp_path / "share.html"
    assert report(a, "--dataset", data, "--shareable", "-o", out) == 0
    assert robots in out.read_text()
    assert report(a, "--dataset", data, "--shareable", "--index", "-o", out) == 0
    assert "robots" not in out.read_text().split("</head>")[0]
    private = tmp_path / "r.private.html"
    assert report(a, "--dataset", data, "--index", "-o", private) != 0
    assert "--index is for a --shareable report" in capsys.readouterr().err and not private.exists()
    assert report(a, "--dataset", data, "-o", private) == 0
    assert robots in private.read_text()


def test_a_shareable_report_carries_the_project_icon_inline_and_a_private_one_none(data, tmp_path):
    import base64

    from twasr.announce.icon import load_icons

    a = scored(tmp_path, "a", data, all_right())
    out, private = tmp_path / "share.html", tmp_path / "r.private.html"
    assert report(a, "--dataset", data, "--shareable", "-o", out) == 0
    assert report(a, "--dataset", data, "-o", private) == 0
    head = out.read_text().split("</head>")[0]
    icons = load_icons()
    assert f"data:image/svg+xml;base64,{base64.b64encode(icons.svg).decode()}" in head
    assert f"data:image/png;base64,{base64.b64encode(icons.png32).decode()}" in head
    assert '<link rel="icon" href="data:,">' in private.read_text().split("</head>")[0]


def test_a_shareable_report_carries_none_of_the_gated_sites_wording_shown_or_not(data, tmp_path):
    """A shareable report is published, and a script inlined in a page is part of the page: the gated site's
    rights and removal text is left out of it, as it is out of a public site. A private report keeps it."""
    import re

    a = scored(tmp_path, "a", data, all_right())
    out, private = tmp_path / "share.html", tmp_path / "r.private.html"
    assert report(a, "--dataset", data, "--shareable", "-o", out) == 0
    assert report(a, "--dataset", data, "-o", private) == 0
    words = re.compile(r"下架|takedown|take down|removal|移除|gated-only", re.I)
    assert not words.search(out.read_text(encoding="utf-8"))
    assert "gated-only" in private.read_text(encoding="utf-8")
