"""Whisper-family models on Hugging Face Transformers, one 30 s window per clip.

The registry's [decoding] table drives everything that affects output: `dtype` is the precision
the weights are loaded in, and every other key goes to `WhisperForConditionalGeneration.generate`
unchanged, so run.json records exactly what the model was called with.
"""

import functools
from collections.abc import Mapping
from typing import Any

from adapters import registry


def generate_kwargs(decoding: Mapping[str, Any], model_language: str) -> dict[str, Any]:
    """The keyword arguments for `generate`. An empty model language lets Whisper detect it."""
    kwargs = {key: value for key, value in decoding.items() if key != "dtype"}
    return {**kwargs, "language": model_language or None}


@functools.cache
def _engine():
    import torch
    from transformers import WhisperForConditionalGeneration, WhisperProcessor

    model = registry.selected()
    snapshot = model.snapshot()
    processor = WhisperProcessor.from_pretrained(snapshot)
    network = WhisperForConditionalGeneration.from_pretrained(
        snapshot, dtype=getattr(torch, model.decoding["dtype"]), use_safetensors=True
    )
    return model, processor, network.to("cuda").eval()


def transcribe(audio_path: str, language: str) -> str:
    import soundfile
    import torch

    model, processor, network = _engine()
    audio, rate = soundfile.read(audio_path, dtype="float32", always_2d=True)
    audio = audio.mean(axis=1)
    if len(audio) > model.max_audio_s * rate:
        # The feature extractor would cut the audio to one window without a word.
        raise ValueError(f"{audio_path} is {len(audio) / rate:.1f} s, longer than {model.max_audio_s:g} s")
    features = processor(audio, sampling_rate=rate, return_tensors="pt").input_features
    with torch.inference_mode():
        tokens = network.generate(
            features.to(network.device, network.dtype),
            **generate_kwargs(model.decoding, model.model_language(language)),
        )
    return processor.batch_decode(tokens, skip_special_tokens=True)[0]


registry.preload(_engine)
