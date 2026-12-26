"""Send one clip to a speech-to-text API: a timeout, bounded retries, and a log line per call.

A clip the API did not transcribe raises ApiError, which `twasr run` records as the clip's error,
so a failure is never written as text.
"""

import http.client
import json
import os
import random
import re
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from adapters import registry
from adapters.registry import Model

LOG_ENV = "TWASR_API_LOG"
LOG_FILE = "api_calls.jsonl"
"""The per-call log `python -m adapters run` keeps beside predictions.jsonl. It never holds transcript text."""
TIMEOUT_S = 120.0
MAX_ATTEMPTS = 5
FIRST_BACKOFF_S = 2.0
MAX_WAIT_S = 120.0
RETRY_STATUSES = frozenset({408, 429, 500, 502, 503, 504})
NOT_TRANSIENT = ("insufficient_quota", "credit_balance", "spend_limit", "perday", "per_day")
"""Text in a 429 that waiting minutes will not clear: no credit left, or a daily request quota used up."""
MASKED_KEY = re.compile(r"sk-[A-Za-z0-9_*-]{8,}")
"""OpenAI quotes a masked key in its 401 message. Error text goes into predictions.jsonl, so it is cut."""
MIME_TYPES = {".flac": "audio/flac", ".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg"}


class ApiError(Exception):
    """A clip the API did not transcribe. A reply that was billed but holds no usable transcript, such as
    one cut off at the output-token limit, carries what was served and its cost, so the call log keeps it."""

    def __init__(self, message: str, served: Mapping[str, Any] | None = None, cost_usd: float | None = None):
        super().__init__(message)
        self.served = served
        self.cost_usd = cost_usd


@dataclass(frozen=True)
class Request:
    url: str
    headers: Mapping[str, str]
    body: bytes


@dataclass(frozen=True)
class Reply:
    status: int
    headers: Mapping[str, str]
    body: bytes

    def json(self) -> Any:
        try:
            return json.loads(self.body)
        except ValueError:
            raise ApiError(f"HTTP {self.status}: the response is not JSON") from None

    def snippet(self) -> str:
        return MASKED_KEY.sub("sk-[redacted]", " ".join(self.body.decode("utf-8", "replace").split()))[:300]


@dataclass(frozen=True)
class Transcript:
    text: str
    served: Mapping[str, Any]
    cost_usd: float | None


Build = Callable[[Model, Path, str | None, str], Request]
Parse = Callable[[Model, Reply], Transcript]


def transcribe(build: Build, parse: Parse, audio_path: str, language: str) -> str:
    model = registry.selected()
    api = model.api
    if api is None:
        raise ApiError(f"{model.name} is not an api entry")
    sent = model.model_language(language) or None
    entry: dict[str, Any] = {"time": datetime.now(UTC).isoformat(timespec="seconds"), "audio": audio_path}
    entry |= {"model": model.name, "language": language, "sent_language": sent}
    started = time.perf_counter()
    try:
        key = os.environ.get(api.key_env)
        if not key:
            raise ApiError(f"environment variable {api.key_env} is not set")
        reply, entry["attempts"] = send(build(model, Path(audio_path), sent, key))
        entry["status"] = reply.status
        transcript = parse(model, reply)
        entry |= {"served": dict(transcript.served), "cost_usd": transcript.cost_usd}
        return transcript.text
    except Exception as exc:
        entry["error"] = f"{type(exc).__name__}: {exc}"
        if isinstance(exc, ApiError) and exc.served is not None:
            entry |= {"served": dict(exc.served), "cost_usd": exc.cost_usd}
        raise
    finally:
        entry["seconds"] = round(time.perf_counter() - started, 3)
        _log(entry)


def log_summary(path: Path) -> dict[str, Any]:
    """Totals over a run directory's call log: calls, failures, retries, cost and served versions."""
    calls = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    versions = {call.get("served", {}).get("model_version") for call in calls} - {None}
    return {
        "calls": len(calls),
        "failed_calls": sum("error" in call for call in calls),
        "retried_calls": sum((call.get("attempts") or 1) > 1 for call in calls),
        "cost_usd": round(sum(call.get("cost_usd") or 0.0 for call in calls), 4),
        "served_model_versions": sorted(versions),
    }


def send(request: Request) -> tuple[Reply, int]:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        wait = None
        try:
            reply = _post(request)
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as exc:
            problem = f"{type(exc).__name__}: {exc}"
        else:
            if reply.status < 400:
                return reply, attempt
            problem = f"HTTP {reply.status}: {reply.snippet()}"
            if not _retryable(reply):
                raise ApiError(problem)
            wait = _retry_after(reply)
        if attempt == MAX_ATTEMPTS:
            raise ApiError(f"gave up after {attempt} attempts. Last: {problem}")
        backoff = FIRST_BACKOFF_S * 2 ** (attempt - 1) * random.uniform(0.5, 1.0)
        time.sleep(min(MAX_WAIT_S, max(0.0, backoff if wait is None else wait)))
    raise AssertionError("unreachable")


def multipart(fields: list[tuple[str, str]], audio: Path) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, value in fields
    ]
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="audio{audio.suffix}"\r\n'
        f"Content-Type: {mime_type(audio)}\r\n\r\n".encode()
        + audio.read_bytes()
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def form_value(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value)


def mime_type(audio: Path) -> str:
    try:
        return MIME_TYPES[audio.suffix.lower()]
    except KeyError:
        raise ApiError(f"no MIME type for {audio.suffix!r} files; expected one of {', '.join(MIME_TYPES)}") from None


def _post(request: Request) -> Reply:
    outgoing = urllib.request.Request(request.url, data=request.body, headers=dict(request.headers), method="POST")
    try:
        with urllib.request.urlopen(outgoing, timeout=TIMEOUT_S) as response:
            return Reply(response.status, _lower(response.headers), response.read())
    except urllib.error.HTTPError as exc:
        return Reply(exc.code, _lower(exc.headers), exc.read())


def _lower(headers: Any) -> dict[str, str]:
    return {name.lower(): value for name, value in headers.items()}


def _retryable(reply: Reply) -> bool:
    if reply.status not in RETRY_STATUSES or reply.headers.get("x-should-retry") == "false":
        return False
    body = reply.body.decode("utf-8", "replace").lower()
    return not any(code in body for code in NOT_TRANSIENT)


def _retry_after(reply: Reply) -> float | None:
    for name, scale in (("retry-after-ms", 0.001), ("retry-after", 1.0)):
        try:
            return float(reply.headers[name]) * scale
        except (KeyError, ValueError):
            continue
    return None


def _log(entry: dict[str, Any]) -> None:
    path = os.environ.get(LOG_ENV)
    if path:
        with open(path, "a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")
