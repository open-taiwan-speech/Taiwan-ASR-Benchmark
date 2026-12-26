import base64
import datetime
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

import adapters.__main__ as cli
from adapters import registry
from adapters.api import client, elevenlabs_scribe, gemini_transcribe, openai_transcribe
from adapters.api.client import ApiError
from adapters.registry import Model
from twasr.cli import main as twasr

KEY = "test-key-not-real"
AUDIO = b"fLaC not really audio"
ADAPTERS = {
    "gpt-transcribe": openai_transcribe,
    "gemini-transcribe-1": gemini_transcribe,
    "scribe-v3": elevenlabs_scribe,
}
API_MODELS = sorted(name for name in registry.names() if registry.load(name).api is not None)
OK = {
    "gpt-transcribe": {
        "text": "今天天氣很好。",
        "languages": [{"code": "zh"}],
        "usage": {"type": "duration", "seconds": 3},
    },
    "gemini-transcribe-1": {
        "candidates": [
            {"content": {"parts": [{"audioTranscription": {"text": "今天天氣很好。"}}]}, "finishReason": "STOP"}
        ],
        "usageMetadata": {"promptTokenCount": 76, "candidatesTokenCount": 8},
        "modelVersion": "gemini-transcribe-1",
        "responseId": "abc",
    },
    "scribe-v3": {
        "language_code": "zho",
        "text": "今天天氣很好。",
        "words": [{"text": "今天天氣很好。", "type": "word"}],
        "audio_duration_secs": 3.0,
    },
}


class Stub:
    def __init__(self) -> None:
        self.replies: list[tuple[int, dict[str, str], object]] = []
        self.requests: list[dict] = []
        self.url = ""

    def reply(self, status: int, body: object, headers: dict[str, str] | None = None) -> None:
        self.replies.append((status, headers or {}, body))


@pytest.fixture
def stub():
    state = Stub()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            headers = {name.lower(): value for name, value in self.headers.items()}
            state.requests.append({"path": self.path, "headers": headers, "body": body})
            status, extra, payload = state.replies.pop(0) if len(state.replies) > 1 else state.replies[0]
            if payload == "hang":
                time.sleep(1.0)
                payload = {}
            data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            self.send_response(status)
            for name, value in extra.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            try:
                self.wfile.write(data)
            except BrokenPipeError:
                pass  # The client timed out first.

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    state.url = f"http://127.0.0.1:{server.server_port}/endpoint"
    yield state
    server.shutdown()


@pytest.fixture
def audio(tmp_path: Path) -> Path:
    path = tmp_path / "clip.flac"
    path.write_bytes(AUDIO)
    return path


@pytest.fixture
def select(tmp_path: Path, stub: Stub, monkeypatch: pytest.MonkeyPatch):
    """Point a registry model at the stub and give it a key, as `python -m adapters run` would."""
    monkeypatch.setattr(client, "FIRST_BACKOFF_S", 0.0)
    monkeypatch.setenv(client.LOG_ENV, str(tmp_path / "calls.jsonl"))
    models = tmp_path / "models"
    models.mkdir()

    def choose(name: str) -> Model:
        model = registry.load(name)
        text = (registry.MODELS_DIR / f"{name}.toml").read_text(encoding="utf-8")
        path = models / f"{name}.toml"
        path.write_text(
            text.replace(f'endpoint = "{model.api.endpoint}"', f'endpoint = "{stub.url}"'), encoding="utf-8"
        )
        monkeypatch.setattr(registry, "MODELS_DIR", models)
        monkeypatch.setenv(registry.MODEL_ENV, str(path))
        monkeypatch.setenv(model.api.key_env, KEY)
        return registry.load(path)

    return choose


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    waits: list[float] = []
    monkeypatch.setattr(client, "time", SimpleNamespace(sleep=waits.append, perf_counter=time.perf_counter))
    return waits


class FixedDate:
    def __init__(self, day: str) -> None:
        self.day = datetime.date.fromisoformat(day)

    def today(self) -> datetime.date:
        return self.day


def form_fields(body: bytes) -> list[tuple[str, str]]:
    fields = []
    for part in body.split(b"\r\n--")[:-1]:
        head, _, value = part.partition(b"\r\n\r\n")
        name = head.split(b'name="')[1].split(b'"')[0].decode()
        fields.append((name, value if name == "file" else value.decode()))
    return fields


def test_taigi_and_hakka_are_sent_as_the_mandarin_code_and_marked_unsupported() -> None:
    assert API_MODELS == sorted(ADAPTERS)
    for name in API_MODELS:
        model = registry.load(name)
        assert model.model_language("nan-TW") == model.model_language("hak-TW") == model.model_language("zh-TW")
        assert model.languages["nan-TW"].support == model.languages["hak-TW"].support == "unsupported"
        assert model.model_language("") == ""


def test_openai_request(stub: Stub, select, audio: Path) -> None:
    select("gpt-transcribe")
    stub.reply(200, OK["gpt-transcribe"])
    assert openai_transcribe.transcribe(str(audio), "nan-TW") == "今天天氣很好。"
    request = stub.requests[0]
    assert request["headers"]["authorization"] == f"Bearer {KEY}"
    assert form_fields(request["body"]) == [
        ("model", "gpt-transcribe"),
        ("response_format", "json"),
        ("temperature", "0"),
        ("languages[]", "zh-tw"),
        ("file", AUDIO),
    ]


def test_gemini_request(stub: Stub, select, audio: Path) -> None:
    select("gemini-transcribe-1")
    stub.reply(200, OK["gemini-transcribe-1"])
    assert gemini_transcribe.transcribe(str(audio), "zh-TW") == "今天天氣很好。"
    request = stub.requests[0]
    assert request["path"] == "/endpoint"
    assert request["headers"]["x-goog-api-key"] == KEY
    assert json.loads(request["body"]) == {
        "contents": [
            {
                "role": "user",
                "parts": [{"inlineData": {"mimeType": "audio/flac", "data": base64.b64encode(AUDIO).decode()}}],
            }
        ],
        "generationConfig": {"audioTranscriptionConfig": {"languageCodes": ["cmn-Hant-TW"]}},
        "store": False,
    }


def test_elevenlabs_request(stub: Stub, select, audio: Path) -> None:
    select("scribe-v3")
    stub.reply(200, OK["scribe-v3"])
    assert elevenlabs_scribe.transcribe(str(audio), "en") == "今天天氣很好。"
    request = stub.requests[0]
    assert request["headers"]["xi-api-key"] == KEY
    assert form_fields(request["body"]) == [
        ("model_id", "scribe_v3"),
        ("temperature", "0"),
        ("language_code", "eng"),
        ("file", AUDIO),
    ]


def test_withheld_hint_sends_no_language_to_openai(stub: Stub, select, audio: Path) -> None:
    select("gpt-transcribe")
    stub.reply(200, OK["gpt-transcribe"])
    openai_transcribe.transcribe(str(audio), "")
    assert [name for name, _ in form_fields(stub.requests[0]["body"])] == [
        "model",
        "response_format",
        "temperature",
        "file",
    ]


def test_withheld_hint_sends_no_language_to_gemini(stub: Stub, select, audio: Path) -> None:
    select("gemini-transcribe-1")
    stub.reply(200, OK["gemini-transcribe-1"])
    gemini_transcribe.transcribe(str(audio), "")
    assert json.loads(stub.requests[0]["body"])["generationConfig"] == {"audioTranscriptionConfig": {}}


def test_withheld_hint_sends_no_language_to_elevenlabs(stub: Stub, select, audio: Path) -> None:
    select("scribe-v3")
    stub.reply(200, OK["scribe-v3"])
    elevenlabs_scribe.transcribe(str(audio), "")
    assert [name for name, _ in form_fields(stub.requests[0]["body"])] == ["model_id", "temperature", "file"]


def test_elevenlabs_drops_audio_event_words(stub: Stub, select, audio: Path) -> None:
    select("scribe-v3")
    words = [
        {"text": "[背景杂音]", "type": "audio_event"},
        {"text": " ", "type": "spacing"},
        {"text": "Hello", "type": "word"},
        {"text": " ", "type": "spacing"},
        {"text": "(laughter)", "type": "audio_event"},
        {"text": " ", "type": "spacing"},
        {"text": "world.", "type": "word"},
    ]
    stub.reply(200, {"text": "[背景杂音] Hello (laughter) world.", "words": words})
    assert elevenlabs_scribe.transcribe(str(audio), "en") == "Hello world."


def test_elevenlabs_text_without_events_is_returned_unchanged(stub: Stub, select, audio: Path) -> None:
    select("scribe-v3")
    stub.reply(200, {"text": " Hello  world ", "words": [{"text": " Hello  world ", "type": "word"}]})
    assert elevenlabs_scribe.transcribe(str(audio), "en") == " Hello  world "


def test_gemini_blocked_reply_is_an_error_not_empty_text(stub: Stub, select, audio: Path) -> None:
    select("gemini-transcribe-1")
    stub.reply(200, {"candidates": [{"finishReason": "RECITATION"}]})
    with pytest.raises(ApiError, match="RECITATION"):
        gemini_transcribe.transcribe(str(audio), "zh-TW")


def test_gemini_reply_cut_off_at_the_token_limit_is_an_error_whose_cost_is_logged(
    stub: Stub, select, audio: Path, tmp_path: Path
) -> None:
    select("gemini-transcribe-1")
    reply = json.loads(json.dumps(OK["gemini-transcribe-1"]))
    reply["candidates"][0]["finishReason"] = "MAX_TOKENS"
    reply["usageMetadata"]["candidatesTokenCount"] = 20000
    stub.reply(200, reply)
    with pytest.raises(ApiError, match="MAX_TOKENS"):
        gemini_transcribe.transcribe(str(audio), "zh-TW")
    [call] = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert "MAX_TOKENS" in call["error"]
    assert call["served"]["model_version"] == "gemini-transcribe-1"
    assert call["cost_usd"] == pytest.approx((76 * 1.25 + 20000 * 7.50) / 1e6)
    assert client.log_summary(tmp_path / "calls.jsonl")["cost_usd"] == round(call["cost_usd"], 4)


def test_gemini_part_without_a_transcription_is_an_error(stub: Stub, select, audio: Path) -> None:
    select("gemini-transcribe-1")
    reply = json.loads(json.dumps(OK["gemini-transcribe-1"]))
    reply["candidates"][0]["content"]["parts"].append({"text": "not a transcription"})
    stub.reply(200, reply)
    with pytest.raises(ApiError, match="no audioTranscription"):
        gemini_transcribe.transcribe(str(audio), "zh-TW")


def test_gemini_silence_is_an_empty_transcript(stub: Stub, select, audio: Path) -> None:
    select("gemini-transcribe-1")
    stub.reply(200, {"candidates": [{"finishReason": "STOP", "index": 0}], "usageMetadata": {"promptTokenCount": 51}})
    assert gemini_transcribe.transcribe(str(audio), "zh-TW") == ""


@pytest.mark.parametrize(
    ("name", "headers", "cost"),
    [
        ("gpt-transcribe", {}, 3 / 3600 * 0.27),
        ("gemini-transcribe-1", {}, (76 * 1.25 + 8 * 7.50) / 1e6),
        ("scribe-v3", {}, 3 / 3600 * 0.20),
        ("scribe-v3", {"fiat-cost-before-overages": "0.000364"}, 0.000364),
    ],
)
def test_each_call_is_priced_from_the_usage_the_reply_reports(
    name: str, headers: dict[str, str], cost: float, stub: Stub, select, audio: Path, tmp_path: Path
) -> None:
    select(name)
    stub.reply(200, OK[name], headers)
    ADAPTERS[name].transcribe(str(audio), "zh-TW")
    [call] = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert call["cost_usd"] == pytest.approx(cost)


@pytest.mark.parametrize("name", API_MODELS)
def test_reply_without_a_transcript_is_an_error(name: str, stub: Stub, select, audio: Path) -> None:
    select(name)
    stub.reply(200, {"unexpected": True})
    with pytest.raises(ApiError):
        ADAPTERS[name].transcribe(str(audio), "zh-TW")


@pytest.mark.parametrize("retry_after, wait", [("7", 7.0), ("-3", 0.0)])
def test_rate_limit_is_retried_after_the_wait_the_server_asks_for(
    retry_after: str, wait: float, stub: Stub, select, audio: Path, sleeps: list[float]
) -> None:
    select("gpt-transcribe")
    stub.reply(429, {"error": {"code": "rate_limit_exceeded"}}, {"Retry-After": retry_after})
    stub.reply(200, OK["gpt-transcribe"])
    assert openai_transcribe.transcribe(str(audio), "zh-TW") == "今天天氣很好。"
    assert len(stub.requests) == 2 and sleeps == [wait]


def test_per_minute_quota_that_mentions_billing_is_retried(
    stub: Stub, select, audio: Path, sleeps: list[float]
) -> None:
    select("gemini-transcribe-1")
    message = "You exceeded your current quota, please check your plan and billing details."
    violation = {"quotaId": "GenerateRequestsPerMinutePerProjectPerModel"}
    stub.reply(429, {"error": {"message": message, "details": [{"violations": [violation]}]}})
    stub.reply(200, OK["gemini-transcribe-1"])
    assert gemini_transcribe.transcribe(str(audio), "zh-TW") == "今天天氣很好。"
    assert len(stub.requests) == 2


def test_server_errors_are_retried_a_bounded_number_of_times(stub: Stub, select, audio: Path) -> None:
    select("scribe-v3")
    stub.reply(503, {"detail": {"status": "system_busy"}})
    with pytest.raises(ApiError, match=f"gave up after {client.MAX_ATTEMPTS} attempts"):
        elevenlabs_scribe.transcribe(str(audio), "zh-TW")
    assert len(stub.requests) == client.MAX_ATTEMPTS


@pytest.mark.parametrize(
    "status, body, headers",
    [
        (400, {"error": {"message": "Language code 'nan' is not recognized."}}, {}),
        (429, {"error": {"code": "insufficient_quota"}}, {}),
        (429, {"error": {"details": [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel"}]}]}}, {}),
        (429, {"error": {"code": "rate_limit_exceeded"}}, {"x-should-retry": "false"}),
    ],
)
def test_errors_that_waiting_cannot_fix_are_not_retried(status, body, headers, stub: Stub, select, audio: Path) -> None:
    select("gpt-transcribe")
    stub.reply(status, body, headers)
    with pytest.raises(ApiError, match=f"HTTP {status}"):
        openai_transcribe.transcribe(str(audio), "zh-TW")
    assert len(stub.requests) == 1


def test_timeout_is_retried(stub: Stub, select, audio: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    select("gemini-transcribe-1")
    monkeypatch.setattr(client, "TIMEOUT_S", 0.2)
    stub.reply(200, "hang")
    stub.reply(200, OK["gemini-transcribe-1"])
    assert gemini_transcribe.transcribe(str(audio), "zh-TW") == "今天天氣很好。"
    assert len(stub.requests) == 2


def test_error_text_does_not_quote_a_masked_key(stub: Stub, select, audio: Path) -> None:
    select("gpt-transcribe")
    stub.reply(401, {"error": {"message": "Incorrect API key provided: sk-proj-abcd****************wxyz."}})
    with pytest.raises(ApiError, match=r"sk-\[redacted\]") as raised:
        openai_transcribe.transcribe(str(audio), "zh-TW")
    assert "abcd" not in str(raised.value)


def test_missing_key_fails_without_a_request(stub: Stub, select, audio: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    model = select("gpt-transcribe")
    monkeypatch.delenv(model.api.key_env)
    with pytest.raises(ApiError, match=model.api.key_env):
        openai_transcribe.transcribe(str(audio), "zh-TW")
    assert stub.requests == []


def test_run_records_failures_as_errors_and_a_resume_retries_only_them(
    stub: Stub, select, manifest: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    select("gpt-transcribe")
    monkeypatch.setattr(cli, "date", FixedDate("2026-12-25"))
    stub.reply(200, OK["gpt-transcribe"])
    stub.reply(400, {"error": {"message": "bad request"}})
    stub.reply(200, OK["gpt-transcribe"])
    out = tmp_path / "run"

    assert cli.main(["run", "gpt-transcribe", str(manifest), "-o", str(out)]) == 1

    predictions = [json.loads(line) for line in (out / "predictions.jsonl").read_text().splitlines()]
    assert predictions[0] == {"id": "clip-0", "text": "今天天氣很好。", "latency_s": predictions[0]["latency_s"]}
    assert predictions[1]["text"] == "" and "HTTP 400" in predictions[1]["error"]
    run = json.loads((out / "run.json").read_text())
    assert (run["access"], run["decoding"]) == ("api", {"response_format": "json", "temperature": 0})
    assert twasr(["validate", str(manifest), str(out)]) == 0

    monkeypatch.setattr(cli, "date", FixedDate("2026-12-26"))
    assert cli.main(["run", "gpt-transcribe", str(manifest), "-o", str(out)]) == 0

    assert len(stub.requests) == 5
    assert json.loads((out / "run.json").read_text())["model_revision"] == "2026-12-25"
    log = (out / client.LOG_FILE).read_text(encoding="utf-8")
    assert [json.loads(line)["sent_language"] for line in log.splitlines()] == [
        "zh-tw",
        "zh-tw",
        "zh-tw",
        "en",
        "zh-tw",
    ]
    assert "今天" not in log and KEY not in log
    capsys.readouterr()


def test_run_without_the_hint_sends_no_language(
    stub: Stub, select, manifest: Path, tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    select("scribe-v3")
    stub.reply(200, OK["scribe-v3"])
    out = tmp_path / "run"
    assert cli.main(["run", "scribe-v3", str(manifest), "-o", str(out), "--no-language-hint"]) == 0
    assert json.loads((out / "run.json").read_text())["uses_language_hint"] is False
    assert all("language_code" not in dict(form_fields(request["body"])) for request in stub.requests)
    capsys.readouterr()


def test_smoke_adds_the_call_log_totals_and_no_transcript(
    stub: Stub, select, manifest: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    select("gemini-transcribe-1")
    monkeypatch.setattr(cli, "date", FixedDate("2026-12-25"))
    stub.reply(200, OK["gemini-transcribe-1"])
    out = tmp_path / "smoke"
    assert cli.main(["smoke", "gemini-transcribe-1", str(manifest), "-o", str(out)]) == 0
    summary = json.loads((out / "smoke.json").read_text(encoding="utf-8"))
    assert summary["api"] == {
        "calls": 4,
        "failed_calls": 0,
        "retried_calls": 0,
        "cost_usd": round(4 * (76 * 1.25 + 8 * 7.50) / 1e6, 4),
        "served_model_versions": ["gemini-transcribe-1"],
    }
    assert (summary["revision"], summary["hardware"]) == ("2026-12-25", None)
    assert "今天" not in json.dumps(summary, ensure_ascii=False)
    capsys.readouterr()
