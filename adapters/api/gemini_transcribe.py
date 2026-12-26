"""Gemini Transcribe: generateContent with the audio inline and `audioTranscriptionConfig`.

generateContent rather than the Interactions API, because its reply names the served
`modelVersion` and a `responseId`. https://aistudio.google.com/docs/transcribe
"""

import base64
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from adapters.api import client
from adapters.api.client import ApiError, Reply, Request, Transcript
from adapters.registry import Model


def build(model: Model, audio: Path, language: str | None, key: str) -> Request:
    data = base64.b64encode(audio.read_bytes()).decode("ascii")
    config = {} if language is None else {"languageCodes": [language]}
    body = {
        "contents": [{"role": "user", "parts": [{"inlineData": {"mimeType": client.mime_type(audio), "data": data}}]}],
        "generationConfig": {"audioTranscriptionConfig": config},
    }
    body = _merge(body, model.decoding)
    headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
    return Request(model.api.endpoint, headers, json.dumps(body).encode())


def parse(model: Model, reply: Reply) -> Transcript:
    payload = reply.json()
    candidates = payload.get("candidates") if isinstance(payload, dict) else None
    if not candidates:
        raise ApiError(f"HTTP {reply.status}: no candidate, promptFeedback {payload.get('promptFeedback')}")
    candidate = candidates[0]
    turns = [part.get("audioTranscription") for part in candidate.get("content", {}).get("parts", [])]
    usage = payload.get("usageMetadata", {})
    served = {
        "model_version": payload.get("modelVersion"),
        "response_id": payload.get("responseId"),
        "detected_languages": [turn.get("languageCode") for turn in turns if turn is not None],
        "usage": usage,
    }
    output_tokens = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
    cost = (
        usage.get("promptTokenCount", 0) * model.api.price["usd_per_million_input_tokens"]
        + output_tokens * model.api.price["usd_per_million_output_tokens"]
    ) / 1e6
    if candidate.get("finishReason") != "STOP":
        # Billed all the same: a reply cut off at MAX_TOKENS can hold many thousand output tokens.
        raise ApiError(f"HTTP {reply.status}: finishReason {candidate.get('finishReason')}, not STOP", served, cost)
    if None in turns:
        raise ApiError(f"HTTP {reply.status}: a part holds no audioTranscription", served, cost)
    # Turns carry no whitespace between them, so the docs join them with a space.
    return Transcript(" ".join(turn.get("text", "") for turn in turns), served, cost)


def transcribe(audio_path: str, language: str) -> str:
    return client.transcribe(build, parse, audio_path, language)


def _merge(base: dict[str, Any], extra: Mapping[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in extra.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = value
    return merged
