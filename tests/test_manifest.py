# Every cue text in this file is invented for the tests. Never paste real caption lines here.
import json
import re

from dataset.captions import CLEANING_VERSION
from dataset.manifest import MANIFEST_DIR, ROW_KEYS, Manifest, Row, check_compatible, compare, read_manifest
from dataset.manifest import write_manifest as write
from dataset.registry import Language, ReferenceType, load_registry
from dataset.segments import Span, segment_id, text_sha256

HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
SECRET = "這句參考答案不能出現在清單裡"


def row(start_ms: int, end_ms: int, text: str = SECRET) -> Row:
    span = Span(start_ms, end_ms)
    return Row(
        segment_id("abcDEF12345", span), "abcDEF12345", span, Language.ZH_TW, ReferenceType.VERBATIM, text_sha256(text)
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
    assert check_compatible(manifest, registry.version, {v: s.subtitle_track for v, s in by_video.items()}) == []
    assert set(manifest.subtitle_tracks) == set(by_video)
    for r in manifest.rows:
        source = by_video[r.video_id]
        assert (r.language, r.reference_type) == (source.language, source.reference_type)
        assert r.id == segment_id(r.video_id, r.span)
        assert 5000 <= r.span.end_ms - r.span.start_ms <= 30_000


def test_manifest_from_other_code_or_registry_is_refused():
    manifest = Manifest("0.0.1", "0", {"abcDEF12345": "zh", "zzzZZZ00000": "en"}, (row(0, 6000),))
    problems = check_compatible(manifest, "0.0.2", {"abcDEF12345": "zh-TW"})
    assert len(problems) == 4  # cleaning version, dataset version, unknown video, changed track
    fits = Manifest("0.0.1", CLEANING_VERSION, {"abcDEF12345": "zh"}, ())
    assert check_compatible(fits, "0.0.1", {"abcDEF12345": "zh"}) == []
