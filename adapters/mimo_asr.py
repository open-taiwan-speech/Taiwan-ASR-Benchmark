"""Xiaomi MiMo-V2.5-ASR, run through the vendor's inference code checked out in the environment.

The vendor's `asr_sft()` draws its instruction at random from a list of phrasings on every call.
This adapter builds the same prompt with the instruction fixed by the registry's [decoding], so two
runs give the same transcripts. Everything else (audio loading, the audio tokenizer, generation) is
the vendor's code.
"""

import contextlib
import functools
import io
import sys
from pathlib import Path

from adapters import registry

VENDOR = "MiMo-V2.5-ASR"
AUDIO_TOKENIZER = "XiaomiMiMo/MiMo-Audio-Tokenizer"
LANGUAGE_TAGS = ("<chinese>", "<english>")


def clean(text: str) -> str:
    """Drop the language tag the model writes when it chose the language itself."""
    for tag in LANGUAGE_TAGS:
        text = text.replace(tag, "")
    return text.strip()


@functools.cache
def _engine():
    sys.path.insert(0, str(Path(sys.prefix) / "src" / VENDOR))
    import torch
    from src.mimo_audio.mimo_audio import MimoAudio
    from src.mimo_audio.modeling_mimo_audio import MiMoSampler

    model = registry.selected()
    tokenizer = model.component(AUDIO_TOKENIZER)
    mimo = MimoAudio(str(model.snapshot()), str(registry.hub_snapshot(tokenizer.source, tokenizer.revision)))
    if mimo.model.dtype != getattr(torch, model.decoding["dtype"]):
        raise RuntimeError(f"the vendor code loaded {mimo.model.dtype}, the registry says {model.decoding['dtype']}")
    mimo.task_sampler_configs["asr"] = {
        "global": MiMoSampler(**model.decoding["text_sampler"]),
        "local": MiMoSampler(**model.decoding["speech_sampler"]),
    }
    return model, mimo


def _prompt(mimo, audio_path: str, tag: str, instruction: str):
    """The vendor's `get_asr_sft_prompt`, with the instruction given instead of drawn at random."""
    from src.mimo_audio.process_speechdata import InputSegment

    parts = [
        "<|im_start|>user\n",
        mimo.preprocess_input(audio_path),
        instruction,
        "<|im_end|>\n",
        "<|im_start|>assistant\n",
        f"<think>\n\n</think>\n{tag}",
    ]
    segments = [
        InputSegment(
            **({"text": part} if isinstance(part, str) else {"audio": part}),
            speech_zeroemb_idx=mimo.speech_zeroemb_idx,
            text_zeroemb_idx=mimo.empty_token,
        )
        for part in parts
    ]
    return mimo.get_input_ids(segments)


def transcribe(audio_path: str, language: str) -> str:
    model, mimo = _engine()
    import torch
    from src.mimo_audio.modeling_mimo_audio import MiMoStopper

    tag = model.model_language(language)
    input_ids = _prompt(mimo, audio_path, tag, model.decoding["instruction"][tag])
    stop = MiMoStopper(
        stop_tokens=[mimo.tokenizer.eos_token_id, mimo.im_end_idx],
        group_size=mimo.group_size,
        audio_channels=mimo.audio_channels,
    )
    torch.manual_seed(model.decoding["seed"])
    # forward() prints each transcript; keep it off the run's output.
    with contextlib.redirect_stdout(io.StringIO()):
        text = mimo.forward(
            input_ids, stopping_criteria=[stop], max_new_tokens=model.decoding["max_new_tokens"], task_name="asr"
        )
    return clean(text)


registry.preload(_engine)
