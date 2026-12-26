# Every reference and transcript here is invented. Never paste real caption lines or model output.
import json

import pytest

from dataset import timing_trial
from dataset.captions import NO_SHIFT, Cue, Timing, clean_cues
from dataset.segments import Span
from dataset.timing_trial import Cut, Group, compare_sides, edge_errors, family, group_segments

VIDEO = "abcDEF12345"
CUES = [Cue(0, 2000, "一二三"), Cue(2000, 4000, "四五六"), Cue(4000, 6000, "七八九"), Cue(6000, 8000, "十百千")]


def cleaned(timing=NO_SHIFT, duration_ms=10_000):
    return clean_cues(CUES, duration_ms=duration_ms, timing=timing)


def test_segments_that_split_the_same_cues_differently_form_one_group():
    old = {"o1": Span(0, 4000), "o2": Span(4000, 8000)}
    new = {"n1": Span(500, 2500), "n2": Span(2500, 8500)}
    [group] = group_segments(VIDEO, "hak-TW", old, new, cleaned(), cleaned(Timing(500)))
    assert (group.old, group.new, group.same_cues) == (("o1", "o2"), ("n1", "n2"), True)


def test_one_to_one_segments_stay_apart():
    old = {"o1": Span(0, 4000), "o2": Span(4000, 8000)}
    new = {"n1": Span(300, 4300), "n2": Span(4300, 8300)}
    groups = group_segments(VIDEO, "hak-TW", old, new, cleaned(), cleaned(Timing(300)))
    assert [(g.old, g.new) for g in groups] == [(("o1",), ("n1",)), (("o2",), ("n2",))]


def test_a_cue_kept_on_one_side_only_marks_the_group_as_different_text():
    old = {"o1": Span(0, 8000)}
    new = {"n1": Span(2900, 8900)}  # shifted past the end of the media, the last cue is dropped on the new side
    [group] = group_segments(VIDEO, "hak-TW", old, new, cleaned(), cleaned(Timing(900), duration_ms=8_500))
    assert not group.same_cues


@pytest.mark.parametrize(
    "ops,edges",
    [
        (["deletion", "deletion", "match", "insertion", "match", "deletion"], 3),
        (["match", "substitution"], 0),
        (["insertion", "insertion"], 2),
        ([], 0),
    ],
)
def test_edge_errors_count_only_the_ends(ops, edges):
    assert edge_errors(ops) == edges


def refs(**texts):
    return {i: ("hak-TW", "mandarin_rendering", t) for i, t in texts.items()}


def both(references, hypotheses, new_excluded=()):
    """The two cuts, for tests whose old and new segments have different ids."""
    return Cut(references, hypotheses), Cut(references, hypotheses, frozenset(new_excluded))


def test_a_cut_that_loses_and_borrows_words_scores_worse_than_the_corrected_one():
    groups = [Group(f"{VIDEO}#{k:03d}", VIDEO, "hak-TW", (f"o{k}",), (f"n{k}",), True) for k in range(8)]
    references = refs(**{f"o{k}": "一二三四五六" for k in range(8)}, **{f"n{k}": "一二三四五六" for k in range(8)})
    hypotheses = {f"o{k}": "零一二三四" for k in range(8)} | {f"n{k}": "一二三四五六" for k in range(8)}
    [all_clips, scored] = compare_sides(groups, *both(references, hypotheses))
    assert (all_clips.clips, all_clips.groups, all_clips.old.errors, all_clips.new.errors) == (
        "all",
        8,
        24,
        0,
    )  # one borrowed, two lost per clip
    assert (all_clips.old.edges, all_clips.new.edges) == (24, 0)
    assert all_clips.difference == pytest.approx(-24 / 48)
    assert all_clips.ci95 is not None and all_clips.ci95[1] < 0
    assert all_clips.better == 8 and scored.groups == 8


def test_flagged_segments_leave_scored_clips_but_stay_in_all_clips():
    groups = [Group(f"{VIDEO}#{k:03d}", VIDEO, "hak-TW", (f"o{k}",), (f"n{k}",), True) for k in range(3)]
    references = refs(**{f"{s}{k}": "一二三" for s in "on" for k in range(3)})
    hypotheses = {f"{s}{k}": "一二三" for s in "on" for k in range(3)} | {"n2": "四五六"}
    all_clips, scored = compare_sides(groups, *both(references, hypotheses, {"n2"}))
    assert (all_clips.groups, all_clips.new.errors, all_clips.ci95) == (3, 3, None)  # too few groups for an interval
    assert (scored.groups, scored.new.errors) == (2, 0)


def test_groups_whose_two_sides_hold_different_text_are_not_compared():
    groups = [Group("g", VIDEO, "hak-TW", ("o",), ("n",), False)]
    assert all(r.groups == 0 for r in compare_sides(groups, *both(refs(o="一", n="一"), {"o": "一", "n": "一"})))


def test_a_missing_prediction_counts_every_reference_token_as_deleted():
    groups = [Group("g", VIDEO, "hak-TW", ("o",), ("n",), True)]
    [result, _] = compare_sides(groups, *both(refs(o="一二", n="一二"), {"o": "一二", "n": None}))
    assert (result.old.errors, result.new.errors) == (0, 2)


def test_a_control_segment_keeps_its_id_and_each_side_is_scored_with_its_own_run():
    groups = [Group("g", VIDEO, "hak-TW", ("c",), ("c",), True)]
    old, new = Cut(refs(c="一二三"), {"c": "一二三"}), Cut(refs(c="一二三"), {"c": "一二"})
    [result, _] = compare_sides(groups, old, new)
    assert (result.old.errors, result.new.errors) == (0, 1)


def test_families_group_fine_tunes_with_their_base():
    assert family("breeze-asr-26") == family("whisper-large-v3") == "whisper"
    assert family("fun-asr-nano-2512") == family("qwen3-asr-1-7b")
    assert family("some-new-engine") == "some-new-engine"


def test_compare_reads_runs_and_mapping_from_disk(tmp_path):
    """The command's file handling, on an invented trial folder: one control group, unchanged audio."""
    snapshot, trial = tmp_path / "snapshot", tmp_path / "trial"
    record = {"language": "hak-TW", "reference_type": "mandarin_rendering", "text": "一二三", "scored": True}
    for folder, i in ((snapshot, "o"), (trial / "dataset", "n")):
        (folder / "hak-TW").mkdir(parents=True)
        (folder / "hak-TW" / "metadata.jsonl").write_text(json.dumps(record | {"id": i}) + "\n", encoding="utf-8")
    group = {"group": "g", "video": VIDEO, "language": "hak-TW", "same_cues": True, "same_text": True}
    group |= {"old": [{"id": "o"}], "new": [{"id": "n"}]}
    (trial / "mapping.jsonl").write_text(json.dumps(group) + "\n", encoding="utf-8")
    for run, i in ((tmp_path / "old", "o"), (trial / "m", "n")):
        run.mkdir(parents=True)
        (run / "predictions.jsonl").write_text(json.dumps({"id": i, "text": "一二"}) + "\n", encoding="utf-8")
    [result, _] = timing_trial.run_compare(trial, snapshot, tmp_path / "old", trial / "m", None)
    assert (result.old.errors, result.new.errors, result.difference) == (1, 1, 0.0)


def trial_folder(tmp_path, old_ids=("o",)):
    """An invented trial with one group (old segment o, new segment n) and an engine `m` run on both cuts."""
    snapshot, trial = tmp_path / "snapshot", tmp_path / "trial"
    record = {"language": "hak-TW", "reference_type": "mandarin_rendering", "text": "一二三", "scored": True}
    for folder, i in ((snapshot, "o"), (trial / "dataset", "n")):
        (folder / "hak-TW").mkdir(parents=True)
        (folder / "hak-TW" / "metadata.jsonl").write_text(json.dumps(record | {"id": i}) + "\n", encoding="utf-8")
    group = {"group": "g", "video": VIDEO, "language": "hak-TW", "same_cues": True, "same_text": True}
    group |= {"old": [{"id": "o"}], "new": [{"id": "n"}]}
    (trial / "mapping.jsonl").write_text(json.dumps(group) + "\n", encoding="utf-8")
    old_run = tmp_path / "old-runs" / "m"
    old_run.mkdir(parents=True)
    lines = "".join(json.dumps({"id": i, "text": "一二"}) + "\n" for i in old_ids)
    (old_run / "predictions.jsonl").write_text(lines or "\n", encoding="utf-8")
    (trial / "m").mkdir()
    (trial / "m" / "predictions.jsonl").write_text(json.dumps({"id": "n", "text": "一二三"}) + "\n", encoding="utf-8")
    return snapshot, trial, old_run


def test_a_run_that_lacks_trial_segments_is_incomplete(tmp_path):
    snapshot, trial, old_run = trial_folder(tmp_path, old_ids=())
    with pytest.raises(timing_trial.Incomplete, match="lacks 1 of 1"):
        timing_trial.run_compare(trial, snapshot, old_run, trial / "m", None)


def test_an_engine_without_a_complete_old_run_is_left_out_and_named(tmp_path, capsys):
    snapshot, trial, _ = trial_folder(tmp_path, old_ids=("unrelated",))  # an old run still in progress
    argv = ["compare", "--trial-dir", str(trial), "--snapshot", str(snapshot), "--old-root", str(tmp_path / "old-runs")]
    assert timing_trial.main(argv) == 0
    out = capsys.readouterr().out
    assert "left out" in out and "m: old run" in out and "verdict" not in out


def result(video, old_errors, new_errors, old_edges=0, new_edges=0, groups=8, length=100):
    """A video result whose groups each carry the same counts."""
    pair = (timing_trial.Side(old_errors, length, old_edges), timing_trial.Side(new_errors, length, new_edges))
    return timing_trial.VideoResult(video, "all", (pair,) * groups)


def test_a_change_within_an_api_engines_control_noise_counts_as_none():
    video, control = "F8QY8oPtM-Y", "qn6eBu5p8zk"
    every = {
        "whisper-large-v3": [result(video, 20, 18, 4, 1), result(control, 20, 20)],
        "gpt-transcribe-run1": [result(video, 20, 21, 4, 3), result(control, 20, 22, 4, 0)],  # noise 2 points
    }
    v = timing_trial.judge(every, video, "all", "passes apart, TT entries checking")
    assert v.median == pytest.approx(-0.01)  # median of -2 points and 0 (gpt's +1 point is within its noise)
    assert v.edges_fall == 0.5  # gpt's edge errors fall by 1 per 100 tokens, within its noise of 4
    assert v.worse_families == () and not v.supported


def test_passes_of_one_api_pool_into_one_engine_and_checking_entries_follow_the_reading():
    video = "F8QY8oPtM-Y"
    every = {
        "scribe-v3-run1": [result(video, 20, 10, 4, 0)],
        "scribe-v3-run2": [result(video, 20, 30, 4, 8)],
        "taiwan-tongues-asr-ce-api": [result(video, 20, 10, 4, 0)],
    }
    apart = timing_trial.judge(every, video, "all", "passes apart, TT entries fresh")
    pooled = timing_trial.judge(every, video, "all", "passes pooled, TT entries checking")
    assert (apart.fresh, pooled.fresh) == (3, 1)
    assert pooled.median == 0.0 and pooled.checking == (-0.1,)
    assert timing_trial.model_of("gpt-transcribe-run3") == "gpt-transcribe"
