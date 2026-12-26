from collections import Counter

import pytest

from dataset.captions import NO_SHIFT, Timing
from dataset.registry import Language, ReferenceType, RegistryError, load_registry, parse_registry

RECORD = """\
  - video_id: abcDEF12345
    url: https://www.youtube.com/watch?v=abcDEF12345
    language: nan-TW
    reference_type: mandarin_rendering
    subtitle_track: zh-TW
    channel: Example Channel
    programme: Example Programme
    episode: "7"
    genre: news
    publish_date: 2026-01-02
    rights_holder: Example Broadcaster
    license: YouTube Standard License, all rights reserved
"""


def registry(record: str = RECORD) -> str:
    return 'version: "0.0.1"\nsources:\n' + record


def test_valid_record_parses_into_typed_fields():
    [source] = parse_registry(registry()).sources
    assert source.language is Language.NAN_TW
    assert source.reference_type is ReferenceType.MANDARIN_RENDERING
    assert source.rights_holder == "Example Broadcaster"
    assert source.publish_date.isoformat() == "2026-01-02"
    assert source.exclude == ()


@pytest.mark.parametrize(
    "broken",
    [
        RECORD.replace("    rights_holder: Example Broadcaster\n", ""),
        RECORD.replace("rights_holder: Example Broadcaster", 'rights_holder: ""'),
        RECORD.replace("rights_holder: Example Broadcaster", 'rights_holder: "   "'),
        RECORD.replace("rights_holder: Example Broadcaster", "rights_holder:"),
    ],
    ids=["absent", "empty", "blank", "null"],
)
def test_record_without_rights_holder_is_rejected(broken):
    with pytest.raises(RegistryError, match="rights_holder"):
        parse_registry(registry(broken))


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("language: nan-TW", "language: nan"),
        ("reference_type: mandarin_rendering", "reference_type: translation"),
        ("genre: news", "genre: drama"),
        ("watch?v=abcDEF12345", "watch?v=abcDEF12345&list=PL1"),
        ("video_id: abcDEF12345", "video_id: short"),
        ("publish_date: 2026-01-02", "publish_date: soon"),
        ("    license:", "    licence: x\n    license:"),
        (
            '    episode: "7"\n',
            '    episode: "7"\n    exclude:\n      - {start: "00:00:05.000", end: "00:00:04.000", reason: x}\n',
        ),
    ],
    ids=["language", "reference_type", "genre", "url", "video_id", "date", "unknown_key", "exclude_order"],
)
def test_malformed_record_is_rejected(old, new):
    with pytest.raises(RegistryError):
        parse_registry(registry(RECORD.replace(old, new)))


def test_duplicate_video_id_is_rejected():
    with pytest.raises(RegistryError, match="duplicate"):
        parse_registry(registry(RECORD + RECORD))


def test_exclude_span_parses_to_milliseconds():
    text = RECORD + '    exclude:\n      - {start: "00:01:02.345", end: "01:00:00.000", reason: sung_lyric}\n'
    [source] = parse_registry(registry(text)).sources
    [span] = source.exclude
    assert (span.start_ms, span.end_ms, span.reason) == (62_345, 3_600_000, "sung_lyric")


def test_withdrawn_record_is_kept_out_of_the_active_sources():
    other = RECORD.replace("abcDEF12345", "xyzXYZ98765")
    reg = parse_registry(registry(RECORD + other + "    withdrawn: 2026-12-20\n"))
    assert [s.video_id for s in reg.sources] == ["abcDEF12345"]
    [gone] = reg.withdrawn
    assert (gone.video_id, gone.withdrawn.isoformat()) == ("xyzXYZ98765", "2026-12-20")


@pytest.mark.parametrize("value", ["soon", "2026-13-01", "", "20261220"])
def test_withdrawn_must_be_a_date(value):
    with pytest.raises(RegistryError):
        parse_registry(registry(RECORD + f"    withdrawn: {value}\n"))


def test_committed_registry_lists_the_86_videos_of_version_0_4_0():
    sources = load_registry().sources
    assert Counter(s.language for s in sources) == {"nan-TW": 20, "hak-TW": 24, "zh-TW": 21, "en": 21}
    for s in sources:
        expected = "mandarin_rendering" if s.language in ("nan-TW", "hak-TW") else "verbatim"
        assert s.reference_type == expected, s.video_id
        assert s.rights_holder, s.video_id


def test_caption_timing_is_optional_and_parses_to_whole_milliseconds():
    [plain] = parse_registry(registry()).sources
    assert plain.caption_timing == NO_SHIFT
    [shifted] = parse_registry(
        registry(RECORD + "    caption_timing: {offset_ms: -70, drift_ms_per_min: -64}\n")
    ).sources
    assert shifted.caption_timing == Timing(-70, -64)


@pytest.mark.parametrize("timing", ["{}", "{offset_ms: 0.5}", "{offset_ms: 9000}", "{lag: 100}", "900"])
def test_malformed_caption_timing_is_rejected(timing):
    with pytest.raises(RegistryError, match="caption_timing"):
        parse_registry(registry(RECORD + f"    caption_timing: {timing}\n"))
