# Every cue text in this file is invented for the tests. Never paste real caption lines here.
import json
import re

import pytest

from dataset.captions import CLEANING_VERSION, Timing
from dataset.manifest import MANIFEST_DIR, ROW_KEYS, Manifest, Row, check_compatible, compare, read_manifest
from dataset.manifest import write_manifest as write
from dataset.registry import Language, ReferenceType, load_registry, parse_registry
from dataset.review import Flag, Review, Status, load_review, status_for
from dataset.segments import Span, segment_id, text_sha256

HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
SECRET = "這句參考答案不能出現在清單裡"


def row(start_ms: int, end_ms: int, text: str = SECRET, status: Status | None = None) -> Row:
    span = Span(start_ms, end_ms)
    return Row(
        segment_id("abcDEF12345", span),
        "abcDEF12345",
        span,
        Language.ZH_TW,
        ReferenceType.VERBATIM,
        text_sha256(text),
        status,
    )


def test_written_manifest_holds_hashes_and_never_text(tmp_path):
    write(tmp_path, Manifest("0.0.1", "1", {"abcDEF12345": "zh"}, (row(5000, 20_000), row(0, 5000, "另一句"))))
    lines = (tmp_path / "segments.jsonl").read_text(encoding="utf-8").splitlines()
    assert [tuple(json.loads(line)) for line in lines] == [ROW_KEYS, ROW_KEYS]
    for path in tmp_path.iterdir():
        content = path.read_text(encoding="utf-8")
        assert SECRET not in content and not HAN.search(content), path.name
    back = read_manifest(tmp_path)
    assert [r.id for r in back.rows] == ["abcDEF12345_0000000_0005000", "abcDEF12345_0005000_0020000"]
    assert back.rows[1] == row(5000, 20_000)
    assert back.subtitle_tracks == {"abcDEF12345": "zh"}


def test_review_status_survives_the_manifest_and_a_contradiction_is_refused(tmp_path):
    flagged = row(0, 6000, status=Status(Flag.LANGUAGE_MISMATCH, Review.AUTO, "nan-TW"))
    write(tmp_path, Manifest("0.0.1", "2", {"abcDEF12345": "zh"}, (flagged, row(6000, 12_000))))
    back = read_manifest(tmp_path)
    assert back.rows == (flagged, row(6000, 12_000))
    lines = (tmp_path / "segments.jsonl").read_text(encoding="utf-8").splitlines()
    d = json.loads(lines[0])
    assert (d["language"], d["spoken_language"], d["scored"], d["flag"], d["review"]) == (
        "zh-TW",
        "nan-TW",
        False,
        "language_mismatch",
        "auto",
    )
    (tmp_path / "segments.jsonl").write_text(json.dumps(d | {"scored": True}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="inconsistent"):
        read_manifest(tmp_path)


def test_compare_reports_matches_mismatches_and_missing_segments():
    a, b, c = row(0, 6000, "甲"), row(6000, 12_000, "乙"), row(12_000, 18_000, "丙")
    verdict = compare([a, b, c], {a.id: a.text_sha256, b.id: text_sha256("乙!")})
    assert (verdict.matched, verdict.mismatched, verdict.missing) == ((a.id,), (b.id,), (c.id,))
    assert not verdict.ok
    assert compare([a], {a.id: a.text_sha256}).ok


def test_committed_manifest_contains_no_subtitle_text():
    for path in MANIFEST_DIR.iterdir():
        content = path.read_text(encoding="utf-8")
        assert not HAN.search(content), f"{path.name} contains Han characters"
    for line in (MANIFEST_DIR / "segments.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        assert tuple(d) == ROW_KEYS
        assert re.fullmatch(r"[0-9a-f]{64}", d["text_sha256"])


def test_committed_manifest_matches_the_registry():
    registry = load_registry()
    manifest = read_manifest()
    by_video = {s.video_id: s for s in registry.sources}
    assert check_compatible(manifest, registry) == []
    assert set(manifest.subtitle_tracks) == set(by_video)
    for r in manifest.rows:
        source = by_video[r.video_id]
        assert (r.language, r.reference_type) == (source.language, source.reference_type)
        assert r.id == segment_id(r.video_id, r.span)
        assert 5000 <= r.span.end_ms - r.span.start_ms <= 30_000


def test_committed_manifest_carries_the_statuses_of_review_tsv():
    review = load_review()
    rows = {r.id: r for r in read_manifest().rows}
    known = set(rows) | {r.video_id for r in rows.values()}
    assert set(review) <= known, "review.tsv names segments or videos the manifest lacks"
    stale = [i for i, r in rows.items() if r.status != status_for(review, i, r.video_id)]
    assert not stale, f"run `uv run python -m dataset.review` to copy review.tsv into the manifest: {stale[:5]}"


# Whole episodes the owner left out of scoring, with the date of the decision. dataset/README.md gives the reason.
OWNER_EXCLUDED = {"E_cGvcUsyaI": 20261226}  # Sustainable Footprints: captions rewritten, not verbatim


def test_every_segment_of_an_episode_the_owner_excluded_has_a_manual_row():
    review = load_review()
    for video, decided in OWNER_EXCLUDED.items():
        ids = [r.id for r in read_manifest().rows if r.video_id == video]
        assert ids, f"{video} has no segments"
        wrong = [i for i in ids if i not in review or review[i].status.review != Review.MANUAL]
        assert not wrong, f"{video}: segments without the owner's manual row: {wrong[:5]}"
        assert {review[i].evidence.get("decided") for i in ids} == {decided}


def registry(version: str, track: str, timing: str = ""):
    return parse_registry(f'''version: "{version}"
sources:
  - video_id: abcDEF12345
    url: https://www.youtube.com/watch?v=abcDEF12345
    language: zh-TW
    reference_type: verbatim
    subtitle_track: {track}
    channel: Example Channel
    programme: Example Programme
    genre: news
    publish_date: 2026-01-02
    rights_holder: Example Broadcaster
    license: YouTube Standard License, all rights reserved
{timing}''')


def test_manifest_from_other_code_or_registry_is_refused():
    manifest = Manifest("0.0.1", "0", {"abcDEF12345": "zh", "zzzZZZ00000": "en"}, (row(0, 6000),))
    problems = check_compatible(manifest, registry("0.0.2", "zh-TW"))
    assert len(problems) == 4  # cleaning version, dataset version, unknown video, changed track
    fits = Manifest("0.0.1", CLEANING_VERSION, {"abcDEF12345": "zh"}, ())
    assert check_compatible(fits, registry("0.0.1", "zh")) == []


def test_a_manifest_cut_with_other_caption_timing_is_refused_and_the_timing_round_trips(tmp_path):
    corrected = registry("0.0.1", "zh", "    caption_timing: {offset_ms: 900}\n")
    old = Manifest("0.0.1", CLEANING_VERSION, {"abcDEF12345": "zh"}, ())
    assert check_compatible(old, corrected) == [
        "abcDEF12345: manifest cut with caption timing Timing(offset_ms=0, drift_ms_per_min=0),"
        " registry has Timing(offset_ms=900, drift_ms_per_min=0)"
    ]
    write(tmp_path, Manifest("0.0.1", CLEANING_VERSION, {"abcDEF12345": "zh"}, (), {"abcDEF12345": Timing(900)}))
    assert check_compatible(read_manifest(tmp_path), corrected) == []
    params = json.loads((tmp_path / "params.json").read_text(encoding="utf-8"))
    assert params["videos"]["abcDEF12345"]["caption_timing"] == {"offset_ms": 900, "drift_ms_per_min": 0}
