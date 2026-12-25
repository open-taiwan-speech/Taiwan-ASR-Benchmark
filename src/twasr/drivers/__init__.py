"""Ways to produce predictions.jsonl from a manifest.

Every driver reduces an engine to one `Transcribe` function. `runner.run_engine` owns resuming,
failure capture and writing, so the drivers only know how to reach their engine.
"""

from collections.abc import Callable

Transcribe = Callable[[str, str], str]
"""(audio_path, language) -> raw text. `language` is "" when the run withholds the language hint."""


class DriverError(Exception):
    pass
