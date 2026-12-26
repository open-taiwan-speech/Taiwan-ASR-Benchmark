import pytest

from dataset import build
from dataset.captions import CLEANING_VERSION
from dataset.manifest import Manifest
from dataset.registry import parse_registry

WITHDRAWN = """\
version: "0.0.1"
sources:
  - video_id: abcDEF12345
    url: https://www.youtube.com/watch?v=abcDEF12345
    language: en
    reference_type: verbatim
    subtitle_track: en
    channel: Example Channel
    programme: Example Programme
    genre: talk
    publish_date: 2026-01-02
    rights_holder: Example Broadcaster
    license: YouTube Standard License, all rights reserved
    withdrawn: 2026-12-20
"""


@pytest.mark.skipif(build.fcntl is None, reason="no flock on this platform")
def test_second_build_on_the_same_data_directory_stops(tmp_path):
    held = build._lock(tmp_path)
    with pytest.raises(SystemExit, match="another build"):
        build._lock(tmp_path)
    held.close()
    build._lock(tmp_path).close()


def test_verify_refuses_a_manifest_that_lists_a_withdrawn_video(tmp_path, capsys):
    reg = parse_registry(WITHDRAWN)
    manifest = Manifest("0.0.1", CLEANING_VERSION, {"abcDEF12345": "en"}, ())
    assert build.verify(reg, manifest, tmp_path, jobs=1) == 2
    assert "abcDEF12345" in capsys.readouterr().err
