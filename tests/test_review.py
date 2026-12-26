import json

import pytest

from dataset.manifest import Manifest, Row, read_manifest, write_manifest
from dataset.registry import Language, ReferenceType
from dataset.review import (
    COLUMNS,
    Entry,
    Flag,
    Review,
    ReviewError,
    Status,
    load_review,
    main,
    status_fields,
    write_review,
)
from dataset.segments import Span, segment_id, text_sha256

HEADER = "\t".join(COLUMNS)
VIDEO = "abcDEF12345"
A, B, C = "abcDEF12345_0000000_0006000", "abcDEF12345_0006000_0012000", "abcDEF12345_0012000_0018000"
OTHER = "xyz_XYZ9876_0000000_0006000"  # a segment of another video


def entry(seg_id: str, flag: Flag = Flag.LANGUAGE_MISMATCH, review: Review = Review.AUTO, **evidence) -> Entry:
    return Entry(seg_id, Status(flag, review, "zh-TW" if flag is Flag.LANGUAGE_MISMATCH else None), evidence)


def test_written_review_reads_back_and_holds_only_ids_codes_and_numbers(tmp_path):
    path = tmp_path / "review.tsv"
    entries = [entry(B, Flag.REFERENCE_MISMATCH, ref_wer=0.462, model_wer=0.08), entry(A, verbatim_cov=0.9)]
    write_review(path, entries)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines == [
        HEADER,
        f"{A}\tauto\tlanguage_mismatch\tzh-TW\tverbatim_cov=0.9",
        f"{B}\tauto\treference_mismatch\t\tref_wer=0.462 model_wer=0.08",
    ]
    assert load_review(path) == {e.id: e for e in entries}


@pytest.mark.parametrize(("decision", "is_scored"), [("cleared", True), ("manual", False), ("auto", False)])
def test_the_owner_changes_one_word_on_one_line_to_clear_or_confirm_a_flag(tmp_path, decision, is_scored):
    path = tmp_path / "review.tsv"
    write_review(path, [entry(A, mandarin_cer=0.05), entry(B, mandarin_cer=0.07)])
    text = path.read_text(encoding="utf-8")
    edited = text.replace(f"{A}\tauto", f"{A}\t{decision}")
    assert sum(x != y for x, y in zip(text.splitlines(), edited.splitlines(), strict=True)) <= 1
    path.write_text(edited, encoding="utf-8")
    review = load_review(path)
    assert review[A].status.scored is is_scored
    assert review[B].status.scored is False
    assert review[A].evidence == {"mandarin_cer": 0.05}


@pytest.mark.parametrize(
    "line",
    [
        f"{A}\tauto\tsounds_odd\t\tx=1",
        f"{A}\tmaybe\tmarkup\t\tx=1",
        f"{A}\tauto\tmarkup\t\tnote=reference-says-something",
        f"{A}\tauto\tlanguage_mismatch\tMandarin\tx=1",
        f"{A}\tauto\tmarkup\t\tx=1\textra",
        f"{VIDEO}\tauto\treference_mismatch\t\t",
        f"{VIDEO}\tcleared\treference_mismatch\t\t",
    ],
    ids=[
        "unknown_flag",
        "unknown_review",
        "text_evidence",
        "bad_language",
        "extra_column",
        "auto_video",
        "cleared_video",
    ],
)
def test_malformed_review_row_is_rejected(tmp_path, line):
    path = tmp_path / "review.tsv"
    path.write_text(f"{HEADER}\n{line}\n", encoding="utf-8")
    with pytest.raises(ReviewError):
        load_review(path)


def test_two_rows_for_one_segment_are_rejected(tmp_path):
    path = tmp_path / "review.tsv"
    path.write_text(f"{HEADER}\n{A}\tauto\tmarkup\t\tx=1\n{A}\tcleared\tmarkup\t\tx=1\n", encoding="utf-8")
    with pytest.raises(ReviewError, match="second row"):
        load_review(path)


def test_unflagged_and_cleared_segments_are_scored_the_others_are_not():
    assert status_fields(None) == {"spoken_language": None, "scored": True, "flag": None, "review": None}
    cleared = Status(Flag.LANGUAGE_MISMATCH, Review.CLEARED, "zh-TW")
    assert status_fields(cleared) == {
        "spoken_language": "zh-TW",
        "scored": True,
        "flag": "language_mismatch",
        "review": "cleared",
    }
    assert status_fields(Status(Flag.MARKUP, Review.MANUAL))["scored"] is False


def manifest_rows(*seg_ids: str) -> tuple[Row, ...]:
    rows = []
    for seg_id in seg_ids:
        video, start, end = seg_id.rsplit("_", 2)
        span = Span(int(start), int(end))
        assert segment_id(video, span) == seg_id
        rows.append(Row(seg_id, video, span, Language.HAK_TW, ReferenceType.MANDARIN_RENDERING, text_sha256(seg_id)))
    return tuple(rows)


def test_sync_copies_review_statuses_into_the_manifest(tmp_path):
    write_manifest(tmp_path, Manifest("0.0.1", "2", {"abcDEF12345": "zh-TW"}, manifest_rows(A, B, C)))
    review = tmp_path / "review.tsv"
    write_review(review, [entry(A, mandarin_cer=0.05), entry(C, Flag.MARKUP, Review.MANUAL, timing=1)])
    assert main(["--review", str(review), "--manifest-dir", str(tmp_path)]) == 0
    rows = {r.id: r for r in read_manifest(tmp_path).rows}
    assert rows[A].status == Status(Flag.LANGUAGE_MISMATCH, Review.AUTO, "zh-TW")
    assert rows[B].status is None
    assert rows[C].status == Status(Flag.MARKUP, Review.MANUAL)
    lines = [json.loads(line) for line in (tmp_path / "segments.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(d["scored"], d["flag"]) for d in lines] == [
        (False, "language_mismatch"),
        (True, None),
        (False, "markup"),
    ]


def test_sync_refuses_a_review_row_for_a_segment_the_manifest_lacks(tmp_path):
    write_manifest(tmp_path, Manifest("0.0.1", "2", {"abcDEF12345": "zh-TW"}, manifest_rows(A)))
    review = tmp_path / "review.tsv"
    write_review(review, [entry(B, mandarin_cer=0.05)])
    before = (tmp_path / "segments.jsonl").read_text(encoding="utf-8")
    assert main(["--review", str(review), "--manifest-dir", str(tmp_path)]) == 1
    assert (tmp_path / "segments.jsonl").read_text(encoding="utf-8") == before


def sync(tmp_path, *extra: str) -> int:
    return main(["--review", str(tmp_path / "review.tsv"), "--manifest-dir", str(tmp_path / "manifest"), *extra])


def test_a_video_row_excludes_the_segments_of_that_video_that_have_no_row_of_their_own(tmp_path):
    tracks = {VIDEO: "zh-TW", "xyz_XYZ9876": "zh-TW"}
    write_manifest(tmp_path / "manifest", Manifest("0.0.1", "2", tracks, manifest_rows(A, B, C, OTHER)))
    review = tmp_path / "review.tsv"
    write_review(review, [entry(A, mandarin_cer=0.05), entry(C, Flag.MARKUP, Review.CLEARED, timing=1)])
    with review.open("a", encoding="utf-8") as f:
        f.write(f"{VIDEO}\tmanual\treference_mismatch\t\t\n")
    assert sync(tmp_path) == 0
    rows = {r.id: r for r in read_manifest(tmp_path / "manifest").rows}
    assert rows[A].status == Status(Flag.LANGUAGE_MISMATCH, Review.AUTO, "zh-TW")
    assert rows[B].status == Status(Flag.REFERENCE_MISMATCH, Review.MANUAL)
    assert rows[C].status == Status(Flag.MARKUP, Review.CLEARED)
    assert rows[OTHER].status is None


def test_sync_refuses_a_video_row_for_a_video_the_manifest_lacks(tmp_path):
    write_manifest(tmp_path / "manifest", Manifest("0.0.1", "2", {VIDEO: "zh-TW"}, manifest_rows(A)))
    (tmp_path / "review.tsv").write_text(f"{HEADER}\nxyz_XYZ9876\tmanual\treference_mismatch\t\t\n", encoding="utf-8")
    assert sync(tmp_path) == 1
    assert read_manifest(tmp_path / "manifest").rows[0].status is None


def record(seg_id: str) -> dict:
    """A metadata record as the build writes it, with the status fields of an unflagged segment."""
    return {
        "id": seg_id,
        "file_name": f"audio/{seg_id}.flac",
        "language": "hak-TW",
        "reference_type": "mandarin_rendering",
        **status_fields(None),
        "duration": 6.0,
        "source_video_id": seg_id.rsplit("_", 2)[0],
    }


def write_metadata(path, *records: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")


def read_metadata(path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_sync_with_data_dir_rewrites_only_the_status_fields_of_the_metadata(tmp_path):
    write_manifest(tmp_path / "manifest", Manifest("0.0.1", "2", {VIDEO: "zh-TW"}, manifest_rows(A, B, C)))
    write_review(tmp_path / "review.tsv", [entry(A, mandarin_cer=0.05)])
    metadata = tmp_path / "data" / "hak-TW" / "metadata.jsonl"
    write_metadata(metadata, record(A), record(B))  # a partial build: no record for C
    audio = tmp_path / "data" / "hak-TW" / "audio" / f"{A}.flac"
    audio.parent.mkdir()
    audio.write_bytes(b"fLaC")
    assert sync(tmp_path, "--data-dir", str(tmp_path / "data")) == 0
    expected = [
        record(A) | {"spoken_language": "zh-TW", "scored": False, "flag": "language_mismatch", "review": "auto"}
    ]
    assert [list(r.items()) for r in read_metadata(metadata)] == [list(r.items()) for r in [*expected, record(B)]]
    assert audio.read_bytes() == b"fLaC"

    before = metadata.stat()
    assert sync(tmp_path, "--data-dir", str(tmp_path / "data")) == 0
    after = metadata.stat()
    assert (after.st_ino, after.st_mtime_ns) == (before.st_ino, before.st_mtime_ns)


def test_sync_with_data_dir_refuses_a_record_the_manifest_lacks_and_writes_nothing(tmp_path, capsys):
    write_manifest(tmp_path / "manifest", Manifest("0.0.1", "2", {VIDEO: "zh-TW"}, manifest_rows(A)))
    write_review(tmp_path / "review.tsv", [entry(A, mandarin_cer=0.05)])
    metadata = tmp_path / "data" / "hak-TW" / "metadata.jsonl"
    write_metadata(metadata, record(A), record(B))
    manifest_before = (tmp_path / "manifest" / "segments.jsonl").read_text(encoding="utf-8")
    metadata_before = metadata.read_text(encoding="utf-8")
    assert sync(tmp_path, "--data-dir", str(tmp_path / "data")) == 1
    assert B in capsys.readouterr().err
    assert (tmp_path / "manifest" / "segments.jsonl").read_text(encoding="utf-8") == manifest_before
    assert metadata.read_text(encoding="utf-8") == metadata_before
