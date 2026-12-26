from adapters import registry
from adapters.faster_whisper import file_api_text, join_segments, transcribe_options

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


def test_the_repetition_cleanup_switch_is_not_a_transcribe_argument():
    options = transcribe_options({**DECODING, "repetition_cleanup": True}, "zh")
    assert "repetition_cleanup" not in options


def test_the_file_api_text_collapses_loops_and_drops_a_repeated_segment_as_the_vendor_api_does():
    # Taiwan Tongues' api/file_asr.py strips each segment, collapses a phrase of three or more tokens said three or
    # more times in a row, drops a segment equal to the one before it once punctuation is ignored, and joins the
    # rest with nothing between them.
    segments = [" we will go we will go we will go", " next part", " next part.", " yes yes yes"]
    assert file_api_text(segments) == "we will gonext partyes yes yes"
    assert file_api_text([]) == ""


def test_segments_join_without_the_leading_space_whisper_adds():
    assert join_segments([" Hello there,", " general Kenobi."]) == "Hello there, general Kenobi."
    assert join_segments(["made", "up"]) == "madeup"
    assert join_segments([]) == ""


def test_every_faster_whisper_model_names_its_engine_settings():
    for model in registry.load_all():
        if model.adapter == "adapters.faster_whisper":
            assert isinstance(model.decoding["compute_type"], str)
            assert isinstance(model.decoding["sampling_seed"], int)
