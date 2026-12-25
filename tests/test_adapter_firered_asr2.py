import pytest

from adapters import registry
from adapters.firered_asr2 import ASR_TYPES, transcript, vendor_config


def test_every_registry_model_on_this_adapter_names_a_vendor_asr_type():
    models = [model for model in registry.load_all() if model.adapter == "adapters.firered_asr2"]
    assert models
    assert all(model.model_id in ASR_TYPES for model in models)


@pytest.mark.parametrize(("dtype", "half"), [("float32", False), ("bfloat16", True)])
def test_dtype_sets_the_vendor_half_precision_switch_and_the_prompt_is_not_passed(dtype, half):
    config = vendor_config({"dtype": dtype, "beam_size": 3, "prompt": "made up"})
    assert config == {"beam_size": 3, "use_gpu": True, "use_half": half}


def test_a_dtype_the_vendor_cannot_load_is_refused():
    with pytest.raises(ValueError, match="dtype"):
        vendor_config({"dtype": "float16"})


def test_transcript_is_the_vendor_text_unchanged():
    assert transcript([{"uttid": "a", "text": "made up words", "rtf": "0.1000"}]) == "made up words"


@pytest.mark.parametrize(
    "results",
    [
        [],
        [{"uttid": "a", "text": ""}],
        [{"uttid": "a", "text": "x", "rtf": "0"}, {"uttid": "b", "text": "y", "rtf": "0"}],
    ],
    ids=["decode failed", "features failed", "two results"],
)
def test_a_failure_the_vendor_caught_is_an_error_not_an_empty_transcript(results):
    with pytest.raises(RuntimeError, match="failed"):
        transcript(results)
