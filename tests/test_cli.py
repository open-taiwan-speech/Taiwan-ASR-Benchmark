import json
import subprocess
import sys

import pytest

from twasr import __version__
from twasr.cli import main

RUN_JSON = {
    "engine": "fake",
    "model_id": "org/fake",
    "model_revision": "r1",
    "access": "api",
    "uses_language_hint": True,
}


def test_version_flag_prints_package_version():
    result = subprocess.run([sys.executable, "-m", "twasr.cli", "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout.strip() == f"twasr {__version__}"


def make_run_dir(tmp_path, lines, run_json=RUN_JSON):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "predictions.jsonl").write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    if run_json is not None:
        (run_dir / "run.json").write_text(json.dumps(run_json), encoding="utf-8")
    return run_dir


def test_validate_accepts_a_good_run_and_counts_missing_ids(manifest, tmp_path, capsys):
    lines = [
        '{"id": "clip-0", "text": "你好"}',
        '{"id": "clip-1", "text": "", "error": "timeout"}',
        '{"id": "clip-3", "text": "hello"}',
    ]
    run_dir = make_run_dir(tmp_path, lines)
    assert main(["validate", str(manifest), str(run_dir)]) == 0
    out = capsys.readouterr().out
    assert f"{manifest}: 4 clips" in out
    assert "2 of 4 clips answered, 1 failed, 1 missing" in out


def test_validate_checks_a_manifest_alone(manifest, capsys):
    assert main(["validate", str(manifest)]) == 0
    assert f"{manifest}: 4 clips" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("lines", "run_json", "expected"),
    [
        (['{"id": "clip-0", "text": "a"}', '{"id": "clip-0", "text": "b"}'], RUN_JSON, ":2: duplicate id 'clip-0'"),
        (['{"id": "zzz", "text": "a"}'], RUN_JSON, ":1: id 'zzz' is not in the manifest"),
        (['{"id": "clip-0", "text": "a"', '{"id": "clip-1"}'], RUN_JSON, ":1: not valid JSON"),
        (['{"id": "clip-0", "text": "a"}', '{"id": "clip-1"}'], RUN_JSON, ":2: missing field 'text'"),
        (['{"id": "clip-0", "text": "a"}'], None, "run.json: file not found"),
        (['{"id": "clip-0", "text": "a"}'], {**RUN_JSON, "access": "free"}, "run.json: field 'access' must be one of"),
    ],
)
def test_validate_rejects_each_malformed_case_naming_the_problem(manifest, tmp_path, capsys, lines, run_json, expected):
    run_dir = make_run_dir(tmp_path, lines, run_json)
    assert main(["validate", str(manifest), str(run_dir)]) == 1
    assert expected in capsys.readouterr().err


def test_validate_reports_problems_in_both_files_at_once(manifest, tmp_path, capsys):
    run_dir = make_run_dir(tmp_path, ['{"id": "zzz", "text": "a"}'], {**RUN_JSON, "access": "free"})
    assert main(["validate", str(manifest), str(run_dir)]) == 1
    err = capsys.readouterr().err
    assert "id 'zzz' is not in the manifest" in err
    assert "field 'access' must be one of" in err


def test_validate_rejects_a_bad_manifest(tmp_path, capsys):
    path = tmp_path / "manifest.jsonl"
    path.write_text('{"id": "a", "audio": "/a.wav", "language": "en", "sampling_rate": 16000}\n', encoding="utf-8")
    assert main(["validate", str(path)]) == 1
    assert f"{path}:1: missing field 'duration'" in capsys.readouterr().err
