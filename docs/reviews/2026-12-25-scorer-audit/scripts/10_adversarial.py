"""Adversarial synthetic pairs (all written by the auditor) run through twasr.score.score.

Each case: category, language, reference, hypothesis, expectation.
  same  = a careful human would call the hypothesis a correct transcript of the reference -> errors should be 0
  diff  = the hypothesis is wrong (or says something else)                               -> errors should be > 0
Writes out/adversarial_results.tsv (every case with normalised text and counts) and prints the misbehaviours.
"""
import os, sys, collections
from twasr.score import Utterance, score
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = "zh-TW"
C = []
def add(cat, exp, pairs, lang=Z):
    for p in pairs.strip().split("\n"):
        r, h = p.split("|", 1); C.append((cat, lang, r.strip(), h.strip(), exp))

add("ROC year / year reading", "same", """民國114年|民國一百一十四年
民國114年|民國一一四年
民國99年|民國九十九年
民國105年|民國一百零五年
2026年|二零二六年
2026年|兩千零二十六年
2000年|兩千年
2026世足賽|二零二六世足賽
從2020開始|從二零二零開始
90年代|九零年代
1999年|一九九九年""")
add("number with 2 (兩/二)", "same", """第2名|第二名
第2季|第二季
第2個|第二個
第2天|第二天
第2代|第二代
2點|兩點
2年|兩年
2次|兩次
2倍|兩倍
2成|兩成
2岸|兩岸
2手|二手
2度|二度
2分之1|二分之一
2個|兩個
200|兩百
2萬|兩萬
12,000人|一萬兩千人
1億2千萬|一億兩千萬
二千|兩千
2D|二d""")
add("grouped / large numbers", "same", """1,000|一千
1,000元|一千元
2,300公尺|兩千三百公尺
1,234,567|一百二十三萬四千五百六十七
35000|三萬五千
3萬5千|三萬五千
3萬5千|35000
1500|一千五百
1500|一千五
100%|百分之百""")
add("digit strings (phone, id, codes)", "same", """打110|打一一零
打119|打一一九
0912345678|零九一二三四五六七八
02-2345-6789|零二二三四五六七八九
A123456789|a一二三四五六七八九
1999專線|一九九九專線
0800|零八零零
165|一六五
1922|一九二二
台北101|台北一零一
921地震|九二一地震
228事件|二二八事件
88風災|八八風災
A380|a三八零
737|七三七
N95|n九五""")
add("percent, decimal, fraction, date, time (expected to work)", "same", """3.5%|百分之三點五
30％|百分之三十
3.14|三點一四
0.5|零點五
1/2|二分之一
12月25日|十二月二十五日
2026/12/25|二零二六年十二月二十五日
下午3點30分|下午三點三十分
3:30|三點三十分
每35年換一次|每三十五年換一次
第1名|第一名
1個人|一個人
20多歲|二十多歲""")
add("units and money as said in Taiwan", "same", """10kg|十公斤
50cm|五十公分
1.5m|一點五公尺
3mm|三公釐
5m²|五平方公尺
25°C|攝氏二十五度
25°C|二十五度
-5度|零下五度
NT$100|一百元
$100|一百元
NT$100|新台幣一百元
100W|一百瓦
64GB|六十四gb
60km/h|時速六十公里""")
add("digit + Latin (brands, models)", "same", """3M口罩|三m口罩
M3 Max|m3max
iPhone 5s|iphone五s
iPhone 15 Pro|iPhone15Pro
COVID-19|COVID 19
COVID-19|covid十九
F-16|f十六
GPT-4|gpt四
7-11|seven eleven
7-ELEVEN|seven eleven
B-52|b五二
9m88|九m八八
5 mm|五mm""")
add("Latin spacing, hyphen, abbreviation", "same", """Wi-Fi|WiFi
YouTube|You Tube
Facebook|face book
e-mail|email
LINE Pay|LinePay
K-pop|Kpop
hip-hop|hiphop
卡拉OK|卡拉 O K
KTV|K T V
AI|A I
A.I.|AI
CEO|C E O
U.S.|US
Ph.D.|PhD
OK|okay
T恤|T-shirt
café|cafe
Pokémon|Pokemon""")
add("Latin case and width (expected to work)", "same", """ＯＫ|OK
TAIWAN|Taiwan
我用 iPhone 拍|我用iphone拍
ＩＢＭ２４小時|IBM24小時
USB-C|usb c
PM2.5|pm 2.5""")
add("Traditional vs Simplified hypothesis", "same", """我們今天在臺灣開會|我们今天在台湾开会
看著他走過來|看着他走过来
沿著河邊走|沿着河边走
牠是一隻狗|它是一只狗
妳好嗎|你好吗
甚麼時候|什么时候
頭髮很長|头发很长
乾淨的衣服|干净的衣服
瞭解狀況|了解状况
這裡的麵很好吃|这里的面很好吃
颱風來了|台风来了
為什麼|为什么""")
add("Taiwan variant characters / spellings", "same", """台灣|臺灣
裡面|裏面
為了|爲了
群眾|羣衆
啟動|啓動
計畫|計劃
規劃|規畫
身分證|身份證
一部分|一部份
紀錄片|記錄片
聯絡|連絡
其他|其它
姊姊|姐姐
砲彈|炮彈
抽菸|抽煙
週末|周末
佔領|占領
他說的對|他說得對
做法|作法""")
add("inaudible pronoun spellings", "same", """牠很可愛|它很可愛
牠很可愛|他很可愛
祂保佑我們|他保佑我們
妳來了|你來了
她來了|他來了""")
add("particles and interjections (spelling variants)", "same", """好喔|好哦
好喔|好噢
欸你看|誒你看
欸你看|ㄟ你看
對啊|對阿
走囉|走咯
是唷|是喲
嗯好|恩好
嗯好|好
呃我覺得還好|我覺得還好
uh 我 um 覺得|我覺得""")
add("punctuation, quotes, brackets (expected to work)", "same", """你好，世界！|你好世界
「真的嗎？」他說。|真的嗎他說
《我們的島》很好看|我們的島很好看
喬·拜登|喬拜登
不…不是|不不是
你好 世界|你好世界
你好♪|你好
你好👍|你好""")
add("non-speech tags written by the model", "same", """你好|[音樂]你好
你好|(音樂)你好
你好|（笑）你好
你好|【音樂】你好
你好|♪你好♪
你好|<|zh|>你好""")
add("wrong hypothesis that scores as right: script fold", "diff", """頭髮|頭發
乾淨|幹淨
皇后|皇後
公里|公裡
面對|麵對
北斗|北鬥
山谷|山穀
松樹|鬆樹
姓范|姓範
一隻狗|一只狗
我在後面|我在后面
颱風|台風""")
add("wrong hypothesis that scores as right: deleted content", "diff", """唔好|好
打呃|打
MM巧克力|巧克力
UM|
你好|你好<這裡可以寫任何字>
你好|你好[這裡可以寫任何字]
溫度<30度而且>20度|溫度20度
嗯|
5 mm|五""")
add("wrong hypothesis that scores as right: number expansion", "diff", """1,000|一零零零
2,300公尺|二三百公尺
3M口罩|三米口罩
iPhone 5s|iphone五秒
COVID-19|covid負十九
7-11|七減十一
NT$100|nt一百美元
台北101|台北一百零一
0912345678|零九億一千二百三十四萬五千六百七十八
打110|打幺幺零
M3 Max|m三米ax
li2 ho2|li兩小時o二""")
add("wrong hypothesis that must be charged (controls)", "diff", """今天天氣很好|今天天氣不好
我用iPhone|我用Android
啊|
umbrella|brella
三百|四百
他|我""")
add("romanisation and Bopomofo", "same", """tsia̍h-pn̄g|tsiah8-png7
Tâi-uân|Tai-uan
lí hó|li2 ho2
ngai2 oi4 ngi2|ngai2 oi4 ngi2
很ㄎㄧㄤ|很ㄎㄧㄤ
ㄅㄆㄇ|ㄅ ㄆ ㄇ
好ㄉ|好的""")
E = "en"
add("English numbers and money", "same", """a hundred|100
one hundred|100
ten thirty|10:30
half|1/2
two thirds|2/3
NT$100|100 NT dollars
US$5 million|5 million US dollars
oh|0
double o seven|007
3 km|3 kilometers
25°C|25 degrees celsius
twenty twenty six|2026
fifty percent|50%
Taipei 101|Taipei one oh one""", E)
add("English contractions, compounds, names", "same", """can't|cannot
cannot|can not
o'clock|oclock
Taiwan's|Taiwans
Lai Ching-te|Lai Chingte
Tsai Ing-wen|Tsai Ingwen
night market|nightmarket
healthcare|health care
anyone|any one
kinda|kind of
'cause|because
yeah|yes
e.g.|for example
AI|A I
A.I.|AI
U.S.|United States
Wi-Fi|wifi
colour|color
Mr. Chen|mister Chen
I'm gonna|I am going to""", E)
add("English wrong hypothesis that scores as right", "diff", """he's done|he is done
he has gone|he's gone
007|7
hmm|
o'clock|0 clock
the cat (not the dog) ran|the cat not the dog ran
[laughter] hello|hello
ten thirty|1030""", E)
add("English code-switch", "same", """台灣 is beautiful|台灣 is beautiful
他 said OK|他 said okay""", E)

utts = [Utterance(str(i), lang, r, h, "b", "verbatim") for i, (cat, lang, r, h, exp) in enumerate(C)]
res = score(utts, bootstrap_samples=1)
rows = []
for (cat, lang, r, h, exp), u in zip(C, res.utterances):
    e = u.substitutions + u.deletions + u.insertions
    bad = (exp == "same" and e > 0) or (exp == "diff" and e == 0)
    rows.append((cat, lang, exp, r, h, u.reference, u.hypothesis, e, u.reference_length, "MISBEHAVES" if bad else "ok"))
with open(f"{ROOT}/out/adversarial_results.tsv", "w", encoding="utf-8") as f:
    f.write("category\tlanguage\texpectation\treference\thypothesis\tnormalised_reference\tnormalised_hypothesis\terrors\tN\tverdict\n")
    for row in rows: f.write("\t".join(map(str, row)) + "\n")
tot = collections.Counter(); bad = collections.Counter()
for row in rows: tot[row[0]] += 1; bad[row[0]] += row[-1] == "MISBEHAVES"
print(f"{len(rows)} cases, {sum(bad.values())} misbehave")
for cat in tot: print(f"  {bad[cat]:3}/{tot[cat]:3}  {cat}")
if "-v" in sys.argv:
    for row in rows:
        if row[-1] == "MISBEHAVES": print(f"  [{row[0]}] {row[3]!r} vs {row[4]!r} -> {row[5]!r} vs {row[6]!r}: {row[7]}/{row[8]}")
