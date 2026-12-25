"""twasr manifest and twasr check-data, on dataset folders of synthetic text and audio headers."""

import hashlib
import json
from pathlib import Path

import pytest
from conftest import write_tone

from twasr.cli import main
from twasr.contract import read_manifest
from twasr.data import shipped

SECRET = "機密字幕"


def flac(rate: int = 16000, channels: int = 1) -> bytes:
    """A FLAC stream header and nothing else: enough for twasr to read the format."""
    streaminfo = (rate << 44 | (channels - 1) << 41 | 15 << 36 | rate).to_bytes(8, "big")
    return b"fLaC" + bytes([0x80, 0, 0, 34]) + bytes(10) + streaminfo + bytes(16)


def write_data(root: Path, texts: dict[str, str], language: str = "zh-TW", **extra) -> Path:
    """One clip per id, its duration growing with its number, and a FLAC header for audio."""
    (root / language / "audio").mkdir(parents=True, exist_ok=True)
    records = []
    for number, (clip_id, text) in enumerate(texts.items()):
        (root / language / "audio" / f"{clip_id}.flac").write_bytes(flac())
        record = {
            "id": clip_id,
            "file_name": f"audio/{clip_id}.flac",
            "text": text,
            "language": language,
            "reference_type": "mandarin_rendering" if language in ("nan-TW", "hak-TW") else "verbatim",
            "source_video_id": "vid",
            "duration": 5.0 + number,
            **extra,
        }
        records.append(record)
    with (root / language / "metadata.jsonl").open("a", encoding="utf-8") as file:
        file.write("".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records))
    return root


def manifest(*args) -> int:
    return main(["manifest", *map(str, args)])


def test_manifest_lists_every_clip_with_its_audio_format_and_no_reference_text(tmp_path, capsys):
    data = write_data(tmp_path / "data", {f"z{n}": SECRET for n in range(10)})
    write_data(data, {f"e{n}": "secret caption" for n in range(10)}, language="en")
    out = tmp_path / "runs" / "manifest.jsonl"
    assert manifest(data, "-o", out) == 1  # nan-TW and hak-TW are not there
    assert "nan-TW/metadata.jsonl: not found" in capsys.readouterr().err
    assert manifest(data, "-o", out, "--language", "en", "--language", "zh-TW") == 0
    entries = read_manifest(out)
    assert len(entries) == 20
    assert entries["e2"].audio == str((data / "en" / "audio" / "e2.flac").resolve())
    assert (entries["e2"].language, entries["e2"].sampling_rate, entries["e2"].duration) == ("en", 16000, 7.0)
    text = out.read_text(encoding="utf-8")
    assert SECRET not in text and "secret caption" not in text
    assert "20 clips (zh-TW 10, en 10)" in capsys.readouterr().out


def test_manifest_takes_a_sample_spread_over_clip_lengths_and_one_language(tmp_path):
    data = write_data(tmp_path / "data", {f"z{n}": SECRET for n in range(10)})
    write_data(data, {f"e{n}": "secret caption" for n in range(10)}, language="en")
    out = tmp_path / "smoke.jsonl"
    assert manifest(data, "-o", out, "--language", "zh-TW", "--language", "en", "--per-language", 2) == 0
    assert [entry.duration for entry in read_manifest(out).values()] == [7.0, 12.0, 7.0, 12.0]
    assert manifest(data, "-o", out, "--language", "en", "--per-language", 2) == 0
    assert list(read_manifest(out)) == ["e2", "e7"]


def test_manifest_reads_the_sample_rate_from_the_audio(tmp_path):
    data = write_data(tmp_path / "data", {"z0": SECRET}, file_name="audio/z0.wav")
    write_tone(data / "zh-TW" / "audio" / "z0.wav", 440.0, rate=22050)
    out = tmp_path / "manifest.jsonl"
    assert manifest(data, "-o", out) == 1  # the other three languages are not there
    assert manifest(data, "-o", out, "--language", "zh-TW") == 0
    assert read_manifest(out)["z0"].sampling_rate == 22050


@pytest.mark.parametrize(
    ("damage", "expected"),
    [
        (lambda data: (data / "zh-TW" / "audio" / "z1.flac").unlink(), "z1.flac: not found"),
        (lambda data: (data / "zh-TW" / "audio" / "z1.flac").write_bytes(b"ID3"), "z1.flac: not FLAC or WAV"),
    ],
)
def test_manifest_refuses_a_clip_it_cannot_describe_and_writes_nothing(tmp_path, capsys, damage, expected):
    data = write_data(tmp_path / "data", {"z0": SECRET, "z1": SECRET})
    damage(data)
    out = tmp_path / "manifest.jsonl"
    assert manifest(data, "-o", out, "--language", "zh-TW") == 1
    assert expected in capsys.readouterr().err
    assert not out.exists()


def write_rebuild_manifest(root: Path, texts: dict[str, str], language: str = "zh-TW") -> Path:
    folder = root / "rebuild_manifest"
    folder.mkdir(parents=True)
    params = {"dataset_version": "9.9.9", "audio": {"sample_rate": 16000, "channels": 1, "codec": "flac"}}
    (folder / "params.json").write_text(json.dumps(params), encoding="utf-8")
    rows = [
        {
            "id": clip_id,
            "language": language,
            "reference_type": "verbatim",
            "scored": True,
            "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
        }
        for clip_id, text in texts.items()
    ]
    (folder / "segments.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return folder


PUBLISHED = {"a": "今天天氣很好", "b": "明天會下雨"}


def check_data(data: Path, rebuild_manifest: Path) -> int:
    return main(["check-data", str(data), "--rebuild-manifest", str(rebuild_manifest)])


def test_check_data_passes_an_exact_copy(tmp_path, capsys):
    published = write_rebuild_manifest(tmp_path, PUBLISHED)
    assert check_data(write_data(tmp_path / "data", PUBLISHED), published) == 0
    out = capsys.readouterr().out
    assert "dataset version 9.9.9" in out and "Every segment matches" in out
    assert "zh-TW          2       2        0  none" in out


def test_check_data_reports_a_smaller_rebuild_as_missing_only(tmp_path, capsys):
    published = write_rebuild_manifest(tmp_path, PUBLISHED)
    assert check_data(write_data(tmp_path / "data", {"a": PUBLISHED["a"]}), published) == 1
    captured = capsys.readouterr()
    assert "some are missing" in captured.out and "missing: b" in captured.err


@pytest.mark.parametrize(
    ("copy", "extra", "damage", "expected"),
    [
        ({"a": PUBLISHED["a"], "b": "明天不會下雨"}, {}, None, "reference differs: b"),
        ({**PUBLISHED, "c": "多出來的"}, {}, None, "extra: c"),
        (PUBLISHED, {"scored": False}, None, "status differs: a, b"),
        (PUBLISHED, {}, lambda data: (data / "zh-TW" / "audio" / "b.flac").unlink(), "no audio: b"),
        (
            PUBLISHED,
            {},
            lambda data: (data / "zh-TW" / "audio" / "b.flac").write_bytes(flac(rate=44100, channels=2)),
            "audio format differs: b",
        ),
    ],
)
def test_check_data_rejects_a_copy_that_is_not_the_benchmark_without_printing_text(
    tmp_path, capsys, copy, extra, damage, expected
):
    published = write_rebuild_manifest(tmp_path, PUBLISHED)
    data = write_data(tmp_path / "data", copy, **extra)
    if damage:
        damage(data)
    assert check_data(data, published) == 2
    captured = capsys.readouterr()
    assert "NOT the benchmark's data" in captured.out
    assert expected in captured.err
    for text in [*copy.values(), *PUBLISHED.values()]:
        assert text not in captured.out + captured.err


def test_check_data_counts_an_unreadable_line_as_not_the_benchmark(tmp_path, capsys):
    published = write_rebuild_manifest(tmp_path, PUBLISHED)
    data = write_data(tmp_path / "data", PUBLISHED)
    with (data / "zh-TW" / "metadata.jsonl").open("a", encoding="utf-8") as file:
        file.write('{"id": "c", "text": "半行\n')
    assert check_data(data, published) == 2
    assert "unreadable:" in capsys.readouterr().err


def test_the_repository_folders_twasr_reads_are_found_in_a_checkout():
    assert (shipped("dataset/rebuild_manifest") / "segments.jsonl").is_file()
    assert any(shipped("adapters/models").glob("*.toml"))
    assert shipped("no/such/folder") is None
