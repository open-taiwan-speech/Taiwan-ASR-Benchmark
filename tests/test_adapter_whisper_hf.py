import pytest

from adapters import registry, whisper_hf

DECODING = {"dtype": "float16", "task": "transcribe", "num_beams": 1, "return_timestamps": True}


def test_every_decoding_setting_but_the_dtype_reaches_generate():
    assert whisper_hf.generate_kwargs(DECODING, "zh") == {
        "task": "transcribe",
        "num_beams": 1,
        "return_timestamps": True,
        "language": "zh",
    }


def test_a_withheld_language_lets_whisper_detect_it():
    assert whisper_hf.generate_kwargs(DECODING, "")["language"] is None


@pytest.mark.parametrize(
    "name", [name for name in registry.names() if registry.load(name).adapter == "adapters.whisper_hf"]
)
def test_every_whisper_model_names_a_torch_dtype_and_passes_no_language_through_decoding(name):
    decoding = registry.load(name).decoding
    assert decoding["dtype"] in ("float16", "bfloat16", "float32")
    assert "language" not in decoding, "the language comes from [languages], per clip"
