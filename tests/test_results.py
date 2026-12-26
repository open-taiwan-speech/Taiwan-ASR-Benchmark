import dataclasses
import hashlib
import json
import shutil
import subprocess

import pytest

from twasr.cli import main
from twasr.contract import SUPPORTED_KEYWORDS, check, schema
from twasr.data import manifest_revision
from twasr.normalize import __version__ as normaliser_version
from twasr.score import LanguageSummary

RUN_JSON = {
    "engine": "fake",
    "model_id": "org/fake",
    "model_revision": "r1",
    "access": "open-weights",
    "uses_language_hint": True,
}
# Characters that are the same in Traditional and Simplified, so the normalised text equals the raw text.
ZH = "天天大雨"
ZH_ONE_WRONG = "天天大雪"
EN = "zebra quartz"
EPISODES = 6


def segment(id, language, text, video, **extra):
    reference_type = "mandarin_rendering" if language in ("nan-TW", "hak-TW") else "verbatim"
    return {
        "id": id,
        "file_name": f"audio/{id}.flac",
        "text": text,
        "text_raw": text,
        "language": language,
        "reference_type": reference_type,
        "source_video_id": video,
        "duration": 5.0,
        **extra,
    }


def zh_segments(**extra):
    return [segment(f"z{n}", "zh-TW", ZH, f"vid{n}", **extra) for n in range(EPISODES)]


def write_dataset(path, segments, version=None):
    for record in segments:
        folder = path / record["language"]
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "metadata.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
    if version:
        (path / "build_report.json").write_text(json.dumps({"dataset_version": version}), encoding="utf-8")
    return path


def write_run(path, predictions, run_json=RUN_JSON):
    """predictions: id -> text, or id -> None for a prediction that reports an error."""
    path.mkdir(parents=True)
    lines = [
        {"id": clip_id, "text": "", "error": "boom"} if text is None else {"id": clip_id, "text": text}
        for clip_id, text in predictions.items()
    ]
    (path / "predictions.jsonl").write_text(
        "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines), encoding="utf-8"
    )
    if run_json is not None:
        (path / "run.json").write_text(json.dumps(run_json), encoding="utf-8")
    return path


@pytest.fixture
def data(tmp_path):
    return write_dataset(tmp_path / "data", [*zh_segments(), segment("e0", "en", EN, "vidE")])


def score(*args):
    return main(["score", *map(str, args)])


def summary_of(out):
    return json.loads((out / "summary.public.json").read_text(encoding="utf-8"))


def row(summary, language):
    (found,) = [r for r in summary["languages"] if r["language"] == language]
    return found


def all_right():
    return {**{f"z{n}": ZH for n in range(EPISODES)}, "e0": EN}


def test_score_reports_pooled_rates_with_episode_intervals_and_writes_a_valid_summary(data, tmp_path, capsys):
    run = write_run(tmp_path / "run", {**all_right(), "z0": ZH_ONE_WRONG})
    assert score(run, "--dataset", data, "-o", tmp_path / "out") == 0
    summary = summary_of(tmp_path / "out")
    assert check(summary, "summary") == []
    zh, en = row(summary, "zh-TW"), row(summary, "en")
    assert zh["error_rate"] == pytest.approx(1 / (4 * EPISODES))
    assert (zh["substitutions"], zh["deletions"], zh["insertions"], zh["reference_length"]) == (1, 0, 0, 24)
    assert zh["blocks"] == EPISODES and zh["ci95"] is not None
    assert (en["error_rate"], en["blocks"], en["ci95"]) == (0, 1, None)
    assert zh["excluded"] == {} and summary["complete"] is True
    assert summary["normaliser_version"] == normaliser_version
    assert summary["run"] == {**RUN_JSON, "decoding": {}}
    assert summary["predictions_sha256"] == hashlib.sha256((run / "predictions.jsonl").read_bytes()).hexdigest()
    out = capsys.readouterr().out
    assert "CER 4.17%, 95% CI" in out and f"over {EPISODES} episodes" in out
    assert "S 1, D 0, I 0, 24 reference tokens" in out
    assert normaliser_version in out and "no person has checked" in out


def test_private_rows_add_up_to_the_public_rate(data, tmp_path):
    run = write_run(tmp_path / "run", {**all_right(), "z0": ZH_ONE_WRONG, "z1": ZH + "雨"})
    score(run, "--dataset", data, "-o", tmp_path / "out")
    lines = (tmp_path / "out/private/utterances.private.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines if json.loads(line)["language"] == "zh-TW"]
    errors = sum(r["substitutions"] + r["deletions"] + r["insertions"] for r in rows)
    assert errors / sum(r["reference_length"] for r in rows) == row(summary_of(tmp_path / "out"), "zh-TW")["error_rate"]


def test_public_summary_holds_no_text_and_git_ignores_the_private_folder(data, tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    run = write_run(tmp_path / "run", {**all_right(), "z0": ZH_ONE_WRONG})
    score(run, "--dataset", data, "-o", repo / "scores")
    public = (repo / "scores/summary.public.json").read_text(encoding="utf-8")
    private = (repo / "scores/private/utterances.private.jsonl").read_text(encoding="utf-8")
    for text in (ZH, ZH_ONE_WRONG, EN, "z0", "vid0"):
        assert text not in public
    assert ZH_ONE_WRONG in private
    status = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=all"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "scores/summary.public.json" in status
    assert "private" not in status


def test_missing_prediction_counts_as_empty_and_is_loud(data, tmp_path, capsys):
    predictions = all_right()
    del predictions["z3"]
    run = write_run(tmp_path / "run", predictions)
    assert score(run, "--dataset", data, "-o", tmp_path / "out") == 0
    zh = row(summary_of(tmp_path / "out"), "zh-TW")
    assert (zh["missing_predictions"], zh["deletions"], zh["utterances"]) == (1, 4, EPISODES)
    assert zh["error_rate"] == pytest.approx(4 / 24)
    assert summary_of(tmp_path / "out")["complete"] is False
    assert "WARNING: zh-TW: 1 of 6 scored clips have no prediction" in capsys.readouterr().err


def test_failed_prediction_counts_as_empty_whatever_text_it_carries_and_is_loud(data, tmp_path, capsys):
    run = write_run(tmp_path / "run", {**all_right(), "z2": None})
    lines = (run / "predictions.jsonl").read_text(encoding="utf-8").replace('"text": ""', f'"text": "{ZH}"')
    (run / "predictions.jsonl").write_text(lines, encoding="utf-8")
    score(run, "--dataset", data, "-o", tmp_path / "out")
    summary = summary_of(tmp_path / "out")
    zh = row(summary, "zh-TW")
    assert (zh["failed_predictions"], zh["missing_predictions"], zh["deletions"]) == (1, 0, 4)
    assert summary["complete"] is False
    assert "WARNING: zh-TW: 1 of 6 scored clips failed" in capsys.readouterr().err


def test_prediction_for_an_id_outside_the_dataset_fails_and_writes_nothing(data, tmp_path, capsys):
    run_json = {**RUN_JSON, "dataset_revision": "old"}
    run = write_run(tmp_path / "run", {**all_right(), "gone": ZH}, run_json)
    assert score(run, "--dataset", data, "-o", tmp_path / "out") == 1
    err = capsys.readouterr().err
    assert "1 of 8 prediction ids are not in the dataset" in err and "gone" in err
    assert "dataset revision old" in err
    assert not (tmp_path / "out").exists()


def test_predictions_file_that_changes_while_read_fails(data, tmp_path, capsys, monkeypatch):
    import twasr.results

    run = write_run(tmp_path / "run", {"z0": ZH})
    real = twasr.results.read_predictions

    def read_while_the_run_appends(path):
        predictions = real(path)
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"id": "z1", "text": ZH}) + "\n")
        return predictions

    monkeypatch.setattr(twasr.results, "read_predictions", read_while_the_run_appends)
    assert score(run, "--dataset", data, "-o", tmp_path / "out") == 1
    assert "changed while it was read" in capsys.readouterr().err


def test_duplicate_prediction_id_fails(data, tmp_path, capsys):
    run = write_run(tmp_path / "run", all_right())
    with (run / "predictions.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps({"id": "z0", "text": ZH}) + "\n")
    assert score(run, "--dataset", data, "-o", tmp_path / "out") == 1
    assert "duplicate id 'z0'" in capsys.readouterr().err


def write_manifest(path, ids, language="zh-TW"):
    lines = [
        {"id": i, "audio": f"/clips/{i}.flac", "language": language, "sampling_rate": 16000, "duration": 5.0}
        for i in ids
    ]
    path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    return path


def test_manifest_limits_scoring_to_the_clips_the_run_used(data, tmp_path, capsys):
    manifest = write_manifest(tmp_path / "smoke.jsonl", ["z0", "z1"])
    run = write_run(tmp_path / "run", {"z0": ZH, "z1": ZH_ONE_WRONG})
    assert score(run, "--dataset", data, "--manifest", manifest, "-o", tmp_path / "out") == 0
    summary = summary_of(tmp_path / "out")
    assert [r["language"] for r in summary["languages"]] == ["zh-TW"]
    zh = row(summary, "zh-TW")
    assert (zh["utterances"], zh["missing_predictions"], zh["error_rate"]) == (2, 0, 1 / 8)
    assert {key: value for key, value in summary["dataset"].items() if key != "rebuild_manifest"} == {
        "version": None,
        "scope": "manifest",
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "clips": 2,
        "include_excluded": False,
    }
    assert summary["complete"] is True
    assert "the 2 clips of the given manifest, not the whole dataset" in capsys.readouterr().out


def test_without_the_manifest_a_subset_run_scores_the_rest_as_missing(data, tmp_path):
    run = write_run(tmp_path / "run", {"z0": ZH, "z1": ZH_ONE_WRONG})
    score(run, "--dataset", data, "-o", tmp_path / "out")
    zh = row(summary_of(tmp_path / "out"), "zh-TW")
    assert (zh["utterances"], zh["missing_predictions"]) == (EPISODES, EPISODES - 2)


@pytest.mark.parametrize(
    ("ids", "language", "expected"),
    [(["z0", "nope"], "zh-TW", "id 'nope' is not in the dataset"), (["z0"], "en", "id 'z0' is en here and zh-TW")],
)
def test_manifest_that_does_not_fit_the_dataset_fails(data, tmp_path, capsys, ids, language, expected):
    manifest = write_manifest(tmp_path / "m.jsonl", ids, language)
    run = write_run(tmp_path / "run", {"z0": ZH})
    assert score(run, "--dataset", data, "--manifest", manifest, "-o", tmp_path / "out") == 1
    assert expected in capsys.readouterr().err


def test_prediction_outside_the_manifest_fails(data, tmp_path, capsys):
    manifest = write_manifest(tmp_path / "m.jsonl", ["z0"])
    run = write_run(tmp_path / "run", {"z0": ZH, "z1": ZH})
    assert score(run, "--dataset", data, "--manifest", manifest, "-o", tmp_path / "out") == 1
    assert "1 of 2 prediction ids are not in the manifest" in capsys.readouterr().err


def test_language_with_no_prediction_line_is_reported_as_not_run(data, tmp_path, capsys):
    run = write_run(tmp_path / "run", {f"z{n}": ZH for n in range(EPISODES)})
    assert score(run, "--dataset", data, "-o", tmp_path / "out") == 0
    summary = summary_of(tmp_path / "out")
    assert [r["language"] for r in summary["languages"]] == ["zh-TW"]
    assert summary["not_run"] == [{"language": "en", "clips": 1}]
    assert summary["complete"] is False
    captured = capsys.readouterr()
    assert "en: not run" in captured.out
    assert "WARNING: en: not in this run" in captured.err


def test_review_exclusions_are_left_out_unless_asked_for(tmp_path, capsys):
    flagged = segment("z9", "zh-TW", ZH, "vid0", scored=False, flag="language_mismatch", review="auto")
    kept = zh_segments(scored=True, flag=None, review=None)
    data = write_dataset(tmp_path / "data", [*kept, flagged])
    run = write_run(tmp_path / "run", {**{f"z{n}": ZH for n in range(EPISODES)}, "z9": ""})
    assert score(run, "--dataset", data, "-o", tmp_path / "default") == 0
    assert score(run, "--dataset", data, "-o", tmp_path / "all", "--include-excluded") == 0
    default, everything = row(summary_of(tmp_path / "default"), "zh-TW"), row(summary_of(tmp_path / "all"), "zh-TW")
    assert (default["utterances"], default["error_rate"]) == (EPISODES, 0)
    assert (everything["utterances"], everything["deletions"]) == (EPISODES + 1, 4)
    assert default["excluded"] == everything["excluded"] == {"language_mismatch": 1}
    assert default["references_sha256"] != everything["references_sha256"]
    assert summary_of(tmp_path / "all")["dataset"]["include_excluded"] is True
    captured = capsys.readouterr()
    assert "1 left out by dataset review (language_mismatch 1)" in captured.out
    assert "WARNING: --include-excluded" in captured.err


def test_references_hash_changes_when_a_reference_changes(tmp_path):
    run = write_run(tmp_path / "run", all_right())
    hashes = []
    for name, text in (("a", ZH), ("b", ZH), ("c", ZH_ONE_WRONG)):
        data = write_dataset(tmp_path / name, [*zh_segments()[1:], segment("z0", "zh-TW", text, "vid0")])
        write_dataset(data, [segment("e0", "en", EN, "vidE")])
        score(run, "--dataset", data, "-o", tmp_path / f"out-{name}")
        hashes.append(row(summary_of(tmp_path / f"out-{name}"), "zh-TW")["references_sha256"])
    assert hashes[0] == hashes[1] != hashes[2]


def test_differing_revision_labels_warn(tmp_path, capsys):
    data = write_dataset(tmp_path / "data", zh_segments(), version="0.2.0")
    run = write_run(tmp_path / "run", {f"z{n}": ZH for n in range(EPISODES)}, {**RUN_JSON, "dataset_revision": "0.1.0"})
    assert score(run, "--dataset", data, "-o", tmp_path / "out") == 0
    assert summary_of(tmp_path / "out")["dataset"]["version"] == "0.2.0"
    assert "run.json says dataset revision 0.1.0 and the dataset says version 0.2.0" in capsys.readouterr().err


def test_the_version_tag_of_the_hub_names_the_dataset_version(tmp_path, capsys):
    data = write_dataset(tmp_path / "data", zh_segments(), version="0.2.0")
    run = write_run(
        tmp_path / "run", {f"z{n}": ZH for n in range(EPISODES)}, {**RUN_JSON, "dataset_revision": "v0.2.0"}
    )
    assert score(run, "--dataset", data, "-o", tmp_path / "out") == 0
    assert "says dataset revision" not in capsys.readouterr().err


def test_a_bare_predictions_file_is_scored_without_run_identity(data, tmp_path, capsys):
    run = write_run(tmp_path / "run", all_right(), run_json=None)
    assert score(run / "predictions.jsonl", "--dataset", data, "-o", tmp_path / "out") == 0
    assert summary_of(tmp_path / "out")["run"] is None
    assert "no run.json" in capsys.readouterr().err


def test_a_run_directory_needs_its_run_json(data, tmp_path, capsys):
    run = write_run(tmp_path / "run", all_right(), run_json=None)
    assert score(run, "--dataset", data, "-o", tmp_path / "out") == 1
    assert "run.json: file not found" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("predictions", "metadata", "expected"),
    [
        ("", None, "predictions.jsonl: no predictions"),
        ('{"id": "z0", "text": "a"}\n{"id": "z1"', None, "predictions.jsonl:2: not valid JSON"),
        (
            None,
            {"id": "z0", "language": "zh-TW", "reference_type": "verbatim", "source_video_id": "v"},
            "missing field 'text'",
        ),
        (None, segment("z0", "en", ZH, "v"), "language 'en' in the zh-TW folder"),
        (None, {**segment("z0", "zh-TW", ZH, "v"), "scored": "no"}, "field 'scored' must be boolean"),
        (None, "", "no segments in any <language>/metadata.jsonl"),
    ],
)
def test_empty_or_malformed_input_fails_naming_the_problem(tmp_path, capsys, predictions, metadata, expected):
    data = tmp_path / "data"
    (data / "zh-TW").mkdir(parents=True)
    lines = "" if metadata == "" else json.dumps(metadata or segment("z0", "zh-TW", ZH, "v")) + "\n"
    (data / "zh-TW/metadata.jsonl").write_text(lines, encoding="utf-8")
    run = write_run(tmp_path / "run", {"z0": ZH})
    if predictions is not None:
        (run / "predictions.jsonl").write_text(predictions, encoding="utf-8")
    assert score(run, "--dataset", data, "-o", tmp_path / "out") == 1
    assert expected in capsys.readouterr().err


def scored(tmp_path, name, data, predictions, *extra):
    out = tmp_path / f"scored-{name}"
    assert score(write_run(tmp_path / f"run-{name}", predictions), "--dataset", data, "-o", out, *extra) == 0
    return out


def test_compare_reports_the_paired_difference_interval_and_p_value(data, tmp_path, capsys):
    a = scored(tmp_path, "a", data, {**all_right(), **{f"z{n}": ZH_ONE_WRONG for n in range(EPISODES)}})
    b = scored(tmp_path, "b", data, all_right())
    capsys.readouterr()
    assert main(["compare", str(a), str(b)]) == 0
    out = capsys.readouterr().out
    assert "CER A 25.00%, B 0.00%, difference +25.00 points" in out
    assert f"sign-flip p = {2 / 2**EPISODES:.3g}" in out
    assert "en (verbatim), 1 utterances over 1 episodes" in out
    assert "not reported: 1 episodes" in out


def test_compare_refuses_languages_scored_on_different_utterances(data, tmp_path, capsys):
    manifest = write_manifest(tmp_path / "m.jsonl", ["z0", "z1"])
    a = scored(tmp_path, "a", data, {"z0": ZH, "z1": ZH}, "--manifest", manifest)
    b = scored(tmp_path, "b", data, all_right())
    capsys.readouterr()
    assert main(["compare", str(a), str(b)]) == 1
    captured = capsys.readouterr()
    assert "not compared, zh-TW (verbatim): scored on different utterances or references" in captured.err
    assert "en (verbatim): scored in B only" in captured.out


def test_compare_refuses_runs_with_and_without_review_exclusions(tmp_path, capsys):
    data = write_dataset(tmp_path / "data", [*zh_segments(), segment("z9", "zh-TW", ZH, "vid0", scored=False)])
    predictions = {f"z{n}": ZH for n in range(EPISODES)}
    a, b = scored(tmp_path, "a", data, predictions), scored(tmp_path, "b", data, predictions, "--include-excluded")
    assert main(["compare", str(a), str(b)]) == 1
    assert "zh-TW (verbatim): scored on different utterances or references" in capsys.readouterr().err


def test_compare_refuses_different_normaliser_versions(data, tmp_path, capsys):
    a, b = scored(tmp_path, "a", data, all_right()), scored(tmp_path, "b", data, all_right())
    summary = summary_of(b)
    summary["normaliser_version"] = "twasr-norm-0.9"
    (b / "summary.public.json").write_text(json.dumps(summary), encoding="utf-8")
    assert main(["compare", str(a), str(b)]) == 1
    assert f"scored with normalisers {normaliser_version} and twasr-norm-0.9" in capsys.readouterr().err


def test_compare_refuses_a_private_file_its_summary_does_not_name(data, tmp_path, capsys):
    a, b = scored(tmp_path, "a", data, all_right()), scored(tmp_path, "b", data, all_right())
    with (b / "private/utterances.private.jsonl").open("a", encoding="utf-8") as file:
        file.write("\n")
    assert main(["compare", str(a), str(b)]) == 1
    assert "not the file" in capsys.readouterr().err


def test_compare_warns_when_a_run_has_missing_or_failed_predictions(data, tmp_path, capsys):
    a = scored(tmp_path, "a", data, {**all_right(), "z1": None})
    b = scored(tmp_path, "b", data, {"z0": ZH, "e0": EN})
    capsys.readouterr()
    assert main(["compare", str(a), str(b)]) == 0
    err = capsys.readouterr().err
    assert "A has 1 failed prediction in zh-TW, scored as empty" in err
    assert "B has 5 missing predictions in zh-TW, scored as empty" in err


def _keywords(rule) -> set[str]:
    found = set(rule)
    for sub in [*rule.get("properties", {}).values(), rule.get("items"), rule.get("additionalProperties")]:
        if isinstance(sub, dict):
            found |= _keywords(sub)
    return found


@pytest.mark.parametrize("name", ["summary", "metadata"])
def test_new_schemas_use_only_keywords_contract_checks(name):
    assert _keywords(schema(name)) - SUPPORTED_KEYWORDS - {"$schema", "title", "description"} == set()


def test_summary_schema_holds_every_scorer_field_and_rejects_any_other():
    language = schema("summary")["properties"]["languages"]["items"]
    scorer_fields = {field.name for field in dataclasses.fields(LanguageSummary)}
    assert set(language["properties"]) == scorer_fields | {"excluded", "references_sha256"}
    assert set(language["required"]) == set(language["properties"])
    entry = {name: None for name in language["properties"]}
    assert "unknown field 'languages[0].reference_text'" in check(
        {"languages": [{**entry, "reference_text": "x"}]}, "summary"
    )


def write_rebuild_manifest(path, segments, version="0.2.0"):
    """A rebuild manifest pinning `segments` as they are: a hash of each reference, never its text."""
    path.mkdir(parents=True)
    params = {"dataset_version": version, "audio": {"codec": "flac", "sample_rate": 16000, "channels": 1}}
    (path / "params.json").write_text(json.dumps(params), encoding="utf-8")
    rows = [
        {
            "id": s["id"],
            "language": s["language"],
            "reference_type": s["reference_type"],
            "scored": s.get("scored", True),
            "text_sha256": hashlib.sha256(s["text"].encode("utf-8")).hexdigest(),
        }
        for s in segments
    ]
    (path / "segments.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def benchmark_segments():
    return [*zh_segments(), segment("e0", "en", EN, "vidE")]


def test_scores_on_the_benchmark_data_name_the_rebuild_manifest_revision(tmp_path, capsys):
    data = write_dataset(tmp_path / "data", benchmark_segments())
    # The manifest pins a Hakka segment this copy lacks: a partial rebuild is not a different dataset.
    rebuild = write_rebuild_manifest(tmp_path / "rebuild", [*benchmark_segments(), segment("h0", "hak-TW", ZH, "v")])
    run = write_run(tmp_path / "run", all_right())
    assert score(run, "--dataset", data, "--rebuild-manifest", rebuild, "-o", tmp_path / "out") == 0
    summary = summary_of(tmp_path / "out")
    assert check(summary, "summary") == []
    revision = manifest_revision(rebuild)
    assert revision.name.startswith("v0.2.0-")
    assert summary["dataset"]["rebuild_manifest"] == {
        "revision": revision.name,
        "sha256": revision.sha256,
        "matches": True,
        "differing": 0,
    }
    captured = capsys.readouterr()
    assert f"Data: every clip in scope matches rebuild manifest {revision.name}" in captured.out
    assert "NOT the benchmark's data" not in captured.out and "rebuild manifest" not in captured.err


@pytest.mark.parametrize(
    "change",
    [
        {"text": ZH_ONE_WRONG},
        {"reference_type": "mandarin_rendering"},
        {"scored": False, "flag": "language_mismatch"},  # excluded from scoring, still in scope
        {"id": "z99"},  # no row in the manifest
    ],
)
def test_one_clip_that_differs_from_the_rebuild_manifest_is_loud_and_still_scored(tmp_path, capsys, change):
    rebuild = write_rebuild_manifest(tmp_path / "rebuild", benchmark_segments())
    changed = [{**benchmark_segments()[0], **change}, *benchmark_segments()[1:]]
    data = write_dataset(tmp_path / "data", changed)
    run = write_run(tmp_path / "run", {s["id"]: s["text"] for s in changed})
    assert score(run, "--dataset", data, "--rebuild-manifest", rebuild, "-o", tmp_path / "out") == 0
    summary = summary_of(tmp_path / "out")
    assert check(summary, "summary") == []
    name = manifest_revision(rebuild).name
    identity = summary["dataset"]["rebuild_manifest"]
    assert (identity["revision"], identity["matches"], identity["differing"]) == (name, False, 1)
    assert [r["error_rate"] for r in summary["languages"]] == [0] * len(summary["languages"])
    captured = capsys.readouterr()
    assert (
        f"NOT the benchmark's data: 1 of 7 clips in scope differ from rebuild manifest {name},"
        " so these are not benchmark scores." in captured.out
    )
    assert f"WARNING: 1 of 7 clips in scope differ from rebuild manifest {name}" in captured.err
    for text in (ZH, ZH_ONE_WRONG, EN):
        assert text not in captured.out + captured.err


def test_the_version_comes_from_dataset_json_and_a_newer_one_suggests_updating_twasr(tmp_path, capsys):
    rebuild = write_rebuild_manifest(tmp_path / "rebuild", benchmark_segments())
    newer = [{**benchmark_segments()[0], "text": ZH_ONE_WRONG}, *benchmark_segments()[1:]]
    data = write_dataset(tmp_path / "data", newer)
    labels = {"dataset_version": "0.3.0", "revision": "v0.3.0-0123abcd", "rebuild_manifest_sha256": "0" * 64}
    (data / "dataset.json").write_text(json.dumps(labels), encoding="utf-8")
    run = write_run(tmp_path / "run", all_right())
    assert score(run, "--dataset", data, "--rebuild-manifest", rebuild, "-o", tmp_path / "out") == 0
    assert summary_of(tmp_path / "out")["dataset"]["version"] == "0.3.0"
    assert "The data says it is version 0.3.0; if that is newer, update twasr." in capsys.readouterr().out


def test_build_report_version_wins_over_dataset_json(tmp_path):
    data = write_dataset(tmp_path / "data", benchmark_segments(), version="0.2.0-local")
    (data / "dataset.json").write_text(json.dumps({"dataset_version": "0.2.0"}), encoding="utf-8")
    run = write_run(tmp_path / "run", all_right())
    score(run, "--dataset", data, "-o", tmp_path / "out")
    assert summary_of(tmp_path / "out")["dataset"]["version"] == "0.2.0-local"


@pytest.mark.parametrize("label", ["version", "revision"])
def test_a_run_that_names_the_data_version_or_its_matching_revision_does_not_warn(tmp_path, capsys, label):
    rebuild = write_rebuild_manifest(tmp_path / "rebuild", benchmark_segments())
    data = write_dataset(tmp_path / "data", benchmark_segments())
    (data / "dataset.json").write_text(json.dumps({"dataset_version": "0.2.0"}), encoding="utf-8")
    named = "0.2.0" if label == "version" else manifest_revision(rebuild).name
    run = write_run(tmp_path / "run", all_right(), {**RUN_JSON, "dataset_revision": named})
    assert score(run, "--dataset", data, "--rebuild-manifest", rebuild, "-o", tmp_path / "out") == 0
    assert "WARNING" not in capsys.readouterr().err


def test_without_a_rebuild_manifest_the_summary_records_null_and_warns(data, tmp_path, capsys, monkeypatch):
    import twasr.cli

    monkeypatch.setattr(twasr.cli, "REBUILD_MANIFEST", None)
    assert score(write_run(tmp_path / "run", all_right()), "--dataset", data, "-o", tmp_path / "out") == 0
    summary = summary_of(tmp_path / "out")
    assert summary["dataset"]["rebuild_manifest"] is None and check(summary, "summary") == []
    captured = capsys.readouterr()
    assert "Data: not checked, because this twasr has no rebuild manifest" in captured.out
    assert "WARNING: no rebuild manifest" in captured.err


def test_a_summary_written_before_the_rebuild_manifest_field_still_reads_and_compares(data, tmp_path, capsys):
    a, b = scored(tmp_path, "a", data, all_right()), scored(tmp_path, "b", data, all_right())
    for out in (a, b):
        summary = summary_of(out)
        del summary["dataset"]["rebuild_manifest"]
        assert check(summary, "summary") == []
        (out / "summary.public.json").write_text(json.dumps(summary), encoding="utf-8")
    capsys.readouterr()
    assert main(["compare", str(a), str(b)]) == 0
    assert "difference +0.00 points" in capsys.readouterr().out


def test_check_data_names_the_manifest_revision_and_what_dataset_json_says(tmp_path, capsys):
    rebuild = write_rebuild_manifest(tmp_path / "rebuild", benchmark_segments())
    data = write_dataset(tmp_path / "data", benchmark_segments())
    name = manifest_revision(rebuild).name
    labels = {"dataset_version": "0.2.0", "revision": name, "rebuild_manifest_sha256": "0" * 64}
    (data / "dataset.json").write_text(json.dumps(labels), encoding="utf-8")
    main(["check-data", str(data), "--rebuild-manifest", str(rebuild)])  # no audio here, so it fails on that
    out = capsys.readouterr().out
    assert f"Rebuild manifest {rebuild}: dataset version 0.2.0, revision {name}" in out
    assert f"{data / 'dataset.json'}: dataset version 0.2.0, revision {name}" in out
