"""The model registry: one TOML file per reference model in `adapters/models/`.

An adapter never hard-codes a repo id, a revision, a language code or a decoding setting. It asks
this module for the model named by the `TWASR_MODEL` environment variable and reads them from its
file, so `run.json`, the leaderboard and the code that ran the model all quote one source.

This module uses the standard library only, because every model environment imports it.
"""

import datetime
import os
import re
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

ADAPTERS_DIR = Path(__file__).parent
MODELS_DIR = ADAPTERS_DIR / "models"
ENVS_DIR = ADAPTERS_DIR / "envs"
MODEL_ENV = "TWASR_MODEL"

LANGUAGES = ("zh-TW", "nan-TW", "hak-TW", "en")
ACCESS = ("open-weights", "api", "private")
SUPPORT = ("supported", "experimental", "unsupported")
SCRIPTS = ("Hant", "Hans", "mixed", "Latn")
CONTAMINATION = ("clean", "low", "possible", "unknown", "high")
COMPONENT_KINDS = ("hf", "git")
VERDICTS = ("sensible", "poor", "garbage", "empty")
STATUS = ("preview", "official")
"""A result is a preview until the dataset is final and the model has been rerun against it."""
METRICS = ("cer", "wer")
REFERENCE_TYPES = ("verbatim", "mandarin_rendering")
"""The scorer's own values, repeated here because this module may not import `twasr`."""

REVISION = re.compile(r"[0-9a-f]{40}")
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
SHA256 = re.compile(r"[0-9a-f]{64}")


class RegistryError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Language:
    support: str
    """What the model's own documentation claims for this language, one of SUPPORT."""
    model_language: str
    """What the adapter passes to the model for this benchmark code. "" lets the model decide."""
    note: str = ""


@dataclass(frozen=True)
class Component:
    """Something the model needs besides its own weights: another Hub repo or a vendor code repo."""

    kind: str
    source: str
    revision: str
    purpose: str


@dataclass(frozen=True)
class Api:
    """How a hosted model is reached, what it costs, and what the vendor does with the audio."""

    vendor: str
    endpoint: str
    key_env: str
    """The environment variable that holds the API key. A key is read from the environment only."""
    price: Mapping[str, Any]
    data: Mapping[str, Any]
    """Training use, retention and opt-out, each quoted from the vendor's terms, and their URLs."""
    runs: tuple[Mapping[str, Any], ...] = ()
    """Each full run over the benchmark, oldest first. A hosted model can change under the same name,
    so a result is a dated snapshot: what was served, how repeatable it was and what it cost."""


@dataclass(frozen=True)
class Model:
    name: str
    model_id: str
    revision: str
    """A full commit hash for open weights. A hosted model has no commit: its entry may give a
    dated snapshot name, or nothing ("")."""
    adapter: str
    env: str | None
    """The environment the adapter runs in. None for a model that is not run locally."""
    access: str
    license: str
    gated: bool
    params_b: float | None
    output_script: str
    max_audio_s: float
    long_form: str
    no_hint_language: str
    languages: Mapping[str, Language]
    decoding: Mapping[str, Any]
    contamination_flag: str
    contamination_basis: str
    caveats: tuple[str, ...]
    components: tuple[Component, ...]
    license_note: str
    provenance: Mapping[str, Any]
    """Where the model comes from and when it was released, each date with the URL it was read from.
    Empty only for an entry outside the shipped registry; the tests require it there."""
    smoke: Mapping[str, Any] | None
    results: tuple[Mapping[str, Any], ...] = ()
    """One record per scored run over the benchmark, oldest first, written by `adapters record-result`
    from a run's `summary.public.json`. Each names the dataset version, the normaliser and the model
    revision it measured, so a score is never read without them. Previews until the dataset is final."""
    api: Api | None = None
    """Set for an `api` entry, and only for one."""
    domain_mismatch: str | None = None
    """Set when the model was trained on a different kind of speech than broadcast: why, in one or two sentences.
    A results page lists such a model apart from the comparison."""

    def model_language(self, language: str) -> str:
        """Map a benchmark language code, or "" for a withheld hint, to the model's own setting."""
        if language == "":
            return self.no_hint_language
        if language not in self.languages:
            raise ValueError(f"unknown benchmark language {language!r}, expected one of {', '.join(LANGUAGES)}")
        return self.languages[language].model_language

    def unsupported_languages(self) -> tuple[str, ...]:
        return tuple(code for code, language in self.languages.items() if language.support == "unsupported")

    def snapshot(self) -> Path:
        """The pinned snapshot of the model's weights in the local Hugging Face cache."""
        return hub_snapshot(self.model_id, self.revision)

    def component(self, source: str) -> Component:
        for component in self.components:
            if component.source == source:
                return component
        raise KeyError(f"{self.name} lists no component {source!r}")


def hub_cache() -> Path:
    if cache := os.environ.get("HF_HUB_CACHE"):
        return Path(cache)
    home = os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface"
    return Path(home) / "hub"


def hub_snapshot(repo_id: str, revision: str) -> Path:
    """Resolve a pinned revision in the local cache. Adapters never download weights themselves."""
    path = hub_cache() / f"models--{repo_id.replace('/', '--')}" / "snapshots" / revision
    if not path.is_dir():
        raise FileNotFoundError(
            f"{repo_id} at revision {revision} is not in the Hugging Face cache ({hub_cache()})."
            f" Fetch it first: hf download {repo_id} --revision {revision}"
        )
    return path


def load(name_or_path: str | os.PathLike[str]) -> Model:
    """Read one model, by registry name or by the path of its TOML file."""
    path = Path(name_or_path)
    if path.suffix != ".toml":
        path = MODELS_DIR / f"{name_or_path}.toml"
    try:
        record = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        known = ", ".join(names()) or "none"
        raise RegistryError([f"{path}: no such model. Known models: {known}"]) from None
    except tomllib.TOMLDecodeError as exc:
        raise RegistryError([f"{path}: not valid TOML ({exc})"]) from None
    problems = _problems(record, path.stem)
    if problems:
        raise RegistryError([f"{path}: {problem}" for problem in problems])
    contamination = record["contamination"]
    return Model(
        name=record["name"],
        model_id=record["model_id"],
        revision=record.get("revision", ""),
        adapter=record["adapter"],
        env=record.get("env"),
        access=record["access"],
        license=record["license"],
        gated=record["gated"],
        params_b=float(record["params_b"]) if "params_b" in record else None,
        output_script=record["output_script"],
        max_audio_s=float(record["max_audio_s"]),
        long_form=record["long_form"],
        no_hint_language=record["no_hint_language"],
        languages=MappingProxyType({code: Language(**record["languages"][code]) for code in LANGUAGES}),
        decoding=MappingProxyType(record.get("decoding", {})),
        contamination_flag=contamination["flag"],
        contamination_basis=contamination["basis"],
        caveats=tuple(record.get("caveats", ())),
        components=tuple(Component(**component) for component in record.get("components", ())),
        license_note=record.get("license_note", ""),
        provenance=MappingProxyType(record.get("provenance", {})),
        smoke=record.get("smoke"),
        results=tuple(MappingProxyType(result) for result in record.get("results", ())),
        api=_api(record["api"]) if "api" in record else None,
        domain_mismatch=record["domain_mismatch"]["basis"] if "domain_mismatch" in record else None,
    )


def _api(table: dict) -> Api:
    fields = {key: MappingProxyType(value) if isinstance(value, dict) else value for key, value in table.items()}
    fields["runs"] = tuple(MappingProxyType(run) for run in table.get("runs", ()))
    return Api(**fields)


def names() -> list[str]:
    return sorted(path.stem for path in MODELS_DIR.glob("*.toml"))


def load_all() -> list[Model]:
    return [load(name) for name in names()]


def selected() -> Model:
    """The model this process was started for. `python -m adapters run` sets the variable."""
    value = os.environ.get(MODEL_ENV)
    if not value:
        raise RegistryError([f"{MODEL_ENV} is not set. Start the adapter with: python -m adapters run MODEL ..."])
    return load(value)


def preload(engine: Callable[[], object]) -> None:
    """Load the model while the adapter module is imported, if a model is selected.

    `twasr run` imports the adapter before it touches the first clip. Loading then makes a broken
    setup fail before any prediction is written, and keeps the load time out of the clip timing.
    Importing the module with no model selected, as the tests do, loads nothing.
    """
    if os.environ.get(MODEL_ENV):
        engine()


_TOP = {
    "name": str,
    "model_id": str,
    "adapter": str,
    "access": str,
    "license": str,
    "gated": bool,
    "output_script": str,
    "max_audio_s": (int, float),
    "long_form": str,
    "no_hint_language": str,
    "languages": dict,
    "contamination": dict,
}
_OPTIONAL = {
    "license_note": str,
    "decoding": dict,
    "caveats": list,
    "components": list,
    "smoke": dict,
    "api": dict,
    "provenance": dict,
    "domain_mismatch": dict,
    "results": list,
}
_WEIGHTS = {"revision": str, "env": str, "params_b": (int, float)}
"""Required for open weights, which are pinned to a commit and run in a local environment.
Optional for `api` and `private` entries, which have neither."""
_API = {"vendor": str, "endpoint": str, "key_env": str, "price": dict, "data": dict}
"""Required for an `api` entry, in its `[api]` table."""
_API_RUN = {
    "date": str,
    "dataset": str,
    "clips": int,
    "passes": int,
    "served_model": str,
    "failed_clips": int,
    "s_per_clip": (int, float),
    "cost_usd": (int, float),
    "usd_per_audio_hour": (int, float),
}
"""One `[[api.runs]]` entry: a full run of every clip, `passes` times."""
_API_RUN_REPEATS = {"identical_share": (int, float), "max_range_points": (int, float)}
"""Required when a run has more than one pass: the share of clips with the same text in every pass, and the
largest spread of a language's error rate across the passes, in percentage points."""
_PRICE = {"usd_per_audio_hour": (int, float), "basis": str, "source": str}
_TOKEN_PRICE = {"usd_per_million_input_tokens": (int, float), "usd_per_million_output_tokens": (int, float)}
"""For a vendor that bills tokens rather than audio time."""
_DATA = {"training": str, "retention": str, "opt_out": str, "sources": list}
_SMOKE = {"date": str, "clips": int, "s_per_clip": (int, float), "rtfx": (int, float), "languages": dict}
_SMOKE_LOCAL = {"hardware": str, "peak_gpu_mem_mib": int, "load_s": (int, float)}
"""Required for open weights, which a smoke run measures on a local machine."""
_SMOKE_LANGUAGE = {"clips": int, "nonempty": int, "script": str, "verdict": str}
_RESULT = {
    "date": str,
    "dataset": str,
    "normaliser": str,
    "model_revision": str,
    "status": str,
    "complete": bool,
    "clips": int,
    "passes": int,
    "summary_sha256": str,
    "predictions_sha256": str,
    "note": str,
    "languages": dict,
}
"""One `[[results]]` record: the scores of one run, with everything needed to read them. `clips` counts
the clips the run was scored over, and `complete` says whether every one of them was answered."""
_RESULT_OPTIONAL = {"not_run": list}
"""The benchmark languages the run did not score. An experiment may cover one language only."""
_RESULT_REPEATS = {"recorded_pass": int}
"""Required when a run has more than one pass: which pass these scores come from."""
_RESULT_LANGUAGE = {
    "sent": str,
    "reference_type": str,
    "metric": str,
    "error_rate": (int, float),
    "ci95": list,
    "utterances": int,
}
"""Per language: the code the adapter sent, what the reference is, and the rate with its interval.
Error rates and intervals are percentages. `sent` is "" where the run let the model choose."""
_RESULT_LANGUAGE_OPTIONAL = {
    "chrf": (int, float),
    "script_fidelity": (int, float),
    "missing_predictions": int,
    "failed_predictions": int,
}
"""chrF and script fidelity are shares of 1, and only where the summary has a value. A prediction
count is written only when it is not zero, so a record with none is complete."""
_RESULT_LANGUAGE_REPEATS = {"error_rate_range": list}
"""Required when a run has more than one pass: the lowest and highest rate across its passes."""


def _typed(record: dict, rules: dict, where: str, required: bool = True) -> list[str]:
    problems = []
    for key, kind in rules.items():
        if key not in record:
            if required:
                problems.append(f"missing {where}'{key}'")
        elif not isinstance(record[key], kind) or (kind is not bool and isinstance(record[key], bool)):
            problems.append(f"{where}'{key}' has the wrong type, got {type(record[key]).__name__}")
    return problems


def _one_of(value: Any, allowed: tuple[str, ...], what: str) -> list[str]:
    return [] if value in allowed else [f"{what} must be one of {', '.join(allowed)}, got {value!r}"]


def _problems(record: dict, stem: str) -> list[str]:
    open_weights = record.get("access") == "open-weights"
    problems = _typed(record, _TOP, "") + _typed(record, _OPTIONAL, "", required=False)
    problems += _typed(record, _WEIGHTS, "", required=open_weights)
    problems += [f"unknown key '{key}'" for key in record if key not in {**_TOP, **_OPTIONAL, **_WEIGHTS}]
    if problems:
        return problems
    if record["name"] != stem or not NAME.fullmatch(stem):
        problems.append(f"'name' must be the file name, in lower-case words joined by hyphens, got {record['name']!r}")
    if open_weights and not REVISION.fullmatch(record["revision"]):
        problems.append("'revision' must be a full 40-character commit hash, not a branch or tag")
    problems += _one_of(record["access"], ACCESS, "'access'")
    problems += _one_of(record["output_script"], SCRIPTS, "'output_script'")
    if record["max_audio_s"] <= 0 or record.get("params_b", 1) <= 0:
        problems.append("'max_audio_s' and 'params_b' must be greater than 0")
    if not all(isinstance(caveat, str) for caveat in record.get("caveats", [])):
        problems.append("'caveats' must be a list of strings")

    languages = record["languages"]
    if sorted(languages) != sorted(LANGUAGES):
        problems.append(f"'languages' must have exactly {', '.join(LANGUAGES)}, got {', '.join(sorted(languages))}")
    for code, language in languages.items():
        where = f"languages.{code}."
        found = _typed(language, {"support": str, "model_language": str}, where)
        found += _typed(language, {"note": str}, where, required=False)
        found += [f"unknown key '{where}{key}'" for key in language if key not in ("support", "model_language", "note")]
        problems += found or _one_of(language["support"], SUPPORT, f"'{where}support'")

    contamination = record["contamination"]
    found = _typed(contamination, {"flag": str, "basis": str}, "contamination.")
    problems += found or _one_of(contamination["flag"], CONTAMINATION, "'contamination.flag'")

    for number, component in enumerate(record.get("components", []), start=1):
        where = f"components[{number}]."
        found = _typed(component, {"kind": str, "source": str, "revision": str, "purpose": str}, where)
        found = found or _one_of(component["kind"], COMPONENT_KINDS, f"'{where}kind'")
        if not found and not REVISION.fullmatch(component["revision"]):
            found = [f"'{where}revision' must be a full 40-character commit hash"]
        problems += found

    if "provenance" in record:
        problems += _provenance_problems(record["provenance"], open_weights)

    if "domain_mismatch" in record:
        mismatch = record["domain_mismatch"]
        found = _typed(mismatch, {"basis": str}, "domain_mismatch.")
        found += [f"unknown key 'domain_mismatch.{key}'" for key in mismatch if key != "basis"]
        if not found and not mismatch["basis"].strip():
            found.append("'domain_mismatch.basis' must say what the model was trained on")
        problems += found

    if (record["access"] == "api") != ("api" in record):
        problems.append('an [api] table is required for access = "api" and allowed only there')
    elif "api" in record:
        problems += _api_problems(record["api"])

    if "smoke" in record:
        smoke = record["smoke"]
        found = _typed(smoke, _SMOKE, "smoke.") + _typed(smoke, _SMOKE_LOCAL, "smoke.", required=open_weights)
        found += _typed(smoke, {"cost_usd": (int, float)}, "smoke.", required=False)
        for code, measured in ({} if found else smoke["languages"]).items():
            where = f"smoke.languages.{code}."
            inner = _one_of(code, LANGUAGES, f"'smoke.languages' key {code!r}")
            inner += _typed(measured, _SMOKE_LANGUAGE, where)
            found += inner or _one_of(measured["verdict"], VERDICTS, f"'{where}verdict'")
        problems += found

    if "results" in record:
        problems += _results_problems(record["results"], record, open_weights)
    return problems


def _results_problems(results: list, record: dict, open_weights: bool) -> list[str]:
    problems = []
    seen: set[tuple[str, str]] = set()
    for number, result in enumerate(results, start=1):
        where = f"results[{number}]."
        if not isinstance(result, dict):
            problems.append(f"'{where[:-1]}' must be a table")
            continue
        repeated = isinstance(result.get("passes"), int) and result["passes"] > 1
        found = _typed(result, _RESULT, where) + _typed(result, _RESULT_REPEATS, where, required=repeated)
        found += _typed(result, _RESULT_OPTIONAL, where, required=False)
        known = {**_RESULT, **_RESULT_OPTIONAL, **_RESULT_REPEATS}
        found += [f"unknown key '{where}{key}'" for key in result if key not in known]
        if found:
            problems += found
            continue
        problems += _one_of(result["status"], STATUS, f"'{where}status'")
        if not _calendar(result["date"], "%Y-%m-%d"):
            problems.append(f"'{where}date' must be a date like 2026-12-26, got {result['date']!r}")
        for key in ("summary_sha256", "predictions_sha256"):
            if not SHA256.fullmatch(result[key]):
                problems.append(f"'{where}{key}' must be a 64-character sha256 of the file the record was made from")
        problems += _revision_problems(result, where, record, open_weights)
        if result["clips"] < 1:
            problems.append(f"'{where}clips' must count the clips the run was scored over")
        if result["passes"] < 1:
            problems.append(f"'{where}passes' must be at least 1")
        elif repeated and not 1 <= result["recorded_pass"] <= result["passes"]:
            problems.append(f"'{where}recorded_pass' must name one of the {result['passes']} passes")
        key = (result["dataset"], result["status"])
        if key in seen:
            problems.append(f"'{where[:-1]}' repeats the {result['status']} result for dataset {result['dataset']}")
        seen.add(key)
        problems += _result_language_problems(result, where, repeated)
    return problems


def _revision_problems(result: dict, where: str, record: dict, open_weights: bool) -> list[str]:
    """The run must name the weights the entry pins, or, for a hosted model with none, the run's date."""
    revision = record.get("revision", "")
    if open_weights or revision:
        if result["model_revision"] != revision:
            return [f"'{where}model_revision' must be the revision the entry pins, {revision!r}"]
    elif not _calendar(result["model_revision"], "%Y-%m-%d"):
        return [f"'{where}model_revision' must be the date the run started, because the entry pins no snapshot"]
    return []


def _result_language_problems(result: dict, where: str, repeated: bool) -> list[str]:
    languages, not_run = result["languages"], result.get("not_run", [])
    if sorted([*languages, *not_run]) != sorted(LANGUAGES):
        return [
            f"'{where}languages' and 'not_run' together must cover exactly {', '.join(LANGUAGES)},"
            f" got {', '.join(sorted([*languages, *not_run])) or 'none'}"
        ]
    problems = []
    unanswered = 0
    for code, scores in languages.items():
        inner = f"{where}languages.{code}."
        found = _typed(scores, _RESULT_LANGUAGE, inner)
        found += _typed(scores, _RESULT_LANGUAGE_REPEATS, inner, required=repeated)
        found += _typed(scores, _RESULT_LANGUAGE_OPTIONAL, inner, required=False)
        known = {**_RESULT_LANGUAGE, **_RESULT_LANGUAGE_OPTIONAL, **_RESULT_LANGUAGE_REPEATS}
        found += [f"unknown key '{inner}{key}'" for key in scores if key not in known]
        if found:
            problems += found
            continue
        found += _one_of(scores["reference_type"], REFERENCE_TYPES, f"'{inner}reference_type'")
        found += _one_of(scores["metric"], METRICS, f"'{inner}metric'")
        if scores["utterances"] < 1:
            found.append(f"'{inner}utterances' must count the utterances the rate was measured on")
        found += _bracket(scores, "ci95", inner)
        if repeated:
            found += _bracket(scores, "error_rate_range", inner)
        for key in ("chrf", "script_fidelity"):
            if not 0 <= scores.get(key, 0) <= 1:
                found.append(f"'{inner}{key}' is a share of 1")
        unanswered += scores.get("missing_predictions", 0) + scores.get("failed_predictions", 0)
        problems += found
    if problems:
        return problems
    if result["complete"] != (not unanswered):
        problems.append(f"'{where}complete' must be false exactly when a clip of the run went unanswered")
    return problems


def _bracket(scores: dict, key: str, where: str) -> list[str]:
    """An interval or a range of error rates, which must be two percentages around the recorded one."""
    bracket = scores[key]
    numbers = all(isinstance(value, int | float) and not isinstance(value, bool) for value in bracket)
    if len(bracket) != 2 or not numbers:
        return [f"'{where}{key}' must be two percentages, lowest first"]
    if not bracket[0] <= scores["error_rate"] <= bracket[1]:
        return [f"'{where}{key}' must hold 'error_rate', got {bracket} around {scores['error_rate']}"]
    return []


def _api_problems(api: dict) -> list[str]:
    problems = _typed(api, _API, "api.") + _typed(api, {"runs": list}, "api.", required=False)
    problems += [f"unknown key 'api.{key}'" for key in api if key not in {**_API, "runs": list}]
    if problems:
        return problems
    for number, run in enumerate(api.get("runs", []), start=1):
        where = f"api.runs[{number}]."
        if not isinstance(run, dict):
            problems.append(f"'{where[:-1]}' must be a table")
            continue
        repeated = isinstance(run.get("passes"), int) and run["passes"] > 1
        problems += _typed(run, _API_RUN, where) + _typed(run, _API_RUN_REPEATS, where, required=repeated)
        problems += _typed(run, {"note": str}, where, required=False)
        known = {**_API_RUN, **_API_RUN_REPEATS, "note": str}
        problems += [f"unknown key '{where}{key}'" for key in run if key not in known]
    price, data = api["price"], api["data"]
    problems += _typed(price, _PRICE, "api.price.") + _typed(price, _TOKEN_PRICE, "api.price.", required=False)
    problems += [f"unknown key 'api.price.{key}'" for key in price if key not in {**_PRICE, **_TOKEN_PRICE}]
    problems += _typed(data, _DATA, "api.data.")
    problems += [f"unknown key 'api.data.{key}'" for key in data if key not in _DATA]
    if not problems and not all(isinstance(url, str) and url.startswith("https://") for url in data["sources"]):
        problems.append("'api.data.sources' must be a list of https URLs")
    return problems


UNKNOWN = "unknown"
_PROVENANCE = {"source_url": str, "released": str}
_PROVENANCE_OPTIONAL = {
    "released_source": str,
    "released_about": str,
    "released_about_basis": str,
    "paper_url": str,
    "code_url": str,
    "note": str,
}
_PROVENANCE_WEIGHTS = {
    "revision_date": str,
    "revision_source": str,
    "weight_files": list,
    "hub_created": str,
    "hub_created_source": str,
}
"""Required for open weights and allowed only there: the Hub's dates for the pinned snapshot, which
scripts/check_provenance.py reads and checks. A hosted model has no weights to date."""


def _provenance_problems(provenance: dict, open_weights: bool) -> list[str]:
    weights = _PROVENANCE_WEIGHTS if open_weights else {}
    problems = _typed(provenance, _PROVENANCE, "provenance.") + _typed(provenance, weights, "provenance.")
    problems += _typed(provenance, _PROVENANCE_OPTIONAL, "provenance.", required=False)
    known = {**_PROVENANCE, **_PROVENANCE_OPTIONAL, **weights}
    problems += [f"unknown key 'provenance.{key}'" for key in provenance if key not in known]
    if problems:
        return problems
    released = provenance["released"]
    if released == UNKNOWN:
        if "released_source" in provenance or not provenance.get("note"):
            problems.append("an unknown 'provenance.released' has no released_source, and a note says what was checked")
        about = provenance.get("released_about")
        if about is not None and not (_calendar(about, "%Y-%m") and provenance.get("released_about_basis")):
            problems.append("'provenance.released_about' is a month, YYYY-MM, with released_about_basis saying why")
    elif "released_about" in provenance or "released_about_basis" in provenance:
        problems.append("'provenance.released_about' is an estimate, only for an unknown 'provenance.released'")
    elif not _calendar(released, "%Y-%m-%d", "%Y-%m"):
        problems.append(f"'provenance.released' must be YYYY-MM-DD, YYYY-MM or {UNKNOWN!r}, got {released!r}")
    elif "released_source" not in provenance:
        problems.append("missing provenance.'released_source': the URL the release date was read from")
    for key in ("revision_date", "hub_created"):
        if key in provenance and not _calendar(provenance[key], "%Y-%m-%dT%H:%M:%SZ"):
            problems.append(f"'provenance.{key}' must be a UTC time like 2025-11-28T04:04:31Z")
    files = provenance.get("weight_files")
    if files is not None and not (files and all(isinstance(pattern, str) for pattern in files)):
        problems.append("'provenance.weight_files' must list the weight files the adapter loads")
    urls = [value for key, value in provenance.items() if key.endswith(("_url", "_source"))]
    if not all(url.startswith("https://") for url in urls):
        problems.append("every 'provenance' URL must be an https URL")
    return problems


def _calendar(value: str, *formats: str) -> bool:
    for form in formats:
        try:
            datetime.datetime.strptime(value, form)
        except ValueError:
            continue
        return True
    return False
