"""What the Cohere Transcribe adapter hands to Transformers, checked with a stand-in for the library."""

import contextlib
import sys
import types

import pytest

from adapters import cohere_transcribe, registry

MODEL = registry.load("cohere-transcribe-2-0")


class Inputs(dict):
    def to(self, device, dtype):
        return self


class Processor:
    def __init__(self):
        self.requests = []

    def apply_transcription_request(self, audio, language, transcript_mode):
        self.requests.append({"audio": audio, "language": language, "transcript_mode": transcript_mode})
        return Inputs(input_features="features", audio_chunk_index=[(0, None)])

    def decode(self, outputs, skip_special_tokens, audio_chunk_index):
        assert skip_special_tokens and audio_chunk_index == [(0, None)]
        return [f"made-up transcript of {outputs}"]


class Network:
    device, dtype = "cuda", "bfloat16"

    def __init__(self):
        self.generate_kwargs = []

    def generate(self, **kwargs):
        self.generate_kwargs.append(kwargs)
        return "tokens"


@pytest.fixture
def library(monkeypatch):
    processor, network = Processor(), Network()
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(inference_mode=contextlib.nullcontext))
    monkeypatch.setattr(cohere_transcribe, "_engine", lambda: (MODEL, processor, network))
    return processor, network


@pytest.mark.parametrize(
    ("language", "expected"), [("zh-TW", "zh"), ("nan-TW", "zh"), ("hak-TW", "zh"), ("en", "en"), ("", None)]
)
def test_the_language_reaches_the_processor_and_a_withheld_hint_means_detection(library, language, expected):
    processor, _ = library
    assert cohere_transcribe.transcribe("/clips/a.flac", language) == "made-up transcript of tokens"
    assert processor.requests == [{"audio": "/clips/a.flac", "language": expected, "transcript_mode": "verbatim"}]


def test_generation_uses_the_registry_decoding_settings(library):
    _, network = library
    cohere_transcribe.transcribe("/clips/a.flac", "en")
    [kwargs] = network.generate_kwargs
    assert kwargs["input_features"] == "features"
    assert (kwargs["num_beams"], kwargs["do_sample"], kwargs["max_length"]) == (1, False, 512)
