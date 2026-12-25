import json
import math

import pytest

from twasr.contract import ManifestEntry, Prediction, hypotheses
from twasr.normalize import __version__ as normaliser_version
from twasr.score import AlignedToken, Utterance, score


def utt(id, reference, hypothesis, language="zh-TW", block="ep1", reference_type="verbatim", prediction="ok"):
    return Utterance(id, language, reference, hypothesis, block, reference_type, prediction)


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


def test_taiwan_traditional_hypothesis_has_full_script_fidelity():
    summary = only_summary(score([utt("a", "一群學生躺在床上睡覺", "一群學生躺在床上睡覺")]))
    assert summary.script_fidelity == 1.0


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


TEN_EPISODES = [utt(f"e{n}", "天" * (n + 3), "天" * (n + 3 - n * 7 % 5), block=f"e{n}") for n in range(10)]
# (errors, reference tokens) per episode, written as deletions.
SIX_BLOCKS = [(1, 4), (2, 5), (0, 6), (3, 7), (1, 8), (2, 9)]
SEVEN_BLOCKS = [*SIX_BLOCKS, (4, 10)]
# Student's t, 0.975 quantile (printed tables: 2.571 and 2.447).
T_975 = {5: 2.5705818366, 6: 2.4469118511}


def episodes_from(blocks, hypothesis=lambda errors, length: "天" * (length - errors)):
    return [
        utt(f"e{n}", "天" * length, hypothesis(errors, length), block=f"e{n}")
        for n, (errors, length) in enumerate(blocks)
    ]


@pytest.mark.parametrize("blocks", [SIX_BLOCKS, SEVEN_BLOCKS])
def test_interval_is_the_log_scale_t_interval_over_blocks(blocks):
    k, total = len(blocks), sum(n for _, n in blocks)
    rate = sum(e for e, _ in blocks) / total
    se = math.sqrt(k / (k - 1) * sum((e - rate * n) ** 2 for e, n in blocks)) / total
    factor = math.exp(T_975[k - 1] * se / rate)
    summary = only_summary(score(episodes_from(blocks)))
    assert summary.error_rate == pytest.approx(rate)
    assert summary.ci95 == pytest.approx((rate / factor, rate * factor), rel=1e-9)


def test_interval_is_built_from_the_same_errors_as_the_rate_insertions_included():
    summary = only_summary(score(episodes_from(SIX_BLOCKS, lambda errors, length: "天" * length + "地" * errors)))
    assert summary.insertions == 9 and summary.deletions == 0
    low, high = summary.ci95
    assert 0 < low < summary.error_rate < high
    assert math.sqrt(low * high) == pytest.approx(summary.error_rate)


def test_interval_does_not_depend_on_utterance_order():
    assert only_summary(score(list(reversed(TEN_EPISODES)))).ci95 == only_summary(score(TEN_EPISODES)).ci95


def test_splitting_episodes_into_utterances_leaves_the_interval_unchanged():
    split = [
        utt(f"{row.id}-{i}", row.reference, row.hypothesis, block=row.block) for row in TEN_EPISODES for i in range(3)
    ]
    assert only_summary(score(split)).ci95 == pytest.approx(only_summary(score(TEN_EPISODES)).ci95)


def test_interval_collapses_when_every_block_has_the_same_rate():
    episodes = [utt(f"e{n}", "今天", "明天", block=f"e{n}") for n in range(6)]
    assert only_summary(score(episodes)).ci95 == (0.5, 0.5)


def test_interval_is_zero_when_there_are_no_errors():
    episodes = [utt(f"e{n}", "今天", "今天", block=f"e{n}") for n in range(6)]
    assert only_summary(score(episodes)).ci95 == (0.0, 0.0)


@pytest.mark.parametrize("blocks", [1, 2, 5])
def test_no_interval_when_too_few_blocks_support_one(blocks):
    episodes = [utt(f"e{n}", "今天天氣很好", "今天天氣不好", block=f"e{n}") for n in range(blocks)]
    summary = only_summary(score(episodes))
    assert summary.error_rate == pytest.approx(1 / 6)
    assert summary.ci95 is None
    assert summary.blocks == blocks


def test_interval_is_reported_from_six_blocks():
    episodes = [utt(f"e{n}", "今天天氣很好", "今天天氣不好" if n % 2 else "今天", block=f"e{n}") for n in range(6)]
    low, high = only_summary(score(episodes)).ci95
    assert low < only_summary(score(episodes)).error_rate < high


def test_results_serialise_to_json():
    results = score([utt("a", "我用iPhone", ""), utt("b", "你好", "")])
    data = json.loads(results.to_json())
    assert data["summaries"][0]["ci95"] is None
    assert data["summaries"][0]["blocks"] == 1
    assert data["utterances"][0]["alignment"][2] == {"op": "deletion", "ref": "iphone", "hyp": None}


def test_reference_that_normalises_to_nothing_is_scored_not_dropped():
    results = score([utt("a", "。", "幻覺"), utt("b", "你好", "你好", block="ep2")])
    summary = only_summary(results)
    assert (summary.utterances, summary.insertions, summary.reference_length) == (2, 2, 2)
    assert summary.error_rate == 1.0


def test_group_without_reference_tokens_has_no_rate():
    summary = only_summary(score([utt("a", "。", "幻覺"), utt("b", "，", "", block="ep2")]))
    assert (summary.error_rate, summary.ci95) == (None, None)
    assert (summary.insertions, summary.reference_length) == (2, 0)


def test_summary_counts_missing_and_failed_predictions():
    results = score(
        [
            utt("ok", "你好", "你好"),
            utt("gone", "你好嗎", "", prediction="missing"),
            utt("broke", "再見", "", prediction="failed"),
        ]
    )
    summary = only_summary(results)
    assert (summary.utterances, summary.missing_predictions, summary.failed_predictions) == (3, 1, 1)
    assert (summary.deletions, summary.reference_length) == (5, 7)
    assert [row.prediction for row in results.utterances] == ["ok", "missing", "failed"]


def test_missing_and_failed_predictions_are_counted_apart():
    results = score(
        [
            utt("gone", "你好", "", prediction="missing"),
            utt("lost", "你好", "", prediction="missing"),
            utt("broke", "再見", "", prediction="failed"),
        ]
    )
    assert (only_summary(results).missing_predictions, only_summary(results).failed_predictions) == (2, 1)


def test_predictions_joined_by_the_contract_keep_their_status():
    manifest = {clip: ManifestEntry(clip, f"/audio/{clip}.wav", "zh-TW", 16000, 1.0) for clip in ("a", "b", "c")}
    joined = hypotheses(manifest, {"a": Prediction("a", "你好"), "b": Prediction("b", "", error="timeout")})
    status = {clip: "missing" for clip in joined.missing} | {clip: "failed" for clip in joined.failed}
    summary = only_summary(
        score(utt(clip, "你好", joined.texts[clip], prediction=status.get(clip, "ok")) for clip in manifest)
    )
    assert (summary.missing_predictions, summary.failed_predictions) == (1, 1)
    assert summary.error_rate == pytest.approx(4 / 6)


@pytest.mark.parametrize("prediction", ["missing", "failed"])
def test_a_missing_or_failed_prediction_has_no_text(prediction):
    with pytest.raises(ValueError, match="no hypothesis text"):
        utt("a", "你好", "你好", prediction=prediction)


def test_rejects_duplicate_ids():
    with pytest.raises(ValueError, match="duplicate"):
        score([utt("a", "好", "好"), utt("a", "好", "好")])


@pytest.mark.parametrize(
    ("language", "reference_type", "prediction"),
    [("zh-CN", "verbatim", "ok"), ("zh-TW", "translation", "ok"), ("zh-TW", "verbatim", "late")],
)
def test_rejects_unknown_language_reference_type_or_prediction(language, reference_type, prediction):
    with pytest.raises(ValueError):
        utt("a", "好", "", language=language, reference_type=reference_type, prediction=prediction)


def test_script_fidelity_is_null_without_script_evidence():
    summary = only_summary(score([utt("a", "我是人", "我是人")]))
    assert (summary.traditional_chars, summary.simplified_chars, summary.script_fidelity) == (0, 0, None)


def test_bracketed_model_tags_do_not_count_against_script_fidelity():
    summary = only_summary(score([utt("a", "臺灣", "[开会]臺灣")]))
    assert (summary.traditional_chars, summary.simplified_chars, summary.script_fidelity) == (2, 0, 1.0)


def test_english_hypothesis_with_han_is_scored_per_word():
    summary = only_summary(score([utt("a", "hello world", "hello 你好", language="en")]))
    assert (summary.substitutions, summary.deletions, summary.insertions) == (1, 0, 0)
