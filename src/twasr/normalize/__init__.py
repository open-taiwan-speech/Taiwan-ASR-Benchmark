"""Text normalisers applied to reference and hypothesis alike at scoring time (twasr-norm).

`__version__` covers the whole set: the Han and English normalisers, the vendored
Open ASR Leaderboard code they wrap, the pinned opencc and wetext releases, and the
script tables. Any change to their output is a new version.
"""

from twasr.normalize.english import normalize_english, tokenize_english
from twasr.normalize.han import ScriptCounts, normalize_han, script_counts, tokenize_han

__version__ = "twasr-norm-1.1"

__all__ = [
    "ScriptCounts",
    "__version__",
    "normalize_english",
    "normalize_han",
    "script_counts",
    "tokenize_english",
    "tokenize_han",
]
