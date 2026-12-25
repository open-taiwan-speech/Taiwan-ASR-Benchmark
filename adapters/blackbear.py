"""BlackBear-ASR (OpenFormosa) through its own package, blackbear_ice, installed in the blackbear environment."""

import functools

from adapters import registry

NO_SPEECH = "（沒有語音）"
"""BlackBear's answer for audio it hears no speech in (blackbear_ice.api.NO_SPEECH): a message, not a transcript."""


def transcript(answer: str) -> str:
    """The transcript in one of BlackBear's answers: empty when the model says it heard no speech."""
    return "" if answer == NO_SPEECH else answer


@functools.cache
def _engine():
    from blackbear_ice import api

    # Barbet skips these Triton kernels without a word when they fail to import and runs a slow reference
    # scan instead. Importing them here makes a broken environment fail before the first clip.
    from mamba_ssm.ops.triton import layernorm_gated, ssd_combined  # noqa: F401

    if api.NO_SPEECH != NO_SPEECH:
        raise RuntimeError(f"blackbear_ice now answers {api.NO_SPEECH!r} for silence: update adapters/blackbear.py")
    model = registry.selected()
    return model, api.BlackBearASR.from_pretrained(str(model.snapshot()), device=model.decoding["device"])


def transcribe(audio_path: str, language: str) -> str:
    model, asr = _engine()
    decoding = model.decoding
    answer = asr.transcribe(
        audio_path,
        language=model.model_language(language),
        punctuation=decoding["punctuation"],
        hotwords=decoding["hotwords"],
        json_output=decoding["json_output"],
        normalize=decoding["normalize"],
        max_new_tokens=decoding["max_new_tokens"],
    )
    return transcript(answer)


registry.preload(_engine)
