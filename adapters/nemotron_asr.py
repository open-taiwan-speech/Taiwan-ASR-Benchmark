"""Nemotron 3.5 ASR streaming 0.6B through its Transformers-native implementation (Nemotron3_5Asr).

Follows the model card's offline Transformers recipe: the whole clip in one `generate` call, with
the language prompt and the right attention context (lookahead) taken from the registry.
"""

import functools

from adapters import registry


@functools.cache
def _engine():
    import torch
    from transformers import AutoModelForRNNT, AutoProcessor

    model = registry.selected()
    snapshot = model.snapshot()
    processor = AutoProcessor.from_pretrained(snapshot)
    processor.set_num_lookahead_tokens(model.decoding["num_lookahead_tokens"])
    network = AutoModelForRNNT.from_pretrained(
        snapshot, dtype=getattr(torch, model.decoding["dtype"]), use_kernels=model.decoding["use_hub_kernels"]
    )
    return model, processor, network.to("cuda").eval()


def transcribe(audio_path: str, language: str) -> str:
    import torch
    from transformers.audio_utils import load_audio

    model, processor, network = _engine()
    rate = processor.feature_extractor.sampling_rate
    inputs = processor(
        load_audio(audio_path, sampling_rate=rate),
        sampling_rate=rate,
        language=model.model_language(language),
        return_tensors="pt",
    ).to(network.device, dtype=network.dtype)
    with torch.inference_mode():
        output = network.generate(**inputs, return_dict_in_generate=True)
    # Special tokens include the language tag the model appends in auto mode.
    return processor.batch_decode(output.sequences, skip_special_tokens=True)[0]


registry.preload(_engine)
