# Results page: `twasr announce`

`twasr report` is a tool for people who read every clip. `twasr announce` writes the page for everyone else:
officials, the public and developers who want the headline numbers, the charts, the complete score table and the limits,
laid out like a model-launch post. It is one self-contained HTML file in Chinese and English, readable with
JavaScript off, and it makes no network request.

```bash
uv run twasr announce scores/* --dataset data --copy docs/announce/preview.toml \
  --label "preview 2026-12-26" --explorer-href data.html -o site/index.html
```

| Option | Meaning |
| --- | --- |
| `RESULTS...` | Directories `twasr score` wrote, as for `twasr report`. Default and `include-excluded` scorings of one run merge. |
| `--dataset DIR` | The dataset the runs were scored on. Clip durations and episode counts come from it; its text never reaches the page. |
| `--copy FILE` | The copy file: what the page says. Default `docs/announce/preview.toml` when it exists, otherwise a generic page. |
| `--label LABEL` | A label such as `preview 2026-12-26`. The generic page uses it as its title. |
| `--explorer-href URL` | Where the "full data explorer" link points, such as a `twasr report --shareable` page beside this one. |
| `--registry DIR` | The model registry (default `adapters/models`). Claimed languages, the code sent and experiments come from it. |
| `--speed FILE...` | `speed.public.json` files; the table gains an RTFx column. |
| `--draft` | A strip at the top: 「草稿：版面與內容尚未完成」 / "Draft: layout and content unfinished". |
| `--url URL` | The page's public `https://` address: adds the canonical link and the link-preview tags `og:url` and `og:image`. Without it a link preview has no image. |
| `--canonical URL` | The address that the canonical link names, when it differs from `--url`. Use it for a rehearsal served at `--url` of a page whose final address is known. `og:url` and `og:image` keep `--url`. |
| `--index` | Lets search engines index the page: no robots meta tag and no robots header in `_headers`. Only for the final build at the final address, so it needs `--url`. |
| `-o OUT` | The page (default `index.html`). The link-preview card, `_headers`, `404.html`, `apple-touch-icon.png` and, with `--index`, `robots.txt` are written beside it. |

The command prints the page's path and size, the card to render to PNG, whether search engines may index the page, and every warning. A failed check, or an unknown fact, run, block
type or footnote, stops the build with a message that names the block, and no file is written.

## What the page can hold

The numbers come from the same code as `twasr report --shareable`: `twasr.report.load_runs` and
`build_payload(..., mode="shareable")`. The command never reads predictions, and the renderer refuses any payload
that is not the shareable one. The page therefore holds scores, intervals and counts only: no clip id, caption,
model output, episode title, video id or local path. Programme and channel names, which are public metadata, are
printed in one place, the `sources` block. Examples are illustrations: sentences written for the page and scored
at build time.

## The copy file

A TOML file. Text fields are `{ zh = "…", en = "…" }`; both languages must cite the same footnotes.

| Table | Holds |
| --- | --- |
| `[page]` | `kicker`, `tags`, `title`, `deck`, `nav` (each `href` is `#` and a block id), `standing_note` (printed under every chart and the table), `rendering_note` (added wherever Taigi or Hakka appears), `short` (optional, the top bar's title), `about` (optional, in the footer), `contact = { name = { zh, en }, email }` (optional: the words before the address, and the address, printed in the footer after `about` as a `mailto:` link; a page without it holds no address), `byline` (optional: who made the page, one small line under the deck, followed by the same contact), `experimental_note` (optional: what the 實驗性 / experimental tag means, printed in place of the generic note under every chart and the table that shows one; name each such cell and guard it with checks) and `checks` (checks over the page-wide fields; a failure stops the build and names `[page]`) |
| `[languages.<code>]` | `name` for each of `zh-TW`, `nan-TW`, `hak-TW`, `en` |
| `[models.<run>]` | `label` and `maker` for a run name in the registry; each is a string, or `{ zh, en }` when it differs by language. A run with no entry is shown by its run name, and the build says so |
| `[footnotes.<id>]` | Footnote text. Numbered in order of first citation. An unreferenced footnote is a warning. |
| `[[block]]` | The page, in order |

Block types: `stats`, `caveats`, `findings`, `heading`, `prose`, `chart` (`matrix`, `bars`, `pair`), `example`,
`table`, `method`, `faq`, `footnotes`, `code`, `links`, `sources`. `docs/announce/preview.toml` uses every field. A
`bars` chart needs `unclaimed = "plot"` (a hatched group below a divider) or `"list"` (one line under the chart).
Its `annotation` entries (`run`, `footnote`) put that footnote's mark on each named run, so a note about some
models (BlackBear's training data; the models that write Taigi in its own characters) sits on their bars.
A `findings` block may end with `note`, one small line after the last finding, for what its counts leave
out. A `heading` with `fold = true` closes what follows it, up to the next heading, behind one disclosure whose
summary is the heading: the HTML has it open, so a page read with script off shows everything, and the script
closes it on load. A link, a footnote mark or an address that points inside opens it first (the top bar's
方法與限制, a tile's footnote mark, `#about`). The preview folds the method, the questions, the notes and About; a
`faq` or `footnotes` block under such a heading leaves out its own `title`. A `matrix` chart's `sort` names one of
its languages: with script the rows start sorted by it, and the sort control changes it; without script they stay
in the table's order. A `table` block may carry `experiments_note`, printed directly under the table when it has experiments, and
`mismatch_title` and `mismatch_note`, the header and sentence of the group of runs trained on a different kind of
speech (below).

A `stats` block puts one tile per language at the top: `label`, the leading group's sentence (`group`, or
`single` when the lowest run stands alone), and optional `short` and `short_single`, the one sentence a phone
shows instead of the names: `short` when there is a group (`{model}` is the lowest run, `{rest}` how many more
the paired test cannot separate from it), `short_single` when the lowest stands alone (`{model}`). A footnote
mark the block's `annotation` gives the lowest run stays on its name.

A `sources` block (`title`, `languages`, optional `note`) says what was tested, one row per language: the
programmes and the channels as the dataset metadata names them (most clips first), the episodes, clips and hours,
and the range of the episodes' upload dates. Nothing in it is typed. It shows sources, never licences: rights
information lives only in `dataset/sources.yaml`. With `short` (a sentence of totals, every number a fact) and
`more` (the label of a disclosure), a phone shows the sentence in place of the title and rows, and the rows in a
closed disclosure under it; wider screens show the title, rows and `note`. The two forms are two copies switched
by width, so neither needs script. When a fact in `short` cannot be computed the build warns and a phone shows
the rows, each a short stack of lines.

Inline syntax in text: `{fact}`, `**bold**`, `` `code` ``, `[^footnote]` and `[label](href)`. Nothing else is
interpreted; HTML is escaped.

### Sets and the leading group

A run claims a language when the registry says `supported` or `experimental`. A registry entry whose first
caveat starts with "Experiment, not the reference recipe" is an experiment. A registry entry with a
`[domain_mismatch]` table was trained on a different kind of speech than broadcast: it is in no set but
`@mismatch`, so it reaches no chart, tile, pair chart, leading group or unclaimed list, and the table lists it in
its own untinted block between the compared runs and the experiments, with the registry's `basis` in a closed list
beneath. It still counts in `{models}`.

| Set | Runs with a score in the language, experiments and `@mismatch` never included |
| --- | --- |
| `@all` | every run |
| `@claimed`, `@unclaimed` | runs that do or do not claim the language |
| `@api`, `@open` | commercial APIs, open-weights models |
| `@level` | claimed runs the paired test cannot separate from `@best`, `@best` itself excluded |
| `@mismatch` | runs whose registry entry has `[domain_mismatch]`, and only those |

`@best` is the claimed run with the lowest error rate. The leading group is `@best` plus `@level`. Two runs
cannot be told apart when the 95% interval of their paired difference, from the payload's `pairs`, includes zero.
A pair without an interval counts as level and prints a warning.

### Facts

| Fact | Renders |
| --- | --- |
| `rate RUN LANG` | `24.2%` |
| `ci RUN LANG` | `20.8–28.2%` |
| `per100 RUN LANG` | errors per 100 reference tokens, whole |
| `diff A B LANG` | the distance in points between the two rates as printed, no sign or unit: `2.2` |
| `diff_ci A B LANG` | paired interval of A − B in points: `−0.8 到 +1.0` / `−0.8 to +1.0` |
| `name RUN [LANG]` | the label from `[models]`, else the run name |
| `names SET LANG` | labels by error rate: `A、B 與 C` / `A, B and C` |
| `min`, `max`, `range SET LANG` | `9.1%`, `20.6%`, `9.1–20.6%` |
| `spread SET LANG`, `lead SET LANG` | max − min, and second lowest − lowest, in points, from the printed rates |
| `nth SET LANG N` | the N-th lowest rate |
| `count SET LANG`, `count_within SET LANG P` | runs, and runs within P points of the lowest |
| `count_above SET LANG P%`, `count_below SET LANG P%` | runs strictly above or below P% |
| `clips`, `episodes`, `hours LANG\|total` | scored clips, episodes, hours |
| `models`, `experiments` | number of runs that are not experiments, and of experiments |
| `mismatched` | number of runs trained on a different kind of speech, experiments left out |
| `open_models`, `api_models` | `models` split by access: open weights, and commercial APIs; experiments left out |
| `normaliser`, `generated`, `label` | from the payload |
| `dataset_version` | the dataset version the runs were scored on, `dataset.version` in every `summary.public.json` given (both scorings of a run), such as `0.3.0`; an error, which names the runs, when they disagree or when a summary records none (`null`: scored on a dataset with no `build_report.json`), so the page never prints a version it does not know |
| `episode_ratio RUN LANG min\|max\|median` | over the language's episodes, the run's error rate on an episode divided by the median error rate of every other run in `@all` on the same episode (claimed or not), two decimals: `0.41` |
| `episode_ratio RUN LANG after DAY` | that ratio on the episodes published after DAY: the ratio when one qualifies, `0.40–0.52` (text, which checks cannot compare) when several do, an error when none does. DAY is `YYYY-MM-DD` or `revision`, the date the run's weight files last changed |
| `count_after_revision RUN LANG` | episodes of the language published after the run's revision date |
| `others RUN LANG` | how many runs the episode median is taken over |
| `episodes_after LANG DATE` | episodes of the language published after the date; every episode must have a date |
| `revision_date RUN` | the calendar date, in UTC+8, when the run's weight files last changed (`[provenance].revision_date`); an error when the registry has none |
| `published_range LANG` | the first and last upload date of the language's episodes, `2026-03-01 至 2026-12-20` / `2026-03-01 to 2026-12-20`, or one date; an error when an episode has none |
| `published_months SCOPE` | the first and last upload month of a language's episodes, or of every scored episode with `total`, `2025-12 至 2026-12` / `2025-12 to 2026-12`, or one month; an error when an episode has no date |
| `channels SCOPE` | the channels a language's episodes, or every scored episode with `total`, come from, as the dataset metadata names them, most clips first; an error when the metadata names none |
| `programmes LANG` | how many programmes the language's episodes come from, as the dataset metadata names them |
| `programme LANG N` | the name of the language's Nth programme by its share of the scored reference, as the dataset metadata names it |
| `programme_share LANG N` | that programme's share of the language's scored reference (characters or words, as the language's metric counts them), `64%` |
| `episode_share LANG` | the largest share of the language's scored reference that one episode holds, `16%` |
| `clip_min`, `clip_max` | the shortest and longest scored clip, in seconds, one decimal |
| `licenses SET` | the registry `license` of the set's runs in any language, such as `CC-BY-NC-4.0`; an error when a run has none |
| `run_dates` | the dates the runs were made (`run.json` `date`), as one date or a range; an error when a run records none |
| `count_experimental` | cells the registry marks `experimental`, over every run on the page (experiments and runs listed apart included) |
| `predates_all`, `count_predates_all` | runs in `@all` of any language whose revision date is before every scored episode's publication date, as names (an error when there are none) and as a count. A run without a revision date, such as an API, is never one |

`RUN` is a run name or `@best`. A printed difference is always the difference of the two rates as printed, each
rounded to one decimal first: 97.6% and 9.2% are 88.4 points apart, though the unrounded rates may differ by
88.5. The pair chart's verdict follows the same rule; `diff_ci` stays the paired interval. A numeric fact's
number, which checks compare, is the number as printed, so `rate A LANG == rate B LANG` means the two print
the same. No fact prints 100 minus a rate: an error rate is not an accuracy. Ranges use an en dash and signs a real minus (U+2212). An episode is
published after a day when its publication date (a Taiwan calendar date) is later than that day; a revision
timestamp is turned into its UTC+8 calendar date first. Episode keys never reach the page.

### Checks

Every block can carry `checks`, a list that must all hold or the build stops:
`level A B LANG`, `separable A B LANG`, `lower A B LANG` (lower and separable), `lowest RUN SET LANG`,
`above RUN LANG P%`, `below RUN LANG P%`, `claims RUN LANG`, `unclaimed RUN LANG`, `experimental RUN LANG` (the registry marks the claim experimental),
`level_best SETA SETB LANG`
(the best of each set cannot be told apart), `episode_ratio_below RUN LANG X` and `episode_ratio_above RUN LANG X`
(every episode's ratio is below or above X), `noncommercial SET` (every run in the set, in any language, has a
Creative Commons NonCommercial licence, `-NC`), and a numeric fact compared with a number or another numeric fact
with `<`, `<=`, `>`, `>=` or `==`, such as `spread @claimed zh-TW < 15` or
`spread @claimed hak-TW >= spread @claimed nan-TW`.

## The table

One row per run in three blocks: the compared runs, then the runs trained on a different kind of speech (never
tinted), then the experiments. Within a block, and in the matrix, runs are listed open weights first, then
commercial APIs, each by English label; the order is not a ranking. Columns: the model (its name links to its source page when
the registry gives one; the maker, open weights or API, and the model id beneath), one column per language
(rate, 95% interval and 「代碼 xx」 / "code xx", the language code sent, or 不指定 / none), RTFx when `--speed`
is given, release date, training data and output script. Language, speed and date columns sort; sorting is per
block and adds no rank. The date column gives the release date; for a model with none but a revision date it
gives 「權重 YYYY-MM-DD」 / "weights YYYY-MM-DD" (the weights' date in UTC+8), never a bare date; — only when
neither is known, and a note under the table says what the label means. A model id may wrap only after a `/`
or a `-` (`<wbr>`); an interval never wraps.

On a phone (40rem or less) each row is a card: the name, maker and type, the four languages in a 2 × 2 grid (each
cell labelled from its `data-zh` / `data-en` column name), then release date, training data and script as
labelled lines. The header row is visually hidden and the ARIA roles keep it a table for a screen reader.
The cards fold behind one control under the heading and its intro, closed by default: a visually hidden checkbox
and its label, 「展開完整分數表（N 個模型）」 / "Show the complete score table (N models)", N the models in the table without
experiments. It works with script off and holds the one copy of the table; the notes under the table stay
visible. With script, a link or an address that points inside the fold opens it before the browser scrolls. A
selected model's card is marked whether the fold is open or not. Wider screens and print never fold.

Under the table the experiments note stays in view, then one disclosure, 「這張表怎麼讀」 / "How to read this
table", holds the notes on the tint, the gaps in a leading group, "not claimed", the experimental tag, dates,
training data and script, and the lists of each label's basis. Like a folded section it is open in the HTML and
closed by the script. The standing note stays in view under it.

- **Training data** reads the registry's `[contamination]` flag, in one vocabulary for every model: `clean`
  and `low` are 已公開 / Disclosed, `unknown` 未公開 / Not disclosed, `possible` 未公開（網路影音） / Not
  disclosed (web-scale audio), `high` 未公開（提及同類字幕） / Not disclosed (card mentions subtitles of this
  kind), and no table "—". A closed list under the table gives each model's registry `basis` verbatim. The
  page's own words never call a model contaminated.
- **Release date** and the **source link** come from `provenance()` in `src/twasr/announce/__init__.py`, the
  only code that knows where they are kept: the payload run's `provenance` when the payload carries it, else
  the registry entry's `[provenance]` table (`released`: `YYYY-MM-DD`, `YYYY-MM` or `unknown`;
  `revision_date`: a UTC timestamp, open weights only; `source_url`: an https URL). When the registry changes
  these names, change that function. A value that does not parse is dropped with a warning and shown as "—".

## Adding a finding

1. Write the sentence with every number as a fact: `{rate @best nan-TW}`, never `24.2%`.
2. Add the checks the sentence depends on: a "clearly lower" needs `separable`, "cannot be told apart" needs
   `level`, a count in words needs `count_… == N`.
3. Build. If a check fails after new runs arrive, the claim no longer holds: rewrite the sentence, do not drop the
   check.
4. Look at the page at 390 px and 1280 px, in both languages, and run the phone check (below).

### Phone check

`tests/manual/phone_check.py PAGE.html` (needs Playwright and Chrome; pytest does not collect it) opens the page
as a touch phone at 360 and 390 px, light and dark, Chinese and English, plus a landscape phone (844 × 390) and a
20 px root font. It fails when the page scrolls sideways, body text is under 16 px or chart text under 12 px, or
text is cut with an ellipsis, or a button or stand-alone link has a target (with its `::after` hit area) under 44
× 44 px, which it lists. It also prints the top bar's height and how many screens come before the first finding
and the first chart. It prints selectors and sizes, never the page's text. On a touch screen the page gives small
marks, names, sort buttons and the basis list a 44 px target without moving the layout.

When the page has the matrix picker, the phone cases are repeated with three families in the table and the
picker open, and bar mode is measured with 3, 6, 7 and every run, at 360 and 390 px (touch) and 1280 px, light
and dark, Chinese and English: the narrowest column, every rotated name whole and at least 6 px from the next
name's box, every tag whole in its own column, the smallest text, values running into a neighbour's, in how
many panels the intervals are printed, how many bars are in view before scrolling, the marks' size, and the
lower-unclaimed line showing in exactly the panels that show such a bar. With six runs the status line and the
axis must end within the first screen. It then checks, in one phone, what the overview's script does: the
address read and written, unknown names ignored, a group added and removed, a highlighted run joining the
choice, the panels in build order with the sort hidden, a tap on a bar, its mark or its name marking the run in
every panel and the table, the chip leading to its row, Back, the sideways count following the frame, the
lower-unclaimed line shown with such a bar and not without (absent everywhere on a page with no such bar), Copy
link, and the complete score table with script off.

`load_copy` lints the file without data (block fields, fact and check grammar, footnotes, run names in the
registry); `tests/test_announce.py` runs it on the committed copy.

## The matrix

A `matrix` chart (`languages`) gives every run in `@all` of any of its languages a row of its own, one cell per
language, so every mark is named by the row it sits in. Experiments and runs listed apart have no row.

- A cell prints the value and puts a dot on a strip that is the same 0–100% scale in every cell; a value above
  100% stops the dot at the 100% mark with a › after it, inside the strip, and the value is printed as it is.
  Hatching on the page means only "not claimed". The leading group's
  cell has the accent dot, a bold value and the table's tint; another claimed cell a grey dot; a cell whose run
  does not claim the language a hollow ring, a grey value and the words 未宣稱 / not claimed; an experimental
  claim says 實驗性 / experimental. No interval in the cell: it is in the details and the bar charts.
- Each row is `<details id="m-<run>" name="model">` whose summary is the whole row, so it opens with script off.
  The details hold, per language, the value, its 95% interval, whether the run claims the language and the code
  sent, then type, maker, release date and the weights' date (權重定版, each on its own line when known, — when
  neither is), training data, output script, model id and source link, all read from
  the same Entry the table reads, and links to the run's row in each bars chart (`#<chart id>-<run>`).
- On a phone (40rem or less) the name takes a line above the four cells; the column header sticks under the top
  bar and marks Taigi and Hakka with a star, explained in the legend, instead of the full note.
- `#m-<run>` in the address tints that row with no script (`:target`). With script, opening a row or arriving
  with `#m-<run>` opens it, writes the fragment with `history.replaceState`, and marks every element carrying
  `data-run="<run>"` (its rows in the bars and pair charts, the table row) with a neutral ground and a ▸ before
  the name. A chip fixed at the bottom says 已選：<model> / Selected: <model>; its ✕ clears the mark and the
  fragment. Closing the row keeps the mark. While the chip shows, the page keeps its measured height free at
  the bottom (padding at the end, `scroll-padding-bottom` everywhere), so it never covers what a link lands on. A model's name in a bars chart is a link to `#m-<run>`; in the overview's bar view a tap on a bar sets the mark.
- With script a sort control (名稱 and one button per language) sorts the rows; by a language, the runs that claim
  it come first by value, then the others, with no position numbers. Without script the control is hidden.
- A line under the control says what the order is: by type and name, not a ranking, and where to look for who is
  lowest in one language (without script, the language charts). Sorted by a language it says so instead, in a
  few words: 「依台語 CER 由低到高」.
- A row a reader opens lands with its summary below the top bar and the sticky column head: by tap (only when
  it was under the head), by a `#m-<run>` address, by the chip, or by a model's name in a bar chart. With script
  the page measures the head and scrolls; without, the row's `scroll-margin-top` and the page's
  `scroll-padding-top` do it.
- The complete table is the matrix's tabular alternative, and a visually hidden sentence says so.

### Comparing some models: the picker and bar mode

With script, the matrix gets a status line, a picker, a 表格｜長條圖 / Table | Bars switch and a 複製連結 / Copy
link button above the sort control. Without script they are hidden and the complete score table shows, with a `<noscript>`
line inside the figure saying why.

- **One choice, two views.** The picker is a `<details>` that opens in place: group buttons (add a whole group;
  pressed again when all its runs are chosen, it removes them; a dashed border when some are chosen), then a
  checkbox per matrix run, grouped as the matrix is, and a 完成，看結果 / Done, show results button. Nothing chosen
  means every run; the first tick starts a subset; ticking every run, or unticking the last, goes back to all.
  The sort applies to the table; each bar panel keeps its own lowest-first order.
- **Groups.** Type groups (開放權重, 商用 API) come from the registry's `access`. Family groups come from the copy
  file, on the matrix block, and are listed first:

  ```toml
  [[block.family]]
  label = { zh = "Whisper", en = "Whisper" }
  runs = ["whisper-large-v2", "whisper-large-v3"]
  ```

  `load_copy` checks each family's fields and that its runs are in the registry; the build stops, naming the
  block, if a run is not in the matrix (an experiment, a run listed apart, or one with no score). No model name is
  written in Python or JavaScript. Experiments and runs listed apart are not offered; a line under the checklist
  counts them from the data and links to the complete score table.
- **Table view** hides the rows not chosen, and a group heading with no row left.
- **Bar view** has one panel per language, one under another at every width (measured at 1280 px: two side by
  side leave 478 px a panel, and 17 runs then scroll with 9 in view; one a row shows all 17 in 55 px columns).
  Each panel is a vertical bar chart with every matrix run, rendered at build time and hidden until chosen.
  - **One ascending run.** Bars go from the lowest rate on the left, by the panel's own language, claimed or not;
    a run with no result comes last and says so. The order is the build's; the script reorders nothing, and the
    sort buttons are hidden in this view (the table keeps them). A line under the switch says so: sorted by error
    rate, lowest on the left, claimed or not; hatched bars do not claim the language; not a ranking, neighbours
    often cannot be told apart, see the brackets. No position numbers.
  - **A bar** has the language chart's classes: the leading group's colour (worked out over the runs that claim
    the language), grey for another claimed run, hatching for a run that does not claim it. The rate is printed
    above the bar, over the top of its interval; the 95% interval is a bracket beside the bar, not through it.
    Two values that would run into each other (two bars cut at the top of the ruler) are measured and the right
    one lifted by its own height.
  - **Under the axis**, in the bar's own column: the maker's mark, then the tag, upright (未宣稱 / not claimed for
    a run that does not claim the language, 實驗性 / experimental for an experimental claim), then the name, which
    reads up to the bar at 60 degrees, in at most two lines broken at a space, never inside a word, never cut.
    At 60 degrees neighbouring names sit 0.866 of a column apart across their lines, so the gap between two names
    is several times the gap between a name's own lines. A tag wraps between words only; the script widens a
    column whose tag is still wider (in English: 53 px for "not claimed", 86 px for "Experimental", against the
    44 px minimum; the Chinese tags fit 44 px).
  - **The ruler** is the language chart's: the same maximum, cut rule and cut marks, a labelled zero and labelled
    gridlines, never refitted to the selection.
  - **Intervals in figures.** The script prints each interval under its value only in a panel where every shown
    interval fits its column; otherwise a tap on a bar prints it, with the maker, on the line under the chart, and
    the model's row in the table has it.
  - **A tap** on a bar, its mark or its name sets the 已選 highlight: the model is marked in all four panels and in
    the table, the readout line under each panel gives its rate and interval, and the chip names it and its maker
    and leads to its row (a history entry, so Back returns to the bars).
  - **On a phone** a panel whose bars do not fit scrolls sideways inside its own frame, with shades at the edges
    that have more and a line under it: 畫面內是第 1–6 個，共 17 個；左右滑動看其他 › / Bars 1–6 of 17 in view;
    swipe for more ›, updated as the frame scrolls. The page itself never scrolls sideways.
  - **The panel's words.** The head names the language, the metric and 越低越好; Taigi and Hakka say the rate is a
    distance from a Mandarin caption. A dotted line marks the lowest rate of every run that claims the language,
    with its sentence (claim stays in the English); script adds （未在所選之中） when that run is not shown, 所選的
    模型都不在領先群 when no shown run is in the leading group, and 圖中有未宣稱支援的模型低於此線，僅供參考，不列入領先群 /
    "A model shown here that does not claim the language is below this line; it is for reference and is not in
    the leading group" exactly when a shown bar carries the build's `data-below` (a run that does not claim the
    language, lower than every claimed one). The note that the leading group need not be contiguous prints from
    the build, as in the language chart. Every panel ends with a footer a crop keeps: how many of how many runs
    are shown, 越低越好, the page's date and preview tags, 字幕未經人工校對, and for Taigi and Hakka the rendering
    note.
  - The panels are hidden from assistive technology; the table and the matrix are the accessible path.
- **What each view says.** On the matrix block the copy's `subtitle` and `caption` describe the table: its rows
  and their order, the one 0–100% strip in every cell, a row that opens. They show in table view and without
  script; bar view hides them (class `when-table`) and says its own lines instead: the order line under the
  switch, the marks notice and the ruler line under the panels, and each panel's head and footer. The status
  line under the figure (越低越好, and whether a subset shows), the over-100% note, the experimental note, the
  rendering note and the standing note show in both. `phone_check` reads each view's shown sentences in Chinese
  and English and fails if a view shows one that belongs to the other.
- **What filtering does not change.** Each panel's ruler is its language chart's (same maximum, cut rule and cut
  marks), the leading group is worked out over every run that claims the language, and the lowest rate is that
  of every claiming run. Filtering only hides rows and counts them; the browser computes no other number.
- **Saying it is a subset.** The status line, the figure caption, each panel footer and, in the table, the sticky
  column head say 只顯示 17 個模型中的 6 個 / Showing 6 of 17 models while a subset shows, with a 全部顯示 / Show all
  button; otherwise 顯示全部 17 個模型.
- **The address.** `?models=<run>~<run>&view=bars` is written with `history.replaceState` on every change and read
  on load and on Back or Forward. Unknown runs are ignored; no choice, or every run, removes `models`; the table,
  the default, removes `view`. Other parameters (`lang`) and the fragment (`#m-<run>`, `#fig-…`) are kept. A
  highlighted run (`#m-<run>`, the 已選 chip) that is not chosen joins the choice. 複製連結 copies the address, or
  shows it selected in a read-only field when the clipboard is not available. `readChoice` and `writeChoice` in
  `page.js` are pure and tested with node.

### Makers' marks

Each bar has its maker's mark under it, and each picker row has the mark beside the maker's printed name, which is
the key from mark to name. The table's rows have none.

- **Where they live.** `src/twasr/announce/maker-marks/`: the files (.svg or .png), `manifest.json` as the survey
  delivered it (per key: file, type, bytes, tile letters, `source_url`, `source_page`, `source_kind`, `fetched`),
  `SOURCES.md` (what each maker publishes about its marks, and the owner's decision of 2026-12-26 to show them),
  and `marks.toml`, which gives each maker, by its English name in the copy file, its manifest key:
  `"MediaTek Research" = "mediatek-research"`. A mark may be added only with its source, date and what its maker
  publishes recorded in `manifest.json` and `SOURCES.md`.
- **Drawn whole.** A mark is its file's bytes as a data: URI in one CSS class every bar of that maker uses: never
  SVG nodes in the page, so nothing in a file (an SVG's own style rule, say) reaches it, and nothing is fetched.
  Every mark sits in the same 28 px square, on the same light plate in both themes, with the same 2 px inset on
  every side, scaled to fit, never recoloured, cropped or swapped for a dark variant. 28 px is the largest of 20,
  24 and 28 that leaves the 44 px column as it is. Standing alone under a bar a mark is named (`role="img"`, the
  maker's name); beside the printed name it is hidden from assistive technology.
- **Fallback.** A maker with no line in `marks.toml` gets a neutral tile with its initials, and the build warns.
  A line naming a key the manifest lacks, or a file that is missing, not the size the manifest records, not the
  image it says it is, over 64 KiB, or that links outside itself or holds a script, stops the build.
- **The notice.** When at least one mark is on the page, a line says, directly under the bar panels (inside the
  figure) and in the footer: 各商標與名稱屬於其所有人，僅用來標示模型的開發者，不代表其背書或合作關係；商標所有人如有意見，請聯絡維護者。
  The words 聯絡維護者 / maintainer contact link to the footer's contact; the line adds no address.

## Honesty rules the renderer enforces

- No rank numbers anywhere. Order is by error rate; the accent marks the leading group, which can skip a run
  that sits between its members, and is drawn that way.
- A run that does not claim a language is hatched, tagged "未宣稱支援 / Language not claimed", grouped apart below
  a divider (or listed under the chart), never in the leading group and never emphasised in the table.
- Notes a chart needs because of what it shows print under it without copy: when the leading group skips a run
  (naming the skipped runs and saying the paired comparison, not bar length or overlapping intervals, decides),
  when a value passes 100%, and when a row is tagged experimental. The table prints the first in a general form.
- Experiments appear only in the table's second block.
- The standing note prints under every chart and the table, as one line that starts with the rendering note
  wherever Taigi or Hakka appears. Taigi and Hakka scores are described as distance from a Mandarin caption,
  never as accuracy.
- On a phone a bars or pair chart puts each name on its own line right above its bar (2 px), with the row's
  spacing and a hairline above the name, so a name is never nearer another row's bar.
- A bars axis ends at a tidy value no higher than 125%. A longer bar is cut with a mark and its value is printed
  in full. The interval is a bracket 2 px under the bar; one that runs past the axis stops at the edge with an
  arrowhead. The legend names a cut bar and a cut interval separately, each only on a chart that has one. A chart
  with more than eight rows repeats its tick labels above the first row; a shorter one has its axis below only.

## Building and publishing the public page

1. Build with `--draft` until the owner has reviewed the page, then without it.
2. Scan both the page and anything published beside it. The scan that publishes the preview builds every Han
   6-gram and English 7-gram from the references of every dataset version built (the one the page was scored on
   and each earlier one, since a re-cut clip keeps most of its caption text) and from the predictions of every
   run folder, trial runs included, then counts in the page: Han 6-gram hits, English 7-gram hits, clip ids of
   any version, local paths and a personal email address. All five counts must be zero. An illustration sentence
   that collides with a real caption is rewritten, never exempted.
   Two exemptions are exact and printed with their counts: the address the copy file declares as `contact`, in
   the announcement page only, and the programme and channel names in the dataset metadata, which the scan
   removes from the page before counting. Anything else that matches still counts.
3. Keep every preview out of search engines, which the build does by default: a robots meta tag and, in the
   `_headers` file it writes beside the page (Cloudflare Pages reads it), `X-Robots-Tag: noindex, nofollow`,
   both from one constant so they cannot disagree. The file takes the header off the card image again (`!
   X-Robots-Tag`, Cloudflare's syntax): that file exists to be fetched by the services a link is pasted into. Only the final build at the final address passes
   `--index`, which needs `--url`: the page then has no robots tag, `_headers` has no robots header, and the
   canonical link stays, and the build writes a `robots.txt` that allows everything; a build that is not
   indexed writes none. Every build writes `404.html`, the page a static host serves with status 404 for a
   path that has no file (without it Cloudflare Pages answers any path with the page itself and status 200):
   the page's colours, Chinese and English, a link back to `--url`, and always noindex. The statistics page
   beside it (`data.html`, from `twasr report --shareable`) takes the same switch: it asks not to be indexed
   unless it is built with `--index` too. X's crawler obeys robots rules for its
   cards (X's documentation says so for robots.txt; whether a noindex tag or header also stops the card is not
   verified), so a preview may show no card on X.
4. Deploy to a non-production branch first. Moving to production is a launch step and waits for the owner.

The publication build, in full (RUNS is each scored run's folder and its `include-excluded` folder):

```bash
uv run twasr announce RUNS --dataset DATA --copy docs/announce/preview.toml --label LABEL \
  --explorer-href data.html --url https://FINAL.ADDRESS/ --index -o SITE/index.html
uv run twasr report RUNS --dataset DATA --label LABEL --shareable --home-href index.html --index -o SITE/data.html
uv run --with playwright python -m twasr.announce.card_png SITE/card-YYYYMMDD.html
rm SITE/card-YYYYMMDD.html                      # a build step, not published
uv run python tests/manual/links.py SITE/index.html SITE/data.html --url https://FINAL.ADDRESS/ --fetch
```

Then check the folder before it goes anywhere: the canonical link, `og:url` and `og:image` are at the final
address; no robots meta in either page and no robots header in `_headers`; no preview address in any file; the
card's name carries the date; the scan of step 2. A rehearsal on a preview branch of the final project is the
same build without `--index`, with `--url` the rehearsal's own address and `--canonical` the final one: the
link-preview tags then point at a card that is already served, so a link pasted into a chat shows its image,
and the canonical link names the final address.

## Real clips in the example (gated builds only)

The public page shows illustrations. A copy file `example` block that names a `clip` is refused. A gated build,
such as the hosted report, can render the same component from a real clip: build an
`twasr.announce.example.ExampleModel` with the audio URL, the reference, and each output's alignment ops as the
private report holds them, and pass it to `render_example`. The tag then reads "節目片段（僅供內部檢視）".

## Speed

`--speed` takes `speed.public.json` files in format `twasr-speed-1`. The command reads `format`, `run.engine`
(matched to the run's engine), `rtfx`, `setup.batch_size` and `setup.device`. A record for an API run or for a run
that is not on the page is left out with a warning. Without speed files the table prints the copy's `speed_note`.

## Adoption

- **Leaderboard (planned, `leaderboard/`).** The board's entries are scored runs. Running `twasr announce` over them, with the
  leaderboard's copy file, gives the launch-style page next to the board; the board stays the place for
  submissions and per-pair comparisons.
- **Speed (measurement deferred).** Its `speed.public.json` already has the fields above. Pass the files with `--speed`; nothing
  else changes. RTFx stays out of every chart and is never used to order models.
- **Hosted report (`hosted/`).** Point `--explorer-href` at the hosted report. Its findings file and this copy file
  both compute numbers and check claims at build time; one grammar could serve both later. Its gated build can
  feed real clips to the example component as described above.

## Sharing the page

### Links and the switch: `[page.targets]`

Every place the page links to outside itself is one entry in `[page.targets.<name>]`: `href` (an `https://`
address), `live` (true or false), and optionally `text` (what the page shows for the address, such as a handle),
`unlisted` (true: while not live, the page shows nothing at all for it) and, for the results viewer, `model` and
`language` (address templates with `{run}` and `{lang}`; empty means no such link). In copy, `[label](@name)` is a
link while the target is live; while it is not, the label is followed by 尚未公開 / "not public yet", with the
address as text when there is one, and never becomes a link. A `links` item or a `[page.get]` row may name a target
the same way. A block whose words hold only once a place is public carries the check `live name`, which stops the
build while it is not. `load_copy` refuses a target used in copy that is not in the table, an address that is not
`https://`, and a live target with no address. To open something, flip its `live`.

The committed copy has `repository`, `dataset` and `threads` (the maintainer's account) live; `leaderboard`,
`results` and `report` not live and with no address yet; `viewer` (the clip-by-clip results viewer) not live,
unlisted, with empty templates. When it goes live it appears in the detail links after the overview, under each
language chart (from `language`) and in each model's details (from `model`).

### Where to get the data and reach the maintainer

`[[page.get]]` lists the destinations once, in order: each a target (`href = "@name"`) or the maintainer's mail
(`key = "email"`), a `label`, an optional helper line `text`, and an optional sub-heading `heading` printed above
the row. A `get` block renders them as full-width rows, each link at least 44 px tall on a phone, with the address
under the label; the footer repeats them after the byline (the byline already gives the contact). `[page]
contact.also = "@name"` puts that target beside the mail address wherever the contact is shown.

`[page] actions` are the links under the hero's provenance line (`href` is `#` and a block id); one with `short`
also stays in the top bar, its short label on a phone, so it is in view on every screen. `[page] provenance`
replaces the hero's tags and byline with one line, each ` · ` part kept whole; the tags still feed the bar
panels' footers. A `stats` block's `caveat` is a small line in every tile, and its `note` for a language a second
line (no longer a pill).

### The head, `--url` and the card

`[page] head_title` is the browser tab's title and the link preview's title; `[page] description` the meta and
link-preview description. Both are Chinese in the head, and facts in them are computed like any other copy; a
claim in them is checked by `[page] checks`. The head carries Open Graph (`og:type`, `og:title`,
`og:description`, `og:locale` zh_TW) and a Twitter `summary_large_image` card. `--url URL` (https only) is the
page's public address: it adds the canonical link, `og:url`, and `og:image` and `twitter:image` pointing at the
card beside the page, with its size (1200 × 630) and alt text. Without it there is no canonical address, no
`og:url` and no image, and the build warns.

The card is the project's striped island (`assets/icon/icon-transparent.svg`, read from the package like the
icon), large, with its bars running on as sound, beside 「實測 {models} 個語音辨識模型」 and the four language names,
with the copy's `[page] card.top` (the project's name) down the right edge, in Chinese, on the page's dark ground.
Its only number is the `{models}` fact. It carries no score, so it carries no caveat line (those are in
`og:description` and on the page's first screen), and no date, address or handle. The build writes it as `card-YYYYMMDD.html` beside the page, the date being
the page's generated date, and `og:image` names `card-YYYYMMDD.png`: a new address each day the page is rebuilt,
since an app such as LINE keeps an image by its address and has no refresh. `twasr.announce.card.image_name` is
the one place that name is made. Render the PNG with
`uv run --with playwright python -m twasr.announce.card_png SITE/card-YYYYMMDD.html [--views DIR]`, which writes
it beside the card's page and fails when anything leaves the card, anything in the centre 630 × 630 square leaves
it (LINE crops to that square), or text a reader must read is under 40 px, 10 px when the card is shown 300 px
wide. `--views` also writes the card as a phone shows it 300 px wide and its centre square.

### The icon

The tab icon comes from `assets/icon/`, read at build time. At 16 px the island blurs into a sliver, so the tab
uses the small mark: four bars in the stripes' colours on the navy square, on a 16-unit grid so every edge is a
whole pixel at 16 and 32 px. `icon-small.svg` and `icon-small-32.png` are inlined in the head as data URIs, so
the page makes no request for them (the page's policy allows `img-src data:`). iOS takes no data URI for a
home-screen icon, so the build writes the full island icon, `icon-navy-180.png`, beside the page as
`apple-touch-icon.png`. `make_icon.py` generates all of them; an installed package carries the folder
as `twasr/_shipped/icon`. A missing file stops the build. Two `theme-color` tags give the browser the page's
background in the light and in the dark theme, read from `--plane` in `page.css`.

### The first screen

The page reads like a leaderboard (owner's review of 2026-12-27): the deck says what was compared in one
sentence, the tiles give the numbers, and the strip right under them (a `caveats` block) says each caveat once:
the captions are not checked by a person, Taigi and Hakka are scored against Mandarin captions, and the results
are a preview. `tests/manual/first_screen.py PAGE.html` opens the page on 390 × 844 and 360 × 800 touch phones,
in Chinese and English, and prints where each of these ends: what was tested, on what data, the first score, and
the three caveats. It also checks that the top bar's "get data" action is in view, that each destination row and
its link are at least 44 px tall, and that nothing is wider than the screen. It fails when what was tested, the
data or the first score ends below the first Chinese screen at 390 px, when a caveat is missing, or when any of
those checks fails; the caveats follow the tiles, so on a phone they end on the second screen. It prints fact
names and sizes, never the page's text.

### Speed

Speed is not measured for this preview: the table's `speed_note` says so and the table has no speed column.
`--speed` still adds the column when files are given.
