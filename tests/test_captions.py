# Every cue text in this file is invented for the tests. Never paste real caption lines here.
import pytest

from dataset.captions import CleanCue, Cue, Drop, Edit, Residue, Timing, clean_cues, clean_text, parse_vtt, residue

VTT = """WEBVTT
Kind: captions
Language: zh-TW

00:00:01.000 --> 00:00:02.500
第一行字幕

01:02:03.004 --> 01:02:05.000 align:start position:0%
上面一行
下面一行

00:03.000 --> 00:04.250
<c>tagged</c> words&nbsp;and&amp;more
"""


def test_parse_vtt_reads_times_and_payloads():
    cues = parse_vtt(VTT)
    assert [(c.start_ms, c.end_ms) for c in cues] == [(1000, 2500), (3000, 4250), (3723004, 3725000)]
    assert cues[0].raw == "第一行字幕"
    assert cues[1].raw == "tagged words\xa0and&more"
    assert cues[2].raw == "上面一行\n下面一行"


# An uploader's SRT file lost a blank line, so cue 19 was pasted into cue 18 with its arrow escaped.
PASTED_SRT = """WEBVTT

00:00:42.108 --> 00:00:44.444
第十八句
19
00:00:47,047 --&gt; 00:00:44,944

00:00:50.000 --> 00:00:52.000
前一句
7
00:00:52,000 --&gt; 00:00:53,500
後一句

00:01:47.924 --> 00:01:49.425
1983
"""


def test_srt_cue_pasted_into_a_payload_is_not_caption_text():
    cues = parse_vtt(PASTED_SRT)
    assert [(c.start_ms, c.end_ms, c.raw) for c in cues] == [
        (42_108, 44_444, "第十八句"),
        (47_047, 44_944, ""),
        (50_000, 52_000, "前一句"),
        (52_000, 53_500, "後一句"),
        (107_924, 109_425, "1983"),
    ]
    kept = [c for c in clean_cues(cues, duration_ms=200_000) if c.drop is None]
    assert [c.text for c in kept] == ["第十八句", "前一句", "後一句", "1983"]
    assert not any(residue(c.text) for c in kept)


@pytest.mark.parametrize(
    ("text", "kinds"),
    [
        ("最後一句 19 00:00:47,047 --> 00:00:44,944", {Residue.TIMING}),
        ("<i>slanted</i> words", {Residue.TAG}),
        ("{\\an8}moved up", {Residue.TAG}),
        ("fish &amp; chips", {Residue.ENTITY}),
        ("zero\u200bwidth", {Residue.INVISIBLE}),
        ("bell\x07", {Residue.INVISIBLE}),
        ("字\ue011字", {Residue.PRIVATE_USE}),
        ("plain words, 12:30 and 3.5% and a -> b", set()),
        ("數字 1983 年", set()),
    ],
)
def test_residue_names_text_that_is_not_speech(text, kinds):
    assert residue(text) == kinds


@pytest.mark.parametrize(
    ("raw", "text", "edits"),
    [
        ("我(其實)很喜歡吃飯", "我很喜歡吃飯", {Edit.PARENTHETICAL}),
        ("這是全形（插入）的測試", "這是全形的測試", {Edit.PARENTHETICAL}),
        ("ABC(甲乙丙)很好用", "ABC很好用", {Edit.PARENTHETICAL}),
        ("we ate kiam-png (salty rice), mostly", "we ate kiam-png, mostly", {Edit.PARENTHETICAL}),
        ("- Shall we go?\n- Sure.", "Shall we go? Sure.", {Edit.SPEAKER_DASH}),
        ("-and the rest of it.", "and the rest of it.", {Edit.SPEAKER_DASH}),
        ("-20 degrees tonight", "-20 degrees tonight", set()),
        ("上半句\n下半句", "上半句 下半句", set()),
        ("左邊 / 右邊", "左邊 右邊", {Edit.SLASH_LINE_BREAK}),
        ("open 24/7 here", "open 24/7 here", set()),
        ("[掌聲] 謝謝大家", "謝謝大家", {Edit.SOUND_TAG}),
        ("(laughter) right, okay", "right, okay", {Edit.SOUND_TAG}),
        ("many\xa0\xa0spaces\xa0here ", "many spaces here", set()),
    ],
)
def test_clean_text_rewrites_and_keeps_cue(raw, text, edits):
    assert clean_text(raw) == (text, None, frozenset(edits))


@pytest.mark.parametrize(
    ("raw", "drop"),
    [
        ("(你們今天去哪裡)", Drop.PARENTHETICAL_ONLY),
        ("（全形的整句）", Drop.PARENTHETICAL_ONLY),
        ("[音樂]", Drop.SOUND_TAG_ONLY),
        ("(Applause)", Drop.SOUND_TAG_ONLY),
        ("♪ 一段歌詞 ♪", Drop.MUSIC),
        ("♫", Drop.MUSIC),
        ("-", Drop.EMPTY),
    ],
)
def test_clean_text_drops_cue(raw, drop):
    text, got, _ = clean_text(raw)
    assert (text, got) == ("", drop)


def test_clean_cues_drops_cues_past_the_audio_and_inside_excluded_spans():
    cues = [Cue(0, 2000, "甲"), Cue(2000, 4000, "乙"), Cue(4000, 6000, "丙"), Cue(9000, 10_500, "丁")]
    out = clean_cues(cues, duration_ms=10_000, exclude=[(1500, 4500)])
    assert [c.drop for c in out] == [None, Drop.EXCLUDED_SPAN, None, Drop.BEYOND_MEDIA]
    assert out[0] == CleanCue(0, 2000, "甲", "甲", None, frozenset())


def test_caption_timing_moves_cues_onto_the_speech_before_spans_and_duration_are_checked():
    cues = [Cue(0, 2000, "甲"), Cue(2000, 4000, "乙"), Cue(8000, 9500, "丁")]
    out = clean_cues(cues, duration_ms=10_000, exclude=[(2500, 3500)], timing=Timing(offset_ms=900))
    assert [(c.start_ms, c.end_ms, c.drop) for c in out] == [
        (900, 2900, None),
        (2900, 4900, None),  # its midpoint moved out of the excluded span
        (8900, 10_400, Drop.BEYOND_MEDIA),
    ]


def test_drifting_timing_grows_with_time_and_never_goes_below_zero():
    timing = Timing(offset_ms=-70, drift_ms_per_min=-64)
    assert [timing.speech_ms(t) for t in (0, 60_000, 600_000)] == [0, 59_866, 599_290]
