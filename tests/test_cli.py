import subprocess
import sys

from twasr import __version__


def test_version_flag_prints_package_version():
    result = subprocess.run([sys.executable, "-m", "twasr.cli", "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout.strip() == f"twasr {__version__}"
