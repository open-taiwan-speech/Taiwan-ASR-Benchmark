import pytest

from adapters import mimo_asr, registry


@pytest.mark.parametrize(
    ("raw", "transcript"),
    [
        ("<chinese>今天天氣很好。", "今天天氣很好。"),
        ("<english>Hello there.", "Hello there."),
        ("  plain text  ", "plain text"),
        ("<chinese>", ""),
    ],
)
def test_clean_drops_the_language_tag_the_model_writes(raw, transcript):
    assert mimo_asr.clean(raw) == transcript


def test_every_language_setting_has_an_instruction():
    model = registry.load("mimo-v2-5-asr")
    for language in (*registry.LANGUAGES, ""):
        assert model.model_language(language) in model.decoding["instruction"]
