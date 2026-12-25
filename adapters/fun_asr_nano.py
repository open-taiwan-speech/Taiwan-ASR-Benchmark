"""Fun-ASR-Nano-2512 through its Transformers-native checkpoint (the `-hf` repo, FunAsrNano).

Follows the vendor's canonical Transformers CLI (examples/transformers/transcribe.py in the Fun-ASR
repo): a structured transcription request, greedy `generate`, then decoding only the new tokens.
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
        snapshot, dtype=getattr(torch, model.decoding["dtype"]), use_kernels=model.decoding["use_hub_kernels"]
    )
    return model, processor, network.to("cuda").eval()


def transcribe(audio_path: str, language: str) -> str:
    import torch

    model, processor, network = _engine()
    decoding = model.decoding
    rate = processor.feature_extractor.sampling_rate
    # The registry writes "" for no language, which leaves the language out of the instruction.
    inputs = processor.apply_transcription_request(
        audio=audio_path,
        language=model.model_language(language) or None,
        processor_kwargs={"return_tensors": "pt", "audio_kwargs": {"sampling_rate": rate}},
    ).to(network.device, dtype=network.dtype)
    with torch.inference_mode():
        generated = network.generate(
            **inputs, max_new_tokens=decoding["max_new_tokens"], do_sample=decoding["do_sample"]
        )
    new_tokens = generated[:, inputs.input_ids.shape[1] :]
    return processor.batch_decode(new_tokens, skip_special_tokens=True)[0]


registry.preload(_engine)
