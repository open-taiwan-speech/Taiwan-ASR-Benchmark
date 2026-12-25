"""Counterfactual rescoring: how many twasr errors disappear when one orthographic convention is folded on both sides.

usage: 05_artefacts.py MODEL
Reads out/real_<MODEL>_twasr_results.json (normalised text from twasr.score). Prints counts only, never text.
"""
import json, sys, os, collections, re
import regex
from rapidfuzz.distance import Levenshtein
from twasr.normalize import tokenize_han, tokenize_english
import kaldialign
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
model = sys.argv[1]
res = json.load(open(f"{ROOT}/out/real_{model}_twasr_results.json", encoding="utf-8"))
raw = {}
for l in ["zh-TW", "en", "nan-TW", "hak-TW"]:
    meta = {r["id"]: r["text"] for r in map(json.loads, open(f"{ROOT}/realdata/meta/{l}.jsonl", encoding="utf-8"))}
    pred = {r["id"]: r["text"] for r in map(json.loads, open(f"{ROOT}/realdata/preds/{model}/{l}.jsonl", encoding="utf-8"))}
    for i in meta: raw[i] = (meta[i], pred.get(i, ""))

def tr(table): 
    t = str.maketrans(table); return lambda s: s.translate(t)
def rm(chars):
    p = regex.compile(f"[{chars}]"); return lambda s: p.sub("", s)
def join_latin(s): return regex.sub(r"(?<=[a-z0-9])\s+(?=[a-z0-9])", "", s)
PARTICLES = "啊呀喔哦噢欸诶啦啰咯嘛吧呢吗耶哇唉哎哟唷呦嘿嗨蛤齁吼恩嗯呃唔ㄟ喽哈呵哼嗬"
HOMO = [("身份", "身分"), ("部份", "部分"), ("其它", "其他"), ("纪录", "记录"), ("连络", "联络"), ("规画", "规划"), ("甚么", "什么"), ("帐", "账"), ("想象", "想像"), ("好象", "好像"), ("象是", "像是"), ("了解", "了解"), ("周遭", "周遭"), ("答复", "答覆"), ("反复", "反覆"), ("复盖", "覆盖"), ("秘密", "祕密"), ("秘", "祕"), ("占", "佔"), ("布", "佈"), ("叶", "叶"), ("志", "誌"), ("愿", "願"), ("只", "祇"), ("才", "纔"), ("并", "並"), ("采", "採"), ("舍", "捨"), ("表", "錶"), ("里", "裡")]
def homo(s):
    for a, b in HOMO: s = s.replace(a, b)
    return s
FOLDS = {
    "著/着 (t2s leaves 著 unfolded)": tr({"着": "著"}),
    "两/二": tr({"两": "二"}),
    "幺/一": tr({"幺": "一"}),
    "妳/你 牠/它 祂/他": tr({"妳": "你", "牠": "它", "祂": "他"}),
    "她/他/它 (inaudible)": tr({"妳": "你", "牠": "他", "祂": "他", "她": "他", "它": "他"}),
    "的/得/地 (inaudible de)": tr({"得": "的", "地": "的"}),
    "particle spelling 喔哦噢 欸诶ㄟ 啰咯 呦唷哟": tr({"哦": "喔", "噢": "喔", "诶": "欸", "ㄟ": "欸", "咯": "啰", "唷": "哟", "呦": "哟", "阿": "啊"}),
    "all interjections/particles removed (upper bound)": rm(PARTICLES),
    "那/哪": tr({"哪": "那"}),
    "做/作": tr({"做": "作"}),
    "homophone spelling table (身份/身分 ...)": homo,
    "Latin spacing joined (wi fi = wifi)": join_latin,
    "all Latin/digit tokens removed (upper bound of Latin-related)": lambda s: regex.sub(r"[^\s\p{Han}]+", " ", s),
}
NUM = set("零一二三四五六七八九十百千万亿两幺点")
by_group = collections.defaultdict(list)
for u in res["utterances"]: by_group[u["language"]].append(u)
for lang, us in by_group.items():
    tok = tokenize_english if lang == "en" else tokenize_han
    base_e = sum(u["substitutions"] + u["deletions"] + u["insertions"] for u in us); N = sum(u["reference_length"] for u in us)
    print(f"\n== {model} {lang}: errors {base_e} N {N} rate {100*base_e/N:.2f}%")
    if lang == "en":
        e2 = sum(kaldialign.edit_distance(tuple(u["reference"].split()), tuple(u["hypothesis"].split()), merge_compounds=True)["total"] for u in us)
        print(f"   compound merging (kaldialign merge_compounds): -{base_e-e2} errors = -{100*(base_e-e2)/N:.2f} points")
        dig = sum(1 for u in us for a in u["alignment"] if a["op"] != "match" and regex.search(r"\d", (a["ref"] or "") + (a["hyp"] or "")))
        print(f"   errors involving a token with a digit: {dig} = {100*dig/N:.2f} points (upper bound of number-format artefacts)")
        hy = sum(1 for u in us for a in u["alignment"] if a["op"] != "match")
        continue
    for name, f in FOLDS.items():
        e = n = 0
        for u in us:
            r, h = tok(regex.sub(r"(?<=\p{Han})\s+|\s+(?=\p{Han})", "", " ".join(f(u["reference"]).split()))), tok(regex.sub(r"(?<=\p{Han})\s+|\s+(?=\p{Han})", "", " ".join(f(u["hypothesis"]).split())))
            e += Levenshtein.distance(r, h); n += len(r)
        print(f"   {name:60} errors {e:6} ({e-base_e:+5}), N {n:6}, rate {100*e/n:6.2f}% ({100*(e/n-base_e/N):+.2f} pts)")
    # numeral involvement
    num_err = digit_utts = 0; pat = collections.Counter()
    for u in us:
        rr, hh = raw[u["id"]]
        has_digit = bool(re.search(r"\d", rr) or re.search(r"\d", hh))
        digit_utts += has_digit
        for a in u["alignment"]:
            if a["op"] == "match": continue
            t = (a["ref"] or "") + (a["hyp"] or "")
            if has_digit and any(c in NUM for c in t): num_err += 1
            if a["op"] == "substitution" and {a["ref"], a["hyp"]} == {"两", "二"}: pat["两<->二 substitution"] += 1
            if "幺" in t: pat["error token is 幺"] += 1
            if a["op"] == "substitution" and {a["ref"], a["hyp"]} == {"著", "着"}: pat["著<->着 substitution"] += 1
            if a["op"] == "substitution" and {a["ref"], a["hyp"]} <= set("他她它牠祂你妳") : pat["pronoun-variant substitution"] += 1
            if a["op"] == "substitution" and {a["ref"], a["hyp"]} <= set("的得地"): pat["的得地 substitution"] += 1
            if regex.search(r"[a-z]", t): pat["error involves a Latin token"] += 1
    print(f"   utterances with an Arabic digit in raw ref or hyp: {digit_utts}; numeral-character errors inside them: {num_err} = {100*num_err/N:.2f} pts (upper bound of numeral-format artefacts)")
    print("   patterns:", dict(pat))
    paren = sum(bool(re.search(r"[(（【\[]", raw[u["id"]][1])) for u in us)
    print(f"   hypotheses containing ( （ 【 or [ : {paren}")
    zh著 = sum(u["reference"].count("著") for u in us); print(f"   著 in normalised references: {zh著} = {100*zh著/N:.2f}% of tokens; 着 in normalised hypotheses: {sum(u['hypothesis'].count('着') for u in us)}; 著 in hyps: {sum(u['hypothesis'].count('著') for u in us)}")
