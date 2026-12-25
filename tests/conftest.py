import json
import math
import struct
import sys
import threading
import wave
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

LANGUAGES = ["nan-TW", "hak-TW", "zh-TW", "en"]

FAKE_ENGINE = """
import os
from pathlib import Path

def transcribe(audio_path, language):
    log = Path(os.environ["FAKE_ENGINE_LOG"])
    calls = log.read_text().splitlines() if log.exists() else []
    if str(len(calls)) == os.environ.get("FAKE_ENGINE_INTERRUPT_AT"):
        raise KeyboardInterrupt
    with log.open("a") as file:
        file.write(f"{Path(audio_path).name} {language}\\n")
    if Path(audio_path).name in os.environ.get("FAKE_ENGINE_FAIL", "").split(","):
        raise RuntimeError("engine failed")
    return f"{language}:{Path(audio_path).stem}"
"""


def write_tone(path: Path, frequency: float, rate: int = 16000, seconds: float = 1.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    samples = (int(8000 * math.sin(2 * math.pi * frequency * i / rate)) for i in range(int(rate * seconds)))
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(b"".join(struct.pack("<h", sample) for sample in samples))


@pytest.fixture
def manifest(tmp_path: Path) -> Path:
    """Four one-second tones, one per language, under a directory whose name has a space."""
    lines = []
    for index, language in enumerate(LANGUAGES):
        audio = tmp_path / "audio files" / f"clip-{index}.wav"
        write_tone(audio, 220.0 * (index + 1))
        record = {"id": f"clip-{index}", "audio": str(audio), "language": language}
        lines.append(json.dumps({**record, "sampling_rate": 16000, "duration": 1.0}))
    path = tmp_path / "manifest.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def fake_engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """`fake_engine:transcribe` importable from the current directory. Returns the log of its calls."""
    engine_dir = tmp_path / "engine"
    engine_dir.mkdir()
    (engine_dir / "fake_engine.py").write_text(FAKE_ENGINE, encoding="utf-8")
    monkeypatch.chdir(engine_dir)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.delitem(sys.modules, "fake_engine", raising=False)
    log = tmp_path / "engine-calls.log"
    monkeypatch.setenv("FAKE_ENGINE_LOG", str(log))
    return log


class StubTranscriptionServer:
    """Mimics POST /v1/audio/transcriptions and records each parsed request."""

    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.fail_with: int | None = None
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                head = f"Content-Type: {self.headers['Content-Type']}\r\n\r\n".encode()
                message = BytesParser(policy=HTTP).parsebytes(head + body)
                form = {part.get_param("name", header="content-disposition"): part for part in message.iter_parts()}
                fields = {
                    name: part.get_payload(decode=True).decode("utf-8") for name, part in form.items() if name != "file"
                }
                stub.requests.append(
                    {
                        "path": self.path,
                        "authorization": self.headers.get("Authorization"),
                        "fields": fields,
                        "filename": form["file"].get_filename(),
                        "file": form["file"].get_payload(decode=True),
                    }
                )
                status = stub.fail_with or 200
                payload = b"<html>\n  <p>boom</p>\n</html>\n" if stub.fail_with else b'{"text": "stub text"}'
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"


@pytest.fixture
def stub_server():
    try:
        stub = StubTranscriptionServer()
    except PermissionError:
        pytest.skip("Local sockets are forbidden by this environment; HTTP integration requires loopback access")
    thread = threading.Thread(target=stub.server.serve_forever, daemon=True)
    thread.start()
    yield stub
    stub.server.shutdown()
    stub.server.server_close()
