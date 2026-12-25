"""What the Fun-ASR-Nano adapter hands to Transformers, checked with a stand-in for the library."""

import contextlib
import sys
import types

import pytest

from adapters import fun_asr_nano, registry

MODEL = registry.load("fun-asr-nano-2512")


class Tokens(list):
    """A batch of one token row; slicing `[:, n:]` keeps the tokens after the prompt."""

    def __getitem__(self, key):
        rows, columns = key
        return [row[columns] for row in list(self)[rows]]


class Inputs(dict):
    input_ids = types.SimpleNamespace(shape=(1, 3))

    def to(self, device, dtype):
        return self


class Processor:
    feature_extractor = types.SimpleNamespace(sampling_rate=16000)

    def __init__(self):
        self.requests = []

    def apply_transcription_request(self, audio, language, processor_kwargs):
        self.requests.append({"audio": audio, "language": language, **processor_kwargs["audio_kwargs"]})
        return Inputs(input_ids="prompt")

    def batch_decode(self, rows, skip_special_tokens):
        assert skip_special_tokens
        return [" ".join(rows[0])]


class Network:
    device, dtype = "cuda", "float32"

    def __init__(self):
        self.generate_kwargs = []

    def generate(self, **kwargs):
        self.generate_kwargs.append(kwargs)
        return Tokens([["prompt-1", "prompt-2", "prompt-3", "made-up", "words"]])


@pytest.fixture
def library(monkeypatch):
    processor, network = Processor(), Network()
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(inference_mode=contextlib.nullcontext))
    monkeypatch.setattr(fun_asr_nano, "_engine", lambda: (MODEL, processor, network))
    return processor, network


@pytest.mark.parametrize(
    ("language", "expected"), [("zh-TW", "zh"), ("nan-TW", "zh"), ("hak-TW", "zh"), ("en", "en"), ("", None)]
)
def test_the_language_reaches_the_processor_and_a_withheld_hint_names_none(library, language, expected):
    processor, _ = library
    fun_asr_nano.transcribe("/clips/a.flac", language)
    assert processor.requests == [{"audio": "/clips/a.flac", "language": expected, "sampling_rate": 16000}]


def test_only_the_generated_tokens_are_returned_with_the_registry_decoding_settings(library):
    _, network = library
    assert fun_asr_nano.transcribe("/clips/a.flac", "zh-TW") == "made-up words"
    [kwargs] = network.generate_kwargs
    assert (kwargs["input_ids"], kwargs["max_new_tokens"], kwargs["do_sample"]) == ("prompt", 256, False)
