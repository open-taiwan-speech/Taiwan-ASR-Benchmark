from adapters import registry
from adapters.faster_whisper import join_segments, transcribe_options

DECODING = {"compute_type": "float16", "sampling_seed": 0, "beam_size": 5, "initial_prompt": "", "vad_filter": True}


def test_decoding_settings_become_transcribe_arguments_except_the_engine_ones():
    assert transcribe_options(DECODING, "zh") == {
        "beam_size": 5,
        "initial_prompt": "",
        "vad_filter": True,
        "language": "zh",
    }


def test_a_withheld_language_hint_lets_the_model_detect_the_language():
    assert transcribe_options(DECODING, "")["language"] is None


def test_segments_join_without_the_leading_space_whisper_adds():
    assert join_segments([" Hello there,", " general Kenobi."]) == "Hello there, general Kenobi."
    assert join_segments(["made", "up"]) == "madeup"
    assert join_segments([]) == ""


def test_every_faster_whisper_model_names_its_engine_settings():
    for model in registry.load_all():
        if model.adapter == "adapters.faster_whisper":
            assert isinstance(model.decoding["compute_type"], str)
            assert isinstance(model.decoding["sampling_seed"], int)
