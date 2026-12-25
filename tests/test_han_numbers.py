import pytest

from twasr.normalize import normalize_han
from twasr.score import Utterance, score


@pytest.mark.parametrize("language", ["zh-TW", "nan-TW", "hak-TW"])
@pytest.mark.parametrize(
    ("reference", "hypothesis"),
    [
        ("民國114年成立", "民國一百一十四年成立"),
        ("民國114年成立", "民國一一四年成立"),
        ("114年度", "幺幺四年度"),
        ("2026年", "二零二六年"),
        ("2026年", "二千零二十六年"),
        ("有24個", "有二十四個"),
        ("有2個", "有兩個"),
        ("有兩個", "有二個"),
        ("有2人", "有兩人"),
        ("過2日", "過兩日"),
        ("有2戶", "有兩戶"),
        ("有2家", "有兩家"),
        ("有2套", "有兩套"),
        ("共兩千元", "共二千元"),
        ("第2名", "第二名"),
        ("共1,000", "共一千"),
        ("共12,345元", "共一萬二千三百四十五元"),
        ("共有110", "共有一百一十"),
        ("增加3.5%", "增加百分之三點五"),
        ("負3.5度", "負三點五度"),
        ("−3.5度", "負三點五度"),
        ("−3", "負三"),
        ("2026/12/25", "二零二六年十二月二十五日"),
        ("電話0900123456", "電話零九零零一二三四五六"),
        ("電話02-23456789", "電話零二二三四五六七八九"),
        ("編號00114", "編號零零一一四"),
        ("電話110", "電話幺幺零"),
        ("編號幺二三", "編號一二三"),
        ("編號1", "編號幺"),
        ("有2.5個", "有二點五個"),
        ("占1/2", "占二分之一"),
        ("共1,000.05元", "共一千點零五元"),
        ("花3.5年", "花三點五年"),
        ("2026年01月02日", "二零二六年一月二日"),
        ("2-3個", "二到三個"),
        ("50kg", "五十千克"),
        ("2.5kg", "二點五千克"),
        ("￥100", "一百元"),
        ("￥3.5", "三點五元"),
        ("2-3.5個", "二到三點五個"),
        ("3.5-4.5個", "三點五到四點五個"),
        ("-3.5%", "百分之負三點五"),
    ],
)
def test_number_spellings_match(language, reference, hypothesis):
    reference_type = "verbatim" if language == "zh-TW" else "mandarin_rendering"
    result = score([Utterance("synthetic", language, reference, hypothesis, "test", reference_type)])
    assert result.summaries[0].error_rate == 0


@pytest.mark.parametrize(
    ("reference", "hypothesis"),
    [
        ("民國114年", "民國115年"),
        ("民國114年", "2025年"),
        ("2026年", "2027年"),
        ("有24個", "有42個"),
        ("增加3.5%", "增加35%"),
        ("增加3.5%", "增加3.5"),
        ("負3.5度", "3.5度"),
        ("−3.5度", "3.5度"),
        ("−3", "3"),
        ("編號00114", "編號114"),
        ("電話0900123456", "電話0900123457"),
        ("占1/2", "占2/1"),
        ("幺蛾子", "一蛾子"),
        ("三百五", "三百零五"),
        ("三百五", "三百五十"),
        ("二三個", "二十三個"),
        ("一一百一十四年", "一百一十四年"),
        ("一二十年", "二十年"),
        ("3.5年", "35年"),
        ("2-3個", "23個"),
        ("￥3.5", "3.5"),
        ("2-3.5個", "23.5個"),
        ("3.5-4.5個", "三點五四點五個"),
        ("-3.5%", "3.5%"),
        ("零五年", "五年"),
        ("1,23與45", "123與45"),
    ],
)
def test_distinct_numbers_and_words_remain_distinct(reference, hypothesis):
    assert normalize_han(reference) != normalize_han(hypothesis)


@pytest.mark.parametrize(
    ("reference", "hypothesis"),
    [
        ("COVID-19疫情", "COVID 19疫情"),
        ("F-16戰機", "F16戰機"),
        ("H-1B簽證", "H1B簽證"),
        ("ＣＯＶＩＤ－１９", "COVID 19"),
        ("F−16", "F 16"),
    ],
)
def test_hyphen_joining_a_name_to_its_number_is_not_a_minus_sign(reference, hypothesis):
    result = score([Utterance("synthetic", "zh-TW", reference, hypothesis, "test", "verbatim")])
    assert result.summaries[0].error_rate == 0
    assert "负" not in result.utterances[0].reference


@pytest.mark.parametrize(
    ("negative", "positive"),
    [("-5度", "5度"), ("氣溫-5度", "氣溫5度"), ("降到−5度", "降到5度"), ("零下5度", "5度"), ("-1.5度", "1.5度")],
)
def test_negative_numbers_stay_different_from_positive_ones(negative, positive):
    assert normalize_han(negative) != normalize_han(positive)


@pytest.mark.parametrize("particle", list("呃嗯唔啊喔欸吧啦囉耶") + ["mm", "um"])
def test_han_fillers_and_particles_are_not_deleted(particle):
    assert normalize_han(particle)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("臺灣", "台灣"),
        ("裡面", "裏面"),
        ("看著", "看着"),
        ("屋簷下", "屋檐下"),
        ("藉口", "借口"),
        ("經濟復蘇", "经济复甦"),
    ],
)
def test_orthographic_variants(a, b):
    assert normalize_han(a) == normalize_han(b)


@pytest.mark.parametrize(
    "unit",
    [
        "人",
        "日",
        "戶",
        "家",
        "套",
        "度",
        "米",
        "公里",
        "克",
        "斤",
        "升",
        "毫升",
        "噸",
        "座",
        "場",
        "把",
        "輛",
        "片",
        "碗",
        "杯",
        "瓶",
        "盒",
        "兆",
        "層",
        "週",
        "里",
        "撮",
        "道",
        "對",
        "段",
        "封",
        "枝",
        "公斤",
        "台",
    ],
)
def test_classifier_readings_preserve_numeric_equivalence(unit):
    assert normalize_han("2" + unit) == normalize_han("兩" + unit) == normalize_han("二" + unit)


@pytest.mark.parametrize("measure", ["種", "倍", "隻", "支", "項", "批", "國"])
def test_two_and_liang_fold_whatever_follows(measure):
    assert normalize_han("有2" + measure) == normalize_han("有兩" + measure) == normalize_han("有二" + measure)


def test_liang_before_different_classifiers_is_one_substitution_not_two():
    result = score([Utterance("synthetic", "zh-TW", "兩隻狗", "兩支狗", "test", "verbatim")])
    (row,) = result.utterances
    assert (row.substitutions, row.deletions, row.insertions) == (1, 0, 0)


# From the re-audit's pair table: an approximate count is not the exact number its digits spell.
@pytest.mark.parametrize(
    ("approximate", "exact"),
    [
        ("過了兩三年", "過了二十三年"),
        ("過了兩三年", "過了23年"),
        ("一兩年", "十二年"),
        ("一兩年", "12年"),
        ("三四年前", "三十四年前"),
        ("這五六年來", "這56年來"),
        ("七八年", "七十八年"),
        ("四五年", "45年"),
        ("八九年", "八十九年"),
        ("三五年", "35年"),
        ("兩三個", "二十三個"),
        ("兩三天", "二十三天"),
        ("三四個", "三十四個"),
        ("三五天", "三十五天"),
        ("一兩百", "一百二十"),
        ("兩三千", "二千三百"),
        ("兩三萬", "二萬三千"),
        ("十五六歲", "一百五十六歲"),
        ("二三十個", "二百三十個"),
        ("七八十歲", "七百八十歲"),
        ("兩三點", "二十三點"),
        ("兩三次", "二十三次"),
        ("一兩天", "十二天"),
        ("兩三個月", "23個月"),
        ("三四十年", "三千四百年"),
        ("兩三百年", "二千三百年"),
    ],
)
def test_approximate_counts_differ_from_exact_numbers(approximate, exact):
    assert normalize_han(approximate) != normalize_han(exact)


@pytest.mark.parametrize(("a", "b"), [("兩三年", "二三年"), ("兩三個", "二三個"), ("一兩年", "一二年")])
def test_approximate_counts_written_with_liang_or_er_match(a, b):
    assert normalize_han(a) == normalize_han(b)


# From the re-audit's pair table: a quantity after 手機 or 電話 is not a phone number.
@pytest.mark.parametrize(
    ("digits", "words"),
    [
        ("手機20支", "手機二十支"),
        ("手機2000元", "手機兩千元"),
        ("電話10通", "電話十通"),
        ("手機3000台", "手機三千台"),
        ("手機15", "手機十五"),
        ("電話費500元", "電話費五百元"),
        ("手機 12 Pro", "手機十二Pro"),
        ("這支手機100分", "這支手機一百分"),
        ("手機1000000台", "手機一百萬台"),
        ("手機1000000支", "手機一百萬支"),
    ],
)
def test_quantities_after_phone_words_are_read_as_numbers(digits, words):
    assert normalize_han(digits) == normalize_han(words)


@pytest.mark.parametrize(
    ("digits", "words"),
    [
        ("手機0912-345-678", "手機零九一二三四五六七八"),
        ("手機：0912345678", "手機零九一二三四五六七八"),
        ("電話119", "電話一一九"),
    ],
)
def test_phone_numbers_after_phone_words_are_read_digit_by_digit(digits, words):
    assert normalize_han(digits) == normalize_han(words)


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("3<5", "三小於五"),
        ("3>5", "三大於五"),
        ("3+5", "三加五"),
        ("3+5=8", "三加五等於八"),
        ("3 + 5 = 8", "三加五等於八"),
        ("3=3", "三等於三"),
        ("3×5", "三乘五"),
        ("10÷2", "十除以二"),
        ("3≤5", "三小於等於五"),
        ("3≥2", "三大於等於二"),
        ("1<2且3>2", "一小於二且三大於二"),
    ],
)
def test_operators_between_digits_are_read(written, spoken):
    assert normalize_han(written) == normalize_han(spoken)


@pytest.mark.parametrize(
    ("a", "b"),
    [("3<5", "3>5"), ("3<5", "3 5"), ("3>5", "3 5"), ("5>3", "5<3"), ("1<2且3>2", "1 2且3 2"), ("3+5", "3-5")],
)
def test_operators_between_digits_are_not_dropped(a, b):
    assert normalize_han(a) != normalize_han(b)


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("撥打02-12345678", "撥打零二一二三四五六七八"),
        ("0800123456", "零八零零一二三四五六"),
        ("代號007", "代號零零七"),
        ("撥打幺幺九", "撥打一一九"),
        ("增加5%", "增加百分之五"),
        ("1000000000000", "一兆"),
        ("2020-2021年", "二零二零到二零二一年"),
        ("一十年", "10年"),
        ("½", "二分之一"),
    ],
)
def test_written_numbers_match_how_they_are_read(written, spoken):
    assert normalize_han(written) == normalize_han(spoken)


@pytest.mark.parametrize(("tagged", "spaced"), [("hello<br>world", "hello world"), ("ok<yes no>go", "ok yes no go")])
def test_angle_brackets_separate_the_words_around_them(tagged, spaced):
    assert normalize_han(tagged) == normalize_han(spaced)
