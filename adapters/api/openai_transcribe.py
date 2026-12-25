"""OpenAI speech to text. For gpt-transcribe the language goes in the `languages` array, not `language`.

https://developers.openai.com/api/docs/guides/speech-to-text
"""

from pathlib import Path

from adapters.api import client
from adapters.api.client import ApiError, Reply, Request, Transcript
from adapters.registry import Model


def build(model: Model, audio: Path, language: str | None, key: str) -> Request:
    fields = [("model", model.model_id), *((name, client.form_value(value)) for name, value in model.decoding.items())]
    if language is not None:
        fields.append(("languages[]", language))
    body, content_type = client.multipart(fields, audio)
    return Request(model.api.endpoint, {"Authorization": f"Bearer {key}", "Content-Type": content_type}, body)


def parse(model: Model, reply: Reply) -> Transcript:
    payload = reply.json()
    text = payload.get("text") if isinstance(payload, dict) else None
    if not isinstance(text, str):
        raise ApiError(f"HTTP {reply.status}: no string 'text' in the response")
    usage = payload.get("usage") or {}
    seconds = usage.get("seconds") if usage.get("type") == "duration" else None
    served = {
        "request_id": reply.headers.get("x-request-id"),
        "processing_ms": reply.headers.get("openai-processing-ms"),
        "detected_languages": payload.get("languages"),
        "usage": usage,
    }
    cost = None if seconds is None else seconds / 3600 * model.api.price["usd_per_audio_hour"]
    return Transcript(text, served, cost)


def transcribe(audio_path: str, language: str) -> str:
    return client.transcribe(build, parse, audio_path, language)
