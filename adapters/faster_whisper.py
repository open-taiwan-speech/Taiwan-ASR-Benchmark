"""Whisper models in CTranslate2 format, run with faster-whisper (Taiwan Tongues ASR CE).

Every key of the registry's `[decoding]` table is a `WhisperModel.transcribe` argument, except
the ones in ENGINE_SETTINGS, which configure the model and the sampler instead.
"""

import functools
from collections.abc import Iterable, Mapping
from typing import Any

from adapters import registry

SAMPLING_RATE = 16000
ENGINE_SETTINGS = ("compute_type", "sampling_seed", "repetition_cleanup")
"""`compute_type` is the CTranslate2 dtype. `sampling_seed` reseeds CTranslate2 before every clip,
so the temperature fallback samples the same way on every run and in any clip order.
`repetition_cleanup = true` assembles the transcript as Taiwan Tongues' file API does (`file_api_text`)."""


def transcribe_options(decoding: Mapping[str, Any], model_language: str) -> dict[str, Any]:
    """Keyword arguments for `WhisperModel.transcribe`. An empty language lets the model detect it."""
    options = {key: value for key, value in decoding.items() if key not in ENGINE_SETTINGS}
    return {**options, "language": model_language or None}


def join_segments(texts: Iterable[str]) -> str:
    """One transcript from faster-whisper's segments, without the space Whisper puts before each."""
    return "".join(texts).strip()


def file_api_text(texts: Iterable[str]) -> str:
    """One transcript as Taiwan Tongues' api/file_asr.py builds it, before its punctuation model.

    Each segment is stripped, the vendor's own repetition.py collapses repetition loops and drops a segment
    that repeats the one before it, and the segments are joined with nothing between them.
    """
    from adapters._taiwan_tongues.repetition import clean_segments

    stripped = [text.replace("\r", " ").replace("\n", " ").strip() for text in texts]
    _, kept, _ = clean_segments(stripped, stripped)
    return "".join(kept)


@functools.cache
def _engine():
    from faster_whisper import WhisperModel

    model = registry.selected()
    whisper = WhisperModel(str(model.snapshot()), device="cuda", compute_type=model.decoding["compute_type"])
    return model, whisper


def _audio(audio_path: str):
    """16 kHz mono float32 samples, as the vendor's evaluate_asr.py passes them.

    faster-whisper's own file decoding needs PyAV < 19, so the adapter decodes with libsndfile.
    """
    import soundfile

    samples, rate = soundfile.read(audio_path, dtype="float32", always_2d=True)
    if rate != SAMPLING_RATE:
        raise ValueError(f"{audio_path}: {rate} Hz audio, this adapter takes {SAMPLING_RATE} Hz only")
    return samples.mean(axis=1)


def transcribe(audio_path: str, language: str) -> str:
    import ctranslate2

    model, whisper = _engine()
    ctranslate2.set_random_seed(model.decoding["sampling_seed"])
    options = transcribe_options(model.decoding, model.model_language(language))
    segments, _ = whisper.transcribe(_audio(audio_path), **options)
    texts = (segment.text for segment in segments)
    return file_api_text(texts) if model.decoding.get("repetition_cleanup") else join_segments(texts)


registry.preload(_engine)
