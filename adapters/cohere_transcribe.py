"""Cohere Transcribe 2.0 through its Transformers-native implementation (CohereAsrV2).

Follows the model card's quick start: `apply_transcription_request`, `generate`, then `decode` with
`audio_chunk_index`, which rejoins audio the processor split at quiet points.
"""

import functools

from adapters import registry


@functools.cache
def _engine():
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

    model = registry.selected()
    snapshot = model.snapshot()
    processor = AutoProcessor.from_pretrained(snapshot)
    network = AutoModelForSpeechSeq2Seq.from_pretrained(
        snapshot,
        dtype=getattr(torch, model.decoding["dtype"]),
        use_kernels=model.decoding["use_hub_kernels"],
        device_map="cuda",
    ).eval()
    return model, processor, network


def transcribe(audio_path: str, language: str) -> str:
    import torch

    model, processor, network = _engine()
    decoding = model.decoding
    # The registry writes "" for the model's automatic language detection, which the processor calls None.
    inputs = processor.apply_transcription_request(
        audio_path,
        language=model.model_language(language) or None,
        transcript_mode=decoding["transcript_mode"],
    ).to(network.device, dtype=network.dtype)
    with torch.inference_mode():
        outputs = network.generate(
            **inputs,
            num_beams=decoding["num_beams"],
            do_sample=decoding["do_sample"],
            max_length=decoding["max_length"],
        )
    return processor.decode(outputs, skip_special_tokens=True, audio_chunk_index=inputs["audio_chunk_index"])[0]


registry.preload(_engine)
