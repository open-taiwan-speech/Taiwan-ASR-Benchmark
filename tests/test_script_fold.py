import pytest

from twasr.normalize import normalize_han
from twasr.score import Utterance, score

SIMPLIFIED_TRANSCRIPTS = [
    ("牠是一隻很乖的狗", "它是一只很乖的狗"),
    ("妳今天要去哪裡", "你今天要去哪里"),
    ("妳們看見牠們了嗎", "你们看见它们了吗"),
    ("祂會保佑我們", "他会保佑我们"),
    ("主啊，祢是我的力量", "主啊，你是我的力量"),
    ("你在說甚麼", "你在说什么"),
    ("他揹著書包上學", "他背着书包上学"),
    ("弟弟一邊讀著書一邊吃飯", "弟弟一边读着书一边吃饭"),
    ("病人慢慢甦醒過來", "病人慢慢苏醒过来"),
    ("遠處傳來砲聲", "远处传来炮声"),
    ("我的暱稱是小明", "我的昵称是小明"),
    ("工人正在銲接鋼管", "工人正在焊接钢管"),
    ("她瞇著眼睛看著我", "她眯着眼睛看着我"),
    ("我們在臺灣看著海", "我们在台湾看着海"),
    ("一群人躺在床上睡覺", "一群人躺在床上睡觉"),
    ("請把麵包放在桌上", "请把面包放在桌上"),
]


@pytest.mark.parametrize(("reference", "transcript"), SIMPLIFIED_TRANSCRIPTS)
def test_correct_simplified_transcript_of_a_taiwan_reference_scores_zero(reference, transcript):
    result = score([Utterance("synthetic", "zh-TW", reference, transcript, "test", "verbatim")])
    assert result.summaries[0].error_rate == 0


def test_simplified_transcripts_score_zero_pooled_in_every_han_language():
    for language, reference_type in [("zh-TW", "verbatim"), ("nan-TW", "mandarin_rendering"), ("hak-TW", "verbatim")]:
        utterances = [
            Utterance(str(i), language, reference, transcript, f"ep{i}", reference_type)
            for i, (reference, transcript) in enumerate(SIMPLIFIED_TRANSCRIPTS)
        ]
        (summary,) = score(utterances).summaries
        assert (summary.substitutions, summary.deletions, summary.insertions) == (0, 0, 0)


@pytest.mark.parametrize(
    ("reference", "hypothesis"),
    [
        ("她是老師", "他是老師"),
        ("這是它的窩", "這是他的窩"),
        ("跑得很快", "跑的很快"),
        ("慢慢地走", "慢慢的走"),
        ("他做了決定", "他作了決定"),
        ("甚至更好", "什至更好"),
        ("軟體更新", "软件更新"),
    ],
)
def test_different_words_that_sound_alike_still_cost_an_error(reference, hypothesis):
    assert normalize_han(reference) != normalize_han(hypothesis)
