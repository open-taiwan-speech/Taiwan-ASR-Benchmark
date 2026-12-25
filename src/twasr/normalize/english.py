from twasr.normalize._openasr.normalizer import EnglishTextNormalizer

_normalizer = EnglishTextNormalizer()


def normalize_english(text: str) -> str:
    """The Open ASR Leaderboard's EnglishTextNormalizer, with whitespace collapsed."""
    return " ".join(_normalizer(text).split())


def tokenize_english(normalized: str) -> list[str]:
    return normalized.split()
