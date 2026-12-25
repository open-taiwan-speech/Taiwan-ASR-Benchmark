import pytest

from dataset import build


@pytest.mark.skipif(build.fcntl is None, reason="no flock on this platform")
def test_second_build_on_the_same_data_directory_stops(tmp_path):
    held = build._lock(tmp_path)
    with pytest.raises(SystemExit, match="another build"):
        build._lock(tmp_path)
    held.close()
    build._lock(tmp_path).close()
