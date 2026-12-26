import datetime
import hashlib
import importlib
import json
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

import adapters.__main__ as cli
import twasr.contract
from adapters import registry, smoke
from adapters.__main__ import main, run_command
from adapters.api import client
from adapters.registry import RegistryError

REVISION = "0123456789abcdef0123456789abcdef01234567"
FAKE_MODEL = f"""
name = "fake"
model_id = "org/fake"
revision = "{REVISION}"
adapter = "fake_adapter"
env = "fake"
access = "open-weights"
license = "Apache-2.0"
gated = false
params_b = 0.1
output_script = "Hant"
max_audio_s = 30
long_form = "none"
no_hint_language = "auto"
caveats = ["made up"]

[decoding]
beam_size = 5
prompt = "繁體"

[languages.zh-TW]
support = "supported"
model_language = "zh"

[languages.nan-TW]
support = "experimental"
model_language = "nan"

[languages.hak-TW]
support = "unsupported"
model_language = "zh"
note = "no Hakka mode, decoded as Mandarin"

[languages.en]
support = "supported"
model_language = "en"

[contamination]
flag = "unknown"
basis = "training data undisclosed"
"""
API_TABLE = """
[api]
vendor = "Example"
endpoint = "https://api.example.org/v1/transcribe"
key_env = "FAKE_API_KEY"

[api.price]
usd_per_audio_hour = 0.5
basis = "per hour of audio"
source = "https://example.org/pricing"

[api.data]
training = "not used"
retention = "30 days"
opt_out = "nothing to opt out of"
sources = ["https://example.org/data"]
"""
FAKE_ADAPTER = """
from adapters.registry import selected

def transcribe(audio_path, language):
    model = selected()
    return f"{model.model_language(language)} beam={model.decoding['beam_size']}"
"""


@pytest.fixture
def models_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "models"
    path.mkdir()
    (path / "fake.toml").write_text(FAKE_MODEL, encoding="utf-8")
    monkeypatch.setattr(registry, "MODELS_DIR", path)
    return path


@pytest.fixture
def fake_env(tmp_path: Path, models_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An environment directory whose `twasr` is this interpreter's, and an adapter it can import."""
    twasr = tmp_path / "envs" / "fake" / "bin" / "twasr"
    twasr.parent.mkdir(parents=True)
    twasr.write_text(f'#!/bin/sh\nexec "{sys.executable}" -m twasr.cli "$@"\n', encoding="utf-8")
    twasr.chmod(0o755)
    (tmp_path / "fake_adapter.py").write_text(FAKE_ADAPTER, encoding="utf-8")
    monkeypatch.setenv("TWASR_ENVS", str(tmp_path / "envs"))
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    return tmp_path


def problems_after(models_dir: Path, old: str, new: str, model: str = FAKE_MODEL) -> str:
    assert old in model
    (models_dir / "fake.toml").write_text(model.replace(old, new), encoding="utf-8")
    with pytest.raises(RegistryError) as caught:
        registry.load("fake")
    return str(caught.value)


@pytest.mark.parametrize("name", registry.names())
def test_every_registry_file_is_valid_and_points_at_a_real_adapter_and_environment(name):
    model = registry.load(name)
    assert model.access in ("open-weights", "api")
    if model.access == "open-weights":
        assert (registry.ENVS_DIR / f"{model.env}.sh").exists(), f"no build script for environment {model.env!r}"
    assert model.adapter.startswith("adapters.")
    # The repository's own environment has no model library, so this import also proves that
    # the adapter loads its model lazily.
    assert callable(importlib.import_module(model.adapter).transcribe)


@pytest.mark.parametrize("name", registry.names())
def test_every_model_maps_every_benchmark_language_and_the_withheld_hint(name):
    model = registry.load(name)
    for language in (*registry.LANGUAGES, ""):
        assert isinstance(model.model_language(language), str)


def test_access_values_are_the_contracts():
    assert registry.ACCESS == twasr.contract.ACCESS


def test_a_model_maps_benchmark_languages_to_its_own_settings(models_dir):
    model = registry.load("fake")
    assert [model.model_language(code) for code in ("zh-TW", "nan-TW", "hak-TW", "en", "")] == [
        "zh",
        "nan",
        "zh",
        "en",
        "auto",
    ]
    assert model.unsupported_languages() == ("hak-TW",)
    with pytest.raises(ValueError, match="unknown benchmark language 'zh'"):
        model.model_language("zh")


def test_a_model_can_be_loaded_by_path(models_dir):
    assert registry.load(models_dir / "fake.toml").model_id == "org/fake"


def test_an_unknown_model_lists_the_known_ones(models_dir):
    with pytest.raises(RegistryError, match="Known models: fake"):
        registry.load("nope")


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (REVISION, "main", "'revision' must be a full 40-character commit hash"),
        ('name = "fake"', 'name = "other"', "'name' must be the file name"),
        ('support = "experimental"', 'support = "maybe"', "'languages.nan-TW.support' must be one of"),
        ('flag = "unknown"', 'flag = "dirty"', "'contamination.flag' must be one of"),
        ('output_script = "Hant"', 'output_script = "Traditional"', "'output_script' must be one of"),
        ('access = "open-weights"', 'access = "open"', "'access' must be one of"),
        ("gated = false", 'gated = "no"', "'gated' has the wrong type"),
        ('license = "Apache-2.0"\n', "", "missing 'license'"),
        ('env = "fake"\n', "", "missing 'env'"),
        ("params_b = 0.1\n", "", "missing 'params_b'"),
        ('env = "fake"', 'env = "fake"\nspeed = "fast"', "unknown key 'speed'"),
        ("[languages.en]", "[languages.fr]", "'languages' must have exactly"),
        ('model_language = "en"', "", "missing languages.en.'model_language'"),
        ("[contamination]", '[smoke]\ndate = "2026-12-25"\n[contamination]', "missing smoke.'clips'"),
        ("[contamination]", "[domain_mismatch]\n[contamination]", "missing domain_mismatch.'basis'"),
        ("[contamination]", '[domain_mismatch]\nbasis = " "\n[contamination]', "'domain_mismatch.basis' must say"),
        (
            "[contamination]",
            '[domain_mismatch]\nbasis = "x"\nflag = "y"\n[contamination]',
            "unknown key 'domain_mismatch.flag'",
        ),
    ],
)
def test_a_bad_registry_file_is_rejected_with_the_reason(models_dir, old, new, message):
    assert message in problems_after(models_dir, old, new)


def test_a_model_trained_on_another_kind_of_speech_says_so_in_one_table(models_dir):
    assert registry.load("fake").domain_mismatch is None
    table = '[domain_mismatch]\nbasis = "Fine-tuned on read textbook speech; this benchmark is broadcast speech."\n'
    path = models_dir / "fake.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace("[contamination]", table + "[contamination]"), encoding="utf-8"
    )
    assert registry.load("fake").domain_mismatch.startswith("Fine-tuned on read textbook speech")


def test_components_must_be_pinned_too(models_dir):
    component = '\n[[components]]\nkind = "git"\nsource = "https://example.org/code"\npurpose = "inference code"\n'
    (models_dir / "fake.toml").write_text(FAKE_MODEL + component + 'revision = "v1.0"\n', encoding="utf-8")
    with pytest.raises(RegistryError, match=r"components\[1\].revision' must be a full 40-character commit hash"):
        registry.load("fake")
    (models_dir / "fake.toml").write_text(FAKE_MODEL + component + f'revision = "{REVISION}"\n', encoding="utf-8")
    assert registry.load("fake").component("https://example.org/code").revision == REVISION


def test_snapshot_resolves_the_pinned_revision_in_the_local_cache_only(models_dir, tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    model = registry.load("fake")
    with pytest.raises(FileNotFoundError, match=f"hf download org/fake --revision {REVISION}"):
        model.snapshot()
    snapshot = tmp_path / "hub" / "models--org--fake" / "snapshots" / REVISION
    snapshot.mkdir(parents=True)
    assert model.snapshot() == snapshot


def test_preload_loads_only_when_a_model_is_selected(monkeypatch):
    calls = []
    monkeypatch.delenv(registry.MODEL_ENV, raising=False)
    registry.preload(lambda: calls.append("loaded"))
    assert calls == []
    monkeypatch.setenv(registry.MODEL_ENV, "fake")
    registry.preload(lambda: calls.append("loaded"))
    assert calls == ["loaded"]


def test_run_drives_twasr_run_with_everything_taken_from_the_registry(manifest, fake_env, tmp_path):
    out = tmp_path / "run"
    assert main(["run", "fake", str(manifest), "-o", str(out), "--limit", "3"]) == 0

    rows = [json.loads(line) for line in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [row["text"] for row in rows] == ["nan beam=5", "zh beam=5", "zh beam=5"]
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert (run["engine"], run["model_id"], run["model_revision"]) == ("fake", "org/fake", REVISION)
    assert run["access"] == "open-weights"
    assert run["decoding"] == {"beam_size": 5, "prompt": "繁體"}
    assert run["uses_language_hint"] is True


def test_a_run_is_offline_unless_the_caller_says_otherwise(manifest, fake_env, tmp_path, monkeypatch):
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.delenv("USE_HUB_KERNELS", raising=False)
    _, env = run_command(registry.load("fake"), manifest, tmp_path / "run", [])
    assert (env["HF_HUB_OFFLINE"], env["USE_HUB_KERNELS"]) == ("1", "NO")
    monkeypatch.setenv("HF_HUB_OFFLINE", "0")
    _, env = run_command(registry.load("fake"), manifest, tmp_path / "run", [])
    assert env["HF_HUB_OFFLINE"] == "0"


def test_run_can_withhold_the_language_hint(manifest, fake_env, tmp_path):
    out = tmp_path / "run"
    assert main(["run", "fake", str(manifest), "--no-language-hint", "-o", str(out)]) == 0
    first = json.loads((out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert first["text"] == "auto beam=5"


def test_only_run_passes_unknown_options_on(manifest, fake_env, tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["smoke", "fake", str(manifest), "-o", str(tmp_path / "smoke"), "--limit", "3"])
    assert "unrecognized arguments: --limit 3" in capsys.readouterr().err


def hosted(model: str = FAKE_MODEL, access: str = "api") -> str:
    """The fake model as a hosted entry: no commit hash, environment or parameter count."""
    model = model.replace('access = "open-weights"', f'access = "{access}"')
    for line in (f'revision = "{REVISION}"\n', 'env = "fake"\n', "params_b = 0.1\n"):
        assert line in model
        model = model.replace(line, "")
    return model + API_TABLE if access == "api" else model


def test_an_api_entry_needs_no_commit_hash_environment_or_parameter_count(models_dir):
    (models_dir / "fake.toml").write_text(hosted(), encoding="utf-8")
    model = registry.load("fake")
    assert (model.access, model.revision, model.env, model.params_b) == ("api", "", None, None)
    assert (model.api.key_env, model.api.price["usd_per_audio_hour"]) == ("FAKE_API_KEY", 0.5)

    dated = hosted().replace('adapter = "fake_adapter"', 'adapter = "fake_adapter"\nrevision = "2026-12-25"')
    (models_dir / "fake.toml").write_text(dated, encoding="utf-8")
    assert registry.load("fake").revision == "2026-12-25"


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (API_TABLE, "", 'an [api] table is required for access = "api"'),
        ('vendor = "Example"\n', "", "missing api.'vendor'"),
        ('vendor = "Example"', 'vendor = "Example"\nregion = "us"', "unknown key 'api.region'"),
        ("usd_per_audio_hour = 0.5", 'usd_per_audio_hour = "0.5"', "'usd_per_audio_hour' has the wrong type"),
        ('opt_out = "nothing to opt out of"\n', "", "missing api.data.'opt_out'"),
        ('["https://example.org/data"]', '["see the website"]', "'api.data.sources' must be a list of https URLs"),
    ],
)
def test_an_api_entry_must_state_its_endpoint_price_and_data_handling(models_dir, old, new, message):
    (models_dir / "fake.toml").write_text(hosted(), encoding="utf-8")
    assert message in problems_after(models_dir, old, new, hosted())


def test_only_an_api_entry_may_have_an_api_table(models_dir):
    assert "allowed only there" in problems_after(models_dir, "[contamination]", API_TABLE + "[contamination]")


def test_an_api_smoke_run_needs_no_local_measurements(models_dir):
    measured = '\n[smoke]\ndate = "2026-12-25"\nclips = 20\ns_per_clip = 1.2\nrtfx = 16.0\ncost_usd = 0.03\n'
    measured += '[smoke.languages.en]\nclips = 5\nnonempty = 5\nscript = "Latn"\nverdict = "sensible"\n'
    (models_dir / "fake.toml").write_text(hosted() + measured, encoding="utf-8")
    assert registry.load("fake").smoke["cost_usd"] == 0.03
    (models_dir / "fake.toml").write_text(FAKE_MODEL + measured, encoding="utf-8")
    with pytest.raises(RegistryError, match="missing smoke.'peak_gpu_mem_mib'"):
        registry.load("fake")


API_RUN = """
[[api.runs]]
date = "2026-12-26"
dataset = "preview"
clips = 2183
passes = 3
served_model = "not reported"
failed_clips = 0
s_per_clip = 1.1
cost_usd = 8.7
usd_per_audio_hour = 0.28
identical_share = 0.4
max_range_points = 0.5
"""


def test_an_api_entry_records_each_full_run_as_a_dated_snapshot(models_dir):
    (models_dir / "fake.toml").write_text(hosted() + API_RUN, encoding="utf-8")
    (run,) = registry.load("fake").api.runs
    assert (run["date"], run["served_model"], run["passes"], run["identical_share"]) == (
        "2026-12-26",
        "not reported",
        3,
        0.4,
    )
    (models_dir / "fake.toml").write_text(hosted(), encoding="utf-8")
    assert registry.load("fake").api.runs == ()


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("identical_share = 0.4\n", "", "missing api.runs[1].'identical_share'"),
        ('served_model = "not reported"\n', "", "missing api.runs[1].'served_model'"),
        ("cost_usd = 8.7", 'cost_usd = "8.7"', "'cost_usd' has the wrong type"),
        ("max_range_points = 0.5", "max_range_points = 0.5\nseed = 1", "unknown key 'api.runs[1].seed'"),
    ],
)
def test_a_full_api_run_states_what_was_served_what_it_cost_and_how_repeatable_it_was(models_dir, old, new, message):
    assert message in problems_after(models_dir, old, new, hosted() + API_RUN)


def test_a_single_pass_run_needs_no_repeatability_measure(models_dir):
    single = API_RUN.replace("passes = 3", "passes = 1")
    single = single.replace("identical_share = 0.4\n", "").replace("max_range_points = 0.5\n", "")
    (models_dir / "fake.toml").write_text(hosted() + single, encoding="utf-8")
    assert registry.load("fake").api.runs[0]["passes"] == 1


def test_a_private_entry_has_no_environment_to_run_in(manifest, models_dir, tmp_path, capsys):
    (models_dir / "fake.toml").write_text(hosted(access="private"), encoding="utf-8")
    assert main(["run", "fake", str(manifest), "-o", str(tmp_path / "run")]) == 1
    assert "fake has no environment" in capsys.readouterr().err


def test_an_api_model_runs_here_and_is_dated_by_the_day_its_run_started(
    manifest, fake_env, models_dir, tmp_path, monkeypatch
):
    (models_dir / "fake.toml").write_text(hosted(), encoding="utf-8")
    monkeypatch.setenv("FAKE_API_KEY", "not-a-real-key")
    monkeypatch.setattr(cli, "date", SimpleNamespace(today=lambda: datetime.date(2026, 12, 25)))
    out = tmp_path / "run"
    argv, env = run_command(registry.load("fake"), manifest, out, [])
    assert argv[:3] == [sys.executable, "-m", "twasr.cli"]
    assert env[client.LOG_ENV] == str(out.resolve() / client.LOG_FILE)

    assert main(["run", "fake", str(manifest), "-o", str(out), "--limit", "2"]) == 0
    monkeypatch.setattr(cli, "date", SimpleNamespace(today=lambda: datetime.date(2026, 12, 26)))
    assert main(["run", "fake", str(manifest), "-o", str(out)]) == 0

    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert (run["engine"], run["model_revision"], run["access"]) == ("fake", "2026-12-25", "api")
    assert len((out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()) == 4


def test_an_api_model_does_not_start_without_its_key(manifest, models_dir, tmp_path, monkeypatch, capsys):
    (models_dir / "fake.toml").write_text(hosted(), encoding="utf-8")
    monkeypatch.delenv("FAKE_API_KEY", raising=False)
    assert main(["run", "fake", str(manifest), "-o", str(tmp_path / "run")]) == 1
    assert "FAKE_API_KEY, which is not set" in capsys.readouterr().err
    assert not (tmp_path / "run").exists()


def test_run_names_the_build_script_when_the_environment_is_missing(
    manifest, models_dir, tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv("TWASR_ENVS", str(tmp_path / "nowhere"))
    assert main(["run", "fake", str(manifest), "-o", str(tmp_path / "run")]) == 1
    assert "bash adapters/envs/fake.sh" in capsys.readouterr().err


def test_smoke_validates_the_run_and_summarises_it_without_any_transcript(manifest, fake_env, tmp_path, capsys):
    out = tmp_path / "smoke"
    assert main(["smoke", "fake", str(manifest), "-o", str(out)]) == 0
    summary = json.loads((out / "smoke.json").read_text(encoding="utf-8"))
    assert summary["model"] == "fake"
    assert summary["revision"] == REVISION
    assert (summary["clips"], summary["answered"]) == (4, 4)
    assert summary["twasr_validate_exit"] == 0
    assert summary["unsupported_languages"] == ["hak-TW"]
    assert summary["languages"]["zh-TW"] == {
        "clips": 1,
        "nonempty": 1,
        "errors": 0,
        "loops": 0,
        "script": "Latn",
        "han": 0,
        "traditional_only": 0,
        "simplified_only": 0,
        "latin": 6,
    }
    assert summary["s_per_clip"] >= 0
    segments = (registry.ADAPTERS_DIR.parent / "dataset" / "rebuild_manifest" / "segments.jsonl").read_text()
    assert summary["full_run_clips"] == len(segments.splitlines())
    assert summary["estimated_full_run_s"] >= 0
    assert "beam=5" not in json.dumps(summary)


def test_describe_counts_script_empties_and_loops():
    described = smoke.describe(["這個會議開始了", "", "對對對對對對對對"], errors=1)
    assert (described["clips"], described["nonempty"], described["errors"], described["loops"]) == (3, 2, 1, 1)
    assert described["script"] == "Hant"
    assert smoke.describe(["这个会议开始了"], errors=0)["script"] == "Hans"


@pytest.mark.parametrize(
    ("counts", "script"),
    [
        ((0, 0, 0, 0), "none"),
        ((2, 0, 0, 40), "Latn"),
        ((40, 0, 0, 3), "Han"),
        ((40, 10, 0, 0), "Hant"),
        ((40, 0, 10, 0), "Hans"),
        ((40, 5, 5, 0), "mixed"),
    ],
)
def test_script_of_names_the_script_from_character_counts(counts, script):
    assert smoke.script_of(*counts) == script


def test_registry_files_hold_no_han_text_outside_decoding_settings():
    """Registry files describe models. A transcript or a reference pasted into one must not pass."""
    for name in registry.names():
        record = tomllib.loads((registry.MODELS_DIR / f"{name}.toml").read_text(encoding="utf-8"))
        record.pop("decoding", None)
        assert not smoke.HAN.search(json.dumps(record, ensure_ascii=False)), f"{name}.toml contains Han characters"


def test_entries_that_share_weights_are_one_reference_and_its_labelled_experiments():
    for reference, experiments in _references_and_experiments():
        for experiment in experiments:
            assert experiment.name.startswith(reference.name + "-"), f"{experiment.name} must extend {reference.name}"


def test_experiments_claim_the_same_support_as_their_reference():
    for reference, experiments in _references_and_experiments():
        claims = _support(reference)
        for experiment in experiments:
            assert _support(experiment) == claims, f"{experiment.name} changes the support {reference.name} claims"


EXPERIMENT = "Experiment, not the reference recipe."


def _references_and_experiments() -> list[tuple[registry.Model, list[registry.Model]]]:
    groups: dict[tuple[str, str], list[registry.Model]] = {}
    for model in registry.load_all():
        groups.setdefault((model.model_id, model.revision), []).append(model)
    pairs = []
    for models in groups.values():
        references = [m for m in models if not m.caveats or not m.caveats[0].startswith(EXPERIMENT)]
        assert len(references) == 1, f"{[m.name for m in models]} run the same weights; exactly one is the reference"
        pairs.append((references[0], [m for m in models if m is not references[0]]))
    return pairs


def _support(model: registry.Model) -> dict[str, str]:
    return {code: language.support for code, language in model.languages.items()}


def test_list_shows_claimed_support_next_to_the_smoke_verdict(models_dir, capsys):
    smoke_run = """
[smoke]
date = "2026-12-25"
hardware = "1x RTX 3090"
clips = 20
peak_gpu_mem_mib = 4321
load_s = 9.5
s_per_clip = 0.75
rtfx = 26.0

[smoke.languages.hak-TW]
clips = 5
nonempty = 5
script = "Hant"
verdict = "garbage"
"""
    (models_dir / "fake.toml").write_text(FAKE_MODEL + smoke_run, encoding="utf-8")
    assert main(["list"]) == 0
    row = capsys.readouterr().out.splitlines()[2]
    assert row == (
        f"| fake | org/fake @ {REVISION[:10]} | fake | Apache-2.0 | supported | experimental"
        " | unsupported (garbage) | supported | Hant | unknown | 4321 | 0.75 |"
    )


def test_list_names_a_hosted_model_by_its_access_instead_of_a_revision(models_dir, capsys):
    (models_dir / "fake.toml").write_text(hosted(), encoding="utf-8")
    assert main(["list"]) == 0
    assert capsys.readouterr().out.splitlines()[2].startswith("| fake | org/fake (api) |  | Apache-2.0 |")


PROVENANCE = """
[provenance]
source_url = "https://huggingface.co/org/fake"
released = "2026-01-29"
released_source = "https://example.org/news"
revision_date = "2026-01-28T03:17:06Z"
revision_source = "https://huggingface.co/org/fake/commit/0123456789abcdef0123456789abcdef01234567"
weight_files = ["model.safetensors"]
hub_created = "2026-01-28T03:15:39Z"
hub_created_source = "https://huggingface.co/api/models/org/fake"
"""


@pytest.mark.parametrize("name", registry.names())
def test_every_registry_entry_says_where_the_model_comes_from_and_when_it_was_released(name):
    provenance = registry.load(name).provenance
    assert provenance.get("source_url") and provenance.get("released"), f"{name} has no [provenance] table"


def test_experiments_carry_their_reference_s_provenance():
    for reference, experiments in _references_and_experiments():
        for experiment in experiments:
            assert experiment.provenance == reference.provenance, f"{experiment.name} differs from {reference.name}"


def test_open_weights_are_dated_by_the_hub_and_a_release_date_by_its_source(models_dir):
    (models_dir / "fake.toml").write_text(FAKE_MODEL + PROVENANCE, encoding="utf-8")
    provenance = registry.load("fake").provenance
    assert (provenance["released"], provenance["revision_date"]) == ("2026-01-29", "2026-01-28T03:17:06Z")


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('released = "2026-01-29"', 'released = "29/01/2026"', "'provenance.released' must be YYYY-MM-DD, YYYY-MM or"),
        ('released_source = "https://example.org/news"\n', "", "missing provenance.'released_source'"),
        ('"2026-01-29"\nreleased_source = "https://example.org/news"', '"unknown"', "a note says what was checked"),
        ('"2026-01-28T03:17:06Z"', '"2026-01-28"', "'provenance.revision_date' must be a UTC time"),
        ('weight_files = ["model.safetensors"]\n', "", "missing provenance.'weight_files'"),
        ('"https://example.org/news"', '"example.org/news"', "every 'provenance' URL must be an https URL"),
        ("[provenance]", '[provenance]\nreleased_on = "2026"', "unknown key 'provenance.released_on'"),
    ],
)
def test_a_bad_provenance_table_is_rejected_with_the_reason(models_dir, old, new, message):
    assert message in problems_after(models_dir, old, new, FAKE_MODEL + PROVENANCE)


def test_an_unknown_release_date_is_explained_instead_of_guessed(models_dir):
    unknown = PROVENANCE.replace('"2026-01-29"', '"unknown"').replace(
        'released_source = "https://example.org/news"', 'note = "No dated statement on the card or the blog."'
    )
    (models_dir / "fake.toml").write_text(FAKE_MODEL + unknown, encoding="utf-8")
    assert registry.load("fake").provenance["released"] == "unknown"


RESULT = """
[[results]]
date = "2026-12-26"
dataset = "0.3.0"
normaliser = "twasr-norm-1.1"
model_revision = "0123456789abcdef0123456789abcdef01234567"
status = "preview"
complete = true
clips = 2179
passes = 1
summary_sha256 = "aa11bb22cc33dd44ee55ff66aa77bb88cc99dd00ee11ff22aa33bb44cc55dd66"
predictions_sha256 = "11aa22bb33cc44dd55ee66ff77aa88bb99cc00dd11ee22ff33aa44bb55cc66dd"
note = "Assembled from the timing trial for 82 clips. References are broadcaster captions, unverified."

[results.languages.zh-TW]
sent = "zh"
reference_type = "verbatim"
metric = "cer"
error_rate = 10.22
ci95 = [8.57, 12.18]
utterances = 712
script_fidelity = 0.9989

[results.languages.nan-TW]
sent = "nan"
reference_type = "mandarin_rendering"
metric = "cer"
error_rate = 26.11
ci95 = [23.17, 29.42]
utterances = 308
chrf = 0.5327

[results.languages.hak-TW]
sent = "zh"
reference_type = "mandarin_rendering"
metric = "cer"
error_rate = 78.10
ci95 = [69.85, 87.33]
utterances = 321
chrf = 0.177

[results.languages.en]
sent = "en"
reference_type = "verbatim"
metric = "wer"
error_rate = 97.21
ci95 = [80.06, 118.03]
utterances = 476
"""


def test_metric_and_reference_type_values_are_the_scorers():
    languages = twasr.contract.schema("summary")["properties"]["languages"]["items"]["properties"]
    assert registry.METRICS == tuple(languages["metric"]["enum"])
    assert registry.REFERENCE_TYPES == tuple(languages["reference_type"]["enum"])


def test_a_result_carries_the_dataset_normaliser_and_revision_its_scores_were_measured_with(models_dir):
    (models_dir / "fake.toml").write_text(FAKE_MODEL + RESULT, encoding="utf-8")
    (result,) = registry.load("fake").results
    assert (result["dataset"], result["normaliser"], result["status"]) == ("0.3.0", "twasr-norm-1.1", "preview")
    assert result["model_revision"] == REVISION
    assert result["languages"]["nan-TW"] == {
        "sent": "nan",
        "reference_type": "mandarin_rendering",
        "metric": "cer",
        "error_rate": 26.11,
        "ci95": [23.17, 29.42],
        "utterances": 308,
        "chrf": 0.5327,
    }
    (models_dir / "fake.toml").write_text(FAKE_MODEL, encoding="utf-8")
    assert registry.load("fake").results == ()


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('dataset = "0.3.0"\n', "", "missing results[1].'dataset'"),
        ('normaliser = "twasr-norm-1.1"\n', "", "missing results[1].'normaliser'"),
        ("passes = 1", "passes = 1\nhardware = 'a GPU'", "unknown key 'results[1].hardware'"),
        ('status = "preview"', 'status = "final"', "'results[1].status' must be one of"),
        ('date = "2026-12-26"', 'date = "2026-12"', "'results[1].date' must be a date like"),
        ("summary_sha256 = ", 'summary_sha256 = "aa11bb22" #', "'results[1].summary_sha256' must be a 64-character"),
        ("model_revision = ", 'model_revision = "main" #', "'results[1].model_revision' must be the revision"),
        ("[results.languages.en]", "[results.languages.fr]", "together must cover exactly"),
        ("ci95 = [8.57, 12.18]", "ci95 = [10.5, 12.18]", "'results[1].languages.zh-TW.ci95' must hold 'error_rate'"),
        ("ci95 = [8.57, 12.18]", "ci95 = [8.57]", "'results[1].languages.zh-TW.ci95' must be two percentages"),
        ('metric = "cer"\nerror_rate = 10.22', 'metric = "mer"\nerror_rate = 10.22', "languages.zh-TW.metric' must be"),
        ('reference_type = "verbatim"\nmetric = "cer"', 'reference_type = "caption"\nmetric = "cer"', "must be one of"),
        ("utterances = 712", "utterances = 0", "languages.zh-TW.utterances' must count"),
        ("clips = 2179", "clips = 0", "'results[1].clips' must count the clips"),
        ("script_fidelity = 0.9989", "script_fidelity = 99.89", "'results[1].languages.zh-TW.script_fidelity' is a"),
        ("utterances = 712", "utterances = 712\nfailed_predictions = 2", "'results[1].complete' must be false exactly"),
        ("passes = 1", "passes = 3", "missing results[1].'recorded_pass'"),
    ],
)
def test_a_bad_result_record_is_rejected_with_the_reason(models_dir, old, new, message):
    assert message in problems_after(models_dir, old, new, FAKE_MODEL + RESULT)


RANGE = "error_rate_range = [0.50, 120.00]"


def repeated(result: str = RESULT, passes: int = 3, recorded: int = 2) -> str:
    """The same record as one pass of several, every language carrying the range across the passes."""
    lines = []
    for line in result.splitlines():
        lines.append(line)
        if line.startswith("utterances"):
            lines.append(RANGE)
    return "\n".join(lines).replace("passes = 1", f"passes = {passes}\nrecorded_pass = {recorded}") + "\n"


def test_a_run_of_several_passes_says_which_pass_it_is_and_what_the_others_scored(models_dir):
    (models_dir / "fake.toml").write_text(FAKE_MODEL + repeated(), encoding="utf-8")
    result = registry.load("fake").results[0]
    assert (result["passes"], result["recorded_pass"]) == (3, 2)
    assert result["languages"]["en"]["error_rate_range"] == [0.5, 120.0]

    cases = [
        (RANGE + "\n", "", "missing results[1].languages.zh-TW.'error_rate_range'"),
        ("recorded_pass = 2", "recorded_pass = 4", "'results[1].recorded_pass' must name one of the 3 passes"),
        ("[0.50, 120.00]", "[0.50, 11.00]", "'results[1].languages.nan-TW.error_rate_range' must hold 'error_rate'"),
    ]
    for old, new, message in cases:
        assert message in problems_after(models_dir, old, new, FAKE_MODEL + repeated())


def test_one_dataset_gets_one_preview_and_one_official_result(models_dir):
    official = RESULT.replace('status = "preview"', 'status = "official"').replace("aa11bb22", "bb22aa11")
    (models_dir / "fake.toml").write_text(FAKE_MODEL + RESULT + official, encoding="utf-8")
    assert len(registry.load("fake").results) == 2
    assert "repeats the preview result for dataset 0.3.0" in problems_after(
        models_dir, official, RESULT.replace("aa11bb22", "bb22aa11"), FAKE_MODEL + RESULT + official
    )


def test_an_incomplete_run_names_the_clips_that_went_unanswered(models_dir):
    incomplete = RESULT.replace("complete = true", "complete = false")
    incomplete = incomplete.replace("utterances = 308", "utterances = 308\nfailed_predictions = 1")
    (models_dir / "fake.toml").write_text(FAKE_MODEL + incomplete, encoding="utf-8")
    result = registry.load("fake").results[0]
    assert result["complete"] is False
    assert result["languages"]["nan-TW"]["failed_predictions"] == 1


def test_a_language_that_was_not_run_is_named_instead_of_left_out(models_dir):
    """An experiment may cover one language. The record says which three it leaves out, not nothing."""
    english = RESULT[RESULT.index("[results.languages.en]") :]
    without = RESULT.replace(english, "").replace("clips = 2179", 'clips = 2179\nnot_run = ["en"]')
    (models_dir / "fake.toml").write_text(FAKE_MODEL + without, encoding="utf-8")
    assert registry.load("fake").results[0]["not_run"] == ["en"]
    assert registry.load("fake").results[0]["complete"] is True  # every clip it did run was answered
    assert "together must cover exactly" in problems_after(models_dir, 'not_run = ["en"]\n', "", FAKE_MODEL + without)
    assert "together must cover exactly" in problems_after(
        models_dir, 'not_run = ["en"]', 'not_run = ["en", "zh-TW"]', FAKE_MODEL + without
    )


PREDICTIONS_SHA = "11aa22bb33cc44dd55ee66ff77aa88bb99cc00dd11ee22ff33aa44bb55cc66dd"
NOTE = "Preview. 82 clips come from the timing trial. References are broadcaster captions, unverified."


def summary_file(path: Path, name: str = "summary.public.json", **overrides) -> Path:
    """A `twasr-summary-1` summary of a full run of the fake model, as `twasr score` writes it."""
    rates = {"zh-TW": (0.102211, "cer", "verbatim"), "nan-TW": (0.261079, "cer", "mandarin_rendering")}
    rates |= {"hak-TW": (0.781003, "cer", "mandarin_rendering"), "en": (0.972059, "wer", "verbatim")}
    languages = [
        {
            "language": code,
            "reference_type": kind,
            "metric": metric,
            "error_rate": rate,
            "ci95": [rate - 0.02, rate + 0.02],
            "utterances": 300,
            "missing_predictions": 0,
            "failed_predictions": 0,
            "chrf": 0.5327 if kind == "mandarin_rendering" else None,
            "script_fidelity": None if code == "en" else 0.9989,
            "normaliser_version": "twasr-norm-1.1",
        }
        for code, (rate, metric, kind) in rates.items()
    ]
    summary = {
        "format": "twasr-summary-1",
        "normaliser_version": "twasr-norm-1.1",
        "run": {
            "engine": "fake",
            "model_id": "org/fake",
            "model_revision": REVISION,
            "access": "open-weights",
            "uses_language_hint": True,
            "decoding": {"beam_size": 5, "prompt": "繁體"},
            "date": "2026-12-26",
            "notes": "assembled from the timing trial for 82 clips",
            "timing": {"clips": 2183, "audio_s": 1.0, "wall_s": 2.0},
        },
        "predictions_sha256": PREDICTIONS_SHA,
        "dataset": {"version": "0.3.0", "scope": "dataset", "manifest_sha256": None, "clips": 2179},
        "languages": languages,
        "not_run": [],
        "complete": True,
    }
    summary["dataset"]["include_excluded"] = False
    for key, value in overrides.items():
        summary[key] = {**summary[key], **value} if isinstance(value, dict) else value
    file = path / name
    file.write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
    return file


def test_a_result_is_recorded_from_a_summary_and_the_same_summary_is_not_recorded_twice(models_dir, tmp_path, capsys):
    summary = summary_file(tmp_path)
    assert main(["record-result", "fake", str(summary), "--note", NOTE]) == 0
    first = (models_dir / "fake.toml").read_text(encoding="utf-8")
    (result,) = registry.load("fake").results
    assert (result["dataset"], result["normaliser"], result["status"]) == ("0.3.0", "twasr-norm-1.1", "preview")
    assert (result["model_revision"], result["passes"], result["note"]) == (REVISION, 1, NOTE)
    assert result["predictions_sha256"] == PREDICTIONS_SHA
    assert result["summary_sha256"] == hashlib.sha256(summary.read_bytes()).hexdigest()
    assert result["languages"]["nan-TW"] == {
        "sent": "nan",  # the code the entry says the adapter sends, not anything the summary holds
        "reference_type": "mandarin_rendering",
        "metric": "cer",
        "error_rate": 26.11,
        "ci95": [24.11, 28.11],
        "utterances": 300,
        "chrf": 0.5327,
        "script_fidelity": 0.9989,
    }
    assert "script_fidelity" not in result["languages"]["en"]  # the summary has none for English
    assert "chrf" not in result["languages"]["zh-TW"]  # nor chrF for a verbatim reference

    capsys.readouterr()
    assert main(["record-result", "fake", str(summary), "--note", NOTE]) == 0
    assert "already holds the result of this summary" in capsys.readouterr().out
    assert (models_dir / "fake.toml").read_text(encoding="utf-8") == first


def test_the_passes_of_one_run_give_each_language_the_range_across_them(models_dir, tmp_path):
    summary = summary_file(tmp_path)
    other = summary_file(tmp_path, "pass3.json", predictions_sha256="22" * 32, languages=[])
    worse = json.loads(summary.read_text(encoding="utf-8"))["languages"]
    worse[1] = {**worse[1], "error_rate": 0.299}
    other.write_text(json.dumps({**json.loads(other.read_text()), "languages": worse}), encoding="utf-8")

    argv = ["record-result", "fake", str(summary), "--range-from", str(other), "--note", NOTE]
    assert main([*argv, "--pass", "1"]) == 0
    (result,) = registry.load("fake").results
    assert (result["passes"], result["recorded_pass"]) == (2, 1)
    assert result["languages"]["nan-TW"]["error_rate_range"] == [26.11, 29.9]
    assert result["languages"]["zh-TW"]["error_rate_range"] == [10.22, 10.22]


def test_an_experiment_over_one_language_records_the_three_it_did_not_run(models_dir, tmp_path):
    english = summary_file(tmp_path, dataset={"scope": "manifest", "clips": 583})
    rows = [row for row in json.loads(english.read_text())["languages"] if row["language"] == "en"]
    english.write_text(json.dumps({**json.loads(english.read_text()), "languages": rows}), encoding="utf-8")

    assert main(["record-result", "fake", str(english), "--note", NOTE]) == 0
    (result,) = registry.load("fake").results
    assert (result["clips"], result["complete"]) == (583, True)
    assert result["not_run"] == ["zh-TW", "nan-TW", "hak-TW"]
    assert list(result["languages"]) == ["en"]


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"run": {"engine": "other"}}, "the summary is of 'other', not 'fake'"),
        ({"dataset": {"scope": "manifest"}}, "all four languages scored over a 'manifest' scope"),
        ({"run": {"model_revision": "f" * 40}}, "the entry pins"),
        ({"run": {"decoding": {"beam_size": 1}}}, "decoding differs from the entry's"),
        ({"dataset": {"include_excluded": True}}, "that is not a benchmark result"),
        ({"format": "twasr-summary-2"}, "not a twasr-summary-1 summary"),
        ({"languages": []}, "the summary scores no language"),
    ],
)
def test_a_summary_that_measured_something_else_is_refused(models_dir, tmp_path, capsys, overrides, message):
    assert main(["record-result", "fake", str(summary_file(tmp_path, **overrides)), "--note", NOTE]) == 1
    assert message in capsys.readouterr().err
    assert registry.load("fake").results == ()


def test_a_record_that_would_not_validate_leaves_the_registry_file_alone(models_dir, tmp_path, capsys):
    before = (models_dir / "fake.toml").read_text(encoding="utf-8")
    summary = summary_file(tmp_path, run={"date": "2026-12"})
    assert main(["record-result", "fake", str(summary), "--note", NOTE]) == 1
    assert "'results[1].date' must be a date like" in capsys.readouterr().err
    assert (models_dir / "fake.toml").read_text(encoding="utf-8") == before


def test_recorded_results_quote_one_summary_each():
    """Two entries sharing a summary would mean a score was copied from another model's run."""
    seen: dict[str, str] = {}
    for model in registry.load_all():
        for result in model.results:
            assert result["summary_sha256"] not in seen, f"{model.name} and {seen.get(result['summary_sha256'])}"
            seen[result["summary_sha256"]] = model.name


def test_a_hosted_model_has_a_release_date_but_no_weights_to_date(models_dir):
    hosted_provenance = '\n[provenance]\nsource_url = "https://example.org/docs"\nreleased = "2026-07"\n'
    hosted_provenance += 'released_source = "https://example.org/changelog"\n'
    (models_dir / "fake.toml").write_text(hosted() + hosted_provenance, encoding="utf-8")
    assert registry.load("fake").provenance["released"] == "2026-07"
    dated = hosted_provenance + 'revision_date = "2026-07-28T00:00:00Z"\n'
    (models_dir / "fake.toml").write_text(hosted() + dated, encoding="utf-8")
    with pytest.raises(RegistryError, match="unknown key 'provenance.revision_date'"):
        registry.load("fake")
