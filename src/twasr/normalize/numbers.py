"""Bounded Mandarin number spelling equivalences; see docs/scoring.md.

Keep written quantities in Han characters so that the existing mixed CER token
definition continues to count their characters. No calendar conversion or
arithmetic simplification is performed.
"""

import re

DIGITS = "零一二三四五六七八九"
_DIGIT_MAP = str.maketrans("0123456789〇幺兩两", "零一二三四五六七八九零一二二")
_NUMERALS = "零〇一幺二兩两三四五六七八九十百千"
_YEAR = re.compile(rf"(?<![\d{_NUMERALS}.,/:+\-點点])([0-9{_NUMERALS}]+)(?=年)")
_GROUPED = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{3})+(?![\d,])")
_HAN_OR_DIGIT = "[0-9零〇一幺二三四五六七八九]"
# A classifier or unit after the digits makes them a quantity: 手機20支, 電話10通.
_NOT_A_QUANTITY = r"(?![\d.,/:\-]|[支台臺部隻只個个通元塊块萬万億亿千百十分%折年月日天次種种款])"
_IDENTIFIER = re.compile(
    rf"((?:電話|电话|編號|编号|代碼|代码|郵編|邮编)[:： ]*)({_HAN_OR_DIGIT}+(?:-{_HAN_OR_DIGIT}+)*){_NOT_A_QUANTITY}"
    rf"|((?:手機|手机)[:： ]*)({_HAN_OR_DIGIT}(?:-?{_HAN_OR_DIGIT}){{6,}}){_NOT_A_QUANTITY}"
)
_PHONE = re.compile(r"(?<![\d.,/:+\-])(?:0[2-8]-\d{7,8}|09\d{8}|0\d+)(?![\d.,/:%+\-年月日時时分秒])")
_INTEGER = re.compile(r"(?<![\d.,/:+\-~$￥¥€£])\d+(?![\d.,/:%+\-~a-zA-Z℃°])")
_DECIMAL = re.compile(r"(?<![\d.$￥¥€£/\-~])(-?)(\d+)\.(\d+)(%?)(?![\d.a-zA-Z℃°/\-~])")
_APPROXIMATE_PAIRS = {"12", "23", "34", "45", "56", "67", "78", "89", "35"}
_SPOKEN_DIGITS = re.compile(r"[零〇一幺二三四五六七八九]{2,}")


def _cardinal(value: int) -> str:
    if value < 10:
        return DIGITS[value]
    for unit, name in [(10**12, "兆"), (10**8, "億"), (10**4, "萬"), (1000, "千"), (100, "百"), (10, "十")]:
        if value >= unit:
            quotient, remainder = divmod(value, unit)
            prefix = "" if unit == 10 and quotient == 1 else _cardinal(quotient)
            if not remainder:
                return prefix + name
            zero = "零" if remainder < unit // 10 else ""
            # A tens group inside a larger number needs its leading one.
            tail = _cardinal(remainder)
            if 10 <= remainder < 20:
                tail = "一" + tail
            return prefix + name + zero + tail
    raise AssertionError("nonnegative integer expected")


def _year(match: re.Match) -> str:
    raw = match[1]
    text = raw.translate(_DIGIT_MAP)
    if all(c in DIGITS for c in text):
        digits = "".join(str(DIGITS.index(c)) for c in text)
        if len(digits) > 4 or (len(digits) > 1 and digits.startswith("0")):
            return raw
        # 兩三年, 三四年 and 三五年 are approximate counts, not the years 23, 34 and 35.
        if not raw.isascii() and ("兩" in raw or "两" in raw or digits in _APPROXIMATE_PAIRS):
            return raw
        value = int(digits)
    else:
        value = pending = 0
        for char in text:
            if char in DIGITS:
                pending = DIGITS.index(char)
            else:
                value += (pending or 1) * {"十": 10, "百": 100, "千": 1000}[char]
                pending = 0
        value += pending
        # Reject ambiguous shorthand and malformed unit sequences.
        canonical = _cardinal(value)
        allowed = {canonical, "一" + canonical} if canonical.startswith("十") else {canonical}
        if text not in allowed or value > 9999:
            return raw
    return str(value).translate(_DIGIT_MAP) if value >= 1000 else _cardinal(value)


def before_number_tn(text: str) -> str:
    """Resolve years, grouped quantities and identifiers before WeText guesses a reading."""
    text = _GROUPED.sub(lambda m: m[0].replace(",", ""), text)
    text = _DECIMAL.sub(
        lambda m: (
            ("百分之" if m[4] else "")
            + ("负" if m[1] else "")
            + _cardinal(int(m[2]))
            + "点"
            + m[3].translate(_DIGIT_MAP)
        ),
        text,
    )
    text = _YEAR.sub(_year, text)
    text = _IDENTIFIER.sub(
        lambda m: (m[1] or m[3]) + (m[2] or m[4]).replace("-", "").translate(_DIGIT_MAP),
        text,
    )
    text = _PHONE.sub(lambda m: m[0].replace("-", "").translate(_DIGIT_MAP), text)
    # Structured dates, times, fractions, decimals and ranges stay with WeText.
    return _INTEGER.sub(lambda m: m[0] if m[0] == "2" else _cardinal(int(m[0])), text)


def after_number_tn(text: str) -> str:
    """Fold reading variants only in numeric contexts, never in arbitrary words."""
    text = _YEAR.sub(_year, text)
    text = _SPOKEN_DIGITS.sub(lambda m: m[0].translate(_DIGIT_MAP), text)
    # Everywhere, so both sides fold alike whatever follows 兩.
    return text.replace("两", "二")
