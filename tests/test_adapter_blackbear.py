from adapters import blackbear


def test_the_no_speech_answer_becomes_an_empty_transcript():
    assert blackbear.transcript(blackbear.NO_SPEECH) == ""


def test_a_transcript_comes_back_unchanged_even_when_it_quotes_the_no_speech_answer():
    assert blackbear.transcript("今天天氣很好，我們去公園。") == "今天天氣很好，我們去公園。"
    quoted = f"他說{blackbear.NO_SPEECH}"
    assert blackbear.transcript(quoted) == quoted
