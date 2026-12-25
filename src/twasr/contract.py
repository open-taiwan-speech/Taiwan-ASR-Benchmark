"""Read, write and validate the three files exchanged between the benchmark and an engine.

The JSON Schema files in `twasr/schemas/` own every field name, type and bound. This module checks
records against them, then hands out frozen dataclasses that the rest of the code trusts.
"""

import json
import math
import os
from collections.abc import Container, Iterable
from dataclasses import asdict, dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

SCHEMA_DIR = Path(__file__).with_name("schemas")


@cache
def schema(name: str) -> dict[str, Any]:
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


ACCESS: tuple[str, ...] = tuple(schema("run")["properties"]["access"]["enum"])
LANGUAGES: tuple[str, ...] = tuple(schema("manifest")["properties"]["language"]["enum"])


class ContractError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class ManifestEntry:
    id: str
    audio: str
    language: str
    sampling_rate: int
    duration: float


@dataclass(frozen=True)
class Prediction:
    id: str
    text: str
    error: str | None = None
    latency_s: float | None = None


@dataclass(frozen=True)
class Timing:
    clips: int
    audio_s: float
    wall_s: float


@dataclass(frozen=True)
class RunInfo:
    engine: str
    model_id: str
    model_revision: str
    access: str
    uses_language_hint: bool
    language_map: dict[str, str] | None = None  # None: each clip's own language tag, when there is a hint
    decoding: dict[str, Any] = field(default_factory=dict)
    dataset_revision: str | None = None
    hardware: str | None = None
    date: str | None = None
    notes: str | None = None
    timing: Timing | None = None

    def language_for(self, language: str) -> str:
        """What the engine is given as the language of a clip in `language`. "" gives it none."""
        if not self.uses_language_hint:
            return ""
        return self.language_map[language] if self.language_map else language


Manifest = dict[str, ManifestEntry]
Predictions = dict[str, Prediction]


@dataclass(frozen=True)
class Hypotheses:
    texts: dict[str, str]
    missing: list[str]
    failed: list[str]


def hypotheses(manifest: Manifest, predictions: Predictions) -> Hypotheses:
    """Join predictions onto the manifest. A missing or failed id becomes an empty hypothesis."""
    texts: dict[str, str] = {}
    missing: list[str] = []
    failed: list[str] = []
    for clip_id in manifest:
        prediction = predictions.get(clip_id)
        texts[clip_id] = ""
        if prediction is None:
            missing.append(clip_id)
        elif prediction.error is not None:
            failed.append(clip_id)
        else:
            texts[clip_id] = prediction.text
    return Hypotheses(texts, missing, failed)


def read_manifest(path: str | os.PathLike[str]) -> Manifest:
    path = Path(path)
    records, problems = read_jsonl(path, "manifest")
    entries, duplicates = _by_id(path, records, ManifestEntry)
    problems += duplicates
    problems += [
        f"{path}:{line}: field 'audio' must be an absolute path, got {entry.audio!r}"
        for line, entry in entries.values()
        if not os.path.isabs(entry.audio)
    ]
    if not records and not problems:
        problems.append(f"{path}: no clips")
    if problems:
        raise ContractError(problems)
    return {clip_id: entry for clip_id, (_, entry) in entries.items()}


def read_predictions(path: str | os.PathLike[str], manifest: Container[str] | None = None) -> Predictions:
    """Read predictions.jsonl. With a manifest, every id must be in it; without one, the caller checks ids."""
    path = Path(path)
    records, problems = read_jsonl(path, "predictions")
    predictions, duplicates = _by_id(path, records, Prediction)
    problems += duplicates
    if manifest is not None:
        problems += [
            f"{path}:{line}: id {clip_id!r} is not in the manifest"
            for clip_id, (line, _) in predictions.items()
            if clip_id not in manifest
        ]
    if problems:
        raise ContractError(problems)
    return {clip_id: prediction for clip_id, (_, prediction) in predictions.items()}


def read_run(path: str | os.PathLike[str]) -> RunInfo:
    path = Path(path)
    try:
        record = json.loads(read_bytes(path).decode("utf-8"))
    except UnicodeDecodeError:
        raise ContractError([f"{path}: not valid UTF-8"]) from None
    except json.JSONDecodeError as exc:
        raise ContractError([f"{path}: not valid JSON ({exc.msg}, line {exc.lineno} column {exc.colno})"]) from None
    problems = _problems(record, schema("run"))
    if problems:
        raise ContractError([f"{path}: {problem}" for problem in problems])
    timing = record.get("timing")
    return RunInfo(**{**record, "timing": Timing(**timing) if timing else None})


def write_manifest(path: str | os.PathLike[str], entries: Iterable[ManifestEntry]) -> None:
    write_atomic(Path(path), "".join(_jsonl_line(entry) for entry in entries))


def write_predictions(path: str | os.PathLike[str], predictions: Iterable[Prediction]) -> None:
    write_atomic(Path(path), "".join(_jsonl_line(prediction) for prediction in predictions))


def append_prediction(path: str | os.PathLike[str], prediction: Prediction) -> None:
    with open(path, "a", encoding="utf-8") as file:
        file.write(_jsonl_line(prediction))


def write_run(path: str | os.PathLike[str], info: RunInfo) -> None:
    write_atomic(Path(path), json.dumps(_record(info), ensure_ascii=False, indent=2) + "\n")


def _record(item: Any) -> dict[str, Any]:
    return {key: value for key, value in asdict(item).items() if value is not None}


def _jsonl_line(item: Any) -> str:
    return json.dumps(_record(item), ensure_ascii=False) + "\n"


def write_atomic(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        raise ContractError([f"{path}: file not found"]) from None
    except OSError as exc:
        raise ContractError([f"{path}: cannot read ({exc.strerror})"]) from None


def read_jsonl(path: Path, schema_name: str) -> tuple[list[tuple[int, dict[str, Any]]], list[str]]:
    """Records that pass the schema, with their line numbers, and a problem per line that does not."""
    lines = read_bytes(path).split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    records: list[tuple[int, dict[str, Any]]] = []
    problems: list[str] = []
    for number, raw in enumerate(lines, start=1):
        try:
            record = json.loads(raw.decode("utf-8"))
        except UnicodeDecodeError:
            problems.append(f"{path}:{number}: not valid UTF-8")
            continue
        except json.JSONDecodeError as exc:
            problems.append(f"{path}:{number}: not valid JSON ({exc.msg}, column {exc.colno})")
            continue
        found = _problems(record, schema(schema_name))
        problems += [f"{path}:{number}: {problem}" for problem in found]
        if not found:
            records.append((number, record))
    return records, problems


def _by_id(
    path: Path, records: list[tuple[int, dict[str, Any]]], kind: type
) -> tuple[dict[str, tuple[int, Any]], list[str]]:
    items: dict[str, tuple[int, Any]] = {}
    problems: list[str] = []
    for number, record in records:
        item = kind(**record)
        if item.id in items:
            problems.append(f"{path}:{number}: duplicate id {item.id!r}, first seen on line {items[item.id][0]}")
        else:
            items[item.id] = (number, item)
    return items, problems


SUPPORTED_KEYWORDS = frozenset(
    {
        "type",
        "enum",
        "minLength",
        "minimum",
        "exclusiveMinimum",
        "required",
        "properties",
        "additionalProperties",
        "items",
        "minItems",
        "maxItems",
    }
)


def check(value: Any, schema_name: str) -> list[str]:
    """Problems with one JSON value against `twasr/schemas/<schema_name>.schema.json`; empty when it fits."""
    return _problems(value, schema(schema_name))


def _json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


def _problems(value: Any, rule: dict[str, Any], path: str = "") -> list[str]:
    """Check one JSON value against a schema that uses only SUPPORTED_KEYWORDS."""
    subject = f"field '{path}'" if path else "the record"
    actual = _json_type(value)
    if "type" in rule:
        allowed = [rule["type"]] if isinstance(rule["type"], str) else rule["type"]
        if actual not in allowed and not (actual == "integer" and "number" in allowed):
            return [f"{subject} must be {' or '.join(allowed)}, got {actual}"]
    if "enum" in rule and value not in rule["enum"]:
        return [f"{subject} must be one of {', '.join(rule['enum'])}, got {json.dumps(value, ensure_ascii=False)}"]
    if actual == "string" and len(value) < rule.get("minLength", 0):
        return [f"{subject} must not be empty"]
    if actual in ("integer", "number"):
        if not math.isfinite(value):
            return [f"{subject} must be a finite number"]
        if "minimum" in rule and value < rule["minimum"]:
            return [f"{subject} must be at least {rule['minimum']}, got {value}"]
        if "exclusiveMinimum" in rule and value <= rule["exclusiveMinimum"]:
            return [f"{subject} must be greater than {rule['exclusiveMinimum']}, got {value}"]
    if actual == "array":
        if not rule.get("minItems", 0) <= len(value) <= rule.get("maxItems", len(value)):
            return [f"{subject} has {len(value)} items, outside {rule.get('minItems', 0)}..{rule.get('maxItems')}"]
        return [
            problem
            for i, item in enumerate(value)
            for problem in _problems(item, rule.get("items", {}), f"{path}[{i}]")
        ]
    if actual != "object":
        return []
    properties = rule.get("properties", {})
    extra = rule.get("additionalProperties", True)
    prefix = f"{path}." if path else ""
    problems = [f"missing field '{prefix}{key}'" for key in rule.get("required", []) if key not in value]
    if extra is False:
        problems += [f"unknown field '{prefix}{key}'" for key in value if key not in properties]
    for key, item in value.items():
        if key in properties:
            problems += _problems(item, properties[key], prefix + key)
        elif isinstance(extra, dict):
            problems += _problems(item, extra, prefix + key)
    return problems
