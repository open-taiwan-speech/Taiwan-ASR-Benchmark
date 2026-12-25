import pytest

from twasr.normalize import normalize_english
from twasr.score import Utterance, score


def english_score(reference, hypothesis):
    return score([Utterance("test", "en", reference, hypothesis, "episode", "verbatim")])


@pytest.mark.parametrize(
    ("reference", "hypothesis"),
    [
        ("to morrow", "tomorrow"),
        ("tomorrow", "to morrow"),
        ("any one", "anyone"),
        ("a white paper", "a whitepaper"),
        ("some thing else", "somethingelse"),
    ],
)
def test_split_and_joined_compounds_match(reference, hypothesis):
    result = english_score(reference, hypothesis)
    assert result.summaries[0].error_rate == 0
    assert all(token.op == "match" for token in result.utterances[0].alignment)


@pytest.mark.parametrize(
    ("reference", "hypothesis"),
    [("white paper", "white pepper"), ("white paper", "paper white"), ("ab c", "a bc")],
)
def test_compound_matching_is_not_character_error_rate(reference, hypothesis):
    assert english_score(reference, hypothesis).summaries[0].error_rate > 0


def test_compound_alignment_preserves_words_and_reference_denominator():
    result = english_score("a white paper is blue", "a whitepaper is red")
    row = result.utterances[0]
    assert (row.substitutions, row.deletions, row.insertions, row.reference_length) == (1, 0, 0, 5)
    assert result.summaries[0].error_rate == pytest.approx(1 / 5)
    assert " ".join(token.ref for token in row.alignment if token.ref) == row.reference
    assert " ".join(token.hyp for token in row.alignment if token.hyp) == row.hypothesis


@pytest.mark.parametrize(
    ("reference", "hypothesis"),
    [("a white paper", ""), ("", "a whitepaper"), ("", "")],
)
def test_compound_alignment_handles_empty_sequences(reference, hypothesis):
    row = english_score(reference, hypothesis).utterances[0]
    assert row.deletions == len(normalize_english(reference).split())
    assert row.insertions == len(normalize_english(hypothesis).split())
    assert row.substitutions == 0


@pytest.mark.parametrize("clock", ["o'clock", "o’clock", "o‘clock", "o clock", "oclock", "Ｏ’ＣＬＯＣＫ"])
def test_oclock_does_not_append_zero_to_the_hour(clock):
    normalized = normalize_english(f"Meet at 5 {clock}.")
    assert normalized == "meet at 5 oclock"
    assert normalized == normalize_english("Meet at five o'clock.")
    assert normalized != normalize_english("Meet at fifty clock.")
    assert normalized != normalize_english("Meet at six o'clock.")


@pytest.mark.parametrize("text", ["I can’t go.", "Ｉ ｃａｎ’ｔ ｇｏ.", "I can't go."])
def test_typographic_apostrophes_and_width_preserve_contractions(text):
    assert normalize_english(text) == "i can not go"


def test_oclock_fix_preserves_spoken_zero_in_numbers():
    assert normalize_english("five o one") == "501"
    assert normalize_english("five zero") == "50"


@pytest.mark.parametrize("minus", ["-", "−", "－"])
def test_negative_numbers_keep_their_sign(minus):
    assert normalize_english(f"{minus}3.5") == normalize_english("minus three point five")
    assert normalize_english(f"{minus}3.5") != normalize_english("3.5")


@pytest.mark.parametrize(
    ("reference", "hypothesis", "errors"),
    [
        ("the screw is 5 mm long", "the screw is 5 long", 1),
        ("the screw is 5mm long", "the screw is 5 mm long", 0),
        ("um I think so", "I think so", 0),
        ("mm hmm okay", "okay", 0),
        ("hello there", "<|en|><|transcribe|> hello there", 0),
        ("hello", "<this is not a tag> hello", 5),
    ],
)
def test_hesitations_and_markup_are_dropped_but_units_and_words_are_kept(reference, hypothesis, errors):
    row = english_score(reference, hypothesis).utterances[0]
    assert row.substitutions + row.deletions + row.insertions == errors


@pytest.mark.parametrize(
    ("joined", "spaced"), [("covid-19 cases", "covid 19 cases"), ("item-3", "item 3"), ("a 3MM screw", "a 3 mm screw")]
)
def test_hyphen_after_a_word_is_not_a_minus_and_units_ignore_case(joined, spaced):
    assert normalize_english(joined) == normalize_english(spaced)
