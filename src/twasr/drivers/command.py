import re
import shlex
import subprocess

from twasr.drivers import DriverError, Transcribe

_PLACEHOLDER = re.compile(r"\{(audio|language)\}")


def from_template(template: str) -> Transcribe:
    """Run a shell command once per clip. `{audio}` and `{language}` are replaced with quoted values."""
    if "{audio}" not in template:
        raise DriverError("--cmd template must contain {audio}")

    def transcribe(audio_path: str, language: str) -> str:
        values = {"audio": audio_path, "language": language}
        command = _PLACEHOLDER.sub(lambda match: shlex.quote(values[match[1]]), template)
        done = subprocess.run(command, shell=True, stdin=subprocess.DEVNULL, capture_output=True)
        if done.returncode != 0:
            stderr = " ".join(done.stderr.decode("utf-8", "replace").split())
            raise RuntimeError(f"exit status {done.returncode}: {stderr[-300:]}")
        return done.stdout.decode("utf-8").rstrip("\r\n")

    return transcribe
