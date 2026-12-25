import json
from dataclasses import fields
from pathlib import Path

import pytest

from twasr.contract import (
    SUPPORTED_KEYWORDS,
    ContractError,
    ManifestEntry,
    Prediction,
    RunInfo,
    Timing,
    hypotheses,
    read_manifest,
    read_predictions,
    read_run,
    schema,
    write_manifest,
    write_predictions,
    write_run,
)

GOOD_RUN = {
    "engine": "fake",
    "model_id": "org/fake",
    "model_revision": "abc123",
    "access": "open-weights",
    "uses_language_hint": True,
}


def write_lines(path: Path, lines: list[str]) -> Path:
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    return path


def problems_of(call) -> list[str]:
    with pytest.raises(ContractError) as caught:
        call()
    return caught.value.problems


def test_manifest_reads_every_clip_in_file_order(manifest):
    entries = read_manifest(manifest)
    assert list(entries) == ["clip-0", "clip-1", "clip-2", "clip-3"]
    assert entries["clip-1"].language == "hak-TW"
    assert entries["clip-1"].sampling_rate == 16000


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"text": "參考答案"}, "unknown field 'text'"),
        ({"language": "zh"}, "field 'language' must be one of nan-TW, hak-TW, zh-TW, en, got \"zh\""),
        ({"audio": "relative/clip.wav"}, "field 'audio' must be an absolute path, got 'relative/clip.wav'"),
        ({"sampling_rate": 16000.5}, "field 'sampling_rate' must be integer, got number"),
        ({"duration": 0}, "field 'duration' must be greater than 0, got 0"),
        ({"id": ""}, "field 'id' must not be empty"),
    ],
)
def test_manifest_rejects_a_bad_field_naming_the_line(tmp_path, change, expected):
    good = {"id": "a", "audio": "/clips/a.wav", "language": "en", "sampling_rate": 16000, "duration": 1.0}
    bad = {**good, "id": "b", **change}
    path = write_lines(tmp_path / "manifest.jsonl", [json.dumps(good), json.dumps(bad)])
    assert problems_of(lambda: read_manifest(path)) == [f"{path}:2: {expected}"]


def test_manifest_rejects_duplicate_ids(tmp_path):
    line = json.dumps({"id": "a", "audio": "/clips/a.wav", "language": "en", "sampling_rate": 16000, "duration": 1.0})
    path = write_lines(tmp_path / "manifest.jsonl", [line, line])
    assert problems_of(lambda: read_manifest(path)) == [f"{path}:2: duplicate id 'a', first seen on line 1"]


def test_manifest_rejects_an_empty_file(tmp_path):
    path = write_lines(tmp_path / "manifest.jsonl", [])
    assert problems_of(lambda: read_manifest(path)) == [f"{path}: no clips"]


def test_predictions_with_a_missing_id_are_legal_and_score_that_id_as_empty(manifest, tmp_path):
    lines = [
        json.dumps({"id": "clip-0", "text": "你好"}),
        json.dumps({"id": "clip-2", "text": "", "error": "timeout"}),
        json.dumps({"id": "clip-3", "text": "hello", "latency_s": 0.4}),
    ]
    path = write_lines(tmp_path / "predictions.jsonl", lines)
    outcome = hypotheses(read_manifest(manifest), read_predictions(path, read_manifest(manifest)))
    assert outcome.texts == {"clip-0": "你好", "clip-1": "", "clip-2": "", "clip-3": "hello"}
    assert outcome.missing == ["clip-1"]
    assert outcome.failed == ["clip-2"]


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        (['{"id": "clip-0", "text": "a"}', '{"id": "clip-0", "text": "b"}'], ":2: duplicate id 'clip-0'"),
        (['{"id": "clip-0", "text": "a"}', '{"id": "nope", "text": "b"}'], ":2: id 'nope' is not in the manifest"),
        (['{"id": "clip-0", "text": "a"}', '{"id": "clip-1", "text": "b"'], ":2: not valid JSON"),
        (['{"id": "clip-0", "text": "a"}', ""], ":2: not valid JSON"),
        (['{"id": "clip-0", "text": "a"}', '["clip-1", "b"]'], ":2: the record must be object, got array"),
        (['{"id": "clip-0", "text": "a"}', '{"id": "clip-1"}'], ":2: missing field 'text'"),
        (['{"id": "clip-0", "text": "a"}', '{"id": "clip-1", "text": 7}'], ":2: field 'text' must be string"),
        (['{"id": "clip-0", "text": "a"}', '{"id": "clip-1", "txt": "b"}'], ":2: unknown field 'txt'"),
        (['{"id": "clip-0", "text": "a", "latency_s": NaN}'], ":1: field 'latency_s' must be a finite number"),
    ],
)
def test_predictions_reject_bad_lines_naming_the_line(manifest, tmp_path, lines, expected):
    path = write_lines(tmp_path / "predictions.jsonl", lines)
    problems = problems_of(lambda: read_predictions(path, read_manifest(manifest)))
    assert any(problem.startswith(f"{path}{expected}") for problem in problems), problems


def test_predictions_reject_invalid_utf8_naming_the_line(manifest, tmp_path):
    path = tmp_path / "predictions.jsonl"
    path.write_bytes(b'{"id": "clip-0", "text": "a"}\n{"id": "clip-1", "text": "\xff"}\n')
    assert problems_of(lambda: read_predictions(path, read_manifest(manifest))) == [f"{path}:2: not valid UTF-8"]


def test_run_json_reads_into_typed_fields(tmp_path):
    record = {**GOOD_RUN, "decoding": {"beam_size": 5}, "timing": {"clips": 2, "audio_s": 2.0, "wall_s": 0.5}}
    (tmp_path / "run.json").write_text(json.dumps(record), encoding="utf-8")
    info = read_run(tmp_path / "run.json")
    assert info.decoding == {"beam_size": 5}
    assert info.timing == Timing(clips=2, audio_s=2.0, wall_s=0.5)


def test_run_json_language_map_says_what_each_clip_was_given(tmp_path):
    language_map = {"nan-TW": "", "hak-TW": "zh", "zh-TW": "zh", "en": "en"}
    (tmp_path / "run.json").write_text(json.dumps({**GOOD_RUN, "language_map": language_map}), encoding="utf-8")
    info = read_run(tmp_path / "run.json")
    assert [info.language_for(code) for code in ("nan-TW", "hak-TW", "en")] == ["", "zh", "en"]
    assert RunInfo(**GOOD_RUN).language_for("hak-TW") == "hak-TW"
    assert RunInfo(**{**GOOD_RUN, "uses_language_hint": False}).language_for("hak-TW") == ""


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"access": "free"}, "field 'access' must be one of open-weights, api, private, got \"free\""),
        ({"uses_language_hint": "yes"}, "field 'uses_language_hint' must be boolean, got string"),
        ({"timing": {"clips": 1, "audio_s": 1.0}}, "missing field 'timing.wall_s'"),
        ({"language_map": {"nan-TW": "zh", "hak-TW": "zh", "zh-TW": "zh"}}, "missing field 'language_map.en'"),
        ({"benchmark_version": "1.0"}, "unknown field 'benchmark_version'"),
    ],
)
def test_run_json_rejects_bad_fields(tmp_path, change, expected):
    path = tmp_path / "run.json"
    path.write_text(json.dumps({**GOOD_RUN, **change}), encoding="utf-8")
    assert problems_of(lambda: read_run(path)) == [f"{path}: {expected}"]


def test_run_json_rejects_a_missing_required_field(tmp_path):
    path = tmp_path / "run.json"
    path.write_text(json.dumps({key: value for key, value in GOOD_RUN.items() if key != "model_revision"}))
    assert problems_of(lambda: read_run(path)) == [f"{path}: missing field 'model_revision'"]


def test_written_files_read_back_unchanged(tmp_path):
    entry = ManifestEntry("a", "/clips/a.flac", "nan-TW", 16000, 4.21)
    prediction = Prediction("a", "台語 raw text", error=None, latency_s=0.3)
    info = RunInfo(**GOOD_RUN, decoding={"prompt": "繁體"}, timing=Timing(1, 4.21, 0.3))
    write_manifest(tmp_path / "manifest.jsonl", [entry])
    write_predictions(tmp_path / "predictions.jsonl", [prediction])
    write_run(tmp_path / "run.json", info)
    manifest = read_manifest(tmp_path / "manifest.jsonl")
    assert manifest == {"a": entry}
    assert read_predictions(tmp_path / "predictions.jsonl", manifest) == {"a": prediction}
    assert read_run(tmp_path / "run.json") == info


@pytest.mark.parametrize(("name", "kind"), [("manifest", ManifestEntry), ("predictions", Prediction), ("run", RunInfo)])
def test_each_schema_matches_its_record_type_and_uses_only_checked_keywords(name, kind):
    rule = schema(name)
    assert set(rule["properties"]) == {f.name for f in fields(kind)}
    unchecked = _keywords(rule) - SUPPORTED_KEYWORDS - {"$schema", "title", "description"}
    assert not unchecked, f"{name}.schema.json uses keywords contract.py does not check: {unchecked}"


def _keywords(rule: dict) -> set[str]:
    found = set(rule)
    for subrule in rule.get("properties", {}).values():
        found |= _keywords(subrule)
    return found
