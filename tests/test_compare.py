import itertools
import math

import pytest

from twasr.score import Utterance, compare, score

EPISODES = 12
REFERENCE = "天" * 40


def system(extra_errors: int, *, episodes: int = EPISODES):
    utterances = []
    for n in range(episodes):
        difficulty = n * 3 % 17
        wrong = difficulty + extra_errors
        utterances.append(
            Utterance(f"u{n}", "zh-TW", REFERENCE, "地" * wrong + "天" * (40 - wrong), f"e{n}", "verbatim")
        )
    return score(utterances)


def test_paired_interval_separates_systems_whose_own_intervals_overlap():
    worse, better = system(2), system(0)
    (comparison,) = compare(worse, better)
    assert comparison.difference == pytest.approx(2 / 40)
    assert comparison.ci95[0] > 0
    assert comparison.p_value == 2 / 2**EPISODES
    (summary_worse,), (summary_better,) = worse.summaries, better.summaries
    assert summary_worse.ci95[0] < summary_better.ci95[1]


def test_difference_is_a_minus_b_and_swapping_mirrors_the_interval():
    (forward,) = compare(system(2), system(0))
    (backward,) = compare(system(0), system(2))
    assert (forward.error_rate_a, forward.error_rate_b) == (backward.error_rate_b, backward.error_rate_a)
    assert backward.difference == pytest.approx(-forward.difference)
    assert backward.ci95 == pytest.approx((-forward.ci95[1], -forward.ci95[0]))


def test_system_compared_with_itself_has_no_difference():
    (comparison,) = compare(system(1), system(1))
    assert comparison.difference == 0
    assert comparison.ci95 == (0.0, 0.0)
    assert (comparison.utterances, comparison.blocks) == (EPISODES, EPISODES)


def mixed_pair():
    other = score(
        Utterance(f"u{n}", "zh-TW", REFERENCE, "地" * (n * 5 % 11) + "天" * (40 - n * 5 % 11), f"e{n}", "verbatim")
        for n in range(EPISODES)
    )
    differences = [n * 3 % 17 - n * 5 % 11 for n in range(EPISODES)]
    return system(0), other, differences


def test_p_value_is_the_exact_sign_flip_test_over_blocks():
    a, b, differences = mixed_pair()
    observed = abs(sum(differences))
    flips = list(itertools.product((1, -1), repeat=EPISODES))
    extreme = sum(abs(sum(sign * d for sign, d in zip(signs, differences, strict=True))) >= observed for signs in flips)
    (comparison,) = compare(a, b)
    assert comparison.p_value == extreme / len(flips)
    assert 0.05 < comparison.p_value < 1


def test_paired_interval_is_the_linearised_t_interval_over_blocks():
    a, b, differences = mixed_pair()
    total = 40 * EPISODES
    difference = sum(differences) / total
    se = math.sqrt(EPISODES / (EPISODES - 1) * sum((d - difference * 40) ** 2 for d in differences)) / total
    t_975_11_df = 2.2009851601  # printed tables: 2.201
    (comparison,) = compare(a, b)
    assert comparison.difference == pytest.approx(difference)
    assert comparison.ci95 == pytest.approx((difference - t_975_11_df * se, difference + t_975_11_df * se), rel=1e-9)


def test_paired_interval_and_p_value_are_reported_from_six_blocks():
    (comparison,) = compare(system(2, episodes=6), system(0, episodes=6))
    assert comparison.ci95[0] > 0
    assert comparison.p_value == 2 / 2**6


def test_paired_interval_is_centred_on_the_difference_insertions_included():
    reference = "天" * 10
    a = score(Utterance(f"u{n}", "zh-TW", reference, reference + "地" * (n % 4), f"e{n}", "verbatim") for n in range(8))
    b = score(Utterance(f"u{n}", "zh-TW", reference, reference, f"e{n}", "verbatim") for n in range(8))
    (comparison,) = compare(a, b)
    assert comparison.difference == pytest.approx(12 / 80)
    assert sum(comparison.ci95) / 2 == pytest.approx(comparison.difference)


def test_no_paired_interval_when_too_few_blocks_support_one():
    (comparison,) = compare(system(2, episodes=5), system(0, episodes=5))
    assert comparison.difference == pytest.approx(2 / 40)
    assert (comparison.ci95, comparison.p_value) == (None, None)
    assert comparison.blocks == 5


def test_one_comparison_per_language_and_reference_type():
    def results(hypothesis):
        return score(
            [
                Utterance("zh", "zh-TW", "你好", hypothesis, "e1", "verbatim"),
                Utterance("en", "en", "hello there", "hello there", "e1", "verbatim"),
            ]
        )

    comparisons = compare(results("你"), results("你好"))
    assert [(c.language, c.metric, c.difference) for c in comparisons] == [("zh-TW", "cer", 0.5), ("en", "wer", 0.0)]


def test_rejects_results_over_different_utterances():
    other = score([Utterance("other", "zh-TW", REFERENCE, REFERENCE, "e0", "verbatim")])
    with pytest.raises(ValueError, match="same utterance ids"):
        compare(system(0), other)


def test_rejects_results_with_a_different_reference():
    a = score([Utterance("u", "zh-TW", "你好", "你好", "e0", "verbatim")])
    b = score([Utterance("u", "zh-TW", "您好", "你好", "e0", "verbatim")])
    with pytest.raises(ValueError, match="different reference"):
        compare(a, b)


def test_rejects_results_that_put_an_utterance_in_a_different_block():
    a = score([Utterance("u", "zh-TW", "你好", "你好", "e0", "verbatim")])
    b = score([Utterance("u", "zh-TW", "你好", "你好", "e1", "verbatim")])
    with pytest.raises(ValueError, match="different reference or block"):
        compare(a, b)
