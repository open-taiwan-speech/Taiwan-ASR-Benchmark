"""The hosted full report and the public viewer: what the build writes, what it withholds, what the findings
compute, what the access gate lets through, and what a public site may never carry. Synthetic text and audio
only."""

import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from dataset.registry import parse_registry
from hosted.__main__ import upload_source, withdrawn_site
from hosted.build import HEADERS, PLACEHOLDER, build, load_config, sample_clips, withdraw_sources
from hosted.public import check, fields_of, repeats, sides, unlisted
from twasr.contract import ContractError
from twasr.report import REGISTRY, read_registry, read_segments
from twasr.report.findings import render_findings

ZH, ZH_WRONG, ZH_FILLER = "天天大雨", "天天大雪", "那天天大雨"
EN, EN_HAN = "zebra quartz", "斑馬"
MARKUP = "<img src=x onerror=alert(1)>"
VIDEOS = [f"vid{n}aaaaaaa"[:11] for n in range(6)]  # six episodes, enough for an interval
ENGLISH = "engvideo000"
GATE = Path(__file__).parents[1] / "hosted" / "gate" / "functions" / "_middleware.js"


def segment(clip_id, language, text, video, **extra):
    rendering = language in ("nan-TW", "hak-TW")
    return {
        "id": clip_id,
        "file_name": f"audio/{clip_id}.flac",
        "text": text,
        "text_raw": text,
        "language": language,
        "reference_type": "mandarin_rendering" if rendering else "verbatim",
        "source_video_id": video,
        "duration": 12.0,
        "start": 61.5,
        "programme": "節目",
        **extra,
    }


def source(video, language):
    return (
        f"  - video_id: {video}\n    url: https://www.youtube.com/watch?v={video}\n    language: {language}\n"
        "    reference_type: verbatim\n    subtitle_track: zh-TW\n    channel: Channel\n    programme: Programme\n"
        '    genre: news\n    publish_date: 2026-01-02\n    rights_holder: "Broadcaster (B)"\n'
        "    license: YouTube Standard License, all rights reserved\n\n"
    )


@pytest.fixture
def world(tmp_path):
    """A dataset of six Mandarin episodes and one English one, three runs, and their sources."""
    data = tmp_path / "data"
    segments = [segment(f"z{n}", "zh-TW", ZH, video) for n, video in enumerate(VIDEOS)]
    segments.append(segment("e0", "en", EN, ENGLISH, scored=False, flag="reference_mismatch", review="auto"))
    segments.append(segment("e1", "en", EN, ENGLISH))
    for record in segments:
        folder = data / record["language"]
        (folder / "audio").mkdir(parents=True, exist_ok=True)
        (folder / record["file_name"]).write_bytes(b"fLaC" + record["id"].encode())
        with (folder / "metadata.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
    runs = tmp_path / "runs"
    everything = {**{f"z{n}": ZH for n in range(6)}, "e0": EN, "e1": EN}
    write_run(runs / "a", "whisper-large-v3", {**everything, "z0": ZH_WRONG, "z1": ZH_FILLER, "e1": MARKUP})
    write_run(runs / "b", "breeze-asr-26", {**everything, "z1": ZH_FILLER, "e1": EN_HAN})
    write_run(runs / "unfinished", "breeze-asr-25", {"z0": ZH, "z1": ZH})
    write_run(runs / "_work", "breeze-asr-25", everything)
    sources = tmp_path / "sources.yaml"
    sources.write_text(
        'version: "0.2.0"\n\nsources:\n' + "".join(source(v, "zh-TW") for v in VIDEOS) + source(ENGLISH, "en"),
        encoding="utf-8",
    )
    review = tmp_path / "review.tsv"
    review.write_text(
        "id\treview\tflag\tspoken_language\tevidence\ne0\tauto\treference_mismatch\t\twhisper_err=0.9\n",
        encoding="utf-8",
    )
    findings = tmp_path / "findings.toml"
    findings.write_text(FINDINGS, encoding="utf-8")
    config = tmp_path / "site.toml"
    config.write_text(
        f'project = "p"\nlabel = "test"\ndataset = "{data}"\nruns = ["{runs}"]\nout = "{tmp_path / "out"}"\n'
        f'findings = "{findings}"\ncontact = "owner@example.org"\n',
        encoding="utf-8",
    )
    public = tmp_path / "public.toml"
    public.write_text(
        f'project = "q"\nlabel = "test"\ndataset = "{data}"\nruns = ["{runs}"]\nout = "{tmp_path / "pub"}"\n'
        'contact = "owner@example.org"\npublic = true\naudio = false\nresults = "https://results.example.org/"\n'
        'repository = "https://repo.example.org/"\ndataset_url = "https://data.example.org/"\n'
        'publisher = "A Publisher"\nsample_per_language = 2\n',
        encoding="utf-8",
    )
    return {
        "config": load_config(config),
        "public": load_config(public),
        "sources": sources,
        "review": review,
        "data": data,
        "tmp": tmp_path,
    }


def write_run(path, engine, predictions):
    path.mkdir(parents=True)
    lines = "".join(json.dumps({"id": i, "text": t}, ensure_ascii=False) + "\n" for i, t in predictions.items())
    (path / "predictions.jsonl").write_text(lines, encoding="utf-8")
    info = {"engine": engine, "model_id": f"org/{engine}", "model_revision": "r", "access": "open-weights"}
    (path / "run.json").write_text(json.dumps({**info, "uses_language_hint": True}), encoding="utf-8")


FINDINGS = """
[[finding]]
id = "mandarin"
title = { en = "Whisper on Mandarin", zh = "華語" }
text.en = "CER {rate whisper-large-v3 zh-TW} vs {rate breeze-asr-26 zh-TW}: {diff whisper-large-v3 breeze-asr-26 zh-TW}"
text.zh = "差距 {diff_ci whisper-large-v3 breeze-asr-26 zh-TW}"
numbers = [{ label = "Shared floor", value = "shared zh-TW" }, { label = "Range", value = "rate @claimed zh-TW" }]
checks = ["lowest whisper-large-v3 zh-TW", "level whisper-large-v3 breeze-asr-26 zh-TW"]
examples = [{ clip = "z0", note = "one wrong character" }, { clip = "gone" }]

[[finding]]
id = "english"
title = "English"
text = "{clips breeze-asr-26 en only_han} of {clips breeze-asr-26 en} Han; shared tokens {shared_tokens zh-TW}."
"""


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """The public build reads the results report's card image from its page; tests never reach the network."""
    monkeypatch.setattr("hosted.public.read_card", lambda url: None)


def built(world, config="config", sample=None):
    sample = world[config].sample_per_language if sample is None else sample
    return build(world[config], sources_path=world["sources"], review_path=world["review"], sample=sample)


def test_the_site_keeps_every_text_out_of_the_page_and_the_index(world):
    report = built(world)
    public = world["config"].out / "public"
    assert [Path(run["folder"]).name for run in report["runs"]] == ["a", "b"]
    assert any("unfinished: not finished, clips without a prediction: zh-TW 4" in s for s in report["skipped"])
    page = (public / "index.html").read_text(encoding="utf-8")
    assert '<script src="hosted.js"></script>' in page and "<script>" not in page
    index = (public / "data" / "index.json").read_text(encoding="utf-8")
    counts = (public / "data" / "clips.json").read_text(encoding="utf-8")
    for text in (ZH, ZH_WRONG, EN, MARKUP, EN_HAN):
        assert text not in index and text not in counts and text not in page
    assert "clips" not in json.loads(index)  # the first view loads no clip
    assert "fetch(" not in (public / "app.js").read_text(encoding="utf-8")  # network code is in hosted.js only
    assert (public / "404.html").exists()  # else Pages answers any path with the page
    text = json.loads((public / "data" / "text" / ENGLISH / "e1.json").read_text(encoding="utf-8"))
    assert text["ids"] == ["e1"] and text["reference"] == [EN]
    assert [raw[0] for raw in text["raw"]] == [MARKUP, EN_HAN]  # each run's raw output, in run order
    for clip, video in [("z0", VIDEOS[0]), ("e1", ENGLISH)]:
        assert (public / "audio" / video / f"{clip}.flac").read_bytes() == b"fLaC" + clip.encode()
    clips = json.loads(counts)["clips"]
    assert clips["evidence"][clips["id"].index("e0")] == "whisper_err=0.9"
    assert clips["review"][clips["id"].index("e0")] == "auto"
    assert (world["config"].out / "gate" / "functions" / "_middleware.js").read_text() == GATE.read_text()


def test_every_response_is_marked_noindex_and_robots_are_turned_away(world):
    built(world)
    public = world["config"].out / "public"
    assert (public / "robots.txt").read_text() == "User-agent: *\nDisallow: /\n"
    headers = (public / "_headers").read_text()
    assert "X-Robots-Tag: noindex, nofollow, noarchive" in headers
    assert f"Content-Security-Policy: {HEADERS['Content-Security-Policy']}" in headers
    assert "frame-ancestors 'none'" in headers and "Referrer-Policy: no-referrer" in headers


def test_a_withdrawn_video_is_withheld_entirely(world):
    day = dt.date(2026, 12, 26)
    text, withdrawn = withdraw_sources(world["sources"].read_text(encoding="utf-8"), [VIDEOS[0], "notavideo00"], day)
    assert withdrawn == [VIDEOS[0]] and 'version: "0.3.0"' in text
    registry = parse_registry(text)  # the record stays, as the record of the takedown
    assert [(source.video_id, source.withdrawn) for source in registry.withdrawn] == [(VIDEOS[0], day)]
    assert VIDEOS[0] not in {source.video_id for source in registry.sources}
    assert withdraw_sources(text, [VIDEOS[0]], day) == (text, [])  # a second run changes nothing
    world["sources"].write_text(text, encoding="utf-8")
    report = built(world)
    assert report["withheld_videos"] == [VIDEOS[0]]
    public = world["config"].out / "public"
    # the removed clip's path serves an empty placeholder, which replaces any copy a data center still caches
    removed = {path for path in public.rglob("*") if path.is_file() and (VIDEOS[0] in str(path) or path.stem == "z0")}
    assert removed == {public / "data" / "text" / VIDEOS[0] / "z0.json", public / "audio" / VIDEOS[0] / "z0.flac"}
    assert {path.read_bytes() for path in removed} == {PLACEHOLDER}
    index = (public / "data" / "index.json").read_text(encoding="utf-8")
    counts = (public / "data" / "clips.json").read_text(encoding="utf-8")
    assert VIDEOS[0] not in index and VIDEOS[0] not in counts and "z0" not in json.loads(counts)["clips"]["id"]
    (finding,) = [f for f in json.loads(index)["findings"] if f["id"] == "mandarin"]
    assert [example["clip"] for example in finding["examples"]] == ["gone"]  # z0's example is left out


def test_the_site_is_never_written_inside_the_repository(tmp_path):
    config = tmp_path / "site.toml"
    config.write_text(
        'project = "p"\nlabel = "x"\ndataset = "/d"\nruns = []\nout = "site-out"\ncontact = "c"\n', encoding="utf-8"
    )
    with pytest.raises(ContractError, match="inside the repository"):
        load_config(config)


def test_findings_fill_in_numbers_from_the_runs_and_flag_what_no_longer_holds(world):
    report = built(world)
    index = json.loads((world["config"].out / "public" / "data" / "index.json").read_text(encoding="utf-8"))
    mandarin, english = index["findings"]
    # Run a reads z0 with one substitution and z1 with one insertion: 2 errors over 24 characters; run b 1.
    assert mandarin["text"]["en"] == "CER 8.3% vs 4.2%: +4.2"
    assert mandarin["text"]["zh"] == "差距 −6.5 至 +14.9"
    assert mandarin["title"] == {"en": "Whisper on Mandarin", "zh": "華語"}
    assert mandarin["numbers"][0]["value"]["en"] == "4.2"  # the shared filler: 1 of 24 characters
    assert mandarin["numbers"][1]["value"] == {"en": "4.2% to 8.3%", "zh": "4.2% 至 8.3%"}
    assert [check["holds"] for check in mandarin["checks"]] == [False, True]
    assert mandarin["holds"] is False and {"id": "mandarin", "holds": False} in report["findings"]
    assert [example["present"] for example in mandarin["examples"]] == [True, False]
    assert english["text"]["en"] == "1 of 1 Han; shared tokens 那."
    assert any("check failed: lowest whisper-large-v3 zh-TW" in warning for warning in report["warnings"])


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("{rate nobody zh-TW}", "no run named 'nobody'"),
        ("{speed whisper-large-v3 zh-TW}", "unknown fact 'speed'"),
        ("{clips whisper-large-v3 en tall}", "classes are"),
        ("{rate whisper-large-v3 xx}", "'xx' is not one of"),
    ],
)
def test_a_mistake_in_a_finding_stops_the_build(world, text, problem):
    findings = world["tmp"] / "bad.toml"
    findings.write_text(f'[[finding]]\nid = "x"\ntitle = "t"\ntext = "{text}"\n', encoding="utf-8")
    built(world)  # scores the runs once, below
    from hosted.build import discover, score

    segments = read_segments(world["data"])
    found = discover(world["config"].runs, {"zh-TW": {f"z{n}" for n in range(6)}, "en": {"e0", "e1"}})
    runs, texts = score(found.runs, world["data"])
    with pytest.raises(ContractError, match=problem):
        render_findings(findings, runs, texts, read_registry(REGISTRY), segments)


GATE_CHECK = """
import { onRequest } from %s;
const env = { TWASR_ACCESS_KEY: 'k'.repeat(43) };
async function call(path, init = {}, environment = env) {
  let reached = false;
  const next = async () => {
    reached = true;
    return new Response('content', { headers: { 'Content-Type': 'text/plain', 'Access-Control-Allow-Origin': '*' } });
  };
  const request = new Request('https://site.example' + path, init);
  const response = await onRequest({ request, env: environment, next });
  const headers = Object.fromEntries(response.headers);
  return { status: response.status, reached, headers, body: await response.text() };
}
const out = {};
out.page = await call('/');
out.data = await call('/data/index.json');
out.audio = await call('/audio/v/c.flac');
out.robots = await call('/robots.txt');
out.wrong = await call('/__signin', { method: 'POST', body: new URLSearchParams({ key: 'nope' }) });
out.right = await call('/__signin', { method: 'POST', body: new URLSearchParams({ key: 'k'.repeat(43) }) });
const session = out.right.headers['set-cookie'].split(';')[0];
out.signed = await call('/audio/v/c.flac', { headers: { Cookie: session } });
out.forged = await call('/data/index.json', { headers: { Cookie: 'twasr_session=' + 'A'.repeat(43) } });
const [expires, mac] = session.split('=')[1].split('.');
const stretched = `twasr_session=${Number(expires) + 86400}.${mac}`;
out.extended = await call('/data/index.json', { headers: { Cookie: stretched } });
const realNow = Date.now;
Date.now = () => realNow() + 31 * 24 * 3600 * 1000;
out.expired = await call('/data/index.json', { headers: { Cookie: session } });
Date.now = realNow;
out.unconfigured = await call('/data/index.json', { headers: { Cookie: session } }, {});
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the gate")
def test_the_gate_serves_nothing_without_the_key(tmp_path):
    script = tmp_path / "check.mjs"
    script.write_text(GATE_CHECK % json.dumps(GATE.as_uri()), encoding="utf-8")
    out = json.loads(subprocess.run(["node", str(script)], capture_output=True, text=True, check=True).stdout)
    assert (out["page"]["status"], out["page"]["headers"]["location"]) == (302, "/__signin")
    for name in ("data", "audio", "wrong", "forged", "extended", "expired"):
        assert out[name]["status"] == 401 and not out[name]["reached"]
    assert out["unconfigured"]["status"] == 503 and not out["unconfigured"]["reached"]
    assert out["robots"]["body"] == "User-agent: *\nDisallow: /\n"
    cookie = out["right"]["headers"]["set-cookie"]
    assert out["right"]["status"] == 303 and all(part in cookie for part in ("HttpOnly", "Secure", "SameSite=Lax"))
    assert "k" * 43 not in cookie
    signed = out["signed"]
    assert signed["reached"] and signed["status"] == 200 and signed["headers"]["content-type"] == "audio/flac"
    assert "access-control-allow-origin" not in signed["headers"]
    for response in out.values():
        assert "noindex" in response["headers"]["x-robots-tag"]
        assert response["headers"]["content-security-policy"] == HEADERS["Content-Security-Policy"]


def test_a_run_counts_as_claiming_a_language_only_where_it_scored_it(world):
    write_run(world["tmp"] / "runs" / "english-only", "whisper-large-v3-turbo", {"e0": EN, "e1": EN})
    report = built(world)
    assert "english-only" in [Path(run["folder"]).name for run in report["runs"]]
    index = json.loads((world["config"].out / "public" / "data" / "index.json").read_text(encoding="utf-8"))
    assert index["findings"][0]["numbers"][1]["value"]["en"] == "4.2% to 8.3%"  # the range of the two zh runs


def test_a_public_site_has_no_gate_no_audio_and_holds_only_listed_fields(world):
    report = built(world, "public")
    config = world["public"]
    public = config.out / "public"
    assert report["public"] is True and report["audio"] is False
    assert not (config.out / "gate").exists() and not (public / "audio").exists() and not list(public.rglob("*.flac"))
    assert (public / "hosted.js").read_text() == "'use strict';\n"  # replaces the earlier site's script in Pages' cache
    index = json.loads((public / "data" / "index.json").read_text(encoding="utf-8"))
    assert set(index) == {
        "format", "label", "generated", "normaliser_version", "publisher", "contact", "links", "sample",
        "languages", "runs", "sources",
    }  # fmt: skip
    assert index["publisher"] == "A Publisher" and index["contact"] == "owner@example.org"
    assert index["links"] == {"results": "https://results.example.org/", "repository": "https://repo.example.org/"}
    assert set(index["runs"][0]) == {"name", "engine", "experiment", "same_as", "support", "rates"}
    assert set(next(iter(index["sources"].values()))) == {"url", "channel", "programme", "episode", "published"}
    for path in sorted(public.rglob("*.json")):
        name = str(path.relative_to(public))
        assert not unlisted(json.loads(path.read_text(encoding="utf-8")), fields_of(name)), name
    headers = (public / "_headers").read_text()
    assert "X-Robots-Tag: noindex, nofollow" in headers and "! Access-Control-Allow-Origin" in headers
    assert "frame-src https://www.youtube-nocookie.com" in headers and "frame-ancestors 'none'" in headers
    assert (public / "robots.txt").read_text() == "User-agent: *\nDisallow: /\n"
    icons = Path(__file__).parents[1] / "assets" / "icon"
    assert (public / "icon.svg").read_bytes() == (icons / "icon-navy.svg").read_bytes()
    assert (public / "apple-touch-icon.png").read_bytes() == (icons / "icon-navy-180.png").read_bytes()


def test_a_field_off_the_list_is_refused():
    index = {"format": "x", "runs": [{"name": "a", "notes": "from /mnt/disk"}], "access": {"rights_holders": []}}
    assert unlisted(index, fields_of("data/index.json")) == [".runs[0].notes: not in FIELDS", ".access: not in FIELDS"]
    assert unlisted({"id": "c", "a": [{"x": 1}]}, fields_of("data/text/v/c.json")) == [
        ".a: an object where FIELDS lists a value"
    ]


def test_the_page_head_names_the_site_in_chinese_and_follows_the_index_switch(world, monkeypatch):
    built(world, "public")
    public = world["public"].out / "public"
    page = (public / "index.html").read_text(encoding="utf-8")
    assert '<html lang="zh-Hant-TW">' in page and "<title>逐句比較" in page
    assert '<meta property="og:locale" content="zh_TW">' in page and 'name="description"' in page
    assert '<meta name="robots" content="noindex' in page and "og:image" not in page
    text = world["tmp"] / "indexed.toml"
    text.write_text((world["tmp"] / "public.toml").read_text(encoding="utf-8") + "index = true\n", encoding="utf-8")
    world["indexed"] = load_config(text)
    monkeypatch.setattr("hosted.public.read_card", lambda url: url + "card-20261226.png")
    built(world, "indexed")
    page = (public / "index.html").read_text(encoding="utf-8")
    assert 'name="robots"' not in page and "X-Robots-Tag" not in (public / "_headers").read_text()
    assert (public / "robots.txt").read_text() == "User-agent: *\nAllow: /\n"
    assert '<meta property="og:image" content="https://results.example.org/card-20261226.png">' in page


def test_a_public_site_goes_up_without_any_code_that_pages_runs(world):
    built(world, "public")
    config = world["public"]
    assert upload_source(config, config.out / "public") == (config.out, "public")
    (config.out / "public" / "_worker.js").write_text("export default {}", encoding="utf-8")
    with pytest.raises(ContractError, match="must not carry code"):
        upload_source(config, config.out / "public")
    built(world)
    gated = world["config"]
    assert upload_source(gated, gated.out / "public") == (gated.out / "gate", "../public")


def test_a_withdrawn_site_holds_no_data_and_covers_every_path_of_the_site(world):
    built(world, "public")
    public = world["public"].out / "public"
    site = withdrawn_site(world["public"])
    data = [path.relative_to(public) for path in public.rglob("*") if path.is_file() and path.suffix == ".json"]
    assert data and all((site / path).read_bytes() == PLACEHOLDER for path in data)
    assert {(site / name).read_bytes() for name in ("app.js", "icon-32.png")} == {PLACEHOLDER}
    headers = (site / "_headers").read_text(encoding="utf-8")
    assert "! Access-Control-Allow-Origin" in headers and "X-Robots-Tag: noindex" in headers
    page = (site / "index.html").read_text(encoding="utf-8")
    assert world["public"].contact in page and "<script" not in page


# Owner decision of 2026-12-26: no served file of the public site speaks of removal, permission, licence or terms,
# carries the private or gated report's wording, or names a path, a hash or an access key. The clip text files are
# the exception: they hold captions and model output.
UNSAID = re.compile(
    r"下架|移除|takedown|removal|permission|授權|使用條款|licen[cs]e|access key|勿|local path|sha256|/mnt/|/home/", re.I
)


def test_no_served_file_speaks_of_removal_or_permission_or_ships_gated_code(world):
    built(world, "public")
    public = world["public"].out / "public"
    for path in public.rglob("*"):
        served = path.name != "_headers"  # Pages reads _headers and serves it to no one
        if served and path.is_file() and path.suffix != ".png" and "text" not in path.relative_to(public).parts:
            assert not UNSAID.search(path.read_text(encoding="utf-8")), path.relative_to(public)
    script = (public / "app.js").read_text(encoding="utf-8")
    assert "__signin" not in script and ".flac" not in script and "rights" not in script
    node = shutil.which("node")
    if node:
        subprocess.run([node, "--check", str(public / "app.js")], check=True)
    built(world)  # the gated site keeps all of it
    gated = world["config"].out / "public"
    assert "rights_contact" in (gated / "app.js").read_text(encoding="utf-8")
    assert all(
        "license" in record for record in json.loads((gated / "data" / "index.json").read_text())["sources"].values()
    )


def test_the_build_check_refuses_forbidden_wording_a_clip_outside_the_sample_and_wrong_marks(world):
    built(world, "public")
    public = world["public"].out / "public"
    files = {str(path.relative_to(public)): path.read_bytes() for path in public.rglob("*") if path.is_file()}
    clips = json.loads(files["data/clips.json"])
    assert check(files, {"z5"} - set(clips["clips"]["id"]) or {"nothere"}) == []
    shown = clips["clips"]["id"][0]
    script = files["app.js"].decode() + "\nconst X = '請勿轉傳';"
    counts = json.loads(files["data/clips.json"])
    counts["runs"][0]["s"][0] += 1
    problems = check({**files, "app.js": script.encode(), "data/clips.json": json.dumps(counts).encode()}, {shown})
    assert "app.js: says '勿'" in problems
    assert f"clip {shown} is outside the sample but named in the site" in problems
    assert any(problem.startswith(f"{shown} run 0: ") and "S marks" in problem for problem in problems)


def test_a_simplified_output_is_shown_in_taiwan_traditional_and_its_raw_text_as_written(world):
    simplified = "然后他们在里面"
    for n in range(6):
        write_run(world["tmp"] / "runs" / f"s{n}", "qwen3-asr-1-7b", {**{f"z{k}": ZH for k in range(6)}, "e0": EN})
    shutil.rmtree(world["tmp"] / "runs" / "s1")
    for n in range(2, 6):
        shutil.rmtree(world["tmp"] / "runs" / f"s{n}")
    run = world["tmp"] / "runs" / "s0"
    write_run(run.with_name("s9"), "qwen3-asr-1-7b", {**{f"z{k}": simplified for k in range(6)}, "e0": EN, "e1": EN})
    shutil.rmtree(run)
    built(world, "public")
    public = world["public"].out / "public"
    clips = json.loads((public / "data" / "clips.json").read_text(encoding="utf-8"))
    names = [run["name"] for run in json.loads((public / "data" / "index.json").read_text())["runs"]]
    k = clips["clips"]["language"].index("zh-TW")
    text = json.loads(
        (public / "data" / "text" / clips["clips"]["block"][k] / f"{clips['clips']['id'][k]}.json").read_text()
    )
    r = names.index("qwen3-asr-1-7b")
    assert text["raw"][r] == simplified and clips["runs"][r]["simplified"][k] == 1
    hyps = [token for token in sides(text["a"][r])[2] if token]
    assert "".join(hyps) == "然後他們在裡面"


def test_a_public_site_needs_its_links(world):
    text = world["tmp"] / "bare.toml"
    text.write_text(
        f'project = "q"\nlabel = "x"\ndataset = "/d"\nruns = []\nout = "{world["tmp"] / "o"}"\ncontact = "c"\n'
        "public = true\n",
        encoding="utf-8",
    )
    with pytest.raises(ContractError, match="needs results, repository, dataset_url"):
        load_config(text)


def test_no_served_file_names_a_path_on_this_machine_and_run_notes_stay_out(world):
    run = world["tmp"] / "runs" / "a" / "run.json"
    info = json.loads(run.read_text(encoding="utf-8"))
    run.write_text(json.dumps({**info, "notes": "merged from /mnt/disk/runs/a, see notes"}), encoding="utf-8")
    built(world, "public")
    index = (world["public"].out / "public" / "data" / "index.json").read_text(encoding="utf-8")
    assert "/mnt/disk" not in index and "merged from" not in index
    built(world)
    gated = (world["config"].out / "public" / "data" / "index.json").read_text(encoding="utf-8")
    assert "merged from [local path], see notes" in gated
    (world["tmp"] / "runs" / "b" / "predictions.jsonl").write_text(
        "".join(json.dumps({"id": i, "text": f"saved in {world['data']}"}) + "\n" for i in ["e0", "e1"]),
        encoding="utf-8",
    )
    with pytest.raises(ContractError, match="names paths on this machine"):
        built(world, "public")


def test_a_public_site_never_serves_audio(world):
    text = world["tmp"] / "loud.toml"
    text.write_text(
        f'project = "q"\nlabel = "x"\ndataset = "/d"\nruns = []\nout = "{world["tmp"] / "o"}"\ncontact = "c"\n'
        'public = true\naudio = true\nresults = "https://r.example/"\nrepository = "https://g.example/"\n'
        'dataset_url = "https://d.example/"\n',
        encoding="utf-8",
    )
    with pytest.raises(ContractError, match="never serves audio"):
        load_config(text)


def sample_world(sizes, unscored=1):
    """Clips of one language over episodes of the given scored sizes, each with `unscored` unscored clips."""
    clips = {"id": [], "language": [], "block": [], "scored": []}
    for n, size in enumerate(sizes):
        for k in range(size + unscored):
            for name, value in (("id", f"v{n}_{k}"), ("language", "zh-TW"), ("block", f"v{n}"), ("scored", k < size)):
                clips[name].append(value)
    return clips


def test_a_sample_follows_the_episodes_in_proportion_and_is_the_same_every_time():
    clips = sample_world([2, 4, 6, 8])
    rows = sample_clips(clips, 10)
    assert rows == sample_clips(clips, 10) and rows != sample_clips(clips, 10, seed="other")
    chosen = [clips["block"][i] for i in rows]
    assert [chosen.count(f"v{n}") for n in range(4)] == [1, 2, 3, 4]  # half of each episode's scored clips
    assert all(clips["scored"][i] for i in rows)  # a clip the dataset leaves out of scoring is never picked
    small = sample_world([1, 19])
    assert sorted(small["block"][i] for i in sample_clips(small, 4)) == ["v0", "v1", "v1", "v1"]  # every episode
    assert len(sample_clips(sample_world([3]), 10)) == 3  # fewer clips than asked: all of them


def test_a_sample_never_looks_at_how_a_model_did():
    import inspect

    assert list(inspect.signature(sample_clips).parameters) == ["clips", "per_language", "seed"]
    clips = sample_world([5, 5])
    with_scores = {**clips, "rate": [0.9] * len(clips["id"])}
    assert sample_clips(clips, 4) == sample_clips(with_scores, 4)


def test_a_sampled_site_holds_the_text_of_the_sample_only_and_the_scores_of_every_clip(world):
    full = built(world)
    rates = {
        run["name"]: {row["language"]: row["error_rate"] for row in run["languages"]}
        for run in json.loads((world["config"].out / "public" / "data" / "index.json").read_text())["runs"]
    }
    report = built(world, "public")
    public = world["public"].out / "public"
    counts = json.loads((public / "data" / "clips.json").read_text(encoding="utf-8"))
    index = json.loads((public / "data" / "index.json").read_text(encoding="utf-8"))
    assert report["sample"] == {"per_language": 2, "clips": 3, "of": full["clips"], "seed": "twasr-public-sample-1"}
    assert sorted(counts["clips"]["language"]) == ["en", "zh-TW", "zh-TW"]  # e0 is excluded, so en has one
    assert all(len(run["s"]) == 3 for run in counts["runs"])
    texts = sorted(path.stem for path in (public / "data" / "text").rglob("*.json"))
    assert texts == sorted(counts["clips"]["id"])
    assert {run["name"]: run["rates"] for run in index["runs"]} == rates  # scores count every clip
    with pytest.raises(ContractError, match="a public site shows a sample"):
        build(world["public"], sources_path=world["sources"], review_path=world["review"], sample=None)


def test_an_experiment_is_said_to_repeat_a_model_only_when_every_clip_of_the_site_agrees():
    def run(name, raw, experiment=False):
        return {"name": name, "experiment": experiment, "clips": {"raw": raw}}

    runs = [
        run("model", ["a", "b", None]),
        run("other", ["a", "c", None]),
        run("same", ["a", "b", None], experiment=True),
        run("close", ["a", "c", "d"], experiment=True),
        run("empty", None, experiment=True),
    ]
    assert repeats(runs) == {"same": "model"}
