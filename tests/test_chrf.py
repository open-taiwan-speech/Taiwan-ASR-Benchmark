import pytest

from twasr.score import Utterance, score

CORPUS = [
    ("今天的天氣真的很好，我們去公園散步吧。", "今天天气真的很好我们去公园散步吧啊"),
    ("他住在 New York 很多年了", "他住在new york很久了"),
    ("謝謝", "多謝你"),
]
SACREBLEU_CHRF_OF_CORPUS = 0.7825976916260147


@pytest.mark.parametrize("language", ["nan-TW", "hak-TW"])
def test_chrf_matches_sacrebleu_on_the_normalised_corpus(language):
    results = score(
        Utterance(str(i), language, reference, hypothesis, f"ep{i}", "mandarin_rendering")
        for i, (reference, hypothesis) in enumerate(CORPUS)
    )
    assert results.summaries[0].chrf == pytest.approx(SACREBLEU_CHRF_OF_CORPUS, abs=1e-12)


def test_chrf_weights_recall_over_precision():
    (summary,) = score([Utterance("a", "nan-TW", "謝謝", "多謝你", "ep", "mandarin_rendering")]).summaries
    assert summary.chrf == pytest.approx(5 / 22, abs=1e-12)
