import re
import unicodedata

from twasr.normalize._openasr.normalizer import EnglishTextNormalizer

_normalizer = EnglishTextNormalizer()
_MODEL_MARKUP = re.compile(r"<\|[^<>|]*\|>")
# Straight after a number, "mm" is millimetres, not the hesitation the inherited normaliser drops.
_MILLIMETRES = re.compile(r"(?<=\d)\s*(mm)\b", re.IGNORECASE)


def normalize_english(text: str) -> str:
    """Leaderboard normalisation with typographic contractions, o'clock and units protected."""
    text = unicodedata.normalize("NFKC", text).translate(str.maketrans("’‘ʼ", "'''"))
    text = _MODEL_MARKUP.sub(" ", text)
    text = re.sub(r"(?<![\w.])[-−](?=\d)", "minus ", text)
    # A separated "o" is a spoken zero to the inherited number normaliser.
    text = re.sub(r"\bo(?:\s*'\s*|\s*)clock\b", "oclock", text, flags=re.IGNORECASE)
    pieces = _MILLIMETRES.split(text)
    return " ".join(
        word for i, piece in enumerate(pieces) for word in (piece.lower() if i % 2 else _normalizer(piece)).split()
    )


def tokenize_english(normalized: str) -> list[str]:
    return normalized.split()
