import json

import pytest

from twasr.normalize import __version__ as normaliser_version
from twasr.score import AlignedToken, Utterance, score


def utt(id, reference, hypothesis, language="zh-TW", block="ep1", reference_type="verbatim"):
    return Utterance(id, language, reference, hypothesis, block, reference_type)


def only_summary(results):
    (summary,) = results.summaries
    return summary


def test_number_and_character_variants_cost_nothing():
    summary = only_summary(score([utt("a", "每三十五年就回臺灣聚一次。", "每35年就回台灣聚一次")]))
    assert summary.error_rate == 0.0
    assert summary.reference_length == 12


def test_simplified_hypothesis_scores_like_traditional_but_not_on_script_fidelity():
    reference = "我們今天在臺灣開會"
    traditional = only_summary(score([utt("a", reference, "我們今天在臺灣開會")]))
    simplified = only_summary(score([utt("a", reference, "我们今天在台湾开会")]))
    assert traditional.error_rate == simplified.error_rate == 0.0
    assert traditional.script_fidelity == 1.0
    assert simplified.script_fidelity == 0.0
    assert (simplified.traditional_chars, simplified.simplified_chars) == (0, 4)


def test_empty_hypothesis_counts_every_reference_token_as_deleted():
    results = score([utt("a", "今天天氣很好", "")])
    (row,) = results.utterances
    assert (row.substitutions, row.deletions, row.insertions, row.reference_length) == (0, 6, 0, 6)
    assert {token.op for token in row.alignment} == {"deletion"}
    assert only_summary(results).error_rate == 1.0


def test_substitutions_deletions_and_insertions_are_split():
    (row,) = score([utt("a", "今天天氣很好", "今天天很好呀")]).utterances
    assert (row.substitutions, row.deletions, row.insertions) == (0, 1, 1)
    assert AlignedToken("deletion", "气", None) in row.alignment
    assert AlignedToken("insertion", None, "呀") in row.alignment


def test_english_word_inside_han_text_is_one_token():
    results = score([utt("a", "我用iPhone手機", "我用Android手機")])
    (row,) = results.utterances
    assert row.reference_length == 5
    assert row.alignment[2] == AlignedToken("substitution", "iphone", "android")
    assert only_summary(results).error_rate == pytest.approx(1 / 5)


def test_error_rate_pools_counts_over_utterances():
    summary = only_summary(score([utt("a", "好", "壞"), utt("b", "今天天氣很好今天天", "今天天氣很好今天天")]))
    assert summary.error_rate == pytest.approx(1 / 10)


def test_english_is_scored_by_word_after_the_leaderboard_normaliser():
    summary = only_summary(
        score([utt("a", "Mr. Smith has twenty five colour pencils.", "mister smith has 25 color pencils", "en")])
    )
    assert summary.metric == "wer"
    assert summary.error_rate == 0.0
    assert summary.script_fidelity is None


def test_each_language_and_reference_type_is_summarised_alone():
    results = score(
        [
            utt("zh", "你好", "你好", "zh-TW"),
            utt("en", "hello", "hello", "en"),
            utt("nan-1", "你好", "你好", "nan-TW", reference_type="mandarin_rendering"),
            utt("nan-2", "你好", "你好", "nan-TW", reference_type="verbatim"),
            utt("hak", "你好", "你好", "hak-TW", reference_type="mandarin_rendering"),
        ]
    )
    groups = [(s.language, s.reference_type) for s in results.summaries]
    assert groups == [
        ("zh-TW", "verbatim"),
        ("nan-TW", "verbatim"),
        ("nan-TW", "mandarin_rendering"),
        ("hak-TW", "mandarin_rendering"),
        ("en", "verbatim"),
    ]
    assert not {"error_rate", "chrf"} & set(results.to_dict())


def test_chrf_is_reported_for_hokkien_and_hakka_only():
    results = score(
        [
            utt("zh", "今天天氣很好", "今天天氣很好", "zh-TW"),
            utt("nan", "今天天氣很好", "今天天氣很好", "nan-TW", reference_type="mandarin_rendering"),
            utt("hak", "今天天氣很好", "明天會下雨", "hak-TW", reference_type="mandarin_rendering"),
            utt("en", "fine weather", "fine weather", "en"),
        ]
    )
    chrf = {s.language: s.chrf for s in results.summaries}
    assert chrf["zh-TW"] is None and chrf["en"] is None
    assert chrf["nan-TW"] == 1.0
    assert 0.0 <= chrf["hak-TW"] < 0.2


def test_summary_counts_utterances_blocks_and_records_normaliser_version():
    summary = only_summary(score([utt("a", "好", "好", block="ep1"), utt("b", "好", "好", block="ep2")]))
    assert (summary.utterances, summary.blocks) == (2, 2)
    assert summary.normaliser_version == normaliser_version


def test_bootstrap_resamples_whole_blocks():
    # Block rates 0, 1/3, 1/3, 1/3. A resample of four blocks has three or more 1/3 blocks with
    # probability 0.74 and three zero blocks with probability 0.047, so the 2.5% and 97.5%
    # points of the pooled rate are 1/12 and 1/3.
    hypotheses = {"e1": "今天天氣很好", "e2": "今天天氣", "e3": "明天天氣不好", "e4": "今天很好"}
    episodes = [utt(f"{e}-{i}", "今天天氣很好", hyp, block=e) for e, hyp in hypotheses.items() for i in range(3)]
    summary = only_summary(score(episodes))
    assert summary.error_rate == pytest.approx(1 / 4)
    assert summary.ci95 == pytest.approx((1 / 12, 1 / 3))


TEN_EPISODES = [utt(f"e{n}", "天" * (n + 3), "天" * (n + 3 - n * 7 % 5), block=f"e{n}") for n in range(10)]


def test_bootstrap_interval_is_deterministic_for_a_seed():
    first = only_summary(score(TEN_EPISODES, seed=7)).ci95
    assert only_summary(score(TEN_EPISODES, seed=7)).ci95 == first
    assert only_summary(score(list(reversed(TEN_EPISODES)), seed=7)).ci95 == first
    assert only_summary(score(TEN_EPISODES, seed=8)).ci95 != first
    assert first == (0.16084392014519056, 0.40587944664031617)


def test_bootstrap_interval_collapses_when_every_block_has_the_same_rate():
    summary = only_summary(score([utt("a", "今天", "明天", block="e1"), utt("b", "好的", "壞的", block="e2")]))
    assert summary.ci95 == (0.5, 0.5)


def test_results_serialise_to_json():
    results = score([utt("a", "我用iPhone", "")])
    data = json.loads(results.to_json())
    assert data["summaries"][0]["ci95"] == [1.0, 1.0]
    assert data["utterances"][0]["alignment"][2] == {"op": "deletion", "ref": "iphone", "hyp": None}
    assert (data["bootstrap_samples"], data["seed"]) == (1000, 0)


def test_rejects_duplicate_ids():
    with pytest.raises(ValueError, match="duplicate"):
        score([utt("a", "好", "好"), utt("a", "好", "好")])


@pytest.mark.parametrize(("language", "reference_type"), [("zh-CN", "verbatim"), ("zh-TW", "translation")])
def test_rejects_unknown_language_or_reference_type(language, reference_type):
    with pytest.raises(ValueError):
        utt("a", "好", "好", language=language, reference_type=reference_type)
