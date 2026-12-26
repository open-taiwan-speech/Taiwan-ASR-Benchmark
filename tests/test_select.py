import datetime as dt
import re

from dataset.captions import CleanCue
from dataset.select import (
    MAX_CAPTION_WER,
    MIN_IN_LANGUAGE,
    WINDOW_MS,
    Programme,
    caption_problem,
    caption_wer,
    choose,
    episode_key,
    in_language,
    load_rejected,
    vtt_words,
    window,
)


def programme(name="P", genre="talk", episode=None):
    return Programme("nan-TW", name, "new", genre, "zh", "x", episode=re.compile(episode) if episode else None)


def cue(start_s, end_s, text):
    return CleanCue(start_s * 1000, end_s * 1000, text, text, None, frozenset())


def test_episode_key_takes_the_number_then_a_title_date_then_an_exact_upload_date():
    numbered = programme(episode=r"EP\.?\s*(\d+)")
    upload = dt.date(2026, 3, 1)
    assert episode_key(numbered, "標題 EP.012", upload, "vid", exact=False) == "12"
    assert episode_key(programme(), "新聞 2026/07/25 特輯", upload, "vid", exact=False) == "2026-07-25"
    assert episode_key(programme(), "Taiwan News | Mar 5, 2026", upload, "vid", exact=False) == "2026-03-05"
    assert episode_key(programme(), "無日期", upload, "vid", exact=True) == "2026-03-01"


def test_an_approximate_upload_date_never_merges_two_videos():
    # A flat channel listing dates a video "3 months ago", so many videos share a date they were not uploaded on.
    upload = dt.date(2026, 8, 27)
    assert episode_key(programme(), "無日期", upload, "a", exact=False) == "video:a"
    assert episode_key(programme(), "無日期", upload, "b", exact=False) == "video:b"


def test_choose_takes_a_missing_genre_first():
    talk, news, documentary = programme("t", "talk"), programme("n", "news"), programme("d", "documentary")
    [first] = choose([talk, news, documentary], {"news", "talk"}, "seed", "nan-TW", 1)
    assert first is documentary
    assert choose([talk, news], {"talk"}, "seed", "nan-TW", 1) == [news]


def test_window_is_twelve_minutes_inside_the_captions_and_absent_for_a_short_episode():
    long = [cue(60 + 10 * i, 65 + 10 * i, "字") for i in range(300)]  # captions from 1:00 to 50:55
    start, end = window("vid", long, "seed")
    assert end - start == WINDOW_MS
    assert 60_000 <= start and end <= long[-1].end_ms
    assert window("vid", long, "seed") == (start, end)
    assert window("vid", long[:60], "seed") is None


def test_caption_problem_rejects_captions_written_in_taigi_characters():
    mandarin = [cue(0, 5, "我們今天在台南看到很多年輕人回到家鄉工作")] * 50
    taigi = [cue(0, 5, "阮今仔日佇台南看著真濟少年人轉來厝裡做穡")] * 50
    assert caption_problem("nan-TW", mandarin) is None
    assert caption_problem("nan-TW", taigi) == "captions_in_dialect_characters"
    assert caption_problem("en", [cue(0, 5, "Hello and welcome to the programme")]) is None
    assert caption_problem("en", mandarin) == "captions_not_english"


def test_in_language_counts_a_clip_as_another_language_only_while_its_mismatch_flag_stands():
    def clip(video, flag=None, review=None):
        return {"source_video_id": video, "flag": flag, "review": review}

    rows = [clip("a"), clip("a", "language_mismatch", "auto"), clip("a", "repeated_cue", "auto")]
    rows += [clip("b", "language_mismatch", "auto")] * 3 + [clip("b", "language_mismatch", "cleared"), clip("b")]
    rows += [clip("c", "language_mismatch", "manual")]
    shares = in_language(rows)
    assert shares == {"a": (2, 3), "b": (2, 5), "c": (0, 1)}
    assert [v for v, (i, n) in shares.items() if i / n < MIN_IN_LANGUAGE] == ["b", "c"]


def test_the_walk_reads_each_replaced_video_with_its_reason(tmp_path):
    path = tmp_path / "replacements.tsv"
    path.write_text("video_id\treason\treplaced_by\nA\tcaption_timing_correction_proposed\tB\nC\tr2\t\n")
    assert load_rejected(path) == {"A": "caption_timing_correction_proposed", "C": "r2"}


def test_caption_words_are_read_once_inside_the_window_without_sound_tags():
    track = """WEBVTT
Kind: captions
Language: en

00:00:00.000 --> 00:00:01.000
[Music]

00:00:01.000 --> 00:00:03.000
Welcome <c>back</c> to the show

00:00:03.000 --> 00:00:05.000
Welcome back to the show

00:00:05.000 --> 00:00:07.000
it's a (laughs) quiet day

00:01:00.000 --> 00:01:02.000
outside the window
"""
    assert vtt_words(track, lambda ms: ms < 60_000) == "welcome back to the show it's a quiet day".split()


def test_caption_wer_collapses_rolling_repeats_and_flags_a_track_that_departs_from_the_speech():
    manual = "we rode north along the coast to the harbour".split()
    rolled = "we rode north along we rode north along the coast to the harbour".split()
    assert caption_wer(manual, rolled) == 0
    paraphrase = "we went up the coastline toward the port".split()
    assert caption_wer(manual, paraphrase) > MAX_CAPTION_WER
    assert caption_wer(manual, manual[:-1]) == 1 / len(manual) <= MAX_CAPTION_WER
