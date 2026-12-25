"""FireRedASR2-AED and FireRedASR2-LLM, run through the vendor's FireRedASR2S code in the environment.

Only the ASR model runs: no VAD, language identification or punctuation model. Each clip is read
as 16-bit samples in memory and handed to the vendor's `FireRedAsr2.transcribe` the way the
vendor's own `FireRedAsr2System` hands over a segment, so the model sees the samples it would read
from a 16-bit WAV file.
"""

import functools
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from adapters import registry

VENDOR = "FireRedASR2S"
ASR_TYPES = {"FireRedTeam/FireRedASR2-AED": "aed", "FireRedTeam/FireRedASR2-LLM": "llm"}
USE_HALF = {"float32": False, "bfloat16": True}
"""The vendor's `use_half` casts the whole model to bfloat16, or to float16 on a card without it."""
SAMPLE_RATE = 16000


def vendor_config(decoding: Mapping[str, Any]) -> dict[str, Any]:
    """`FireRedAsr2Config` arguments from the registry's [decoding].

    `dtype` picks the vendor's `use_half` switch. `prompt` is fixed in the vendor code, so it is
    checked against the code rather than passed. Every other key is a `FireRedAsr2Config` field.
    """
    if decoding["dtype"] not in USE_HALF:
        raise ValueError(f"dtype must be one of {', '.join(USE_HALF)}, got {decoding['dtype']!r}")
    settings = {key: value for key, value in decoding.items() if key not in ("dtype", "prompt")}
    return {**settings, "use_gpu": True, "use_half": USE_HALF[decoding["dtype"]]}


def transcript(results: list[dict[str, Any]]) -> str:
    """The text of the vendor's one result for one clip.

    The vendor code catches its own errors. A failed decode returns no result, and failed feature
    extraction returns one without the `rtf` timing. Both raise here instead of passing as silence.
    """
    if len(results) != 1 or "rtf" not in results[0]:
        raise RuntimeError("FireRedASR2 failed on this clip; the vendor code caught the error, see its log")
    return results[0]["text"]


@functools.cache
def _engine():
    sys.path.insert(0, str(Path(sys.prefix) / "src" / VENDOR))
    import torch
    from fireredasr2s.fireredasr2.asr import FireRedAsr2, FireRedAsr2Config

    model = registry.selected()
    config = FireRedAsr2Config(**vendor_config(model.decoding))
    if config.use_half and not torch.cuda.is_bf16_supported():
        raise RuntimeError("this GPU has no bfloat16, so the vendor code would run float16 instead")
    asr = FireRedAsr2.from_pretrained(ASR_TYPES[model.model_id], str(model.snapshot()), config)
    if "prompt" in model.decoding:
        _check_prompt(asr.tokenizer, model.decoding["prompt"])
    return asr


def _check_prompt(tokenizer, prompt: str) -> None:
    from fireredasr2s.fireredasr2.tokenizer.llm_tokenizer import LlmTokenizerWrapper

    input_ids, _, _, _ = LlmTokenizerWrapper.preprocess_texts([""], tokenizer, max_len=128, decode=True)
    if prompt not in tokenizer.decode(input_ids[0]):
        raise RuntimeError(f"the vendor's LLM prompt no longer contains the registry's {prompt!r}")


def transcribe(audio_path: str, language: str) -> str:
    """Transcribe one clip. The models take no language setting, so `language` is not used."""
    import soundfile

    asr = _engine()
    samples, rate = soundfile.read(audio_path, dtype="int16")
    if rate != SAMPLE_RATE:
        raise ValueError(f"{audio_path}: {rate} Hz, the model needs {SAMPLE_RATE} Hz")
    return transcript(asr.transcribe([Path(audio_path).stem], [(rate, samples)]))


registry.preload(_engine)
