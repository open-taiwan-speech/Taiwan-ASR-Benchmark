import json
import urllib.error
import urllib.request
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from twasr import __version__
from twasr.drivers import DriverError, Transcribe

TIMEOUT_S = 600
RESERVED_FIELDS = frozenset({"file", "model", "language", "response_format"})
# The `language` the OpenAI API takes is ISO 639-1, and most compatible servers reject other codes.
# The nan-TW and hak-TW references are Mandarin renderings, so those clips ask for Mandarin text.
ISO_639_1 = {"nan-TW": "zh", "hak-TW": "zh", "zh-TW": "zh", "en": "en"}


def connect(base_url: str, model: str, api_key: str | None, decoding: Mapping[str, Any]) -> Transcribe:
    """POST each clip to `{base_url}/audio/transcriptions`, the OpenAI transcription API shape.

    `decoding` entries are sent as extra form fields, so what run.json records is what the server got.
    """
    clash = RESERVED_FIELDS & decoding.keys()
    if clash:
        raise DriverError(f"--decoding cannot set {', '.join(sorted(clash))}; twasr sends those fields itself")
    url = base_url.rstrip("/") + "/audio/transcriptions"
    extra = {key: value if isinstance(value, str) else json.dumps(value) for key, value in decoding.items()}
    headers = {"User-Agent": f"twasr/{__version__}"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    def transcribe(audio_path: str, language: str) -> str:
        fields = {"model": model, "response_format": "json", **extra}
        if language:
            fields["language"] = language
        body, content_type = _multipart(fields, audio_path)
        request = urllib.request.Request(url, data=body, headers={**headers, "Content-Type": content_type})
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                payload = json.load(response)
        except urllib.error.HTTPError as exc:
            detail = " ".join(exc.read().decode("utf-8", "replace").split())
            raise RuntimeError(f"HTTP {exc.code} from {url}: {detail[:300]}") from None
        text = payload.get("text") if isinstance(payload, dict) else None
        if not isinstance(text, str):
            raise RuntimeError(f"response from {url} has no string 'text' field")
        return text

    return transcribe


def _multipart(fields: Mapping[str, str], audio_path: str) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, value in fields.items()
    ]
    filename = "audio" + Path(audio_path).suffix
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n".encode()
        + Path(audio_path).read_bytes()
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"
