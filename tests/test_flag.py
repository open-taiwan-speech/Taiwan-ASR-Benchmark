# Every cue text and transcript in this file is invented for the tests. Never paste real caption lines
# or model transcripts here.
import json

import pytest

from dataset import flag
from dataset.flag import Heard, Segment, merge
from dataset.registry import Language
from dataset.review import Entry, Flag, Review, Status, load_review, write_review

ID = "abcDEF12345_0000000_0006000"
MANDARIN = "今天我們一起去市場買菜回家煮飯"  # a sentence the Mandarin models are imagined to write back verbatim
TAIGI = "伊佮阮拢讲今仔日欲去菜市仔"  # the dialect characters Qwen is imagined to write for Taigi speech
HAKKA = "佢係講今晡日愛去市場嘅"  # Cantonese script, as Qwen writes for Hakka speech


def seg(language: Language, reference: str = MANDARIN, repeated: int = 0, touching=(False, False)) -> Segment:
    return Segment(ID, language, reference, repeated, touching)


def heard(whisper: str, qwen: str, lid: str = "Chinese", taigi: str = "") -> Heard:
    return Heard({"whisper": whisper, "qwen": qwen, "taigi": taigi or whisper}, lid)


def verdict(segment: Segment, h: Heard) -> tuple[Flag, str | None] | None:
    entry = flag.flag(segment, h)
    return entry and (entry.status.flag, entry.status.spoken_language)


@pytest.mark.parametrize("language", [Language.NAN_TW, Language.HAK_TW])
def test_mandarin_speech_in_a_dialect_programme_is_flagged_with_the_language_heard(language):
    assert verdict(seg(language), heard(MANDARIN, MANDARIN)) == (Flag.LANGUAGE_MISMATCH, "zh-TW")


@pytest.mark.parametrize("language,qwen", [(Language.NAN_TW, TAIGI), (Language.HAK_TW, HAKKA)])
def test_dialect_speech_in_its_own_programme_is_kept(language, qwen):
    assert verdict(seg(language), heard(MANDARIN, qwen)) is None


def test_taigi_speech_the_taigi_model_follows_far_better_than_whisper_is_kept():
    garbled = "今天我們一起去市場買個長長的東西"  # Whisper, forced to Mandarin, half-follows Taigi speech
    assert verdict(seg(Language.NAN_TW), heard(garbled, garbled)) == (Flag.LANGUAGE_MISMATCH, "zh-TW")
    assert verdict(seg(Language.NAN_TW), heard(garbled, garbled, taigi=MANDARIN)) is None


def test_mandarin_rendering_the_models_cannot_match_is_not_taken_for_mandarin_speech():
    paraphrase = "我們今天一同到菜場購物再返家做飯"  # same meaning, almost no four-character run in common
    assert verdict(seg(Language.HAK_TW), heard(paraphrase, paraphrase)) is None


@pytest.mark.parametrize("qwen,spoken", [(TAIGI, "nan-TW"), (HAKKA, "hak-TW")])
def test_dialect_speech_in_a_mandarin_programme_is_flagged_with_the_dialect(qwen, spoken):
    assert verdict(seg(Language.ZH_TW), heard(MANDARIN, qwen)) == (Flag.LANGUAGE_MISMATCH, spoken)


def test_a_language_qwen_cannot_name_reliably_is_still_not_mandarin():
    assert verdict(seg(Language.ZH_TW), heard("", "salamat pagi", lid="Malay")) == (Flag.LANGUAGE_MISMATCH, "und")


def test_japanese_speech_with_a_translated_caption_is_flagged_japanese():
    assert verdict(seg(Language.HAK_TW), heard("", "今日はいい天気", lid="Japanese")) == (Flag.LANGUAGE_MISMATCH, "ja")


def test_mandarin_speech_in_an_english_programme_is_flagged():
    english = seg(Language.EN, "we went to the market today")
    assert verdict(english, heard("we went to the market", MANDARIN)) == (Flag.LANGUAGE_MISMATCH, "zh-TW")


def test_reference_no_model_comes_close_to_is_flagged_where_models_can_judge():
    english = seg(Language.EN, "the committee approved the budget after a long debate")
    other = "so I think people should recycle more at home every day"
    assert verdict(english, heard(other, other, lid="English")) == (Flag.REFERENCE_MISMATCH, None)
    assert verdict(english, heard(english.reference, other, lid="English")) is None


def test_reference_two_agreeing_models_both_depart_from_is_flagged_in_verbatim_programmes():
    english = seg(Language.EN, "the committee approved the new budget after a long debate on tuesday")
    said = "so the committee they approve the new budget after they debate long on the tuesday"
    assert verdict(english, heard(said, said, lid="English")) == (Flag.REFERENCE_MISMATCH, None)
    other = "a committee approved new budgets after long debates tuesday night"
    assert verdict(english, heard(said, other, lid="English")) is None  # the models disagree: hard audio


def test_reference_that_only_leaves_out_spoken_words_is_kept():
    english = seg(Language.EN, "the committee approved the new budget after a long debate on tuesday")
    said = "so um the committee you know approved the new budget uh after a long long debate on tuesday right"
    assert verdict(english, heard(said, said, lid="English")) is None


@pytest.mark.parametrize("language", [Language.NAN_TW, Language.HAK_TW])
def test_mandarin_renderings_are_spared_the_error_rules(language):
    """Taigi and Hakka references render the speech in Mandarin; any model's rendering differs from them."""
    rendering = "完全不同的句子內容甲乙丙丁"
    assert verdict(seg(language), heard(rendering, HAKKA, lid="Cantonese", taigi=rendering)) is None


LINE = "the committee approved the new budget after a long debate on tuesday and the mayor signed it"
BOTH = (True, True)


def test_caption_words_spoken_after_a_touching_cut_are_a_boundary_mismatch():
    said = LINE.rsplit(" ", 2)[0]  # the last two words fall after the cut, into the next clip
    entry = flag.flag(seg(Language.EN, LINE, touching=BOTH), heard(said, said, lid="English"))
    assert entry.status == Status(Flag.BOUNDARY_MISMATCH, Review.AUTO)
    assert entry.evidence == {
        "head_del": 0,
        "head_ins": 0,
        "tail_del": 2,
        "tail_ins": 0,
        "head_touch": 1,
        "tail_touch": 1,
    }


def test_the_previous_captions_words_at_a_touching_start_are_a_boundary_mismatch():
    said = "signed it " + LINE
    assert verdict(seg(Language.EN, LINE, touching=(True, False)), heard(said, said, lid="English")) == (
        Flag.BOUNDARY_MISMATCH,
        None,
    )


def test_mandarin_needs_three_characters_across_the_cut():
    reference = MANDARIN + "然後一起回家"
    two, three = reference[:-2], reference[:-3]
    assert verdict(seg(Language.ZH_TW, reference, touching=BOTH), heard(two, two)) is None
    assert verdict(seg(Language.ZH_TW, reference, touching=BOTH), heard(three, three)) == (Flag.BOUNDARY_MISMATCH, None)


def test_a_cut_in_a_caption_pause_or_one_model_alone_raises_no_boundary_flag():
    said = LINE.rsplit(" ", 2)[0]
    assert verdict(seg(Language.EN, LINE, touching=(True, False)), heard(said, said, lid="English")) is None
    assert verdict(seg(Language.EN, LINE, touching=BOTH), heard(said, LINE, lid="English")) is None


@pytest.mark.parametrize("language", [Language.NAN_TW, Language.HAK_TW])
def test_mandarin_renderings_get_no_boundary_flag(language):
    """A rendering may drop or add a phrase at either end; its edges say nothing about the cut."""
    rendering, said = (
        seg(language, MANDARIN + "然後一起回家", touching=BOTH),
        heard(MANDARIN, MANDARIN, lid="Cantonese"),
    )
    assert flag.boundary(rendering, said) is not None  # the same edges in a verbatim programme would be flagged
    assert verdict(rendering, said) is None


def test_segment_where_the_models_hear_almost_nothing_is_flagged():
    assert verdict(seg(Language.HAK_TW), heard("好", "", lid="Thai")) == (Flag.REFERENCE_MISMATCH, None)


def test_caption_checks_need_no_model_and_record_only_numbers():
    markup = flag.flag(seg(Language.ZH_TW, MANDARIN + "\ue011"), None)
    assert markup == Entry(ID, Status(Flag.MARKUP, Review.AUTO), {"private_use": 1})
    repeated = flag.flag(seg(Language.ZH_TW, repeated=2), None)
    assert repeated == Entry(ID, Status(Flag.REPEATED_CUE, Review.AUTO), {"repeated_cues": 2})


def test_model_evidence_is_numbers_only():
    entry = flag.flag(seg(Language.NAN_TW), heard(MANDARIN, MANDARIN, taigi=MANDARIN))
    assert entry.evidence["verbatim_cov"] == 1 and entry.evidence["dialect_marks"] == 0
    assert all(isinstance(v, int | float) for v in entry.evidence.values())


def test_rerun_replaces_auto_rows_and_keeps_every_row_the_owner_wrote():
    def row(seg_id, review, f=Flag.LANGUAGE_MISMATCH):
        return Entry(seg_id, Status(f, review, "zh-TW" if f is Flag.LANGUAGE_MISMATCH else None), {})

    a, b, c, d = (f"abcDEF12345_00{n}0000_00{n}6000" for n in range(4))
    existing = {a: row(a, Review.CLEARED), b: row(b, Review.MANUAL, Flag.REFERENCE_MISMATCH), c: row(c, Review.AUTO)}
    merged = {e.id: e for e in merge([row(a, Review.AUTO), row(d, Review.AUTO)], existing)}
    assert merged == {a: existing[a], b: existing[b], d: row(d, Review.AUTO)}


REGISTRY = """\
version: "0.0.1"
sources:
  - video_id: abcDEF12345
    url: https://www.youtube.com/watch?v=abcDEF12345
    language: zh-TW
    reference_type: verbatim
    subtitle_track: zh-TW
    channel: Example Channel
    programme: Example Programme
    genre: news
    publish_date: 2026-01-02
    rights_holder: Example Broadcaster
    license: YouTube Standard License, all rights reserved
"""

VTT = """WEBVTT

00:00:00.000 --> 00:00:03.000
大家好

00:00:03.000 --> 00:00:06.000
大家好

00:00:06.000 --> 00:00:12.000
今天我們一起去市場

00:00:12.000 --> 00:00:18.000
今天我們一起去市場買菜
"""


def test_tool_writes_review_tsv_from_a_build_and_its_transcripts(tmp_path):
    data, runs = tmp_path / "data", tmp_path / "runs"
    (data / "zh-TW").mkdir(parents=True)
    (data / "cache" / "abcDEF12345").mkdir(parents=True)
    (data / "cache" / "abcDEF12345" / "subtitles.zh-TW.vtt").write_text(VTT, encoding="utf-8")
    spans = {"abcDEF12345_0000000_0006000": "大家好 大家好", "abcDEF12345_0006000_0012000": "今天我們一起去市場"}
    spans["abcDEF12345_0012000_0018000"] = "今天我們一起去市場買菜"
    records = [
        {"id": i, "text": t, "source_video_id": "abcDEF12345", "start": int(i[12:19]) / 1000, "end": int(i[20:]) / 1000}
        for i, t in spans.items()
    ]
    (data / "zh-TW" / "metadata.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    runs.mkdir()
    said = {i: (t, t) for i, t in spans.items()} | {"abcDEF12345_0012000_0018000": ("今天我們", TAIGI)}
    for role, n in (("whisper", 0), ("qwen", 1)):
        lines = [{"id": i, "text": t[n]} | ({"language": "Chinese"} if role == "qwen" else {}) for i, t in said.items()]
        (runs / f"{role}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lines), encoding="utf-8")
    review, registry = tmp_path / "review.tsv", tmp_path / "sources.yaml"
    registry.write_text(REGISTRY, encoding="utf-8")
    owner = Entry("abcDEF12345_0006000_0012000", Status(Flag.REFERENCE_MISMATCH, Review.MANUAL), {})
    write_review(review, [owner])

    args = ["--data-dir", str(data), "--transcripts", str(runs), "--review", str(review), "--registry", str(registry)]
    assert flag.main(args) == 0
    rows = load_review(review)
    assert {i: (e.status.flag, e.status.review, e.status.spoken_language) for i, e in rows.items()} == {
        "abcDEF12345_0000000_0006000": (Flag.REPEATED_CUE, Review.AUTO, None),
        "abcDEF12345_0006000_0012000": (Flag.REFERENCE_MISMATCH, Review.MANUAL, None),
        "abcDEF12345_0012000_0018000": (Flag.LANGUAGE_MISMATCH, Review.AUTO, "nan-TW"),
    }
