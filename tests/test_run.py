import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from twasr.cli import main

MODEL = ["--model-id", "org/fake", "--model-revision", "r1", "--access", "open-weights"]
PYTHON = ["--python", "fake_engine:transcribe"]


def run(manifest: Path, out: Path, *args: str) -> int:
    return main(["run", str(manifest), "-o", str(out), *args])


def predictions(out: Path) -> list[dict]:
    return [json.loads(line) for line in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]


def run_json(out: Path) -> dict:
    return json.loads((out / "run.json").read_text(encoding="utf-8"))


def audio_of(manifest: Path, clip_id: str) -> Path:
    lines = manifest.read_text(encoding="utf-8").splitlines()
    return Path(next(json.loads(line)["audio"] for line in lines if json.loads(line)["id"] == clip_id))


def test_python_driver_writes_valid_predictions_and_run_json(manifest, fake_engine, tmp_path):
    out = tmp_path / "run"
    assert run(manifest, out, *PYTHON, *MODEL) == 0
    assert predictions(out) == [
        {"id": "clip-0", "text": "nan-TW:clip-0"},
        {"id": "clip-1", "text": "hak-TW:clip-1"},
        {"id": "clip-2", "text": "zh-TW:clip-2"},
        {"id": "clip-3", "text": "en:clip-3"},
    ]
    info = run_json(out)
    assert info["engine"] == info["model_id"] == "org/fake"
    assert info["uses_language_hint"] is True
    assert info["timing"]["clips"] == 4
    assert info["timing"]["audio_s"] == 4.0
    assert main(["validate", str(manifest), str(out)]) == 0


def test_no_language_hint_gives_the_engine_an_empty_language_and_says_so(manifest, fake_engine, tmp_path):
    out = tmp_path / "run"
    assert run(manifest, out, *PYTHON, *MODEL, "--no-language-hint") == 0
    assert [p["text"] for p in predictions(out)] == [":clip-0", ":clip-1", ":clip-2", ":clip-3"]
    assert run_json(out)["uses_language_hint"] is False


def test_python_driver_reports_a_module_it_cannot_import(manifest, tmp_path, capsys):
    assert run(manifest, tmp_path / "run", "--python", "no_such_engine:transcribe", *MODEL) == 1
    assert "cannot import 'no_such_engine'" in capsys.readouterr().err


def test_openai_driver_posts_each_clip_and_records_the_reply(manifest, stub_server, tmp_path, monkeypatch):
    monkeypatch.setenv("STUB_KEY", "secret")
    out = tmp_path / "run"
    decoding = '{"temperature": 0, "prompt": "繁體中文"}'
    assert (
        run(manifest, out, "--openai-url", stub_server.url, "--api-key-env", "STUB_KEY", "--decoding", decoding, *MODEL)
        == 0
    )

    assert len(stub_server.requests) == 4
    first = stub_server.requests[0]
    assert first["path"] == "/v1/audio/transcriptions"
    assert first["authorization"] == "Bearer secret"
    assert first["fields"] == {
        "model": "org/fake",
        "response_format": "json",
        "temperature": "0",
        "prompt": "繁體中文",
        "language": "nan-TW",
    }
    assert first["filename"] == "audio.wav"
    assert first["file"] == audio_of(manifest, "clip-0").read_bytes()
    assert [p["text"] for p in predictions(out)] == ["stub text"] * 4
    assert run_json(out)["decoding"] == {"temperature": 0, "prompt": "繁體中文"}


def test_openai_driver_sends_no_key_and_no_language_unless_asked(manifest, stub_server, tmp_path):
    assert run(manifest, tmp_path / "run", "--openai-url", stub_server.url, "--no-language-hint", *MODEL) == 0
    assert all(request["authorization"] is None for request in stub_server.requests)
    assert all("language" not in request["fields"] for request in stub_server.requests)


def test_openai_driver_records_http_errors_as_failed_clips(manifest, stub_server, tmp_path, capsys):
    stub_server.fail_with = 503
    out = tmp_path / "run"
    assert run(manifest, out, "--openai-url", stub_server.url, *MODEL) == 1
    error = f"RuntimeError: HTTP 503 from {stub_server.url}/audio/transcriptions: <html> <p>boom</p> </html>"
    assert predictions(out)[0] == {"id": "clip-0", "text": "", "error": error}
    assert main(["validate", str(manifest), str(out)]) == 0
    assert "0 of 4 clips answered, 4 failed, 0 missing" in capsys.readouterr().out


def test_command_driver_fills_quoted_placeholders(manifest, tmp_path):
    script = tmp_path / "echo_engine.py"
    script.write_text("import sys, pathlib\nprint(f'cmd:{sys.argv[2]}:{pathlib.Path(sys.argv[1]).name}')\n")
    template = f"{shlex.quote(sys.executable)} {shlex.quote(str(script))} {{audio}} {{language}}"
    out = tmp_path / "run"
    assert run(manifest, out, "--cmd", template, *MODEL) == 0
    assert [p["text"] for p in predictions(out)] == [
        "cmd:nan-TW:clip-0.wav",
        "cmd:hak-TW:clip-1.wav",
        "cmd:zh-TW:clip-2.wav",
        "cmd:en:clip-3.wav",
    ]


def test_command_driver_records_a_failing_command(manifest, tmp_path):
    template = f"{shlex.quote(sys.executable)} -c 'import sys; sys.exit(\"no model loaded\")' {{audio}}"
    out = tmp_path / "run"
    assert run(manifest, out, "--cmd", template, *MODEL) == 1
    assert predictions(out)[0]["error"] == "RuntimeError: exit status 1: no model loaded"


def test_interrupted_run_resumes_and_ends_with_the_same_file(manifest, fake_engine, tmp_path, monkeypatch):
    assert run(manifest, tmp_path / "full", *PYTHON, *MODEL) == 0
    fake_engine.unlink()

    monkeypatch.setenv("FAKE_ENGINE_INTERRUPT_AT", "2")
    assert run(manifest, tmp_path / "resumed", *PYTHON, *MODEL) == 130
    assert [p["id"] for p in predictions(tmp_path / "resumed")] == ["clip-0", "clip-1"]

    monkeypatch.delenv("FAKE_ENGINE_INTERRUPT_AT")
    fake_engine.unlink()
    assert run(manifest, tmp_path / "resumed", *PYTHON, *MODEL) == 0
    assert fake_engine.read_text().splitlines() == ["clip-2.wav zh-TW", "clip-3.wav en"]
    assert (tmp_path / "resumed" / "predictions.jsonl").read_bytes() == (
        tmp_path / "full" / "predictions.jsonl"
    ).read_bytes()


def test_a_last_line_cut_short_is_redone(manifest, fake_engine, tmp_path):
    assert run(manifest, tmp_path / "full", *PYTHON, *MODEL) == 0
    shutil.copytree(tmp_path / "full", tmp_path / "cut")
    data = (tmp_path / "full" / "predictions.jsonl").read_bytes()
    (tmp_path / "cut" / "predictions.jsonl").write_bytes(data[:-10])
    fake_engine.unlink()

    assert run(manifest, tmp_path / "cut", *PYTHON, *MODEL) == 0
    assert fake_engine.read_text().splitlines() == ["clip-3.wav en"]
    assert (tmp_path / "cut" / "predictions.jsonl").read_bytes() == data


def test_failed_clips_are_retried_on_the_next_run(manifest, fake_engine, tmp_path, monkeypatch):
    assert run(manifest, tmp_path / "clean", *PYTHON, *MODEL) == 0
    fake_engine.unlink()

    monkeypatch.setenv("FAKE_ENGINE_FAIL", "clip-1.wav")
    out = tmp_path / "flaky"
    assert run(manifest, out, *PYTHON, *MODEL) == 1
    assert predictions(out)[1] == {"id": "clip-1", "text": "", "error": "RuntimeError: engine failed"}

    monkeypatch.delenv("FAKE_ENGINE_FAIL")
    fake_engine.unlink()
    assert run(manifest, out, *PYTHON, *MODEL) == 0
    assert fake_engine.read_text().splitlines() == ["clip-1.wav hak-TW"]
    assert (out / "predictions.jsonl").read_bytes() == (tmp_path / "clean" / "predictions.jsonl").read_bytes()


def test_limit_stops_early_and_a_rerun_continues(manifest, fake_engine, tmp_path):
    out = tmp_path / "run"
    assert run(manifest, out, *PYTHON, *MODEL, "--limit", "1") == 0
    assert [p["id"] for p in predictions(out)] == ["clip-0"]
    assert run(manifest, out, *PYTHON, *MODEL) == 0
    assert [p["id"] for p in predictions(out)] == ["clip-0", "clip-1", "clip-2", "clip-3"]


def test_resuming_with_a_different_model_is_refused(manifest, fake_engine, tmp_path, capsys):
    out = tmp_path / "run"
    assert run(manifest, out, *PYTHON, *MODEL, "--limit", "2") == 0
    other = ["--model-id", "org/fake", "--model-revision", "r2", "--access", "open-weights"]
    assert run(manifest, out, *PYTHON, *other) == 1
    assert "model_revision is 'r1' there but 'r2' now" in capsys.readouterr().err
    assert [p["id"] for p in predictions(out)] == ["clip-0", "clip-1"]


SCORING_DEPENDENCIES = ("kaldialign", "opencc", "rapidfuzz", "regex", "sacrebleu", "wetext")
WITHOUT_SCORING_DEPENDENCIES = f"""
import sys
for name in {SCORING_DEPENDENCIES!r}:
    sys.modules[name] = None  # import now raises ImportError, as in an environment that lacks the package
from twasr.cli import main
raise SystemExit(main(sys.argv[1:]))
"""


def test_run_and_validate_work_where_twasr_was_installed_without_its_dependencies(manifest, fake_engine, tmp_path):
    # An engine's own environment gets twasr with --no-deps, so the scorer's pins cannot fight the engine's.
    out = tmp_path / "run"
    twasr = [sys.executable, "-c", WITHOUT_SCORING_DEPENDENCIES]
    command = [*twasr, "run", str(manifest), "-o", str(out), *PYTHON, *MODEL]
    ran = subprocess.run(command, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert len(predictions(out)) == 4
    checked = subprocess.run([*twasr, "validate", str(manifest), str(out)], capture_output=True, text=True)
    assert checked.returncode == 0, checked.stderr
    assert "4 of 4 clips answered" in checked.stdout
    score = [*twasr, "score", str(out), "--dataset", str(tmp_path), "-o", str(tmp_path / "scores")]
    refused = subprocess.run(score, capture_output=True, text=True)
    assert refused.returncode == 1
    assert "installed without its dependencies" in refused.stderr
