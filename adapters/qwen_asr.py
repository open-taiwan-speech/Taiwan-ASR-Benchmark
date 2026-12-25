"""Qwen3-ASR 1.7B and 0.6B through the vendor's `qwen-asr` package, Transformers backend.

`Qwen3ASRModel.transcribe` is the vendor's documented entry point. It already removes the
`language X<asr_text>` wrapper the model writes before the transcript, so this adapter returns its
text unchanged. The registry's [decoding] table supplies the load and prompt settings; the
greedy search and the repetition collapse it also records are fixed inside the pinned package.
"""

import functools

from adapters import registry


@functools.cache
def _engine():
    import torch
    from qwen_asr import Qwen3ASRModel

    model = registry.selected()
    decoding = model.decoding
    asr = Qwen3ASRModel.from_pretrained(
        str(model.snapshot()),
        dtype=getattr(torch, decoding["dtype"]),
        device_map="cuda:0",
        attn_implementation=decoding["attn_implementation"],
        max_new_tokens=decoding["max_new_tokens"],
    )
    return model, asr


def transcribe(audio_path: str, language: str) -> str:
    model, asr = _engine()
    # qwen-asr treats an empty language as none: the model detects it and writes the tag itself.
    [result] = asr.transcribe(
        audio=audio_path, context=model.decoding["context"], language=model.model_language(language)
    )
    return result.text


registry.preload(_engine)
