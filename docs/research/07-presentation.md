# 06 – Presenting results to mixed audiences

Survey slice: how measured results are presented to readers who are not specialists. It covers frontier-lab model launch posts, Chinese-language data desks and Traditional Chinese web typography, international data journalism and statistical agencies, research on uncertainty displays, AI benchmark sites, explainers of speech error rates, and the words Taiwan media use for recognition quality. It records the evidence behind the results page that `twasr announce` generates for officials, the public and developers: what was looked at, what was taken and what was rejected. Metric definitions, normalisation and the interval method are in `03-methodology.md` and appear here only where the page shows them.

Research date: 2026-12-26. Pages were rendered in Chrome at 1280 and 390 px wide, or fetched as text, and quotations are what each page showed that day. Every claim carries a label:

- **[V]**: verified against the cited live URL on the research date. `[V, fetched]` means the page was read through a fetcher that relays the text through a summarising model, so a quotation is near-verbatim. `[V, archive]` means the live site was blocked and a web.archive.org copy was read.
- **[I]**: inferred from verified facts, or seen only in a search-result summary. The reasoning is stated.
- **[G]**: guess or judgement call. Check it before you rely on it.

---

## 0. Summary of recommendations

Each item is a decision the page makes.

1. **Use the launch-post form.** One claim as the title, headline numbers before any explanation, one short section per chart, a complete table, then method and numbered footnotes. The owner chose this form as the main model (§1).
2. **Move the caveats the genre buries to the top.** A box directly under the headline numbers says that references are unchecked broadcaster captions, that Taigi and Hakka scores measure distance from a Mandarin caption, and that results are a preview. A standing line repeats this under every chart and the table (§1.3, §2.1, §3.3).
3. **Never print a rank.** For each language the page computes a leading group: the lowest-error model that claims the language, plus every claimed model the paired test cannot separate from it. Bars and table cells mark the group by colour and by a word, and each headline tile names it (§4, §5.4).
4. **Do the comparison for the reader.** Every error rate carries its 95% interval as numbers. Whether two models differ is computed and written as words ("分不出高下", or "低 N 個百分點"), never left to an overlap test by eye (§4.1, §4.3).
5. **Print the direction everywhere.** Every chart subtitle says "越低越好 / lower is better". Bars are horizontal, sorted by error rate and drawn from zero (§1.3, §5.1).
6. **Keep unclaimed languages out of the contest.** A model whose own documentation does not claim a language is drawn hatched or hollow in a separate group, tagged 未宣稱 and never highlighted (§5.1).
7. **Never call an error rate accuracy.** The page does not use 辨識率 or 正確率 for a result and never prints 100 minus an error rate as a score. The FAQ answers the vendor "95%" figure directly (§6).
8. **Teach the metric on the words.** A worked example marks substitutions, deletions and insertions on the characters and writes out the arithmetic. Two more examples show an error rate above 100% and a correct Taigi sentence that scores badly against a Mandarin caption (§5.2, §5.3).
9. **Give no number across languages, and name every mark.** One figure gives each model a row and each language a column, so every mark is named without hover and one model reads across; its caption says the columns cannot be compared (§5.4, §9).
10. **Write headings as findings.** Section headings carry the finding and its numbers. Questions appear only in the FAQ, which names wrong readings and answers "不是" first (§2.1, §3.3, §5.1).
11. **Keep charts static, complete and printable.** Charts are HTML and inline SVG with real text of at least 12px. They read with JavaScript off, at 360px and on paper. Nothing hides behind hover, nothing scrolls under a pinned chart, and the method is always expanded (§2.1, §3.1, §4.2).
12. **Use system fonts set for Traditional Chinese.** `lang="zh-Hant-TW"`, a system 黑體 stack with no webfont and no serif, body text near 18px at line-height 1.8, at most 34em wide, start-aligned (§2.5, §2.6).
13. **Let the reader choose models, and say so wherever a crop can fall.** The overview block gains a picker with group buttons and a checklist, the choice kept in the address, and a bar mode with one panel per language. A filtered view prints 「只顯示 17 個模型中的 N 個」 in its status line, its caption and every panel. The leading group and the lowest value stay computed over all models, and each language keeps the fixed ruler of its own chart (§10). The survey recommended horizontal bars in a common order; the owner chose vertical bars sorted by error rate with makers' marks, and §10.8 records what was built and what that costs.

---

## 1. The launch-post form

### 1.1 Pages studied

The owner chose frontier-lab launch posts as the main model for the page's form. Three were rendered at 1280 px, and OpenAI's and Anthropic's also at 390 px:

- OpenAI, "GPT-5.6: Frontier intelligence that scales with your ambition". [V] https://openai.com/index/gpt-5-6/
- Anthropic, "Introducing Claude Opus 4.6". [V] https://www.anthropic.com/news/claude-opus-4-6
- Google, "A new era of intelligence with Gemini 3". [V] https://blog.google/products/gemini/gemini-3/

### 1.2 What the form is

All items are [V] at the three URLs above.

- **Hero.** A date and one or two category tags, then one headline holding the model name and a single claim, then a one-sentence deck. OpenAI centres a 60px headline at weight 500 over two lines. Google uses 60px/72px at weight 400. Anthropic sets 31px bold, left-aligned.
- **Numbers first.** The opening paragraphs state the headline numbers in prose, each naming its benchmark and the margin over the next model. OpenAI writes "sets a new high of 53.6, eclipsing … by 13.1 points". Anthropic writes "outperforms the industry's next-best model … by around 144 Elo points".
- **Narrow text, wide figures.** OpenAI's text column is 595px at 16px/24.6px sans. Anthropic's is 545px at 16.6px/25.4px serif on warm paper, rgb(250,249,245). Figures break out wider: Anthropic's is 918px and OpenAI's table 1080px.
- **Sticky section list.** OpenAI has a left rail, Anthropic a sticky bar ("02 Evaluating Claude Opus 4.6"), and Google "In this article" with a reading-progress bar.
- **One figure per short section.** OpenAI puts a bold chart title top-left, the legend directly under it, the plot, then an italic one-line caption that says what the benchmark tests ("Agents' Last Exam: Long-horizon agentic workflows across professional domains."). Anthropic's caption is the claim itself ("Opus 4.6 is state-of-the-art on real-world work tasks across several professional domains.").
- **Bars.** Anthropic draws vertical bars with the value printed above each and no y-axis numbers. The new model is in the brand accent, the lab's older models in two other colours, and competitors in neutral grey. Bars are ordered with the lab's models first, not by score.
- **Comparison table.** Anthropic's is an image. Rows are benchmarks with a plain task name above the benchmark name ("Agentic coding / SWE-bench Verified"). The launched model's column is outlined, the best cell per row is bold on a tint, missing results are "—", and run settings sit in tiny type in the cell ("without tools"). Google's, also an image, states direction only where it is unusual ("Elo Rating, higher is better"), writes "not supported" in the cell and links a methodology page under the table. OpenAI's are real HTML tables in an appendix, grouped under category headings, with units in the cell ("1,747.8 Elo"), "—" for missing, and no emphasis on any cell.
- **Method at the end.** Anthropic has numbered footnotes and per-benchmark run settings. Its note 3 turns a gap into a frequency: "obtaining a higher score than GPT-5.2 on this eval approximately 70% of the time". OpenAI has six numbered footnotes on how costs and latencies were estimated. Google keeps methodology on a separate page.
- **Phone.** OpenAI's tables keep their full 2,016px width and scroll sideways inside the page, and Anthropic keeps its figures as scaled images.

### 1.3 What a benchmark release must not copy

- No uncertainty anywhere. No bar or cell carries an interval, and the best cell is bold on gaps as small as 0.1 point. Anthropic bolds 80.9% over 80.8%. [V] Bar order and colour feature the publisher's model, and the order reads as a ranking. [V]
- Caveats live only in footnotes and separate system cards. [V]
- Google's table states direction only for its two unusual metrics. [V] Almost every metric in these posts is higher-is-better, so direction is rarely printed. An error rate is lower-is-better, so a launch-style chart of error rates reads upside down unless the direction is printed on it. [I]
- Anthropic and Google publish their tables as images. [V] An image cannot be searched, copied, read by a screen reader or reflowed on a phone. [I]

### 1.4 How the page adapts the form

The page keeps the hero, the numbers-first opening, one short section per chart, the value printed on every bar, the complete table, the method and footnotes at the end, and the sticky section list (§7.1). Each is changed so it stays truthful. The changes are judgements built on §4 and §5. [G]

- Bars are horizontal and sorted by error rate, with "lower is better" printed on every chart. No rank number appears anywhere.
- The accent marks the leading group, not a winner. The same rule decides which table cells are tinted, so several cells in one column can be emphasised.
- The 95% interval is printed as numbers beside every value and drawn as a bracket under the bar, so the bar itself ends at the measured value. A first build drew the interval through the bar with a halo; the solid part of each bar then ended at the interval's lower bound and read as the value.
- Models that do not claim a language form a separate hatched group that is never highlighted.
- The three caveats the genre buries sit in a box directly under the headline numbers and in a standing line under every chart and the table. They are unverified captions, Mandarin rendering and preview status.
- The page has no house model, so nothing is ordered or coloured by maker.

## 2. 報導者 and other Chinese-language data desks

These pages are the influence on readability and Chinese typography. They were rendered at 1280 and 390 px and measured with `getComputedStyle`.

### 2.1 報導者 The Reporter

| Kind | URL |
| --- | --- |
| Long-form | https://www.twreporter.org/a/ukraine-first-defense-blueprint-for-taiwan |
| Long-form with charts | https://www.twreporter.org/a/rethinking-motorcycle-lane-safety-on-the-danjiang-bridge-2 |
| Data piece, static charts | https://www.twreporter.org/a/data-reporter-urban-trees-issue |
| Data piece, live charts | https://www.twreporter.org/a/data-reporter-2026-local-elections-result-charts |
| Interactive | https://www.twreporter.org/a/school-zone-safety-pov-game |
| Topic page | https://www.twreporter.org/topics/urban-trees-issue |

What works, [V] at the pages named:

- **Chart anatomy.** The same in static images and live components: a thin grey rule, a bold left-aligned title at 26px/39px, the legend directly under the title and before the plot, values printed on the bars, a `註：` line in 14px grey for definitions and caveats ("催票率＝票數／合格選舉人數，反映候選人的動員能力"), and a source line ("資料來源：中央選舉委員會 ｜ 資料整理：…"). Elections and trees pieces.
- **Finding titles.** Investigated pieces title charts with the finding ("六都樹籍資料完善度與開放程度差異大"). The election-night piece mostly uses descriptive titles.
- **The chart is never the only carrier of a number.** The paragraph before a chart says what is compared and why. The paragraph after gives the numbers in prose ("拆除分隔島前兩年，福和橋共有149起傷亡事故…"). Motorcycle piece.
- **Sub-heads are findings with numbers.** "Ⅰ．縣市長選舉結果：六都市長藍綠3比3，總席次藍11、綠10、無黨1". A reader of the table of contents alone gets the results. Elections piece.
- **Caveats stated three times.** The trees piece states one caveat in the prose near the chart, again in the chart's 註 ("保守估算"), and again in its appendix title, "【附錄】樹冠分析方法與限制".
- **Methods appendix.** An always-expanded box at the end of the same page that opens with source, date range and row count ("資料區間為2019年至2026年4月底，共2,404,341筆不重複事故資料"). Motorcycle piece.
- **Inline annotation.** A click on a term opens a block in the text flow under the line. It is not a popover and not hover-driven, so it works on touch and prints. Ukraine piece.
- **One accent, gaps in 百分點.** The reading surface is grey with one muted brown accent, and brand red is kept for donation and newsletter buttons. Differences are written "領先5.7個百分點", and a legend reads "催票率差異（百分點）". Elections piece.

What fails, [V]:

- The first screen at 1280x800 holds only the title, subtitle and hero image. The point arrives in the 引言 after one scroll. On a first visit a push-notification promo covers a quarter of that screen.
- Method text baked into a bitmap chart shrinks to about 8 to 9 CSS px on a phone (trees piece). A dense component at 390px squeezes a map, a bar chart and justified 11px notes into two columns, and an ArcGIS embed shows English UI with a legend over half the frame (motorcycle piece).
- The viewport meta sets `user-scalable=no`, which blocks pinch zoom on Android. Titles and sub-heads are `div`s, not headings. Chart images have empty `alt`.
- The 引言 in bold grey serif runs at 15.6 characters per line on a phone, and the topic page centres an eight-paragraph intro. [V] The researcher judged the first tiring and would not copy the second. [G]

### 2.2 聯合報新媒體中心

Pages: https://vip.udn.com/newmedia/2026/rage_on_threads/ , https://vip.udn.com/newmedia/2026/rage_on_threads/chapter3/ and https://vip.udn.com/newmedia/2023/poverty-in-taiwan/ . No paywall blocked them. [V]

- The first screen carries three teaser facts, with the number enlarged and coloured inside the sentence ("Threads每月文章數兩年約成長 21倍"). The reader gets scale and the question before scrolling. [V] rage_on_threads
- The sentence before a chart says what the metric does not mean: "而這裡的負向情緒指的並非「反對特定立場的比例」". [V] chapter3
- Peaks on a line chart are ringed and labelled with a date, a large number and a plain reading. The chart title itself is only a label, "聲量趨勢圖". [V] chapter3
- The methods box at the end is a list of numbered steps of one or two sentences each. [V] The researcher found it easier to scan than 報導者's appendix. [G]
- The phone version of a line chart labels only the first point, the turning point and the last. [V] poverty piece

Failures [V]: `text-align: justify` stretches a line holding "（Oxford University Press）" character by character at 390px; the poverty chart's y-axis starts at 250,000, which makes a 19% fall look like a collapse; a scrolling text card covers the sticky chart's title; the 2023 piece names `"Noto Serif TC"` for headings with no generic fallback, so digits in a heading fell back to a Times-like face, and it sets `<html lang="en">` on a Chinese page.

### 2.3 READr

Page: https://www.readr.tw/post/3053 [V]

- **報導重點摘要.** A bordered box under the credits holds three bullets of two to four lines each. [V] The researcher called it the clearest "state the point first" device in the Chinese-language study. [G] An ad widget sits inside the same box. [V]
- **System fonts for body text.** The computed body stack is `system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", sans-serif, …`. A mainstream zh-TW data desk already ships long-form body text on system fonts. [V]
- **A typed space between Han and Latin or digits**, as in "AI 需要多少電？" and "2030 年佔比 50%". 報導者, 聯合報 and 中央社 type none. [V]
- **Uncertain data drawn differently.** In one chart the 2029 and 2030 bars are faded, wrapped in a dashed box and tagged "未完全確認". [V]
- **A number made familiar.** "相當於再新增 0.9 座臺中火力發電廠". [V] Chart images carry `alt="3053_4"`, which says nothing. [V]

### 2.4 中央社 新聞小百科

Page: https://project.cna.com.tw/cards/20251008-cpblspectators/ [V]

- A header band holds the title, a two-sentence summary and "最新更新：2025/10/09 10:48". Eight cards follow, each with one image, one short heading that states a point, and one paragraph. [V]
- The font stack is `微軟正黑體, "Microsoft JhengHei", sans-serif`, and body text grows from 16px on desktop to 18px on a phone. [V] These names exist only on Windows, so Apple and Android devices get the browser default. [I]
- No methods section and no source line appear in the HTML. That is enough for an explainer, not for a benchmark report. [G]

### 2.5 Measured typography

All cells are [V] at the pages in §2.1 to §2.4.

| | 報導者 | 聯合報新媒體 | READr | 中央社 cards |
| --- | --- | --- | --- | --- |
| Body size | 18px | 18px | 18px | 16px desktop, 18px phone |
| Line-height | 2.11 | 2.0 | 2.0 | 1.8 |
| Letter-spacing | 0.6px | normal | 0.18px | 1px |
| Characters per line, desktop | 26 (31 at 1600px) | 34 | 33 | 25 |
| Characters per line, 390px phone | 17 | 19 | 19 | 17 |
| Alignment | start | justify | left | start |
| Paragraphs | block, 40px margins | block, 36px | block | block |
| Body face | 黑體 webfont | 黑體 webfont | system stack | system (JhengHei) |
| Heading face | 明體 webfont, title only | 黑體 or 明體 webfont | 黑體 | 黑體 |
| Space between Han and Latin | none | none | typed | none |
| Dark mode | no | fixed dark theme per project | no | no |

No site indents paragraphs. No site exceeds 34 characters per line. All four set body text at 18px on a phone. [V]

報導者's fonts are `Roboto Slab, Noto Sans TC, sans-serif, Tauhu Oo` for body text and `merriweather, source-han-serif-tc, serif` for titles, loaded from Adobe Typekit. Its open-source package confirms both. [V] https://raw.githubusercontent.com/twreporter/twreporter-npm-packages/master/packages/core/src/constants/font.js

W3C, "Requirements for Chinese Text Layout" (clreq), https://www.w3.org/TR/clreq/ [V, fetched]:

- §2.1.2: Taiwan and Hong Kong punctuation sits in the centre of its square, Mainland punctuation at the lower left. A Traditional Chinese page therefore needs `lang="zh-Hant-TW"` to get the right glyphs. [I] for the consequence.
- §3.1.1: Hei is "commonly used in headlines, signs…" and traditionally rare in body text, "though some publications now use it there". §6.1.3: Traditional Chinese does not hang punctuation in horizontal text.
- §6.3.3: the space between Han characters and Western letters or numerals is "no more than" a quarter em. §6.2.1.1: books use a two-em first-line indent and no gap between paragraphs, the opposite of the web desks above.
- clreq gives no number for line length or line-height. The common "25 to 40 characters, 1.7 to 2.0" rule is convention, and the observed sites sit at 25 to 34 characters and 1.8 to 2.1.

### 2.6 Font stack and type scale

The page's body stack is `system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", "PingFang TC", "Microsoft JhengHei", "Noto Sans TC", "Noto Sans CJK TC", sans-serif`. The survey recommended the same stack with "Source Han Sans TC" before `sans-serif`, which the page drops. Headings use the same family at weight 700, code uses `ui-monospace, "SF Mono", "Cascadia Mono", "Noto Sans Mono", monospace`, there is no serif face, and numbers use `font-variant-numeric: tabular-nums`. The reasoning is [I] from §2.5 and from platform knowledge that was not checked on those platforms.

- `system-ui` gives SF Pro with PingFang TC on Apple, Segoe UI with Microsoft JhengHei UI on Windows, and Roboto with Noto Sans CJK on Android. [I] READr ships nearly this stack for body text today. [V] §2.3
- On the Linux research machine, `fc-match` resolves `sans-serif:lang=zh-tw` to Noto Sans CJK TC, the installed family is named "Noto Sans CJK TC" rather than "Noto Sans TC", and PingFang TC is absent. [V, research machine] Both Noto names belong in the stack. [I]
- A 明體 title on system fonts is not safe as a default. Windows falls back to PMingLiU, one weight with synthesised bold, and Android builds vary. [I]

| Role | Survey recommendation, phone and desktop | Page, phone and desktop |
| --- | --- | --- |
| Title | 28px and 40px, line-height 1.3 | 28px and 44px, 1.25 |
| Deck | 18 to 19px and 20px, 1.7 | 18px and 20px, 1.7 |
| Section heading | 22 to 24px and 28px, 1.4 | 22px and 28px, 1.4 |
| Body | 18px, 1.8 to 1.9, at most 34em wide | 17 to 18px, 1.8, at most 34em wide |
| Box text | 16px and 16 to 17px, 1.7 | 16px, 1.7 |
| Captions and notes | 14px, 1.6 | 14px, 1.6 |
| Chart text | at least 12px | at least 12px |
| Big number | 32 to 40px and 40 to 56px | 36px and 52px |

Both use `text-align: start`, block paragraphs with no indent, letter-spacing from 0 to 0.02em, `line-break: strict` and `overflow-wrap: anywhere` for long model ids in a 19-character phone column, sizes in rem, and never `user-scalable=no`. These settings answer the failures in §2.1 and §2.2. [I] The page relies on browser zoom instead of 報導者's three-step text-size control. [G]

## 3. International practice

### 3.1 Data journalism

- **The Pudding**, "What makes writing more readable?" https://pudding.cool/2022/02/plain/ [V]. A "Plain Language on/off" switch gives two reading levels of the same article. At 390px the plain column is pushed mostly off the right edge and reads as clipped text. A widget lets the reader change the input, and one sentence reports the result. Its responsive scrollytelling note https://pudding.cool/process/responsive-scrollytelling/ [V, fetched] says "Whether scrollytelling increases interest and comprehension is up for debate." Hover on touch screens causes "inadvertent interactions", so hover should be replaced with "fixed text or annotation".
- **Archie Tse (NYT)**, "Why we are doing fewer interactives", Malofiej 2016 https://github.com/archietse/malofiej-2016 [V]. "If you make a tooltip or rollover, assume no one will ever see it. If content is important for readers to see, don't hide it." A later slide says "Most visuals are static."
- **NYT Upshot**, "When You Hear the Margin of Error Is Plus or Minus 3 Percent, Think 7 Instead" https://www.nytimes.com/2016/10/06/upshot/when-you-hear-the-margin-of-error-is-plus-or-minus-3-percent-think-7-instead.html [V, archive]. The headline is the finding and the instruction in one line. Real-world poll error "is about twice as big" as the stated margin, and the piece names the error sources the stated margin leaves out. For a benchmark, the parallel is that an interval covers the sampling of test items, not the quality of the references. [I]
- **NYT election needle, 2024** https://www.nytimes.com/interactive/2024/11/05/us/elections/results-president-forecast-needle.html [V, archive]. The reading is a word, then a number ("Leaning Trump / 73% CHANCE OF VICTORY"), and each estimate carries its range in the same line ("Trump 289 / 227 TO 341").
- **Washington Post polling averages** https://www.washingtonpost.com/elections/interactive/2024/presidential-polling-averages/ [V]. This is the closest journalistic match to several contenders that cannot be separated. The caveat sits in the same paragraph as the claim: "Every state is within a normal-sized polling error of 3.5 points and could go either way." Leads under one point print as "<1". The band is labelled on the chart, "90% confidence range", and one dot per poll keeps the raw data visible.
- **FiveThirtyEight 2020** https://web.archive.org/web/20201103120000/https://projects.fivethirtyeight.com/2020-election-forecast/ [V, archive]. A hedged word in the headline ("Biden is favored to win the election"), a grid of simulated maps as frequency framing, and two-part captions that say what a chart is and then how to read it.
- **Reuters Graphics** https://www.reuters.com/graphics/ and https://www.reuters.com/graphics/UKRAINE-CRISIS/DRONES/dwpkeyjwkpm/ [V]. Labels are drawn on the illustration with no legend, and "Drawings are not to scale" sits on the graphic. The drone page also fails: it is 31,092 px tall on a phone, its step captions appear twice in the page text, and three graphics carry alt text from another story ("A map showing shake intensity of the quake.").
- **Financial Times Visual Vocabulary** https://ft-interactive.github.io/visual-vocabulary/ [V] and its README https://github.com/Financial-Times/chart-doctor/tree/main/visual-vocabulary [V, fetched]. Ranking is for "where an item's position in an ordered list is more important than its absolute or relative value". By that test, models with overlapping intervals are a magnitude or distribution story, not a ranking. [I] The vocabulary has no uncertainty category. [V, fetched]
- **John Burn-Murdoch (FT)** https://eyemagazine.com/feature/article/conversation-with-john-burn-murdoch and https://gijn.org/stories/data-visualization-storytelling-tips-john-burn-murdoch/ [V]. Chart titles should make a point, and "a line of red in a sea of grey lines will immediately stand out. But if every line is a different color, nothing stands out at all."

### 3.2 Explanatory science and reports

- **Our World in Data** https://ourworldindata.org/child-mortality and https://ourworldindata.org/grapher/child-mortality [V]. A sticky section bar; Key Insights written as full-sentence findings; a box headed "WHAT YOU SHOULD KNOW ABOUT THIS DATA" at the end of each insight and under the data-page chart, saying which way the data are likely to be wrong; a data-page subtitle that holds the plain definition and the word "Estimated"; the source directly under the chart. On a phone, four of five insights hide in a sideways carousel.
- **Distill**, "How to Use t-SNE Effectively" https://distill.pub/2016/misread-tsne/ [V]. Headings are numbered lessons phrased as conclusions ("2. Cluster sizes in a t-SNE plot mean nothing"). Small multiples stack and stay legible on a phone.
- **Pew Research Center** https://www.pewresearch.org/internet/2025/04/03/how-the-us-public-and-ai-experts-view-artificial-intelligence/ [V]. Each key finding opens with a bold sentence and gives its numbers in brackets. Ties are worded "a similar share" and "alike". The report says what it could not measure: "We did not receive enough responses from Hispanic or Black experts to be able to report expert views by race and ethnicity". Its table of contents and "How we did this" are collapsed.
- **Stanford AI Index 2026** https://hai.stanford.edu/ai-index/2026-ai-index-report [V]. Ten numbered takeaways, each a sentence, a paragraph, a chart and a chapter link. Failures: print-sized chart images whose legends are unreadable at 390px, and "leads by just 2.7%" with no interval and no statement of whether the gap is real.

### 3.3 Guidance written for government

- **GOV.UK** https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/writing-guidelines/clear-structure/ and its clear-language page [V, fetched]. "Put the most important information first." Headings should not "be questions – they're hard to frontload and users want answers, not questions." "Do not use footnotes in your content." Specialist terms are allowed if they are explained the first time. Its figure that readers "only read 20 to 28% of text on a webpage" rests on 25 instrumented users in Nielsen Norman Group's study https://www.nngroup.com/articles/how-little-do-users-read/ [V, fetched], a small sample. [I]
- **UK Government Analysis Function**, "Communicating quality, uncertainty and change" https://analysisfunction.civilservice.gov.uk/policy-store/communicating-quality-uncertainty-and-change/ [V]. "Vital messages about quality – those that have a profound impact on what can be drawn from the numbers – should be presented up front." "Critical caveats or warnings should be included in the commentary besides the points that they relate to." [V, fetched] "Phrases like "care must be taken" and "exercise caution" are not sufficient by themselves". [V, fetched] Model wording for a change that is not real: "This decrease is not statistically significant and it is likely that the natural variation in the figures explains the change."
- **Analysis Function chart guidance** https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-charts/ and https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-colours-in-charts/ [V, fetched]. A headline title states the message and a statistical subtitle says what the data are. Small multiples share one scale. Focus charts highlight one series and grey the rest. Red, amber and green are out because "it is not possible to choose red, amber and green shades that have enough contrast with a white background", and "Colour should not be used as the only way to communicate information." Bars: "Always rank bars by value, unless there is a natural order".
- **ONS** https://www.ons.gov.uk/methodology/methodologytopicsandstatisticalconcepts/uncertaintyandhowwemeasureit [V, fetched]. Lay definitions of an interval, but also the sentence "there is a 95% chance that the true population value lies between…", which is the reading Franconeri et al. list as a common misinterpretation (§4.1). ONS chart titles https://service-manual.ons.gov.uk/data-visualisation/guidance/chart-text [V, fetched] should "sum up the main message shown in the chart in 10 words or less", and "Each chart must include the source of the data directly after the chart."
- **Briefing officials.** An unofficial guide by a former senior civil servant https://civilservant.org.uk/skills-submissions.html [V, fetched] orders a submission as Issue, Recommendation, Timing, Background, Argument, Presentation, and warns that ministers may "do no more than glance at" the reasons. No study of how officials read was found. That officials read only the summary is inferred from this guide and from Nielsen Norman Group. [I]
- **Nielsen Norman Group** on domain experts https://www.nngroup.com/articles/writing-domain-experts/ [V, fetched]. "Overstating outcomes diminishes credibility." "Show dates for time-sensitive information." For a mixed audience, "Use tooltips or links for definitions", which conflicts with Tse and the Pudding (§8.1).

### 3.4 Official statistics that publish ties

- **NAEP** https://www.nationsreportcard.gov/reports/reading/2024/g4_8/state-district-trends/?grade=4 [V]. The heading counts the real differences ("Lower fourth-grade reading scores in 5 states compared to 2022"), followed by "0 states scored higher; 5 states scored lower; and 47 states had no significant change in scores." The map legend has three classes [V, fetched], and "No significant change" gets equal visual standing. A standing note says "Not all apparent differences between estimates are statistically significant."
- **OECD PISA 2022** https://www.oecd.org/en/publications/pisa-2022-results-volume-i_53f23881-en/full-report/how-did-countries-perform-in-pisa_dc514907.html [V]. Each country row lists the countries that are "not statistically significantly different". Countries fall into three bands around, above and below the OECD mean, coloured light grey, blue and dark grey. A range of possible ranks replaces a single rank because "it is often not possible to determine an exact ranking". The report tells readers that "small differences that are not statistically significant or practically meaningful should not be considered".

## 4. Showing uncertainty and ties to lay readers

### 4.1 Research findings

| Study | Finding | Consequence for the page |
| --- | --- | --- |
| Belia, Fidler, Williams and Cumming 2005, PubMed 16392994 | 473 authors of published papers misjudged how error bars relate to significance and did not appreciate whether "the 2 means are independent or come from a repeated measures design". [V] | Readers cannot do the overlap test. Every model is scored on the same clips, so per-model intervals are the wrong tool for a difference, and the page uses the paired test. [I] |
| Newman and Scholl 2012, PubMed 22648655 | Viewers judge points inside a bar as more likely than points equally far outside it, with or without error bars. [V] | Argues against bars from zero. The page uses them anyway (§8.1). [G] |
| Correll and Gleicher 2014, PubMed 26356928, https://pmc.ncbi.nlm.nih.gov/articles/PMC6214189/ | Bars with error bars invite a binary "within the margin of error/outside of the margin of error" reading. Gradient and violin plots are suggested instead. [V] | A hard-edged whisker can read as "inside possible, outside impossible". [I] |
| Hullman, Resnick and Adar 2015, PubMed 26571487, https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0142444 | Hypothetical outcome plots gave "much more accurate judgments about plots of two and three quantities", and did worse on some one-variable trials. [V] | "Would A still beat B on other recordings?" is best answered with re-runs or a count. Not built (§8.2). [I] |
| Kay, Kola, Hullman and Munson 2016, https://www.mjskay.com/papers/chi_2016_uncertain_bus.pdf | A 20-dot quantile dotplot was "the most precise of all conditions"; estimates were "1-3 percentage points more precise". [V] | Countable dots work at small sizes. Not built. [I] |
| Hofman, Goldstein and Hullman 2020, https://mucollective.northwestern.edu/files/2020-Visualizing-Inferential-Uncertainty.pdf | Confidence intervals made readers overestimate effects and "underestimate variability in individual outcomes". [V] | A narrow interval on a mean error rate will be read as "this good on every clip". The page does not show clip-to-clip spread (§8.2). [I] |
| Joslyn and Savelli 2021, https://www.frontiersin.org/journals/computer-science/articles/10.3389/fcomp.2020.590232/pdf | Despite a prominent key, "36% of participants misinterpreted the upper bound as the daytime high temperature and the lower bound as the nighttime low." Blurred, transparent ends "did not help at all". Text aimed at the specific misreading helped. [V] | A legend does not protect an interval. The page states each conclusion in a sentence and says the interval is not the range between the best and worst clips. [I] |
| Franconeri, Padilla, Shah, Zacks and Hullman 2021, PubMed 34907835, https://data.europa.eu/sites/default/files/course/1.1_ScienceOfVisualDataCommunication.FranconeriEtAl2021.pdf | "comparing between subsets of values is slow"; viewers "misread error bars as depicting the edges of a range of data"; lay answers "were unaffected by the level of uncertainty around those means"; frequency framing helps low-numeracy readers most. [V] | One comparison per chart, with the grouping done for the reader. [I] |
| van der Bles et al. 2019 and 2020, PubMed 31218028 and 32205438 | Five experiments, n = 5,780, including a BBC News field experiment, found "only a small decrease in trust in numbers and trustworthiness of the source, and mostly for verbal uncertainty communication". [V] | Print the range beside the number. Do not replace it with "interpret with caution". [I] |
| Goldstein and Spiegelhalter 1996, https://jhanley.biostat.mcgill.ca/bios602/MultilevelData/league-tablesJRSS.pdf | Ranks "are particularly sensitive to sampling variability"; in their school example "about two-thirds of all possible comparisons do not allow separation"; a ranked list "lends any comparisons based on them an authority that they do not have". [V] | A sorted table will be reported as a ranking whatever the footnote says. State conclusions at the coarseness the data support, such as "in the leading group". [I] |

The Cambridge release on the van der Bles work https://www.cam.ac.uk/research/news/uncertainty-about-facts-can-be-reported-without-damaging-public-trust-in-news-study [V, fetched] gives the best-performing format as "an estimated 3.9% (between 3.7%–4.1%)". A longer verbal caveat "significantly diminished trust".

### 4.2 What fails

Taken together, the sources in §3 and §4.1 say these displays mislead [I, synthesis]: a sorted list, which is read as a ranking; bars with error bars; an interval explained only by a legend; a narrow interval on a mean, which is read as consistency; asking readers to judge overlap by eye; vague verbal caveats; colour as the only signal, and traffic lights; hover-only content and carousels; pinned scrollytelling; decimals that imply precision; and many colours or series in one chart.

Pew adds that the margin on a difference "is generally about twice that of the margin for an individual candidate", and "It is not enough for one candidate to be ahead by more than the margin of error". https://www.pewresearch.org/short-reads/2016/09/08/understanding-the-margin-of-error-in-election-polls/ [V, fetched] A gap wider than one model's interval can therefore still be noise. [I] That red and green imply pass and fail on a continuous score, and that readers infer precision from decimals, are both [I].

### 4.3 Wording a tie

- AP Stylebook polls entry, read only in a third-party copy https://ralphehanson.com/blog/ap_poll.html [V, fetched; undated copy]. A lead over twice the sampling error is "leading", between one and two times is "apparently leading" or "slightly ahead", and under the sampling error the candidates are "about even". The current Stylebook was not seen.
- The Washington Post writes "<1" and "could go either way"; Pew writes "a similar share" and "alike"; NAEP writes "No significant change"; the Analysis Function writes "not statistically significant". [V] at the URLs in §3.
- Arena's FAQ answers "Are the top two models clearly separated?" with a generated sentence: "The estimated rank ranges of GPT-6.3 Astra (Max) and Gemini 4 Carbon (High) do not overlap." [V] https://arena.ai/leaderboard/chat/text

### 4.4 What the page does with this

- It never asks the reader to compare intervals. It computes paired comparisons on the shared clips and prints the verdict. [I] from Belia and Franconeri.
- The verdict has two states. 分不出高下, "cannot be told apart", means the 95% interval of the paired difference includes zero. Otherwise the page prints the gap in 百分點. A footnote names the wrong reading: "這不表示兩者一樣好，只表示這批節目不足以分出勝負。" Two states rather than AP's three is a judgement. [G]
- Each leading-group row carries both the accent fill and a text tag (最低, 分不出高下), so the mark does not rest on colour. The group can be non-contiguous in sort order and is drawn that way. [I] from the Analysis Function colour rule.
- Every value prints as an estimate with its interval: the value in bold, the interval in small grey, and a bracket under the bar. [I] from van der Bles and the NYT needle.
- The method section says what the interval is estimated over (episodes), that it is approximate, and that "它不是最好與最差片段的分數" (it is not the range between the best and worst clips). [I] from Joslyn and Savelli. The FAQ asks "長條比較短的模型，就一定比較好嗎？" and answers "只有分得出高下的差距才算數". [I] from Goldstein and Spiegelhalter.

## 5. How AI benchmarks and ASR quality are presented today

### 5.1 Benchmark sites

All cells are [V] at the URLs given, except where marked.

| Site | Device worth taking | What misleads |
| --- | --- | --- |
| Artificial Analysis, speech to text https://artificialanalysis.ai/speech-to-text , method https://artificialanalysis.ai/methodology/speech-to-text | Every chart subtitle holds unit, plain definition and direction: "AA-WER v2.2 · % of words transcribed incorrectly · Lower is better". The version is in the metric name. | No interval on WER. The FAQ names a leader at 1.59% over 1.67% on a test of "~8 hours of audio". Each bar is a different brand colour. |
| Hugging Face Open ASR Leaderboard https://huggingface.co/spaces/hf-audio/open_asr_leaderboard | The multilingual tab has a "Coverage" column ("13/15"), "NA" in cells, and the rule for unsupported languages above the table. A separate metric is "never averaged with WER". | Strict ranks with medals and "Top 10" lines; 4.86 and 4.87 are ranks 4 and 5; "Average ER" mixes CER and WER languages. |
| Arena https://arena.ai/leaderboard/chat/text , method post https://arena.ai/blog/ranking-method [V, fetched] | Whiskers on bars; a FAQ sentence on whether the top two separate; a rank spread, where "two models are tied if their rank spreads overlap". | The default table ranks 1,503, 1,503, 1,501 and 1,501 as 8, 9, 10 and 11. The bar axis starts at 1,400. |
| Scale SEAL https://labs.scale.com/leaderboard/humanitys_last_exam | Each row has a number with its margin ("54.80 ±1.94"), a bar and a whisker, unchanged at 390px. | It states a tie-aware Rank (Upper Bound) rule, then prints 1 to 5 for rows that rule would tie at rank 2. Bars use a relative scale by default. |
| HELM https://crfm.stanford.edu/helm/capabilities/latest/#/leaderboard | None noted. | A bare table: three decimals on a 0 to 1 scale, no direction, no prose. |
| Epoch AI https://epoch.ai/benchmarks | Stat tiles with one explanatory sentence each; sentence chart titles; error bars; a "Common questions" list. | None noted. |
| METR https://metr.org/time-horizons/ | A definition with an example before any chart; a hatched band labelled "Measurements above 16 hrs are unreliable with our current task suite"; a FAQ that names misreadings and answers "No." first. | None noted. |
| SWE-bench https://www.swebench.com/ | None noted. | Two scores of 75.80 ranked 2 and 3. At 390px the score column is off-screen. |
| ARC Prize https://arcprize.org/leaderboard | "—" for empty cells, numbered footnotes for estimates, and results marked "preview" as unofficial. | None noted. |
| Vals AI https://www.vals.ai/benchmarks/vals_index | A dated sentence states the result above the chart. | "ranks first" on a 1.4-point lead. The "±" is one standard error, which a reader will likely take as a 95% interval. [I] |
| UK AI Security Institute https://www.aisi.gov.uk/frontier-ai-trends-report | A "Reading this report" section up front; bold one-sentence findings with figure pointers; "Small differences between data points should not be over-interpreted." | None noted. |

### 5.2 Explaining an error rate

All rows are [V].

| Source | Device |
| --- | --- |
| Stanford fairspeech https://fairspeech.stanford.edu | Never says "WER". It gives natural frequencies: "For every hundred words, the systems made 19 errors for white speakers compared to 35 errors for Black speakers". Axis ends read "worse ↑" and "← better". A click on a bar plays a clip and shows the transcript diff. |
| Microsoft Learn https://learn.microsoft.com/en-us/azure/ai-services/speech-service/how-to-custom-speech-evaluate-data | Two aligned lines with D, I and S brackets on the exact words, then "The word error rate from the previous example is 60%." |
| Hugging Face audio course https://huggingface.co/learn/audio-course/chapter5/evaluation | An aligned table with a label row. It explains why WER has no upper limit: "10 / 2 = 5, or 500%!" |
| Artificial Analysis methodology | One sentence holds all three error types, ending "WER = 3 ÷ 6 = 50%". |
| Speechmatics https://docs.speechmatics.com/speech-to-text/accuracy-benchmarking | The same pair scores 41% before normalisation and 8% after. It also defines "Accuracy = 100 − WER". |
| Google Cloud https://cloud.google.com/speech-to-text/docs/speech-accuracy | "The WER can be greater than 100% in situations with very low accuracy". |
| Wikipedia https://en.wikipedia.org/wiki/Word_error_rate | "the word accuracy can be smaller than 0.0". |
| Gladia https://www.gladia.io/blog/what-is-wer | "WER measures string differences, not meaning or usability". |

Reading across them [I]: the clearest worked example is two aligned lines with the error types marked on the words and the count as a fraction. The clearest public number is "N errors for every 100 words", which needs no direction label and still parses above 100. Only Wikipedia states that accuracy can fall below zero, and no vendor page warns about it.

The page takes the aligned example with S, D and I marked by shape and colour, and the arithmetic written as counts divided by the reference length, all computed by the real scorer at build time. It also takes the "每 100 個字要改 N 處" reading and an example of a looping output above 100%. The click-to-hear device is not on the public page, because benchmark audio, captions and model transcripts are not published. The example component accepts a real clip for the gated site later. [G]

### 5.3 Scoring against a different written form

- Breeze-ASR-26 model card https://huggingface.co/MediaTek-Research/Breeze-ASR-26 [V]: "a perfect Taigi ASR system would not necessarily achieve 0% CER on Mandarin transcriptions. Absolute CER values should therefore be interpreted carefully and used for relative system comparison rather than as a measure of absolute transcription accuracy." This is the most useful lay explanation of the problem found, and it comes from Taiwan. [G]
- "Does Whisper Understand Swiss German?" https://arxiv.org/html/2404.19310v2 [V] calls writing Swiss German speech in Standard German "not a transcription task, but rather a translation task".
- Meta's Hokkien post https://ai.meta.com/blog/ai-translation-hokkien/ [V] calls Hokkien a language that "lacks a standard written form". A Taiwan audience may object, because 教育部 recommended characters and Tâi-lô exist and the same post uses Tâi-lô. [I] Breeze's wording is the safer model. [G] The Whisper model card https://huggingface.co/openai/whisper-large-v3 [V] defines transcription as output in the audio's language and translation as output in another.

The page follows Breeze. Its rendering note says CER here is "與華語字幕的差距，不是聽寫正確率". Taigi and Hakka tiles, chart titles and table headers carry "對照華語字幕". One example shows two outputs that both render the Taigi sentence correctly, one as Mandarin with different wording and one as the Taigi written as spoken, scoring very differently against the Mandarin caption.

### 5.4 Five ways the numbers mislead

The benchmark survey recorded seven patterns. Five concern how numbers are shown, and two concern where they sit on the page.

1. **Unique ranks inside the noise.** SWE-bench, the Open ASR Leaderboard (4.86 against 4.87), Artificial Analysis (1.59 against 1.67 on about 8 hours of audio, with a winner named), Vals ("ranks first" at +1.4 with ±1.1 standard error) and SEAL. [V] for each display; [I] that the gaps are inside the noise where no interval is published. The page prints no rank and marks the leading group from the paired test.
2. **Visual precision the data lacks.** Truncated axes (Arena from 1,400; SEAL's relative scale), two or three decimals (HELM, Artificial Analysis), medals and Top-10 lines (Open ASR Leaderboard), and a "±" that means one standard error (Vals). [V] The page draws bars from zero, prints one decimal and names its intervals as 95%.
3. **Accuracy framing and blurred percentages.** Speechmatics, AssemblyAI https://www.assemblyai.com/blog/word-error-rate and Deepgram https://deepgram.com/product/speech-to-text (">90% word recognition rate (1 - WER)") define accuracy as 100 minus WER with no warning that WER can pass 100. Relative and absolute change are blurred by the Washington Post ("3 percent less likely to get accurate responses", https://www.washingtonpost.com/graphics/2018/business/alexa-does-not-understand-your-accent/), NIST ("solves over 20% more tasks", https://www.nist.gov/news-events/news/2025/09/caisi-evaluation-deepseek-ai-models-finds-shortcomings-and-risks) and MediaTek ("增進 56%", §6.1). [V] The page never subtracts a rate from 100 and writes differences in 百分點.
4. **One average over unlike things.** The Open ASR Leaderboard's "Average ER" mixes CER and WER languages and a differently scored Hindi; Artificial Analysis's index blends three English datasets 50/25/25; HELM reports a "Mean score". [V] That this hides weak languages is [I]. The page gives no cross-language number, and its spread figure tells the reader not to compare rows.
5. **Direction and scale left to the reader.** HELM prints 0.819 with no direction; ML-SUPERB https://multilingual.superbbenchmark.org/leaderboard puts unmarked CER and Acc columns side by side; the AINA Catalan card https://huggingface.co/projecte-aina/whisper-large-v3-ca-3catparla gives "Test Result: 0.96", which could be 0.96% or 96%. [V] The page puts metric and direction in every chart subtitle and table header.

The other two patterns are a first phone screen with no finding on it (Artificial Analysis and the Open ASR Leaderboard; SWE-bench and HELM lose their score columns at 390px), and a method that sits on another page or is stated but not applied (SEAL). [V] The page puts the headline tiles and the caveat box first and keeps the method on the same page.

## 6. The vocabulary Taiwan readers expect

### 6.1 What public text says

All rows are [V] at the URLs given.

| Source | Wording | Metric or test set named |
| --- | --- | --- |
| MediaTek press release on Breeze ASR 25, 2025-07-01 https://www.mediatek.com/zh-tw/press-room/mediatek-research-unveils-mr-breeze-asr-25-an-open-source-ai-model-for-taiwanese-speech | "其精準度相較於 OpenAI 的 Whisper 提升近 10%、中英語轉換表現（Code-switching）則增進 56%" | No metric |
| Breeze-ASR-25 model card https://huggingface.co/MediaTek-Research/Breeze-ASR-25 | A WER table with "CSZS-zh-en 29.49 ... 13.01 (-55.88%)" | Yes |
| 1111 產經新聞, 2026-06-05, on Breeze ASR 26 https://www.1111.com.tw/news/jobns/166167 | "台語辨識率破95%"; "使用真平出版社台語教材及工研院測試文本進行驗證，整體台語辨識率已突破95%" | Test material, no metric |
| Breeze-ASR-26 model card https://huggingface.co/MediaTek-Research/Breeze-ASR-26 | "Average CER (%) 30.13"; "Lower CER = better performance" | Yes, 30 clips |
| 科技新報, 2026-03-12 https://finance.technews.tw/2026/03/12/taiwan-mobile-bronci-myvoca/ | "經客製化調教後模型正確率最高可達 97%" | No |
| iThome company release https://www.ithome.com.tw/pr/165504 | "達到超過95%的辨識準確率" | No |
| 數位時代 https://www.bnext.com.tw/article/45143/cyberon | "平均辨識率達98%（非第三方數據，為公司自行評測）" | No; the reporter flags it as self-reported |
| iThome, 2026-12-04, on Taiwan Tongues ASR CE https://www.ithome.com.tw/news/181028 and repo https://github.com/adi-gov-tw/Taiwan-Tongues-ASR-CE | No accuracy figure; the repo names only "CER 評估" | CER tool, no published score |
| Google Cloud, zh-TW https://cloud.google.com/speech-to-text/docs/speech-accuracy?hl=zh-tw | "字詞錯誤率 (WER)" and "錯字率 (WER)" on one page | Definition |
| Microsoft Learn, zh-TW https://learn.microsoft.com/zh-tw/azure/ai-services/speech-service/how-to-custom-speech-evaluate-data | "字組錯誤率 (WER)" and "詞錯率（WER）" on one page | Definition |

Findings:

1. Public Taiwan text about speech recognition uses higher-is-better words almost entirely: 辨識率, 正確率, 準確率, 辨識準確率 and 精準度. The values quoted are 95%, 97% and 98%, usually with "最高可達" or "突破". [V]
2. None of the five commercial or university claims names its metric. One names its test material, and one article flags its number as self-reported. [V]
3. Error-rate words appear in model cards, code and vendor documentation. No Chinese term is settled: 字錯誤率, 字元錯誤率, 字錯率, 字詞錯誤率, 字組錯誤率, 詞錯率 and 錯字率 all occur, the last four as renderings of WER. [V] Competition papers use 字元錯誤率 and 音節錯誤率 according to search summaries only. [I]
4. One model carries both kinds of number: Breeze ASR 26 at 30.13% CER on its own card and "辨識率 95%" in a news release about textbook material. [V] for both figures. They share neither test audio nor metric. [I] Likewise MediaTek's "56%" matches the Breeze-ASR-25 card's −55.88% relative WER reduction on one dataset, published as a rise in 精準度. [V] for the numbers; [I] for the link.
5. Four searches found no official page of 數位發展部, 客委會, 文化部 or 國科會 that quotes a Taigi or Hakka recognition score. Government communication found was about corpus size, for example "新增約2000萬tokens高品質客語訓練語料" (自由時報, https://ec.ltn.com.tw/article/breakingnews/5515962). [V] for the article; [I] for the absence, which is a search result and not proof.

### 6.2 What it means for the page's wording

An official will arrive expecting a figure in the 90s. A Taigi "CER 30%" will be read as "70% 正確率" and set against a vendor's 95%, although the two share no test audio, no reference type and no metric. [I] "正確率 = 100 − CER" also breaks when insertions push CER over 100. For Taigi and Hakka it turns distance from a Mandarin rendering into a claim of correctness that even a perfect system could not reach. [I]

The page therefore does the following. Each choice is [G] unless marked.

- It names the metric every time, as 字元錯誤率（CER） or 詞錯誤率（WER）, with 越低越好. These are the terms the repository's README already uses. Of the renderings found in public text, 字錯誤率 and 詞錯率 are the closest; 字元錯誤率 and 詞錯誤率 were not among them. [V] for what was found.
- It never uses 辨識率, 正確率 or 準確率 for a result. These words appear only in FAQ questions that quote the reader's expectation. "CER …，就是正確率 … 嗎？" is answered "不是", because an error rate "可以超過 100%，不能用 100 去減". "廠商說辨識率超過 95%，這裡怎麼差這麼多？" is answered by saying that the two numbers cannot be set side by side.
- It explains an error rate once in plain words in the method: "CER 20% 就是每 100 個字要改 20 處". [I] from fairspeech.
- It writes differences between models in 百分點, never as a percent change. [I] from MediaTek's example and 報導者's practice.
- It labels Taigi and Hakka scores "對照華語字幕" in tiles, chart titles and table headers. [I] from Breeze-ASR-26.

## 7. Devices adopted and rejected

### 7.1 Adopted

| Device | Source | Where on the page |
| --- | --- | --- |
| Centred one-claim title, tags for date, status and scoring version, and a one-sentence deck | Launch posts (§1.2); version in the metric name at Artificial Analysis and Hugging Face (§5.1) | Hero |
| Headline numbers before explanation, each naming its metric, with the 95% interval directly under and a leading-group line giving count, range and names when models tie | Launch posts (§1.2); 聯合報 teaser facts (§2.2); Epoch tiles (§5.1); the Cambridge format (§4.1); PISA and NAEP (§3.4) | `stats` tiles |
| A three-item caveat box directly under the tiles | Analysis Function "up front" (§3.3); READr 報導重點摘要 (§2.3); UK AISI "Reading this report" (§5.1) | `caveats` |
| Key findings, each a bold lead sentence and one or two sentences with numbers | Pew and AI Index (§3.2); UK AISI (§5.1) | `findings` |
| Headings that state the finding with its numbers | 報導者 elections piece (§2.1); OWID and Distill (§3.2); NAEP (§3.4) | `heading` blocks |
| Numbers in prose beside every chart, so the chart is never their only carrier | 報導者 motorcycle piece (§2.1) | `prose` blocks |
| Chart anatomy: hairline, bold title top-left, subtitle with metric and "越低越好 / lower is better", legend under the title, plot, caption, notes in small grey | 報導者 (§2.1); OpenAI (§1.2); Analysis Function two titles (§3.3); Artificial Analysis subtitles (§5.1); fairspeech axis (§5.2) | Every chart |
| Horizontal bars from zero, sorted by error rate, with the value printed at the bar end | Anthropic bars (§1.2); Analysis Function "rank bars by value" (§3.3) | `bars` |
| The interval as numbers beside each value, plus a bracket under the bar | SEAL rows (§5.1); NYT needle (§3.1) | `bars`, `pair`, `table` |
| One accent for the leading group, grey for the rest, a text tag on each accented row, shape as well as colour, no red or green | Burn-Murdoch (§3.1); Analysis Function focus charts and colour rules (§3.3); PISA bands (§3.4) | `bars`, `spread`, `table` |
| A comparison verdict computed and printed in words | Arena FAQ (§4.3); Belia and Franconeri (§4.1) | `pair` charts, prose, method |
| Unclaimed languages as a separate hatched or hollow group, or listed under the chart | Open ASR Leaderboard coverage and "NA" (§5.1); METR hatched band (§5.1) | `bars`, `spread`, `table` |
| All four languages in one figure with a row per model and a cell per language (printed value, a dot on a common 0 to 100% strip), each row opening the model's details; the caption says the columns cannot be compared | Artificial Analysis's slot per model (§9.2); The Economist's table as picker (§9.3); "Average ER" as the counter-example (§5.4). It replaced a dot-row figure in which no dot could be named (§9.1) | `matrix` |
| Worked examples with S, D and I marked and the arithmetic in words; a loop above 100%; a Taigi sentence against a Mandarin caption | Microsoft Learn, Hugging Face course and Google Cloud (§5.2); Breeze-ASR-26 (§5.3) | `example` blocks |
| "每 100 個字要改 N 處" as the plain reading of an error rate | fairspeech (§5.2) | Method |
| A FAQ of wrong readings, each answered first | METR and Epoch (§5.1) | `faq` |
| A standing note under every chart and the table, and a rendering note under Taigi and Hakka | 報導者 caveat stated three times (§2.1); Analysis Function (§3.3); OWID (§3.2) | Charts, `table` |
| A complete HTML table with a tint on every leading-group cell, "—" for missing, the language code in small monospace, no ranks, sort on click | OpenAI, Anthropic and Google tables (§1.2); ARC Prize (§5.1) | `table` |
| Method and numbered footnotes at the end, always expanded | Launch posts (§1.2); 報導者 appendix (§2.1); 聯合報 numbered steps (§2.2) | `method`, `footnotes` |
| Sticky section navigation | Launch posts (§1.2); OWID (§3.2) | Top bar |
| Static HTML and SVG charts, text of at least 12px, nothing hover-only, readable with JavaScript off and in print, with a text alternative that states the numbers | Tse and the Pudding (§3.1); 報導者 bitmap failure (§2.1); AI Index (§3.2); Reuters, 報導者 and READr alt text (§3.1, §2.1, §2.3) | All charts |
| On a phone the table scrolls inside its own box with the model column sticky | OpenAI phone tables (§1.2); SWE-bench and HELM losing columns (§5.4) | `table` |
| System font stack, `lang="zh-Hant-TW"`, the measured type scale, start alignment, rem sizes, a typed space between Han and Latin or digits | READr, clreq and the measured sites (§2.3, §2.5, §2.6) | Stylesheet and copy |
| A training-data column for every model, in one neutral vocabulary taken from the registry, with each label's basis listed under the table | None of the benchmark sites in §5.1 was seen printing this per model [I]; the owner asked for it, and one vocabulary for all avoids singling a model out [G] | `table` |
| A release date and a link to each model's own page | Launch-post tables name the versions compared (§1.2); Nielsen Norman Group "Show dates" (§3.3) | `table` |
| A dated snapshot note on commercial API results | Nielsen Norman Group "Show dates" (§3.3); Vals dated sentence (§5.1) | `footnotes` |
| The dense layer linked, not inlined: pairwise comparisons, errors by episode, error types | OWID, Pew and AI Index layering (§3.2) | `links` to the data explorer |

### 7.2 Rejected

| Device | Source | Why not |
| --- | --- | --- |
| Rank numbers, medals, Top-10 lines | Open ASR Leaderboard, SWE-bench, SEAL, Arena (§5.1) | A ranked list gains "an authority that they do not have" (§4.1), and the gaps sit inside the noise (§5.4). |
| A range of ranks such as "1st to 4th" | PISA (§3.4); Arena method (§5.1) | The page prints no rank in any form, and the leading group says the same in words. [G] |
| Bars ordered and coloured to feature one maker | Anthropic (§1.2) | A benchmark has no house model. [G] |
| The best cell bolded on any difference | Anthropic (§1.3) | It bolds 80.9% over 80.8%. The tint goes to the whole leading group instead. |
| Caveats only in footnotes or system cards | Launch posts (§1.3) | The Analysis Function wants vital caveats "up front" (§3.3). |
| Tables and charts as images | Anthropic and Google (§1.2); 報導者, READr, AI Index (§2.1, §2.3, §3.2) | Notes baked into an image shrink to about 8px on a phone. Images cannot be searched or read aloud. [I] |
| Webfonts, a serif title, `text-align: justify` | 報導者 and 聯合報 (§2.1, §2.2) | The page makes no external request, a system serif fails on Windows and Android [I], and justified text stretches mixed Chinese and Latin lines on a phone. |
| Truncated or relative axes, two or three decimals | Arena and SEAL (§5.1); 聯合報 poverty chart (§2.2); HELM and Artificial Analysis (§5.4) | They make small gaps look large and claim precision the data lacks. The page draws from zero and prints one decimal. |
| One colour per model, or red, amber and green | Artificial Analysis (§5.1); Analysis Function (§3.3) | Nothing stands out, red, amber and green fail contrast, and colour cannot be the only signal. |
| Hover tooltips, carousels, collapsed method | Nielsen Norman Group (§3.3); OWID phone layout and Pew (§3.2) | "assume no one will ever see it" (Tse, §3.1). Officials print, so the method stays expanded. [G] |
| Pinned scrollytelling | 聯合報 poverty piece (§2.2); Reuters (§3.1) | The benefit is "up for debate", and the Reuters page is 31,092 px on a phone. |
| A plain-language switch with two texts | The Pudding (§3.1) | It is clipped at 390px. The page is written plainly once. [G] |
| "Accuracy" or 正確率 as 100 minus the error rate | Speechmatics, AssemblyAI, Deepgram (§5.4); Taiwan releases (§6.1) | Rates can pass 100, and Taigi and Hakka have a floor above zero (§5.3, §6.2). |
| One average across languages | Open ASR Leaderboard, Artificial Analysis, HELM (§5.4) | The four tasks differ, and `03-methodology.md` §1.2 recommends no cross-language headline. |
| A fading band or gradient for the interval | Correll and Gleicher (§4.1) | Joslyn and Savelli found blurred ends "did not help at all". The page uses printed numbers and a sentence. [I] |
| A dot with an interval in place of each bar | Synthesis from Newman and Scholl (§4.1) | The launch-post bar with a printed value was kept by choice. This is open (§8.1). [G] |
| Alphabetical order inside a group, or a shaded strip for the leading group | International synthesis (§4.4) | The group can be non-contiguous in error-rate order, and the Analysis Function sorts by value. [G] |
| Three-step verdict wording such as clearly better, probably better, no real difference | AP (§4.3) | The paired test gives two states at 95%. A middle class needs a second threshold. [G] |
| Win frequencies ("A beats B 6 times in 10"), 20-dot strips, outcome plots | Hullman and Kay (§4.1); FiveThirtyEight (§3.1); Anthropic note 3 (§1.2) | Not specified for this release. This is open (§8.2). [G] |
| Questions as section headings | The Pudding and Pew (§3.1, §3.2) | GOV.UK: "users want answers, not questions" (§3.3). Questions appear only in the FAQ. |
| A click on a bar plays the clip and shows the transcript | fairspeech (§5.2) | Benchmark audio, captions and model transcripts are not published (`AGENTS.md`). The component takes a real clip on the gated site only. |
| A relative change written as a percent ("增進 56%") | MediaTek (§6.1) | Readers cannot tell it from percentage points. |
| A text-size control, a reading-progress bar, a reading time | 報導者, READr, 聯合報 (§2.1 to §2.3) | Not built. Browser zoom works because sizes are in rem. [G] |

## 8. Open questions and what was not tested

### 8.1 Where the sources disagree

- **Arena and ties.** The international pass cites Arena's method post as a display that publishes ties: "two models are tied if their rank spreads overlap". [V, fetched] The benchmark pass saw the live leaderboard print a strict rank column with no rank spread in the default view [V], and read in the same post that "There are no ties in the rank column: each model is assigned a unique rank." [V, fetched] Treat Arena as a method that defines ties, not a display that shows them. [I]
- **Bars or dots.** The international synthesis says never to draw estimates as bars from zero, after Newman and Scholl and after Correll and Gleicher. The benchmark pass calls SEAL's row of number, margin, bar and whisker the most phone-friendly uncertainty display seen. The launch form uses bars, and the page uses bars with printed intervals. No study read compared these for this audience. [G] On the interval's edge, Correll and Gleicher suggest gradient plots, but Joslyn and Savelli found blurred ends did not help non-experts. [V] for both.
- **Order.** The Analysis Function says "Always rank bars by value, unless there is a natural order". [V, fetched] The international synthesis says to list a tied group in a stated neutral order. [I] The page sorts by value.
- **Footnotes.** GOV.UK says "Do not use footnotes in your content." [V, fetched] The launch posts use them, and the page does too, with vital caveats kept in the box and the standing notes and detail kept in footnotes. Whether officials accept this is untested. [G]
- **Questions as headings.** GOV.UK rejects them. The Pudding and Pew's short reads [V, fetched], and Epoch and METR [V], use them for general readers. The right choice likely depends on the audience. [I]
- **Tooltips for definitions.** Nielsen Norman Group recommends them for mixed audiences, and the Pudding warns against hover on touch screens [V, fetched], as does Tse [V].
- **Wording an interval.** ONS writes "there is a 95% chance that the true population value lies between…" [V, fetched], which Franconeri et al. list as a common misinterpretation [V]. An early draft of the page's method said the true error rate "大概落在區間內" ("probably lies inside"), close to the ONS wording. The page now says what the interval expresses without a probability claim: "它表示這個數字有多不確定：…換一批同類節目，結果會變動；區間越寬，越不確定". [G]
- **Space between Han and Latin.** READr types one, and 報導者, 聯合報 and 中央社 type none [V]; clreq allows up to a quarter em [V, fetched]. The page types one, as READr does. [G]

### 8.2 Not tested

- No study found tests grouped or tied displays against sorted tables with lay readers. The case rests on the league-table critique and on practice at PISA, NAEP and Arena. [I]
- No paper read tests whether a fading band or a 20-dot strip reads better at phone width for a dozen models at once. Kay et al. tested one distribution per row. [V] for the paper; [I] for the gap.
- No human official, member of the public or developer has been tested on this page. Three language-model readers, each given only the built page and one role (an agency section chief on a desktop, a member of the public on a phone, an ASR engineer), were asked what they understood and where they stumbled. [V] for what they wrote; a simulated reader is weak evidence about real ones. [I] What they tripped on, and what changed:
  - The phone reader stopped before the FAQ and agreed that the lowest Taigi CER means "about 76% right". The caveat box under the tiles now names that reading and says why it is wrong.
  - Two readers took 最低 and 明顯低於 to mean worst, because 越低越好 first appeared on the charts. The tile label, the bar tag and the deck now carry the direction.
  - All three read a leading group that skips a model as an error. The chart now prints a note naming the skipped models and saying the comparison is paired, and the tile no longer prints the group's range.
  - The engineer found a heading that overstated the tie between open models and APIs, a heading that was false for one Taigi-trained model, a sentence that pointed at an unclaimed model as "third lowest", and a difference that did not equal the difference of the two printed rates. All four were rewritten, and differences are now taken between the rates as printed.
  - Both lay readers saw the interval bracket under the bar as separate data. It stays under the bar, closer to it, with a subtitle and legend that say what it is; drawn through the bar it hid where the bar ends.
  - Nobody could tell who made the page; an about line was added. The repeated standing note was called repetitive and stays, because the project requires it wherever a score is shown.
- A second round, on the build with the matrix overview and the phone layout, gave three new readers the same roles; the member of the public read phone-width captures from the top and reported first what a minute of scrolling had taught. [V] for what they wrote; the same weakness applies. [I]
  - In a minute the phone reader reached the key results, could say what was compared and that Taigi and Hakka are far apart, and refused "76% right" by quoting the caveat box, but could not say what 24.2% does mean until the worked example much further down. The caveat box now links to the example.
  - All three named the model behind marks in the overview and followed one model across the four languages. All three also said they read the printed numbers, not the dots: on a common 0 to 100% strip the Mandarin and English dots sit in nearly the same place. The strip shows the spread per language, which is the block's title, and nothing finer.
  - The phone reader met about nine screens of near-identical table cards. At phone width the cards now sit behind one control, closed by default.
  - The official read `nan`, the language code sent for Taigi, as "not a number". Codes in cells are now labelled.
  - The engineer found a release-date cell that read "—" for two models whose weights the FAQ dated, a sentence that said episodes "cannot be in" a model's training data before the upload-date caveat arrived, a note on the models listed apart that gave two causes for their scores as if they were one, and two counts of "models that claim" a language that silently left out the models listed apart. All were rewritten; the weights date is printed with its own label when no release date is known.
  - The official and the engineer both saw hatching mean "over 100%" in the overview and "not claimed" in the bar charts. Hatching now means only "not claimed".
  - Not changed: the official and the engineer asked for cost, speed, licences, a usability threshold and a human-checked sample of the captions. The benchmark has not measured them, so the page does not print them.
- The page does not show how much a model's error rate varies from clip to clip, which Hofman et al. say a narrow interval hides. Errors by episode are only in the linked explorer. [I]
- The method says what the interval is estimated over and that it "不包含字幕本身的錯誤" (does not include errors in the captions themselves), as the NYT and Pew pieces do for polls. How large the caption error is has not been measured. [I]
- The leading group comes from pairwise tests with no correction for multiple comparisons, as the method states. As the number of models grows, the chance that some pair separates by chance grows. [I] When a pair has no interval because there are too few episodes, the build treats it as level and warns.
- The win-frequency reading recommended for the general public ("A beats B about 6 times in 10") was not built. [G]
- No surveyed Chinese-language site offers a user-switchable dark mode. [V] The page has one anyway, with contrast targets from its own spec rather than from any surveyed precedent. [G]
- That officials read only the summary is inferred; no study of officials was found. [I]

### 8.3 Not obtained

- **Chinese-language desks.** 天下雜誌 (web.cw.com.tw, www.cw.com.tw) returned HTTP 403 and a Cloudflare check, so nothing about it is recorded. 端傳媒's homepage loaded, but no data piece was studied. 關鍵評論網 was not studied, and medium.com/twreporter was not read.
- **International outlets.** nytimes.com returned HTTP 403, so two pages were read through web.archive.org. economist.com/graphic-detail, The Economist's Medium post on chart mistakes and bloomberg.com/graphics were blocked. ft.com articles are paywalled, so the FT is covered only through its Visual Vocabulary and two interviews. reuters.com new-style article URLs returned HTTP 401, so Reuters' wording of poll uncertainty was not seen. projects.fivethirtyeight.com redirects away, so a 2020 archive capture was read. Our World in Data publishes no style guide that two searches could find.
- **Style and research sources.** The AP Stylebook is paywalled. Only a third-party copy and a search excerpt of an AP story were seen, and the abcnews copy of that story returned 404. pnas.org returned HTTP 403, so the van der Bles 2020 abstract came from PubMed. The studies Burn-Murdoch relays, Koenecke et al. 2020 in PNAS, the Stanford AI Index PDFs, the Institute for Government submissions PDF and the digital.gov sub-pages on sentences and jargon were not opened.
- **Benchmark and ASR sites.** arena.ai's methodology, FAQ and how-it-works pages hit a Cloudflare challenge and HTTP 429. The international pass could not load the leaderboard either, and the benchmark pass loaded it before the block. picovoice.ai/blog/word-error-rate/ returned 404. deepgram.com/learn/what-is-word-error-rate and commonvoice.mozilla.org/en/datasets redirect elsewhere, and paperswithcode.com state-of-the-art pages redirect to Hugging Face trending papers.
- **Government reports.** A guessed gov.wales URL for the Welsh Language Technology Action Plan final report returned a stub. Irish, Basque, Sami and Catalan government reports were not studied. Four searches found no official 數位發展部, 客委會, 文化部 or 國科會 page quoting a Taigi or Hakka recognition score.

## 9. Identifying a model in a chart

The overview figure `spread` (§7.1) draws one dot per model per language on a shared 0 to 100% axis. A reader of the draft could not tell which dot was which model. This section records how dense comparison pages name each mark and what the figure should become. Pages were rendered on the research date at 1280 and 390 px, with touch emulated at 390. A replacement passes if a reader, without hovering, on a phone and on a desktop, can name the model behind any mark and follow one model across the four languages.

### 9.1 Why the current figure cannot simply gain labels

- The dots carry no model name, title or link, and the plot is hidden from screen readers. [V] on the draft.
- The Mandarin and English rows are too dense. At 1280px, 13 of 18 Mandarin dots fall inside 24px, and neighbouring dots are a median 2.6px apart. At 390px it is 14 dots, 1.1px apart. Taigi and Hakka are looser, with 4 to 6 dots in 24px. [V], measured from each dot's position and the plot width.
- 24px is the WCAG 2.5.8 minimum target size. No label placement can name 13 dots in that width, and no tap can tell them apart. [I]

### 9.2 Artificial Analysis

All items are [V] at https://artificialanalysis.ai/speech-to-text/non-streaming (where `/speech-to-text` redirects), https://artificialanalysis.ai/models, one model page under it, and https://artificialanalysis.ai/leaderboards/models.

- **A slot per model.** Every bar chart prints the model name under its bar, the value on the bar to one decimal, and a maker logo between bar and name. The 11px names are rotated 60° and balanced over up to three lines. Main charts hold 24 to 27 bars, 27 to 30px wide. A settings menu offers "Label size", default "11px".
- **The scatter labels every point.** The error-rate-against-price scatter prints all 27 names at 11px beside 12px dots, some with short leader lines. Four pairs of text boxes overlap at 1280px, and fifteen overlap at 390px, where the plot shrinks to 320px.
- **Colour is the maker.** In one chart three Mistral models share a red and four Google models share a green. A maker keeps its colour across charts, and the scatter's legend lists makers, not models.
- **Hover and tap add precision, not identity.** Hover shows logo, name and two decimals ("1.67%" over a bar labelled "1.7%"). A phone tap shows the same card, and a tap elsewhere closes it. Speech-page bars do not navigate. On the language-model page each name links to the model's own page.
- **A default subset and a picker.** Charts open at "27 of 83 models", with a searchable list and the buttons "Clear", "Select all", "Reset (to default)", "Save" and "Load". On the speech page a change reaches only the sibling chart that shares the list, and a reload loses it. On the language-model page it reaches all 14 charts that share the list and is written into the URL as `?models=`.
- **Focus on a model's own page.** That page redraws every chart with the model at full opacity and every other mark at 0.4, all still labelled. This is how the site lets a reader follow one model across charts.
- **The table.** In the language-model table the model column is sticky at 390px. Names wrap and are never cut, and a maker-colour stripe on each row ties the row to the charts. The speech table's "Details ↗" opens a maker page, not a model page.
- **Phone.** Main charts keep their 972px width and scroll sideways, so 11 of 27 names are in view. A two-line clamp cuts "Mistral Voxtral Small Transcribe 3.1" to "Mistral Voxtral Small Transcrib…". The three summary cards fit 12 to 14 rotated names into 316px, and the names crowd each other.
- **Without script, and as an image.** With JavaScript off every chart is an empty frame under its title, while the 64-row table renders. "Download chart as image" keeps the title, the subtitle with "Lower is better", every name, logo and value. It drops the y-axis numbers and the note that only 27 of 83 models are shown, and it puts the date only in the file name.

Reading [G]: the site names a mark by giving it a slot of its own and printing the name there. Colour, logos and hover are extras. In a vertical bar chart that costs rotated, clamped 11px names and sideways scrolling on a phone.

### 9.3 Other sites

- **Our World in Data** https://ourworldindata.org/grapher/life-expectancy [V]. Line-end names replace the legend. With 18 countries, all 18 names show at 12px on a desktop and 10.5px on a phone. They are stacked in value order with bent leader lines, so they never collide. The PNG and SVG exports need no sign-in and keep every name. With script off the page shows a static labelled image. The scatter https://ourworldindata.org/grapher/life-expectancy-vs-gdp-per-capita labels 18 of 166 points at 1280px and 17 at 390px, a different set at each width. [V] Japan's colour changes between charts and with the selection [V], so colour does not identify a country [I].
- **LMArena** https://lmarena.ai/leaderboard, now arena.ai [V]. All bars are one blue. On a phone the chart shows 10 bars with logos only, four with the same lab logo. A tap does nothing, and 10 of the 15 names in the list below are cut with an ellipsis. The Pareto scatter labels only the frontier models, with boxed 10px labels.
- **Epoch AI** https://epoch.ai/benchmarks [V]. Charts are canvas and coloured by organisation. One benchmark chart labels 12 of 45 points at 1280px and 8 at 390px. Hover or tap opens a card that stays until closed, with "View model →". A text filter writes `&filterText=` into the URL. With script off there is no chart and no fallback image.
- **The Economist, Big Mac index** https://www.economist.com/interactive/big-mac-index [V]. About 2,000 grey dots show, and only the selected country is coloured and named. A click on a table row moves the highlight in two charts and fills in a sentence, so the table works as both legend and picker. No newsroom chart that names many points at once was found in the time available. Reuters was blocked to search, and the FT and NYT were not retried after §8.3.

### 9.4 Guidance on many marks in little space

- Direct labels beat legends: "legends always put an extra mental burden on the reader" (Wilke, *Fundamentals of Data Visualization*, ch. 20, https://clauswilke.com/dataviz/redundant-coding.html) [V]. With a legend "users have to match labels to data using colour alone", which fails WCAG 1.4.1 (Analysis Function checklist, https://analysisfunction.civilservice.gov.uk/policy-store/charts-a-checklist/) [V]. Direct labels stop working when "many elements are close together" (EU Data Visualisation Guide, https://data.europa.eu/apps/data-visualisation-guide/direct-labelling) [V].
- Put long names on a horizontal axis. Wilke ch. 6 calls rotated labels "awkward and difficult to read" [V]. Cleveland's 1984 dot charts "are replacements for bar charts" with "more effective visual decoding" (https://doi.org/10.1080/00031305.1984.10483224) [V, abstract].
- Automatic placement drops labels without telling the reader: "On mobile, fewer labels will appear than on desktop" (Datawrapper Academy, https://www.datawrapper.de/academy/customizing-your-scatter-plot-annotate) [V].
- WCAG 2.5.8 allows a target under 24px only when it is spaced away from other targets or when "a different control on the same page" does the same thing [V, fetched]. Chartability: "Focusing should mirror hovering, selecting (enter or spacebar) should mirror clicks", and a chart needs "a human-readable version of the data" as a table [V, fetched].
- An SVG shape reaches a screen reader only through a title, an ARIA label, a role or `tabindex` (SVG-AAM) [V, fetched]. Highcharts does not expose individual points of large series by default [V]. A real table is the dependable route. [I]

### 9.5 What the page should adopt and reject

Adopt [G]:

1. **One row per model, four language cells.** This replaces the dot rows of `spread`. Each cell holds a dot on its own 0 to 100% strip, the hatched zone past 100%, and the value printed beside or under it.
   - Rows follow the full table's grouping, and the caption says the order is not a ranking. With script on, a click on a language header sorts by that language, as the full table already does.
   - Every mark is named by its row, and one model reads across one row, with script off, in print and in a cropped screenshot.
   - Label collisions disappear because a name never shares an axis with a mark. At 1280px names have their own column. At 390px each name takes its own line above four 75px strips, and the language headers stay at the top.
   - The leading group keeps the accent dot and a bold accent value. An unclaimed language is a hollow ring with a grey value, so one cropped cell still shows it.
   - The bunching of Mandarin and English and the spread of Taigi and Hakka stay visible as dot columns that line up or scatter.
   - A throwaway prototype measured 866px at 1280 and 2,036px at 390, against 811px and 1,232px for the current figure. No name or value overflowed. [V]
2. **Each model name is a link to `#m-<model>`.** CSS `:target` tints the row. A rule generated per model with `:has(#m-<model>:target)` tints the same model in each per-language chart below. A shared link therefore opens with the model picked out, the same function as the `?models=` link at Artificial Analysis, without script. Both highlights worked in Chrome with script off, and a tap on another name moved them. [V] Safari and Firefox are untested.
   - A tap and a keyboard Enter both follow the same link, so focus does what a tap does. Make the link fill its row-header cell, which was at least 43px tall in the prototype, above the 24px minimum.
   - The table is also the screen-reader view. Its row header is the model, and each cell's text gives the value and whether the model claims the language.
3. **Inline script adds only the header sort and a "清除 / Clear" control for the highlight.** The figure reads the same without it.

Second choice [G]: four small-multiple dot plots with names on the axis, each sorted by its own values (§9.4). Every mark is named, but the figure repeats the four labelled bar charts further down, and a model sits in a different row in each panel, so following one model needs the highlight.

Reject [G]:

| Device | Source | Why not |
| --- | --- | --- |
| Labels or a side list for a chosen subset on the shared axis | OWID scatter, Epoch, LMArena Pareto (§9.3) | 13 dots inside 24px (§9.1). The reader cannot tell which models lost their label, and the set changes with width. |
| Hover or tap cards as the only carrier of a name | Artificial Analysis, Epoch (§9.2, §9.3) | A screenshot, a printout and a reader with script off see none of it (§7.2). |
| One colour per model or per maker, or logos | Artificial Analysis, OWID, Epoch, LMArena | 18 colours cannot be told apart, and the accent belongs to the leading group. Logos would add images the page does not carry, and a logo names a maker, not a model. |
| Rotated or clamped names, and charts that scroll sideways | Artificial Analysis (§9.2) | A phone shows 11 of 27 names and cuts the longest. |
| A default subset with a model picker | Artificial Analysis (§9.2) | All 18 models fit, so a picker would hide models for no gain. |
| Canvas charts | Epoch (§9.3) | Nothing renders with script off, and nothing reaches a screen reader. |

### 9.6 What was built

The page follows §9.5 with these differences, each a judgement after looking at the built block on a phone. [G]

- Each row is a native disclosure element with the id `m-<model>`. Opening it shows the model's panel in place: the four scores with intervals, whether each language is claimed, the language code sent, type, maker, release date, training-data label, output script, model id and source link. It opens by tap or keyboard with script off, and it is the page's model detail, so nothing is in a modal or behind hover.
- The highlight across the other charts is set by inline script, not by generated `:has()` rules, because in-app browsers were the stated reading surface and their support was not tested. With script off `:target` still tints the row. A chip within thumb reach names the selected model and clears it.
- An unclaimed cell carries the words 未宣稱 as well as the hollow ring, and an experimental one the word 實驗性, so a crop of one cell still says what it is.
- At phone width a name column was tried first and measured: cells of 47 to 50px could not hold the English headers, and names broke inside words. The name takes a line above the four cells, as in the §9.5 prototype.
- Rows are ordered by type and name, the block says the order is not a ranking, and buttons sort by any one language with unclaimed cells last and no position number.
- Models whose training speech is of a different kind (a registry fact) are not in this figure or any chart; they are listed apart in the full table.
- A phone is treated as the first reading surface. Measured in Chrome's phone emulation at 360 and 390px, light and dark, both languages: the page never scrolls sideways, body text is at least 17px and chart text 12px, every control is at least 44px, and no name is cut with an ellipsis. [V] Real phones, Safari and in-app browsers were not tested. [I]
- What a phone shows differs from a wide screen in four places: each tile names the lowest model and counts the rest of its leading group instead of listing them; "what was tested" is one computed sentence with the four language rows behind a disclosure; the table is one card per model behind a single control; and each bar's name sits on its own line directly above the bar.

## 10. Choosing which models to compare

The owner asked for two things in the overview block 「四種語言一次看」. One is a way to show only the models a reader cares about, such as the Breeze series, the Whisper series and Taiwan Tongues ASR CE. The other is a bar view of those models in the manner of Artificial Analysis, as a second mode of the block. The block has 17 models. Pages were rendered on the research date at 1280 and 390 px, with touch emulated at 390. A design passes if a thumb can choose any subset at 360 and 390 px without sideways scrolling, the address carries the choice, and a screenshot of the filtered view says in words that it is a subset, that lower is better and, for Taigi and Hakka, that the score is distance from a Mandarin caption.

### 10.1 Artificial Analysis

All items are [V] on the block "WER (Non-streaming) by Dataset" at https://artificialanalysis.ai/speech-to-text/non-streaming, which the owner sent as the reference.

- **The picker.** A box over the chart reads "27 of 83 models". It opens a popover with "Search...", the 27 chosen models first with a dot, the other 56 below, and "Clear", "Select all", "Reset (to default)", "Save" and "Load". "Save" asks the reader to sign in. There is no preset by maker, family or type, and the page does not say how the default 27 were chosen.
- **The limits.** "Clear" leaves "0 of 83 models" over "No data available". "Select all" reads "83 of 83 models" but draws 69 bars, because 14 models have no result on that dataset, and the chart scrolls sideways even at 1280 px.
- **The axis follows the selection.** Bars start at zero, but the tallest chosen bar always fills the plot, and the axis has no numbers. One model's 1.4% bar is 93px tall among the default 27, 12px when all 83 are chosen, and 162px beside one other model at 1.5%.
- **"All Datasets".** Besides one tab per dataset, this tab draws grouped bars on one axis, three per model, coloured by dataset instead of maker. With 27 models the rotated values collide.
- **The address.** The tab is written into the query (`?error-rate-by-dataset=all-datasets`), but the selection is not. "Copy link to this section" copies `#error-rate-by-dataset-tabs`, which opens on the default 27. The language-model page does write `?models=` (§9.2).
- **The saved image.** With three models chosen, "Download chart as image" saved a 2464 × 860 PNG with the title, the subtitle ending "Lower is better", names, values and the watermark. It has no "3 of 83", no axis numbers and no date except in the file name.
- **Phone.** The chart keeps 972px and scrolls inside a 332px box, so 9 of 27 names are in view at 10px. The picker is a popover with 28px rows and 32px buttons. Three chosen models fit in 316px.

Reading [G]: the count on the picker is the only sign of a subset, and it reaches neither the saved image nor the copied link. Because the axis refits, the same result is drawn 12px or 162px tall depending on its rivals.

### 10.2 Our World in Data

All items are [V] at https://ourworldindata.org/grapher/life-expectancy.

- **The picker sits beside the chart.** At 1280 px a side panel has a search box, a sort menu, "Selection (6)" with "Clear", the chosen entities pinned on top as ticked rows, then "Filter by type: All (265)" over the whole list. Each row prints its value over a pale bar.
- **The address carries everything.** `?tab=discrete-bar&country=JPN~FRA~BRA` opens the bar view of those three in a fresh browser, and "Clear" writes `?country=` over "No country or region selected". With script off the page shows a server-rendered PNG of the same address, which a static file cannot do. [I]
- **Phone.** "Edit countries" (113 × 32px) opens a 342 × 553px panel over the chart. Rows are 34px tall and "Clear" is a 43 × 17px link.
- **Bars.** The bar view is horizontal, starts at zero and refits to the longest chosen bar. The chart never states how many of the 265 are shown, and no control returns to the default selection.

### 10.3 Other leaderboards

- **MTEB compare** https://mteb-leaderboard.hf.space/compare [V]. "Up to four models across MTEB. Change anything; the link keeps it." Chosen models are chips with an ×, beside "+ Add model", "4 / 4" and "Clear". The selection is a repeated `?model=` parameter, and a floating "Copy link" button copies it. "Across benchmarks" gives each benchmark a row with every chosen model's dot and 95% interval on one Elo axis, each model in its own colour, and writes why a value is missing inside the row ("not evaluated"). At 390 px the page scrolls sideways and the chip × targets are 18 × 18px.
- **Open ASR Leaderboard** https://hf-audio-open-asr-leaderboard.hf.space [V]. Filters sit in a closed accordion above the chart: column chips, a model search that takes comma-separated terms, and switches for API models. The chart title counts what is drawn ("3 models ranked by Average WER"), and a filtered chart keeps the full board's "Top 70" guide line. Nothing is kept in the address.
- **llm-stats** https://llm-stats.com/models/compare/ [V]. Two slots and preset pairs ("OPEN WEIGHTS") make a path such as `a-vs-b`, served without script. Two models get grouped vertical bars on a fixed 0–100 axis with a date in the chart card, but only for the benchmarks both have, and the lower bar is dimmed. A third model replaces the chart with a table.
- **Epoch AI** https://epoch.ai/benchmarks [V]. There is no compare feature. Each leaderboard row puts the name and "96.8% ±1.2%" on one line above a bar from zero on a fixed 100% track, and search filters rows without rescaling.
- **LiveBench and AssemblyAI** [V]. LiveBench's radar chart plots a missing suite at 0, and its "Compare" filter did not change the table in our run. AssemblyAI's benchmark charts have no picker. They are horizontal, sorted and drawn from zero, and the subtitle ends "Lower is better.".

Reading [G]: only MTEB draws several metrics for a chosen few with intervals, keeps the choice in the address and says why a value is missing. Epoch's row is closest to the page's phone bars.

### 10.4 Guidance on filtering and on the axis

- **Apply at once, start unfiltered.** "Use immediate apply when … the data is already loaded" (eBay Playbook, https://playbook.ebay.com/design-system/patterns/filtering-patterns) [V]. "The list should first appear unfiltered" (MOJ Design System, https://design-patterns.service.justice.gov.uk/patterns/filter-a-list/) [V].
- **Keep the count in view.** "The total number of results is always visible" (NN/g, https://www.nngroup.com/articles/mobile-faceted-search/) [V, fetched]. Baymard warns to "Avoid Only Indicating the Number of Applied Filters" (https://baymard.com/blog/how-to-design-applied-filters) [V]. A changing count must reach a screen reader without moving focus (WCAG 2.2 SC 4.1.3) [V, fetched].
- **Targets.** Material 3 filter chips keep "48x48dp target sizes" and wrap to the next line when there is room (https://m3.material.io/components/chips/guidelines) [V].
- **The axis.** Bars start at zero (Few, *Show Me the Numbers*, 2012, p. 196) [V, PDF]. Panels should share axis ranges, and when they cannot, the caption should say so (Wilke ch. 21, https://clauswilke.com/dataviz/multi-panel-figures.html) [V, fetched]. A range set just beyond the data makes every effect look big (Witt 2019, doi 10.15626/MP.2018.895) [V, abstract]. No source found addresses refitting an axis after a filter. [I]

### 10.5 What the block should adopt and reject

Adopt [G]:

1. **One selection, two modes.** A switch 「表格 ｜ 長條圖」 sits under the picker. The selection applies to both modes and survives a switch. With script off the block is today's unfiltered table and the controls are hidden.
2. **An empty selection means all 17.** The block opens unfiltered. The first choice starts a selection, so the owner's example takes three taps (Breeze, Whisper, Taiwan Tongues) where Artificial Analysis needs "Clear" and three picks. Removing the last model returns to all 17, so the block never shows an empty chart.
3. **The picker is one native disclosure under the count.** It opens in place, not over the chart. It holds group buttons, a checklist of the 17 models in the table's two groups with 44px rows, and 「完成，看結果」 at the foot. The groups come from the registry labels: Breeze (2), Whisper (3), Taiwan Tongues (1), Qwen3-ASR (2), 開放權重 (14) and 商用 API (3). A group button adds its models, a second tap removes them, and it shows a tick when all are chosen and a dashed edge when some are. Seventeen rows need no search box.
4. **The address holds the choice beside the model fragment.** `?models=breeze-asr-25~breeze-asr-26~…&view=bars#m-breeze-asr-26`. Run names, not group names, keep a link's meaning when a family gains a model, and `~` is not escaped. A local file ignores the query [V], and a static host should too [I]. A reader without script gets the full table and a `<noscript>` line saying the link may have named models.
5. **The subset is said in words wherever a crop can fall.** A status line reads 「只顯示 17 個模型中的 6 個」 beside 「全部顯示」. The bar figure's caption repeats it with 「越低越好」 and the date. Every language panel ends with the count, the direction, the date, 「字幕未經人工校對」 and, for Taigi and Hakka, 「對照華語字幕」. In table mode the column header carries the count.
6. **The leading group and the lowest value come from all models that claim the language.** Each panel prints 「全部 17 個模型中最低：<model> <rate>」, adds 「（未在所選之中）」 when that model is not chosen, and says 「所選的模型都不在領先群」 when no chosen model is in the group. A dotted line marks the lowest value in every bar's lane. Hiding a rival cannot make a chosen model look like the leader.
7. **The highlight marks; the selection filters.** The 已選 chip and `#m-<run>` keep marking one model wherever it appears, in both modes, and the picker never uses the word 已選. A highlighted model outside the selection joins it, and the count goes up. The chip's ✕ clears only the highlight.
8. **Experiments and the two models listed apart are not pickable.** The table says the experiments are not part of the comparison. The NUTN models were trained on a different kind of speech, and their output may reflect how they were run. The picker points to the full table for both.
9. **Bars run horizontally, one panel per language.** (Not built this way: see §10.8.) The four panels stack on a phone and form a 2 × 2 grid on a desktop. Rows follow the block's sort, claimed models first, then the unclaimed ones hatched below a divider. Each name sits on its own line with the value and interval, as in Epoch's rows, with the interval as a bracket under the bar and the leading group in the accent colour with the word 領先群.
10. **Each language keeps the ruler of its own full chart.** The page already ends each language chart at a tidy value, 0–25%, 0–20%, 0–100% and 0–125% today, and cuts a longer unclaimed bar with a mark. The bar mode reuses those rulers whatever is chosen, prints the ticks, and says in the caption that bars cannot be compared across languages.
11. **No save-image button at launch.** Item 5 makes the reader's own screenshot safe. A PNG export from a self-contained page needs a second drawing of the bar mode in SVG, with its own line breaking and both colour schemes, and system Chinese fonts are not guaranteed when SVG is drawn to a canvas. [I] Artificial Analysis's export drops the count and the date (§10.1).

Reject [G]:

| Device | Source | Why not |
| --- | --- | --- |
| Axis refitted to the chosen models | Artificial Analysis, Our World in Data | One result is drawn 93, 12 or 162px long depending on its rivals, and a small gap fills the plot, the bias Witt describes. |
| One 0–100% ruler for all four panels | The table mode's strips (§9.6) | At 390 px a Mandarin interval is a median 2.9px wide, against 14.6px on Mandarin's own ruler. The owner requires visible intervals. |
| Grouped bars across languages | Artificial Analysis "All Datasets" | WER, CER and distance from a Mandarin caption would share one axis. The page gives no number across languages (§0 item 9). |
| One tab per language | Artificial Analysis | The owner asked for four languages together, and a tab hides the contrast between Mandarin and Taigi. |
| Vertical bars | Artificial Analysis | At 390 px vertical panels split names inside words for 2 of 3, 7 of 7 and 17 of 17 models. Horizontal names stay on one line at all three counts. Overruled by the owner: see §10.8. |
| A popover or modal panel | Artificial Analysis, Our World in Data | Their rows are 28 and 34px tall, and the panel covers the chart. |
| Maker or model colours | Artificial Analysis, MTEB | Colour already encodes the leading group, other claimed and not claimed (§9.5), and six chosen models would need six colours. |
| A cap of four models | MTEB | The owner's own example is six models. |
| Maker presets | — | Only OpenAI has more than one family, and it would mix Whisper with an API. |

### 10.6 What the prototype measured

A static prototype of items 1–10 uses the real model names and per-language claims, with synthetic values that the page labels as synthetic. It was opened with the three families in the address. [V]

- At 360, 390 and 1280 px, light and dark, the page never scrolls sideways, every control is at least 44 × 44px with the picker open or closed, chart text is at least 12px, and no text is cut.
- The subset line is at the top of the screen and the first bar at 567px of 844 at 390 px (588px at 360 px, 428px of 900 at 1280 px).
- Switching to the table keeps `?models=` and the filter. A `#m-` address for a model outside the selection adds that model and raises the count.

### 10.7 Not obtained

- **Sites.** Soniox's compare page is a live demo behind a Cloudflare check, Deepgram's benchmark address redirects to a blog post, and Picovoice's charts are static images. LMArena, Vellum, Scale SEAL, HELM, GSMArena and versus.com were skipped for time. How LiveBench filters is unknown.
- **Not tested.** The prototype was not opened on real phones, in Safari or in in-app browsers. A save-image path was not built.
- **Guidance.** Baymard's paywalled guidelines and the Blackbaud SKY UX filtering page were not read.

### 10.8 What was built

The picker, the status line, the address parameters and the filtered table follow §10.5 items 1 to 8. [V] The bar mode does not follow item 9 or the rejection of vertical bars. The owner decided three things on 2026-12-26 after seeing the prototypes, and the page was built to them.

- **Vertical bars with rotated names.** The rejection in §10.5 rested on a prototype that kept names upright and wrapped them, which split them inside words. The owner's reference rotates the names, and that was not prototyped before the recommendation. [V] The comparison was not a fair one. [I] As built, names are rotated 60 degrees and wrap only at spaces. At 45 degrees the gap between two names was no wider than the gap between one name's own two lines, so a line read as the neighbour's. [V, the build's browser check]
- **One ascending run per language.** Each panel is sorted by its own error rate, lowest on the left, with models that claim the language and models that do not in one run. A model then sits in a different place in each panel, so following one model is a tap that marks it in all four. The sort buttons are hidden in bar mode. [V]
- **Makers' marks under the bars.** Colour still encodes only the leading group, and the marks carry the maker. [V]

Kept from §10.5, because they are what keeps a filtered, sorted chart from misleading: four panels shown together, each on the fixed ruler of its own language chart with a labelled zero; an interval bracket beside every bar; the leading group computed over every model that claims the language, never over the selection; hatching and the word 未宣稱 on a model that does not claim the language, printed upright in the bar's own column; a dotted line at the lowest rate among models that claim the language, with a sentence naming that model and saying when it is not among the chosen; 「只顯示 17 個模型中的 N 個」 above the figure and under every panel. [V]

What the vertical form costs, measured on the build in Chrome's phone emulation [V, the build's browser check unless marked]:

- With all 17 models a phone shows 4 to 7 bars of a panel, and the rest need a sideways swipe inside the chart's own frame. The frame says in words which bars are in view. The page itself does not scroll sideways at 360, 390 or 1280 px. [V, also checked separately]
- Interval figures are printed above the bars only when every one fits its column: with 3 models on a phone, and with up to 7 at 1280 px. Otherwise the bracket shows and a tap on a bar gives the figures.
- The English tags "Not claimed" and "Experimental" are wider than the 44px column and widen it, so fewer bars are in view in English.
- A sorted run with one colour for the leading group makes position look like rank, while neighbours often cannot be told apart. The line under the mode switch says so. Whether readers take the leftmost bar for the winner has to be asked of readers. [I]

On the marks. A survey of each maker's own pages found that nine of the twelve makers' published terms ask for written permission to show the mark, one publishes no guideline, one has a draft policy that does not list this use, and one project has no mark of its own. [V for the sentences read; the survey is not legal advice] The owner decided to show the marks to identify each model's maker, without the makers' permission, and to remove one on request. Each mark is the file the maker publishes on its own site or press kit, or the avatar of its organisation on Hugging Face, unaltered, in the same 28px box on one light plate in both colour schemes. The source address, the date fetched and the governing sentence for each are recorded beside the assets. A line under the panels says the marks belong to their owners, identify the maker only and imply no endorsement. [V] On a screen at one device pixel per CSS pixel two of the marks are not recognisable at that size, and a third only in part. [V, by eye on captures]

Not tested: real phones, Safari and in-app browsers; a screen reader on the bar panels; whether the marks are recognised by readers who do not already know them.

### 10.9 What readers made of the two bar forms

Four fresh test readers, each a language model given one role and only screenshots, read the bar mode: a member of the public on a 390 px phone and an official on a 1280 px desktop, for each form. [V] They are not people, and the result is a check for gross failures, not evidence of how people read. [I] The selection was the same five models in both forms, and the questions were the same. The horizontal form was the earlier build: ordered by name, without makers' marks, and still carrying the table's caption under the bars. [V]

| Question | Vertical, sorted | Horizontal, by name |
| --- | --- | --- |
| Name each bar in the Taigi panel with its value | Both correct | Both correct |
| Is one named model better than another, and is the gap real | Yes, probably real. The desktop reader quoted the two intervals; the phone reader could not, because with five models a phone printed no interval figures | Yes, probably real. Both quoted the two intervals |
| Is the first model better than the second, and is the gap real | Lower, yes; real, cannot tell | Lower, yes; real, cannot tell |
| Is the first model the best of all tested | No: both read "lowest among the models that claim the language" | No, for the same reason |
| With three models that do not claim Taigi, is the first the best | No: both cited the lowest-of-all line and 未在所選之中 | No, for the same reason |
| Which bars do not claim the language | Both correct | Both correct |
| Is this every model | No, 5 of 18, and both found the way back | No, 5 of 17, and both found the way back |
| Does 24.2% mean about 76% right | No, both cited the caption note | No, both cited the caption note |
| Who made this model | Marks identified two makers; for three others both readers could not tell and asked for the name in text | Cannot tell; no maker shown |

[V for every cell: the readers' answers as given]

The vertical form failed nothing outright that the horizontal form passed. Its one loss was interval figures on a phone. [I] Both forms failed the same question, whether the first bar is really better than the second: the colour said one thing, two nearly touching brackets suggested another, and nothing on the chart said what the colour means. [V] No reader in either form took the first bar for the overall winner. [V]

Changed in the vertical form after this round [V, in the build]:

- The legend says what the two colours mean: the lowest model and those a paired comparison cannot tell from it, against those it can. It also explains the dotted line.
- When seven or fewer models are shown and the interval figures do not fit above the bars, a short list under each panel gives each model's rate and interval in words.
- A legend under the four panels pairs each shown maker's mark with its name in text.
- The interval is drawn centred on its bar. A bracket at the bar's right edge had been read as the next bar's.
- A bold name means only the model the reader tapped.
- The line about order says that position is not a rank, instead of "this is not a ranking" under a sorted chart.
- Each panel's heading spells out the metric once.
- Value labels keep clear of each other and of the 100% rule, and a cut bar shows a visible break.
- With a selection active, the note about a leading group that is not contiguous no longer names models that are hidden.

Left as it is: rotated names begin under the bar to their left, and one reader found them easy to shift by one. Tapping a bar marks that model in all four panels. [V]

### 10.10 The round before publication

Three more test readers read the whole page as built on dataset 0.3.0, from phone and desktop screenshots and the page's text in both languages: the maker of a model that ranks badly, a journalist and an official. [V] They are language models given a role, as in §10.9. [I]

- **No wrong number.** None of the three found a figure that disagreed with another figure on the page. [V]
- **Who is behind it.** All three asked who publishes the page, who paid for it, whether it is independent of the makers and how the models were chosen. The official said the page could not be forwarded without that. [V] The page now names the person who started the project in the line under the deck and has an About block: who, funding and hardware, independence, purpose, how models were chosen, where the test audio comes from. The first four are the owner's statements, which the build cannot check; the selection rule, the upload months and the hours are computed. [V]
- **Run settings.** The maker-reader found two sentences about how models were run that were wrong in the particulars: one model's English is sent with a different language code than its maker's tool sends, and one model card gives no inference code, so the default decoding was used. The page now states both exceptions and says the settings are recorded in the registry. [V]
- **Fairness to a model outside its claims.** Sentences that compared a model on a language it does not claim now say so in the same sentence, with a claim check behind each. A causal sentence ("the price of specialising") became "consistent with", with the note that the cause was not tested. [V]
- **Not a basis for choosing a model.** Added to the preview caveat at the journalist's and the official's prompting. [V]
- **The headline.** The first headline used the page's defined term for "cannot be told apart" loosely. The owner replaced it with a plain statement of what was tested; the finding moved to the deck, where "several models share the lead" and "one model leads alone" are claim checks. [V]

An outside code review, asked for by the owner, read the source before this round. Taken from it: bars a keyboard can reach and select; interval strokes in the overview drawn at 3:1 or better against every ground they sit on; the caveats repeated on every cropped unit (headline tiles, bar panel footers, opened rows); the page's language kept in a copied link and unknown model ids reported in words; a switch that lists every bar's value and interval; three named destinations for more detail; and a block that says where the code, the data and the maintainer are. [V] Declined: replacing "cannot be told apart" with a statistical term, because the readers of §8 understood the plain phrase and the method section defines it. [I]

Decided by the owner for publication [V, in the build]: a plain source credit and nothing more about rights on the page; search engines kept out of every preview by one switch that only the final build turns off; a link-preview image that carries the caveats in words and no score; the project icon as the tab icon, with a simplified mark at 16 and 32 px because the full icon did not read at that size.

Not tested: how the link preview appears in LINE, Facebook or X; real phones; a screen reader.
