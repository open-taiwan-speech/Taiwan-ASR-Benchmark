"""What the Nemotron ASR adapter hands to Transformers, checked with a stand-in for the library."""

import contextlib
import sys
import types

import pytest

from adapters import nemotron_asr, registry

MODEL = registry.load("nemotron-3-5-asr-streaming-0-6b")


class Inputs(dict):
    def to(self, device, dtype):
        return self


class Processor:
    feature_extractor = types.SimpleNamespace(sampling_rate=16000)

    def __init__(self):
        self.requests = []

    def __call__(self, audio, sampling_rate, language, return_tensors):
        self.requests.append({"audio": audio, "sampling_rate": sampling_rate, "language": language})
        return Inputs(input_features="features")

    def batch_decode(self, sequences, skip_special_tokens):
        assert skip_special_tokens
        return [f"made-up transcript of {sequences}"]


class Network:
    device, dtype = "cuda", "float32"

    def generate(self, return_dict_in_generate, **inputs):
        assert inputs == {"input_features": "features"}
        return types.SimpleNamespace(sequences="tokens")


@pytest.fixture
def processor(monkeypatch):
    processor = Processor()
    utils = types.SimpleNamespace(load_audio=lambda path, sampling_rate: f"samples of {path} at {sampling_rate}")
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(inference_mode=contextlib.nullcontext))
    monkeypatch.setitem(sys.modules, "transformers", types.SimpleNamespace(audio_utils=utils))
    monkeypatch.setitem(sys.modules, "transformers.audio_utils", utils)
    monkeypatch.setattr(nemotron_asr, "_engine", lambda: (MODEL, processor, Network()))
    return processor


@pytest.mark.parametrize(
    ("language", "expected"),
    [("zh-TW", "zh-CN"), ("nan-TW", "zh-CN"), ("hak-TW", "zh-CN"), ("en", "en-US"), ("", "auto")],
)
def test_the_language_prompt_reaches_the_processor_and_a_withheld_hint_means_auto(processor, language, expected):
    assert nemotron_asr.transcribe("/clips/a.flac", language) == "made-up transcript of tokens"
    assert processor.requests == [
        {"audio": "samples of /clips/a.flac at 16000", "sampling_rate": 16000, "language": expected}
    ]
