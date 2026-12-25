# Every cue text in this file is invented for the tests. Never paste real caption lines here.
from dataset.captions import CleanCue, Drop
from dataset.segments import FRAME_MS, Span, plan_spans, reference, repeated_cues, segment_id, text_sha256


def cue(start_s: float, end_s: float, text: str = "字", drop: Drop | None = None) -> CleanCue:
    return CleanCue(round(start_s * 1000), round(end_s * 1000), text, "" if drop else text, drop, frozenset())


def back_to_back(start_s: float, n: int, length_s: float) -> list[CleanCue]:
    return [cue(start_s + i * length_s, start_s + (i + 1) * length_s, f"c{i}") for i in range(n)]


def seconds(spans: list[Span]) -> list[tuple[float, float]]:
    return [(s.start_ms / 1000, s.end_ms / 1000) for s in spans]


def test_back_to_back_cues_merge_into_segments_of_at_most_30_s():
    spans = plan_spans(back_to_back(0, 40, 2.0))  # 80 s of speech, no pauses
    assert seconds(spans) == [(0, 30), (30, 60), (60, 80)]


def test_segment_never_crosses_a_long_gap():
    cues = back_to_back(0, 4, 2.0) + back_to_back(9.5, 4, 2.0)  # 1.5 s gap after 8 s
    assert seconds(plan_spans(cues)) == [(0, 8), (9.5, 17.5)]


def test_gap_up_to_one_second_is_merged():
    cues = back_to_back(0, 3, 2.0) + back_to_back(7.0, 3, 2.0)  # exactly 1 s gap
    assert seconds(plan_spans(cues)) == [(0, 13)]


def test_segment_never_crosses_a_dropped_cue():
    cues = back_to_back(0, 4, 2.0) + [cue(8, 10, drop=Drop.PARENTHETICAL_ONLY)] + back_to_back(10, 4, 2.0)
    assert seconds(plan_spans(cues)) == [(0, 8), (10, 18)]


def test_run_shorter_than_5_s_yields_no_segment():
    cues = back_to_back(0, 2, 2.0) + back_to_back(20, 5, 2.0)
    assert seconds(plan_spans(cues)) == [(20, 30)]


def test_cut_falls_at_the_widest_pause_within_the_window():
    cues = back_to_back(0, 6, 2.0) + back_to_back(12.6, 12, 2.0)  # 0.6 s pause at 12 s, then 24 s more
    assert seconds(plan_spans(cues)) == [(0, 12), (12.6, 36.6)]


def test_cue_longer_than_30_s_is_skipped():
    cues = [cue(0, 31)] + back_to_back(31, 5, 2.0)
    assert seconds(plan_spans(cues)) == [(31, 41)]


def test_every_segment_lasts_5_to_30_s():
    cues = back_to_back(0, 7, 1.7) + back_to_back(12.5, 50, 0.9) + back_to_back(60, 33, 3.1)
    for span in plan_spans(cues):
        assert 5000 <= span.end_ms - span.start_ms <= 30_000


def test_reference_joins_cleaned_text_and_keeps_raw_captions():
    cues = [
        CleanCue(0, 3000, "我(其實)很好", "我很好", None, frozenset()),
        CleanCue(3000, 6000, "上句\n下句", "上句 下句", None, frozenset()),
        CleanCue(6000, 9000, "(旁白)", "", Drop.PARENTHETICAL_ONLY, frozenset()),
    ]
    [span] = plan_spans(cues)
    assert reference(cues, span) == ("我很好 上句 下句", "我(其實)很好\n上句\n下句")


def test_segment_id_is_video_id_and_zero_padded_milliseconds():
    assert segment_id("ab_cd-EF012", Span(1234, 31_000)) == "ab_cd-EF012_0001234_0031000"


def test_ids_and_hashes_are_stable_and_ids_ignore_text():
    cues = back_to_back(0, 20, 2.0)
    retexted = [CleanCue(c.start_ms, c.end_ms, c.raw, c.text + "!", None, frozenset()) for c in cues]
    first, again, other = plan_spans(cues), plan_spans(list(cues)), plan_spans(retexted)
    assert first == again == other
    assert [segment_id("v1234567890", s) for s in first] == [
        "v1234567890_0000000_0030000",
        "v1234567890_0030000_0040000",
    ]
    hashes = [text_sha256(reference(cues, s)[0]) for s in first]
    assert hashes == [text_sha256(reference(cues, s)[0]) for s in again]
    assert hashes != [text_sha256(reference(retexted, s)[0]) for s in other]


def energy(total_s: float, quiet: list[tuple[float, float]]) -> list[int]:
    """Loud audio (one energy value per frame) except silence over each (start_s, end_s) stretch."""
    frames = [1000] * round(total_s * 1000 / FRAME_MS)
    for start_s, end_s in quiet:
        for f in range(round(start_s * 1000 / FRAME_MS), round(end_s * 1000 / FRAME_MS)):
            frames[f] = 0
    return frames


def test_segment_ends_at_the_touching_boundary_where_the_audio_is_quiet():
    cues = back_to_back(0, 20, 2.0)  # 40 s of touching cues
    assert seconds(plan_spans(cues)) == [(0, 30), (30, 40)]  # without audio the longest segment wins
    assert seconds(plan_spans(cues, energy(41, [(23.95, 24.05)]))) == [(0, 24), (24, 40)]


def test_a_quiet_moment_away_from_every_caption_boundary_moves_no_cut():
    cues = back_to_back(0, 20, 2.0)
    assert seconds(plan_spans(cues, energy(41, [(25.0, 25.1)]))) == [(0, 30), (30, 40)]


def test_a_pause_in_the_captions_still_beats_a_quiet_touching_boundary():
    cues = [*back_to_back(0, 10, 2.0), *back_to_back(20.2, 10, 2.0)]  # 200 ms caption pause at 20 s
    assert seconds(plan_spans(cues)) == [(0, 20), (20.2, 40.2)]
    assert seconds(plan_spans(cues, energy(41, [(26.15, 26.25)]))) == [(0, 20), (20.2, 40.2)]  # boundary at 26.2 s


def test_a_cue_that_repeats_the_one_before_it_is_counted():
    cues = [cue(0, 2, "甲乙"), cue(2, 4, "甲乙"), cue(4, 6, "丙丁"), cue(6, 8, "甲乙"), cue(8, 9, "", Drop.MUSIC)]
    assert repeated_cues(cues, Span(0, 8000)) == 1
    assert repeated_cues(cues, Span(1500, 8000)) == 0  # the first cue's midpoint is outside the span
