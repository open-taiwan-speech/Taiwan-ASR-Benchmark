import pytest

from twasr.normalize import normalize_english, normalize_han, script_counts, tokenize_han


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("每35年換一次", "每三十五年換一次"),
        ("2026年", "二〇二六年"),
        ("臺灣", "台灣"),
        ("ＩＢＭ２４小時", "IBM24小時"),
        ("（笑）", "(笑)"),
        ("你好，世界！", "你好 世界"),
        ("你好 世界", "你好世界"),
        ("「真的嗎？」他說。", "真的嗎他說"),
        ("我們", "我们"),
        ("[音樂]歡迎收看<unk>", "歡迎收看"),
        ("我用 iPhone 拍", "我用iphone拍"),
        ("〇號", "零號"),
        ("你好\u200b世界", "你好世界"),
    ],
)
def test_spellings_that_score_the_same(a, b):
    assert normalize_han(a) == normalize_han(b)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("頭髮", "頭"),
        ("我用iPhone", "我用Android"),
        ("啊", ""),
        ("umbrella", "brella"),
    ],
)
def test_spellings_that_do_not_score_the_same(a, b):
    assert normalize_han(a) != normalize_han(b)


@pytest.mark.parametrize(
    ("raw", "normalised"),
    [
        ("每35年換一次", "每三十五年换一次"),
        ("二〇二六年", "二零二六年"),
        ("你好(嗎)", "你好吗"),
        ("你好，世界！", "你好世界"),
        ("我用 iPhone 15 拍照", "我用iphone十五拍照"),
        ("COVID 疫情", "covid疫情"),
    ],
)
def test_han_golden_outputs(raw, normalised):
    assert normalize_han(raw) == normalised


@pytest.mark.parametrize("tagged", ["<|zh|>你好", "<unk>你好", "<spk:1>你好", "<noise>你好</s>", "[音樂]你好"])
def test_tags_are_removed_from_han_text(tagged):
    assert normalize_han(tagged) == normalize_han("你好")


@pytest.mark.parametrize(
    ("with_brackets", "without_brackets"),
    [
        ("你好<這裡寫什麼都算>", "你好這裡寫什麼都算"),
        ("溫度<30度而且>20度", "溫度30度而且20度"),
        ("你好＜我們＞", "你好我們"),
    ],
)
def test_text_inside_angle_brackets_is_kept(with_brackets, without_brackets):
    assert normalize_han(with_brackets) == normalize_han(without_brackets)
    assert script_counts(with_brackets) == script_counts(without_brackets)


def test_latin_words_inside_han_text_are_one_token_each():
    assert tokenize_han(normalize_han("用iPhone手機拍 New York")) == ["用", "iphone", "手", "机", "拍", "new", "york"]


def test_script_counts_are_taken_before_the_simplified_fold():
    assert script_counts("我們在臺灣開會") == (5, 0)
    assert script_counts("我们在台湾开会") == (0, 4)
    assert script_counts("台北") == (0, 0)


def test_characters_taiwan_writes_are_not_evidence_of_simplified():
    assert script_counts("一群人躺在床上") == (0, 0)
    assert script_counts("山峰 灶 痴 秘密 粽子 村庄 晒 霉 祢") == (0, 0)
    assert script_counts("一群学生躺在床上") == (0, 1)


@pytest.mark.parametrize(
    ("raw", "normalised"),
    [
        ("Hello, World!", "hello world"),
        ("I can't go.", "i can not go"),
        ("Twenty five colours", "25 colors"),
        ("Um, Mr. Smith", "mister smith"),
    ],
)
def test_english_golden_outputs(raw, normalised):
    assert normalize_english(raw) == normalised
