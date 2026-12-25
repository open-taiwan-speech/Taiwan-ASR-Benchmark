"""ElevenLabs Scribe: POST the clip as multipart form data and read `text`, without audio-event tags.

Scribe tags non-speech sounds by default, in the transcript's language and in brackets or
parentheses, for example `[背景杂音]`. Each tag is also a `words` entry of type `audio_event`, so
the adapter drops the entries of that type instead of guessing tags from the text.
https://elevenlabs.io/docs/api-reference/speech-to-text/convert
"""

from pathlib import Path

from adapters.api import client
from adapters.api.client import ApiError, Reply, Request, Transcript
from adapters.registry import Model


def build(model: Model, audio: Path, language: str | None, key: str) -> Request:
    fields = [("model_id", model.model_id)]
    fields += [(name, client.form_value(value)) for name, value in model.decoding.items()]
    if language is not None:
        fields.append(("language_code", language))
    body, content_type = client.multipart(fields, audio)
    return Request(model.api.endpoint, {"xi-api-key": key, "Content-Type": content_type}, body)


def parse(model: Model, reply: Reply) -> Transcript:
    payload = reply.json()
    text = payload.get("text") if isinstance(payload, dict) else None
    words = payload.get("words") if isinstance(payload, dict) else None
    if not isinstance(text, str) or not isinstance(words, list):
        raise ApiError(f"HTTP {reply.status}: no string 'text' and list 'words' in the response")
    events = sum(word.get("type") == "audio_event" for word in words)
    if events:
        text = " ".join("".join(word["text"] for word in words if word.get("type") != "audio_event").split())
    seconds = payload.get("audio_duration_secs")
    fiat = reply.headers.get("fiat-cost-before-overages")
    served = {
        "transcription_id": payload.get("transcription_id"),
        "detected_language": payload.get("language_code"),
        "language_probability": payload.get("language_probability"),
        "audio_events_removed": events,
        "audio_duration_secs": seconds,
        "fiat_cost_header": fiat,
    }
    return Transcript(text, served, _cost(model, fiat, seconds))


def _cost(model: Model, fiat: str | None, seconds: float | None) -> float | None:
    """The vendor's own figure when the reply has one: it includes the one-credit minimum per request."""
    try:
        return float(fiat)
    except (TypeError, ValueError):
        return None if seconds is None else seconds / 3600 * model.api.price["usd_per_audio_hour"]


def transcribe(audio_path: str, language: str) -> str:
    return client.transcribe(build, parse, audio_path, language)
