from pathlib import Path

from dataset import build, overlap
from dataset.captions import clean_cues, parse_vtt
from dataset.registry import parse_registry

INTRO = "歡迎收看本節目，我們今天要帶大家到現場。"
OUTRO = "感謝收看，我們下週同一時間再見。"


def _record(video_id: str, episode: str, programme: str = "Example Programme") -> str:
    return f"""\
  - video_id: {video_id}
    url: https://www.youtube.com/watch?v={video_id}
    language: zh-TW
    reference_type: verbatim
    subtitle_track: zh-TW
    channel: Example Channel
    programme: {programme}
    episode: "{episode}"
    genre: news
    publish_date: 2026-03-01
    rights_holder: Example Broadcaster
    license: YouTube Standard License, all rights reserved
"""


def _registry(*records: str):
    return parse_registry('version: "0.0.1"\nsources:\n' + "".join(records))


def _body(seed: int, sentences: int = 60) -> list[str]:
    """Distinct sentences: each mixes characters chosen by the seed, so two seeds share no long run."""
    han = "天地玄黃宇宙洪荒日月盈昃辰宿列張寒來暑往秋收冬藏閏餘成歲律呂調陽雲騰致雨露結為霜金生麗水玉出崑岡"
    return [
        "".join(han[(seed * 7 + i * 13 + j * (seed + 3)) % len(han)] for j in range(18)) + "。"
        for i in range(sentences)
    ]


def _vtt(lines: list[str]) -> str:
    def at(i: int, ms: str) -> str:
        return f"00:{i // 30:02d}:{i % 30 * 2:02d}.{ms}"

    cues = [f"{at(i, '000')} --> {at(i, '900')}\n{line}\n" for i, line in enumerate(lines)]
    return "WEBVTT\n\n" + "\n".join(cues)


def _cues(lines: list[str]):
    return clean_cues(parse_vtt(_vtt(lines)), duration_ms=10**9)


def _build_with(tmp_path: Path, monkeypatch, registry, captions: dict[str, list[str]]) -> int:
    def prepare(source, data_dir):
        return build.Prepared(tmp_path / "none.flac", 10**9, _cues(captions[source.video_id]), {})

    monkeypatch.setattr(build, "_prepare", prepare)
    return build.build(registry, tmp_path / "data", 1, tmp_path / "manifest", {})


def _assert_nothing_cut(tmp_path: Path):
    data = tmp_path / "data"
    assert not [p for p in data.rglob("*.flac")]
    assert not (data / "rebuild_manifest").exists()
    assert not (tmp_path / "manifest").exists()


def test_build_fails_on_reupload(tmp_path, monkeypatch, capsys):
    episode = [INTRO, *_body(1), OUTRO]
    registry = _registry(_record("aaaaaaaaaaa", "101"), _record("bbbbbbbbbbb", "2026-03-02", "Other Programme"))
    assert _build_with(tmp_path, monkeypatch, registry, {"aaaaaaaaaaa": episode, "bbbbbbbbbbb": episode}) == 2
    assert "aaaaaaaaaaa bbbbbbbbbbb captions 1.0" in capsys.readouterr().err
    _assert_nothing_cut(tmp_path)


def test_build_fails_on_segment_of_used_episode(tmp_path, monkeypatch):
    whole = [INTRO, *_body(2), OUTRO]
    segment = whole[20:32]  # one story of the episode, uploaded on its own
    registry = _registry(_record("aaaaaaaaaaa", "101"), _record("bbbbbbbbbbb", "2026-03-09", "Clips"))
    assert _build_with(tmp_path, monkeypatch, registry, {"aaaaaaaaaaa": whole, "bbbbbbbbbbb": segment}) == 2
    _assert_nothing_cut(tmp_path)


def test_build_fails_on_duplicate_candidates(tmp_path, monkeypatch, capsys):
    """Two uploads of one broadcast episode fail on the episode alone, whatever their captions say."""
    registry = _registry(_record("aaaaaaaaaaa", "101"), _record("bbbbbbbbbbb", "101"))
    captions = {"aaaaaaaaaaa": [INTRO, *_body(3), OUTRO], "bbbbbbbbbbb": [INTRO, *_body(4), OUTRO]}
    assert _build_with(tmp_path, monkeypatch, registry, captions) == 2
    assert "aaaaaaaaaaa bbbbbbbbbbb episode" in capsys.readouterr().err
    _assert_nothing_cut(tmp_path)


def test_distinct_episodes_with_shared_intro_pass():
    a = [INTRO, *_body(5), OUTRO]
    b = [INTRO, *_body(6), OUTRO]
    registry = _registry(_record("aaaaaaaaaaa", "101"), _record("bbbbbbbbbbb", "102"))
    assert overlap.check(registry.sources, {"aaaaaaaaaaa": _cues(a), "bbbbbbbbbbb": _cues(b)}) == []
    assert (
        0
        < overlap.share(
            overlap.caption_shingles(_cues(a), registry.sources[0].language),
            overlap.caption_shingles(_cues(b), registry.sources[0].language),
        )
        < overlap.THRESHOLD
    )


def test_version_0_3_0_episodes_cut_into_stories_may_share_an_episode():
    shared = sorted(overlap.SHARED_EPISODES[0])
    registry = _registry(*(_record(v, "1024") for v in shared))
    assert overlap.episode_repeats(registry.sources) == []


def test_shingles_ignore_punctuation_spaces_and_case():
    from dataset.registry import Language

    assert overlap.shingles("One, two three FOUR five six seven", Language.EN) == {
        "one two three four five six",
        "two three four five six seven",
    }
    assert overlap.shingles("我們的，島 今天在這裡", Language.ZH_TW) == {"我們的島今天在這", "們的島今天在這裡"}
