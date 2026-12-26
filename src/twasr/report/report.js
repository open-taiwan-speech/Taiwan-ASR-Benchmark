'use strict';
// twasr report viewer. Data comes only from the inlined block; nothing is fetched. Text from the
// data is inserted as text nodes, never as HTML.

const LANGS = ['zh-TW', 'nan-TW', 'hak-TW', 'en'];
const PAGE = 50;

const STR = {
  zh: {
    title: 'Taiwan ASR Benchmark 評測報告',
    strip_private: ['私人報告', '內含參考字幕與模型輸出全文，屬公視、客家電視與 TaiwanPlus 的著作。勿提交到 git、勿上傳、勿分享；要分享請用 twasr report --shareable。'],
    strip_shareable: ['可分享版', '只含分數與圖表：沒有參考字幕或模型輸出文字，沒有片段編號，也沒有音檔連結。'],
    generated: '產生於 {0} · twasr {1} · 正規化 {2}',
    nav: { overview: '總覽', pairs: '成對比較', errors: '錯誤來源', clips: '逐句檢視' },
    theme: { light: '亮', dark: '暗' },
    caveats: [
      ['參考答案未經人工校對', '參考答案是電視台的字幕，沒有人逐句核對過。字幕與語音不一致的地方，會算成模型的錯誤。'],
      ['台語、客語是華語轉寫', 'nan-TW 與 hak-TW 的參考答案是華語字幕，不是台語或客語逐字稿。這兩欄衡量的是「語音轉成華語文字」，不是單純的轉寫正確率。'],
      ['區間是近似值', '95% 區間以「集」為單位估計，集與集之間差異很大，區間只是近似；少於 {0} 集不報區間。'],
      ['分數不跨語言合計', '各語言的任務不同，沒有總分。CER 以字計，英文 WER 以詞計。'],
    ],
    preview: '預覽',
    notes: 'run.json 備註',
    preview_note: '預覽執行：資料集與計分器都還會改，這些分數不是正式基準結果。',
    runs: '執行',
    runs_lede: '每一列是一組預測檔。版本、存取方式與日期來自 run.json；語言支援、污染風險、發布日期與來源來自模型登記表 adapters/models。',
    col: { model: '模型', revision: '版本', released: '發布', access: '取得', date: '日期', hint: '語言提示', status: '狀態', contamination: '訓練資料污染' },
    prov: {
      summary: '來源與日期',
      page: '模型頁面',
      paper: '論文',
      code: '程式碼',
      released: '公開發布',
      source: '出處',
      weights: '權重最後更動',
      created: 'Hub 儲存庫建立',
      after: '權重最後更動之後才上傳的集數',
      after_note: '依 YouTube 上傳日期，以台灣時間比較。節目可能先在電視播出才上傳，所以這是模型不可能看過的集數的上限。',
      unknown: '不明',
      weights_short: '權重 {0}',
    },
    yes: '有', no: '無',
    incomplete: '不完整：{0} 句缺漏或失敗，以空白計分',
    with_excluded: '含已排除片段：非基準分數',
    normaliser_differs: '正規化 {0}，與其他執行不同',
    matrix: '各語言主要指標',
    matrix_lede: '點：合併錯誤率；橫線：95% 區間。同一欄共用刻度，可上下比較。點欄位名稱可依該語言排序。空心點表示模型未宣稱支援該語言。',
    episodes_n: '{0} 集 · {1} 句',
    no_ci: '少於 {0} 集，不報區間',
    not_run: '未執行',
    not_scored: '無此語言',
    different_data: '評分資料不同，不可比較',
    dataset_mismatch: '不是用這份資料集評分的',
    missing: '缺 {0} 句',
    failed: '{0} 句失敗',
    trad: '繁 {0}',
    support: { supported: '支援', experimental: '實驗性', unsupported: '未宣稱支援', none: '未登記' },
    contam: { high: '高', possible: '可能', low: '低', clean: '無', unknown: '不明' },
    reftype: { verbatim: '逐字稿', mandarin_rendering: '華語轉寫' },
    rendering_note: '華語轉寫：分數不是單純的轉寫正確率。',
    pairs: '成對比較',
    pairs_lede: '與 twasr compare 相同：差異 = A − B（百分點），小於 0 代表 A 錯誤較少。區間是各集差異的 t 區間（以集為單位），p 值來自以集為單位的成對 sign-flip 檢定；兩者都是近似值。',
    swap: '對調',
    col_pair: { group: '語言', a: 'A', b: 'B', diff: '差異', ci: '95% 區間', p: 'p 值', n: '集 / 句', verdict: '判讀', chart: 'A 較好 ← 0 → B 較好' },
    verdict_a: 'A 錯誤較少', verdict_b: 'B 錯誤較少', verdict_none: '區間含 0：看不出差異', verdict_few: '集數不足，不報區間',
    one_sided: '只有 {0} 評了這個語言',
    refused: '兩者評分的資料不同，不比較',
    pair_error: '無法比較：{0}',
    pp_scale: '刻度 ±{0} 百分點',
    all_pairs: '所有配對',
    all_pairs_lede: '每格是「列 − 欄」的錯誤率差（百分點）。藍色：列的模型錯誤較少；紅色：欄的模型錯誤較少；顏色深淺依差距大小。* 表示 95% 區間不含 0。點一格即在上方比較這一對。',
    row_better: '列較好', col_better: '欄較好', clear_difference: '區間不含 0',
    same_run: '請選兩個不同的執行。',
    one_run: '報告裡只有一個執行。要比較，請把另一個執行的計分結果一起交給 twasr report。',
    errors: '錯誤來源',
    focus: '強調',
    composition: '錯誤組成',
    composition_lede: '長條總長 = 錯誤率，依替換 S、刪除 D、插入 I 分段（各自除以參考長度）。插入多通常是多說或重複；刪除多通常是漏聽或截斷。',
    sdi: { s: '替換 S', d: '刪除 D', i: '插入 I' },
    total: '合計',
    ref_tokens: '參考長度',
    episodes: '各集錯誤率',
    episodes_lede: '同一模型在不同集之間差很多。格子顏色越深錯誤率越高（本表內的相對刻度）。點格子可看該集的逐句結果。',
    episode: '集',
    clips_n: '句數',
    length: '錯誤率與片段長度',
    length_lede: '依片段長度分組的合併錯誤率。灰線是其他模型。',
    seconds: '秒',
    concentration: '錯誤集中程度',
    concentration_lede: '把片段依錯誤數由多到少排列，累積錯誤占比。曲線越早貼近頂端，錯誤越集中在少數片段；虛線是平均分布。',
    half: '一半錯誤來自',
    top10: '最差 10% 片段占',
    perfect: '全對片段',
    of_clips: '{0} 的片段',
    of_errors: '{0} 的錯誤',
    runaway: '失控輸出',
    runaway_lede: '輸出長度至少是參考的 {0} 倍、而且多出 {1} 個字（英文為詞）以上的片段，常見於重複迴圈或幻覺。',
    runaway_n: '片段數',
    runaway_share: '占片段',
    runaway_ins: '占全部插入錯誤',
    view: '檢視',
    clips: '逐句檢視',
    clips_lede: '小方格依序是每個模型在該句的錯誤率（顏色越深越高，框線是選定的模型）。分歧 = 最高減最低，最低 = 表現最好的模型，兩者都不計未宣稱支援該語言的模型。點一列看對齊結果與音檔，按 j / k 換句。',
    f: { language: '語言', episode: '集', flag: '資料集標記', run: '模型', min: '錯誤率至少', preset: '檢視', all: '全部', none: '無標記', any: '有標記', reset: '重設' },
    presets: { all: '全部', disagree: '模型分歧最大', allwrong: '所有模型都錯（皆 ≥ 50%）', runaway: '失控輸出' },
    matching: '{0} 句符合',
    page: '第 {0} / {1} 頁',
    prev: '上一頁', next: '下一頁',
    col_clip: { clip: '片段', dur: '秒', flag: '標記', spread: '分歧', min: '最低' },
    flagged_off: '這些執行只評了基準片段，沒有被資料集標記的片段；用 twasr score --include-excluded 評分並一起傳入，就能檢視。',
    flags: { language_mismatch: '語言不符', reference_mismatch: '字幕與語音不符', repeated_cue: '重複字幕', markup: '標記殘留' },
    excluded: '不計分',
    cleared: '已解除',
    pick: '從左側選一句。',
    prev_clip: '上一句', next_clip: '下一句',
    reference: '參考字幕（計分前）',
    scored_ref: '計分用參考（正規化後）',
    models: '各模型',
    others: '其他模型',
    output: '計分用的模型輸出：正規化後與參考對齊。漢字正規化會轉成簡體、去掉標點並統一數字寫法，所以簡繁不影響分數；原始寫法見「原始輸出」。',
    raw: '原始輸出',
    no_raw: '原始輸出未附：產生報告時用 --raw 傳入執行資料夾即可顯示。',
    status_missing: '沒有預測：以空白計分', status_failed: '引擎回報錯誤：以空白計分',
    not_in_run: '此執行沒有評這句',
    audio_error: '找不到或無法播放音檔：{0}（相對於本報告的位置）。',
    tokens: '輸出 {0} / 參考 {1} {2}',
    unit: { cer: '字', wer: '詞' },
    runaway_badge: '失控輸出',
    no_clips_shareable: '可分享版不含逐句資料。',
    na: '–',
  },
  en: {
    title: 'Taiwan ASR Benchmark report',
    strip_private: ['Private report', 'Holds caption text and model outputs owned by PTS, Hakka TV and TaiwanPlus. Never commit, upload or share it. To share, use --shareable.'],
    strip_shareable: ['Shareable', 'Scores and charts only: no reference or model text, no clip ids and no audio links.'],
    generated: 'Generated {0} · twasr {1} · normaliser {2}',
    nav: { overview: 'Overview', pairs: 'Pairs', errors: 'Error sources', clips: 'Clips' },
    theme: { light: 'Light', dark: 'Dark' },
    caveats: [
      ['References are unchecked captions', 'The references are broadcaster captions that no person has checked. Where a caption departs from the speech, the model is charged with the difference.'],
      ['Taigi and Hakka are Mandarin renderings', 'nan-TW and hak-TW references are Mandarin captions, not Taigi or Hakka transcripts. Those columns measure speech to Mandarin text, not plain transcription accuracy.'],
      ['Intervals are approximate', 'The 95% intervals treat episodes as the sample, and episodes differ a lot, so they are approximate. Below {0} episodes no interval is reported.'],
      ['No cross-language total', 'The languages are different tasks, so there is no overall score. CER counts characters; English WER counts words.'],
    ],
    preview: 'Preview',
    notes: 'run.json notes',
    preview_note: 'Preview runs: the dataset and the scorer are both about to change, so these are not benchmark results.',
    runs: 'Runs',
    runs_lede: 'One row per predictions file. Revision, access and date come from run.json; language support, contamination risk, release date and source from the model registry in adapters/models.',
    col: { model: 'Model', revision: 'Revision', released: 'Released', access: 'Access', date: 'Date', hint: 'Language hint', status: 'Status', contamination: 'Contamination' },
    prov: {
      summary: 'Source and dates',
      page: 'Model page',
      paper: 'Paper',
      code: 'Code',
      released: 'Released',
      source: 'source',
      weights: 'Weights last changed',
      created: 'Hub repo created',
      after: 'Episodes uploaded after the weights were last changed',
      after_note: 'By YouTube upload date, compared in Taiwan time. A programme can air on television before it is uploaded, so this is an upper bound on the episodes the model cannot have seen.',
      unknown: 'unknown',
      weights_short: 'weights {0}',
    },
    yes: 'yes', no: 'no',
    incomplete: 'Incomplete: {0} clips missing or failed, scored as empty',
    with_excluded: 'Includes excluded segments: not benchmark scores',
    normaliser_differs: 'Normaliser {0}, unlike the other runs',
    matrix: 'Headline metric per language',
    matrix_lede: 'Dot: pooled error rate; line: 95% interval. Each column shares one scale. Click a column title to sort by it. A hollow dot marks a language the model does not claim.',
    episodes_n: '{0} episodes · {1} clips',
    no_ci: 'Under {0} episodes, no interval',
    not_run: 'Not run',
    not_scored: 'Not scored',
    different_data: 'Scored on different data: not comparable',
    dataset_mismatch: 'Not scored on this dataset',
    missing: '{0} missing',
    failed: '{0} failed',
    trad: 'Trad. {0}',
    support: { supported: 'supported', experimental: 'experimental', unsupported: 'not claimed', none: 'not in registry' },
    contam: { high: 'high', possible: 'possible', low: 'low', clean: 'none', unknown: 'unknown' },
    reftype: { verbatim: 'verbatim', mandarin_rendering: 'Mandarin rendering' },
    rendering_note: 'Mandarin rendering: not plain transcription accuracy.',
    pairs: 'Pairwise comparison',
    pairs_lede: 'As twasr compare: difference = A − B in percentage points; below zero, A makes fewer errors. The interval is a t interval on the per-episode differences; the p-value comes from a paired sign-flip test over episodes. Both are approximate.',
    swap: 'Swap',
    col_pair: { group: 'Language', a: 'A', b: 'B', diff: 'Difference', ci: '95% interval', p: 'p-value', n: 'Episodes / clips', verdict: 'Reading', chart: 'A better ← 0 → B better' },
    verdict_a: 'A makes fewer errors', verdict_b: 'B makes fewer errors', verdict_none: 'Interval spans 0: no clear difference', verdict_few: 'Too few episodes for an interval',
    one_sided: 'Only {0} scored this language',
    refused: 'Scored on different data: not compared',
    pair_error: 'Cannot compare: {0}',
    pp_scale: 'scale ±{0} points',
    all_pairs: 'All pairs',
    all_pairs_lede: 'Each cell is row minus column, in percentage points. Blue: the row model makes fewer errors; red: the column model does; the deeper the colour, the larger the gap. * marks a 95% interval that excludes 0. Click a cell to compare that pair above.',
    row_better: 'row better', col_better: 'column better', clear_difference: 'interval excludes 0',
    same_run: 'Pick two different runs.',
    one_run: 'This report has one run. To compare, pass another run\u2019s results to twasr report too.',
    errors: 'Error sources',
    focus: 'Focus',
    composition: 'Error composition',
    composition_lede: 'Bar length is the error rate, split into substitutions S, deletions D and insertions I, each over the reference length. Many insertions usually mean extra or repeated output; many deletions, missed or cut speech.',
    sdi: { s: 'Substitution S', d: 'Deletion D', i: 'Insertion I' },
    total: 'Total',
    ref_tokens: 'Reference tokens',
    episodes: 'Error rate per episode',
    episodes_lede: 'One model varies a lot between episodes. Darker cells have higher error rates, on a scale relative to this table. Click a cell to see that episode clip by clip.',
    episode: 'Episode',
    clips_n: 'Clips',
    length: 'Error rate by clip length',
    length_lede: 'Pooled error rate per clip length bin. Grey lines are the other models.',
    seconds: 's',
    concentration: 'How concentrated errors are',
    concentration_lede: 'Clips sorted from most to fewest errors, against the cumulative share of errors. The sooner a curve nears the top, the more the errors sit in a few clips; the dashed line is an even spread.',
    half: 'Half the errors in',
    top10: 'Worst 10% of clips hold',
    perfect: 'Clips with no error',
    of_clips: '{0} of clips',
    of_errors: '{0} of errors',
    runaway: 'Runaway output',
    runaway_lede: 'Clips whose output is at least {0} times as long as the reference and {1} characters (words in English) longer, the usual sign of a repetition loop or hallucination.',
    runaway_n: 'Clips',
    runaway_share: 'Share of clips',
    runaway_ins: 'Share of all insertions',
    view: 'View',
    clips: 'Clips',
    clips_lede: 'The small squares are each model\u2019s error rate on the clip, in run order (darker is higher; the outlined one is the chosen model). Spread is highest minus lowest and Lowest is the best model\u2019s rate, both leaving out models that do not claim the language. Click a row for the alignment and the audio; j and k move between clips.',
    f: { language: 'Language', episode: 'Episode', flag: 'Dataset flag', run: 'Model', min: 'Error rate at least', preset: 'View', all: 'All', none: 'No flag', any: 'Any flag', reset: 'Reset' },
    presets: { all: 'All', disagree: 'Models disagree most', allwrong: 'Every model wrong (all ≥ 50%)', runaway: 'Runaway output' },
    matching: '{0} clips match',
    page: 'Page {0} of {1}',
    prev: 'Previous', next: 'Next',
    col_clip: { clip: 'Clip', dur: 'Sec.', flag: 'Flag', spread: 'Spread', min: 'Lowest' },
    flagged_off: 'These runs scored only the benchmark segments, so no flagged segment is here. Score with twasr score --include-excluded and pass that result too to inspect them.',
    flags: { language_mismatch: 'language mismatch', reference_mismatch: 'reference mismatch', repeated_cue: 'repeated cue', markup: 'markup' },
    excluded: 'not scored',
    cleared: 'cleared',
    pick: 'Pick a clip on the left.',
    prev_clip: 'Previous clip', next_clip: 'Next clip',
    reference: 'Caption reference (before scoring)',
    scored_ref: 'Scored reference (normalised)',
    models: 'Models',
    others: 'Other models',
    output: 'Model output as scored: normalised and aligned against the reference. Han normalisation converts to Simplified script, drops punctuation and unifies numbers, so script never changes the score; see Raw output for what the model wrote.',
    raw: 'Raw output',
    no_raw: 'Raw output not included: pass the run folders with --raw when building the report.',
    status_missing: 'No prediction: scored as empty', status_failed: 'The engine reported an error: scored as empty',
    not_in_run: 'This run did not score this clip',
    audio_error: 'Cannot find or play the audio at {0} (relative to this report).',
    tokens: 'output {0} / reference {1} {2}',
    unit: { cer: 'characters', wer: 'words' },
    runaway_badge: 'runaway output',
    no_clips_shareable: 'The shareable report holds no clip data.',
    na: '–',
  },
};
const LANG_NAMES = {
  zh: { 'zh-TW': '華語', 'nan-TW': '台語', 'hak-TW': '客語', en: '英語' },
  en: { 'zh-TW': 'Taiwan Mandarin', 'nan-TW': 'Taiwanese Hokkien', 'hak-TW': 'Hakka', en: 'English' },
};

const state = {
  ui: 'zh',
  theme: 'light',
  view: 'overview',
  matrixSort: null,
  pairA: 0,
  pairB: 1,
  group: 0,
  focus: 0,
  clips: null,
};
let D = null;

// ---------- small helpers ----------

function t(path, ...args) {
  let value = path.split('.').reduce((node, key) => (node == null ? node : node[key]), STR[state.ui]);
  if (value == null) value = path.split('.').reduce((node, key) => (node == null ? node : node[key]), STR.zh);
  if (typeof value !== 'string') return value;
  return value.replace(/\{(\d)\}/g, (_, i) => String(args[Number(i)]));
}
function langName(code) {
  return LANG_NAMES[state.ui][code] || code;
}
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  setProps(el, props);
  append(el, kids);
  return el;
}
function s(tag, props, ...kids) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  setProps(el, props);
  append(el, kids);
  return el;
}
function setProps(el, props) {
  if (!props) return;
  for (const [key, value] of Object.entries(props)) {
    if (value == null || value === false) continue;
    if (key.startsWith('on')) el.addEventListener(key.slice(2), value);
    else if (key === 'class') el.setAttribute('class', value);
    else el.setAttribute(key, value === true ? '' : String(value));
  }
}
function append(el, kids) {
  for (const kid of kids.flat(Infinity)) {
    if (kid == null || kid === false) continue;
    el.append(kid instanceof Node ? kid : String(kid));
  }
}
const pct = (x, digits = 1) => (x == null ? t('na') : `${(x * 100).toFixed(digits)}%`);
const points = (x) => (x == null ? t('na') : `${x > 0 ? '+' : x < 0 ? '\u2212' : ''}${Math.abs(x * 100).toFixed(2)}`);
const pvalue = (p) => (p == null ? t('na') : p < 0.001 ? '< 0.001' : p.toFixed(3));
const textLang = (language) => (language === 'en' ? 'en' : 'zh-Hant-TW');
function niceMax(value) {
  if (!(value > 0)) return 0.1;
  const steps = [0.04, 0.06, 0.08, 0.1, 0.12, 0.16, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1, 1.2, 1.6, 2, 3, 4, 5];
  return steps.find((step) => step >= value) || Math.ceil(value);
}
function rateOf(row) {
  return row && row.error_rate;
}
function groupKey(g) {
  return `${g.language}|${g.reference_type}`;
}
function runRow(run, group) {
  return run.byGroup.get(groupKey(group)) || null;
}
function supportOf(run, language) {
  if (!run.support) return 'none';
  const entry = run.support[language];
  return (entry && entry.support) || 'none';
}
function supportChip(run, language, always = false) {
  const level = supportOf(run, language);
  if (level === 'supported' && !always) return null;
  const note = run.support && run.support[language] ? run.support[language].note : '';
  return h('span', { class: `chip${level === 'supported' ? '' : ' off'}`, title: note || null }, t(`support.${level}`));
}
function rowChips(run, row, language) {
  return [
    supportChip(run, language),
    row.missing_predictions ? h('span', { class: 'chip warn' }, t('missing', row.missing_predictions)) : null,
    row.failed_predictions ? h('span', { class: 'chip warn' }, t('failed', row.failed_predictions)) : null,
    row.comparable ? null : h('span', { class: 'chip warn' }, t('different_data')),
  ];
}
function episodeLabel(e) {
  return [e.programme, e.episode ? `#${e.episode}` : null, e.published].filter(Boolean).join(' ');
}
function heatStyle(value, max) {
  if (value == null) return '';
  const share = Math.max(0, Math.min(1, max > 0 ? value / max : 0));
  const mix = Math.round(8 + share * 82);
  const ink = mix > 52 ? 'var(--seq-on)' : 'var(--ink)';
  return `background: color-mix(in oklab, var(--seq) ${mix}%, var(--surface)); color: ${ink}`;
}

// ---------- tooltip ----------

const tip = {
  show(event, head, rows) {
    const el = document.getElementById('tip');
    el.replaceChildren(h('div', { class: 't-head' }, head));
    for (const row of rows) {
      el.append(h('div', { class: 't-row' }, row.key || h('i'), h('b', null, row.value), h('span', null, row.label)));
    }
    el.hidden = false;
    const x = event.clientX ?? event.target.getBoundingClientRect().right;
    const y = event.clientY ?? event.target.getBoundingClientRect().top;
    const box = el.getBoundingClientRect();
    el.style.left = `${Math.min(window.innerWidth - box.width - 8, x + 14)}px`;
    el.style.top = `${Math.max(8, Math.min(window.innerHeight - box.height - 8, y + 14))}px`;
  },
  hide() {
    document.getElementById('tip').hidden = true;
  },
};
function keyLine(cls) {
  return h('i', { class: `key${cls ? ` ${cls}` : ''}` });
}
function keySwatch(cls) {
  return h('i', { class: `sw ${cls}` });
}

// ---------- data ----------

async function loadData() {
  const text = document.getElementById('twasr-data').textContent.trim();
  const binary = atob(text);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return JSON.parse(await new Response(stream).text());
}

function prepare(data) {
  for (const run of data.runs) {
    run.byGroup = new Map(run.languages.map((row) => [groupKey(row), row]));
  }
  data.episodeInfo = new Map();
  for (const group of data.groups) for (const e of group.episodes) data.episodeInfo.set(e.id, e);
  data.anyPreview = data.runs.some((run) => run.preview);
  data.normaliserOff = data.runs.filter((run) => run.normaliser_version !== data.normaliser_version);
  if (!data.clips) return data;
  const c = data.clips;
  const n = c.id.length;
  c.index = new Map(c.id.map((id, i) => [id, i]));
  for (const run of data.runs) {
    const r = run.clips;
    r.rate = new Array(n);
    r.runaway = new Array(n);
    for (let i = 0; i < n; i++) {
      if (r.s[i] == null) {
        r.rate[i] = null;
        r.runaway[i] = false;
        continue;
      }
      const errors = r.s[i] + r.d[i] + r.i[i];
      r.rate[i] = r.n[i] ? errors / r.n[i] : errors ? Infinity : 0;
      r.runaway[i] = r.h[i] >= data.runaway.ratio * r.n[i] && r.h[i] - r.n[i] >= data.runaway.extra;
    }
  }
  // Spread and lowest rate leave out models that do not claim the clip's language: a model that fails a
  // language everywhere says nothing about one clip. A language no model claims falls back to all of them.
  const claims = new Map(
    LANGS.map((code) => {
      const claiming = data.runs.filter((run) => supportOf(run, code) !== 'unsupported');
      return [code, claiming.length ? claiming : data.runs];
    }),
  );
  c.spread = new Array(n);
  c.min = new Array(n);
  c.count = new Array(n);
  for (let i = 0; i < n; i++) {
    let lo = Infinity;
    let hi = -Infinity;
    let count = 0;
    for (const run of claims.get(c.language[i]) || data.runs) {
      const rate = run.clips.rate[i];
      if (rate == null || !Number.isFinite(rate)) continue;
      lo = Math.min(lo, rate);
      hi = Math.max(hi, rate);
      count++;
    }
    c.count[i] = count;
    c.min[i] = count ? lo : null;
    c.spread[i] = count > 1 ? hi - lo : null;
  }
  c.hasFlagged = c.flag.some((flag) => flag);
  return data;
}

// ---------- shell ----------

function renderStrip() {
  const [bold, rest] = D.mode === 'private' ? t('strip_private') : t('strip_shareable');
  document.getElementById('strip').replaceChildren(h('b', null, bold), rest);
}

function render() {
  document.documentElement.lang = state.ui === 'zh' ? 'zh-Hant-TW' : 'en';
  document.documentElement.dataset.theme = state.theme;
  renderStrip();
  const views = D.clips ? ['overview', 'pairs', 'errors', 'clips'] : ['overview', 'pairs', 'errors'];
  if (!views.includes(state.view)) state.view = 'overview';
  const label = [D.label, D.anyPreview && !D.label ? t('preview') : null].filter(Boolean);
  const header = h(
    'header',
    { class: 'top' },
    h(
      'div',
      { class: 'grow' },
      h('h1', null, t('title'), ' ', label.map((text) => h('span', { class: 'chip ink' }, text))),
      h('div', { class: 'sub' }, t('generated', D.generated, D.twasr_version, D.normaliser_version)),
    ),
    h(
      'div',
      { class: 'toggles' },
      h(
        'div',
        { class: 'seg', role: 'group', 'aria-label': 'Language' },
        ['zh', 'en'].map((code) =>
          h(
            'button',
            { class: 'btn', 'aria-pressed': String(state.ui === code), onclick: () => update({ ui: code }) },
            code === 'zh' ? '中文' : 'English',
          ),
        ),
      ),
      h(
        'div',
        { class: 'seg', role: 'group', 'aria-label': 'Theme' },
        ['light', 'dark'].map((theme) =>
          h(
            'button',
            { class: 'btn', 'aria-pressed': String(state.theme === theme), onclick: () => update({ theme }) },
            t(`theme.${theme}`),
          ),
        ),
      ),
    ),
  );
  const nav = h(
    'nav',
    { class: 'views', 'aria-label': 'Views' },
    views.map((view) =>
      h(
        'button',
        { 'aria-current': state.view === view ? 'page' : null, onclick: () => go(view) },
        t(`nav.${view}`),
      ),
    ),
  );
  const main = h('main', { id: 'main' });
  ({ overview: renderOverview, pairs: renderPairs, errors: renderErrors, clips: renderClips })[state.view](main);
  document.getElementById('app').replaceChildren(h('div', { class: 'shell' }, header, nav, main));
}

function update(changes) {
  Object.assign(state, changes);
  try {
    localStorage.setItem('twasr-report', JSON.stringify({ ui: state.ui, theme: state.theme }));
  } catch (_) {
    // file:// pages may have no storage; the choice then lasts for this visit only.
  }
  render();
}
function go(view, clipChanges) {
  state.view = view;
  if (clipChanges) Object.assign(clipState(), clipChanges);
  if (location.hash !== `#${view}`) history.replaceState(null, '', `#${view}`);
  render();
  window.scrollTo(0, 0);
}

// ---------- overview ----------

function renderOverview(main) {
  main.append(
    h(
      'ul',
      { class: 'caveats' },
      t('caveats').map(([head, body]) => h('li', null, h('b', null, head), body.replace('{0}', D.min_ci_blocks))),
      D.anyPreview ? h('li', null, h('b', null, t('preview')), t('preview_note')) : null,
    ),
  );
  main.append(renderMatrix());
  main.append(renderRuns());
}

function renderRuns() {
  const rows = D.runs.map((run) => {
    const chips = [];
    if (run.preview) chips.push(h('span', { class: 'chip' }, t('preview')));
    const missing = run.languages.reduce((sum, row) => sum + row.missing_predictions + row.failed_predictions, 0);
    if (missing) chips.push(h('span', { class: 'chip warn' }, t('incomplete', missing)));
    if (run.include_excluded) chips.push(h('span', { class: 'chip warn' }, t('with_excluded')));
    if (run.normaliser_version !== D.normaliser_version)
      chips.push(h('span', { class: 'chip warn' }, t('normaliser_differs', run.normaliser_version)));
    const contamination = run.contamination;
    return h(
      'tr',
      null,
      h('td', null, h('div', { class: 'runname' }, run.name), h('div', { class: 'runmeta' }, run.model_id || ''), provenanceDetails(run.provenance)),
      h('td', { class: 'mono', title: run.model_revision || null }, (run.model_revision || '').slice(0, 10)),
      releasedCell(run.provenance),
      h('td', null, run.access || t('na')),
      h('td', { style: 'white-space: nowrap; font-variant-numeric: tabular-nums' }, run.date || t('na')),
      h('td', null, run.uses_language_hint == null ? t('na') : run.uses_language_hint ? t('yes') : t('no')),
      h(
        'td',
        { title: contamination && contamination.basis ? contamination.basis : null },
        contamination ? t(`contam.${contamination.flag}`) || contamination.flag : t('na'),
      ),
      h('td', null, h('div', { class: 'chips' }, chips), run.notes ? h('details', { class: 'notes' }, h('summary', null, t('notes')), h('p', null, run.notes)) : null),
    );
  });
  const c = t('col');
  return h(
    'section',
    { class: 'panel' },
    h('h2', null, t('runs')),
    h('p', { class: 'lede' }, t('runs_lede')),
    h(
      'div',
      { class: 'scroll-x' },
      h(
        'table',
        null,
        h('thead', null, h('tr', null, [c.model, c.revision, c.released, c.access, c.date, c.hint, c.contamination, c.status].map((x) => h('th', null, x)))),
        h('tbody', null, rows),
      ),
    ),
  );
}

// Where a run's model comes from and when it was released, from the registry's [provenance] table.
function releasedCell(p) {
  if (!p) return h('td', null, t('na'));
  return h(
    'td',
    { style: 'white-space: nowrap; font-variant-numeric: tabular-nums', title: p.note || null },
    p.released === 'unknown' ? t('prov.unknown') : p.released,
    p.revision_date ? h('div', { class: 'runmeta' }, t('prov.weights_short', p.revision_date.slice(0, 10))) : null,
  );
}

function provenanceDetails(p) {
  if (!p) return null;
  const item = (label, ...value) => h('li', null, h('span', { class: 'faint' }, label), ' ', value);
  const links = [[p.source_url, 'page'], [p.paper_url, 'paper'], [p.code_url, 'code']].filter(([url]) => url);
  const after = p.revision_date ? uploadedAfter(taiwanDate(p.revision_date)) : null;
  return h(
    'details',
    { class: 'notes prov' },
    h('summary', null, t('prov.summary')),
    h(
      'ul',
      null,
      h('li', null, links.map(([url, key], i) => [i ? ' · ' : null, link(url, t(`prov.${key}`))])),
      item(
        t('prov.released'),
        p.released === 'unknown' ? t('prov.unknown') : p.released,
        p.released_source ? [' (', link(p.released_source, t('prov.source')), ')'] : null,
      ),
      p.revision_date
        ? item(t('prov.weights'), link(p.revision_source, p.revision_date), ' ', h('span', { class: 'faint' }, (p.weight_files || []).join(', ')))
        : null,
      p.hub_created ? item(t('prov.created'), link(p.hub_created_source, p.hub_created)) : null,
      after ? item(t('prov.after'), after, h('div', { class: 'faint' }, t('prov.after_note'))) : null,
    ),
    p.note ? h('p', null, p.note) : null,
  );
}

// Only https links from the data become links; anything else stays text.
function link(url, text) {
  try {
    if (new URL(url).protocol === 'https:') return h('a', { href: url, target: '_blank', rel: 'noopener noreferrer' }, text);
  } catch (_) {
    // not a URL: shown as text
  }
  return text;
}

// The calendar date in Taiwan of a UTC time. An episode's upload date later than this is later in any time zone.
function taiwanDate(stamp) {
  return new Date(Date.parse(stamp) + 8 * 3600e3).toISOString().slice(0, 10);
}

// Per language, the report's episodes uploaded after `cutoff`, out of those with an upload date.
function uploadedAfter(cutoff) {
  const counts = D.groups
    .map((g) => {
      const dated = g.episodes.filter((e) => e.published);
      return dated.length ? `${langName(g.language)} ${dated.filter((e) => e.published > cutoff).length}/${dated.length}` : null;
    })
    .filter(Boolean);
  return counts.length ? counts.join(' · ') : null;
}

function renderMatrix() {
  const groups = D.groups;
  const scales = groups.map((group) =>
    niceMax(
      Math.max(
        0,
        ...D.runs.map((run) => {
          const row = runRow(run, group);
          if (!row || row.error_rate == null) return 0;
          return row.ci95 ? row.ci95[1] : row.error_rate;
        }),
      ),
    ),
  );
  let order = D.runs.map((_, i) => i);
  if (state.matrixSort != null) {
    const group = groups[state.matrixSort];
    const value = (i) => {
      const row = runRow(D.runs[i], group);
      return row && row.error_rate != null ? row.error_rate : Infinity;
    };
    order = order.sort((a, b) => value(a) - value(b));
  }
  const head = h(
    'tr',
    null,
    h('th', null, t('col.model')),
    groups.map((group, gi) =>
      h(
        'th',
        {
          class: 'group sortable',
          'aria-sort': state.matrixSort === gi ? 'ascending' : null,
          tabindex: 0,
          onclick: () => update({ matrixSort: state.matrixSort === gi ? null : gi }),
          onkeydown: (e) => e.key === 'Enter' && update({ matrixSort: state.matrixSort === gi ? null : gi }),
        },
        h('div', { class: 'lang' }, langName(group.language), ' ', h('span', { class: 'faint' }, group.language)),
        h('div', null, (D.runs.find((run) => runRow(run, group)) ? runRow(D.runs.find((run) => runRow(run, group)), group).metric : '').toUpperCase(), ' · ', t(`reftype.${group.reference_type}`)),
        miniAxis(scales[gi]),
      ),
    ),
  );
  const body = order.map((ri) => {
    const run = D.runs[ri];
    return h(
      'tr',
      null,
      h('td', null, h('div', { class: 'runname' }, run.name), run.preview ? h('span', { class: 'chip' }, t('preview')) : null),
      groups.map((group, gi) => matrixCell(run, group, scales[gi])),
    );
  });
  const notes = groups
    .filter((group) => group.reference_type === 'mandarin_rendering')
    .map((group) => `${langName(group.language)} (${group.language})`);
  return h(
    'section',
    { class: 'panel' },
    h('h2', null, t('matrix')),
    h('p', { class: 'lede' }, t('matrix_lede')),
    h('div', { class: 'scroll-x' }, h('table', { class: 'matrix' }, h('thead', null, head), h('tbody', null, body))),
    notes.length ? h('p', { class: 'note' }, notes.join('、'), ': ', t('rendering_note')) : null,
  );
}

const MINI_W = 150;
function miniAxis(max) {
  const ticks = [0, max / 2, max];
  return s(
    'svg',
    { width: MINI_W, height: 18, viewBox: `0 0 ${MINI_W} 18`, 'aria-hidden': 'true' },
    ticks.map((tick, i) =>
      s(
        'text',
        { x: 4 + (tick / max) * (MINI_W - 8), y: 13, 'text-anchor': i === 0 ? 'start' : i === 2 ? 'end' : 'middle' },
        `${Math.round(tick * 100)}%`,
      ),
    ),
  );
}

function matrixCell(run, group, max) {
  const row = runRow(run, group);
  if (!row) {
    const notRun = run.not_run.some((entry) => entry.language === group.language);
    return h('td', { class: 'cell void' }, notRun ? t('not_run') : t('not_scored'), ' ', supportChip(run, group.language));
  }
  const level = supportOf(run, group.language);
  const marks = [];
  if (row.missing_predictions) marks.push(h('span', { class: 'chip warn' }, t('missing', row.missing_predictions)));
  if (row.failed_predictions) marks.push(h('span', { class: 'chip warn' }, t('failed', row.failed_predictions)));
  if (!row.comparable) marks.push(h('span', { class: 'chip warn' }, t('different_data')));
  if (!row.dataset_ok) marks.push(h('span', { class: 'chip warn' }, t('dataset_mismatch')));
  const x = (value) => 4 + (Math.min(value, max) / max) * (MINI_W - 8);
  const chart = s(
    'svg',
    { width: MINI_W, height: 14, viewBox: `0 0 ${MINI_W} 14`, role: 'img', 'aria-label': `${pct(row.error_rate)}` },
    s('line', { class: 'axis', x1: 4, x2: MINI_W - 4, y1: 7, y2: 7 }),
    row.ci95 ? s('line', { class: 'ci', x1: x(row.ci95[0]), x2: x(row.ci95[1]), y1: 7, y2: 7 }) : null,
    row.error_rate == null ? null : s('circle', { class: `dot${level === 'unsupported' ? ' hollow' : ''}`, cx: x(row.error_rate), cy: 7, r: 4.5 }),
  );
  const second = [];
  if (row.chrf != null) second.push(`chrF ${row.chrf.toFixed(3)}`);
  if (row.script_fidelity != null) second.push(t('trad', pct(row.script_fidelity, row.script_fidelity > 0.99 ? 2 : 1)));
  return h(
    'td',
    { class: `cell${level === 'unsupported' || !row.comparable ? ' dim' : ''}` },
    h('div', null, h('span', { class: 'rate' }, pct(row.error_rate)), ' ', supportChip(run, group.language)),
    chart,
    h('div', { class: 'ci' }, row.ci95 ? `${pct(row.ci95[0])} – ${pct(row.ci95[1])}` : t('no_ci', D.min_ci_blocks)),
    h('div', { class: 'meta' }, t('episodes_n', row.blocks, row.utterances)),
    second.length ? h('div', { class: 'meta' }, second.join(' · ')) : null,
    marks.length ? h('div', { class: 'chips' }, marks) : null,
  );
}

// ---------- pairs ----------

function pairFor(a, b) {
  const pair = D.pairs.find((p) => (p.a === a && p.b === b) || (p.a === b && p.b === a));
  if (!pair || pair.a === a) return pair;
  const flip = (row) => ({
    ...row,
    error_rate_a: row.error_rate_b,
    error_rate_b: row.error_rate_a,
    difference: row.difference == null ? null : -row.difference,
    ci95: row.ci95 ? [-row.ci95[1], -row.ci95[0]] : null,
  });
  return { ...pair, a, b, rows: pair.rows.map(flip) };
}

function runSelect(value, onchange, label) {
  return h(
    'select',
    { 'aria-label': label, onchange: (e) => onchange(Number(e.target.value)) },
    D.runs.map((run, i) => h('option', { value: i, selected: i === value ? true : null }, run.name)),
  );
}

function renderPairs(main) {
  const panel = h('section', { class: 'panel' }, h('h2', null, t('pairs')), h('p', { class: 'lede' }, t('pairs_lede')));
  main.append(panel);
  if (D.runs.length < 2) {
    panel.append(h('p', { class: 'muted' }, t('one_run')));
    return;
  }
  const a = state.pairA;
  const b = state.pairB;
  panel.append(
    h(
      'div',
      { class: 'pairbar' },
      h('b', null, 'A'),
      runSelect(a, (value) => update({ pairA: value }), 'A'),
      h('button', { class: 'btn', onclick: () => update({ pairA: b, pairB: a }) }, t('swap')),
      h('b', null, 'B'),
      runSelect(b, (value) => update({ pairB: value }), 'B'),
    ),
  );
  if (a === b) {
    panel.append(h('p', { class: 'notice' }, t('same_run')));
    return;
  }
  const pair = pairFor(a, b);
  if (pair.error) panel.append(h('p', { class: 'notice' }, t('pair_error', pair.error)));
  const limit = niceMax(
    Math.max(0.01, ...pair.rows.flatMap((row) => (row.ci95 ? row.ci95.map(Math.abs) : [Math.abs(row.difference || 0)]))),
  );
  const W = 240;
  const x = (value) => W / 2 + (Math.max(-limit, Math.min(limit, value)) / limit) * (W / 2 - 8);
  const runA = D.runs[a];
  const runB = D.runs[b];
  const c = t('col_pair');
  const rows = D.groups.map((group) => {
    const row = pair.rows.find((r) => r.language === group.language && r.reference_type === group.reference_type);
    const label = h(
      'td',
      null,
      h('div', null, langName(group.language), ' ', h('span', { class: 'faint' }, group.language)),
      h('div', { class: 'chips' }, supportChip(runA, group.language) && ['A ', supportChip(runA, group.language)], supportChip(runB, group.language) && ['B ', supportChip(runB, group.language)]),
    );
    if (!row) {
      const inA = runRow(runA, group);
      const inB = runRow(runB, group);
      const message = inA && inB ? t('refused') : inA || inB ? t('one_sided', inA ? 'A' : 'B') : t('not_scored');
      return h('tr', null, label, h('td', { colspan: 8, class: 'muted' }, message));
    }
    let verdict = t('verdict_few');
    let strong = false;
    if (row.ci95) {
      if (row.ci95[1] < 0) [verdict, strong] = [t('verdict_a'), true];
      else if (row.ci95[0] > 0) [verdict, strong] = [t('verdict_b'), true];
      else verdict = t('verdict_none');
    }
    const chart = s(
      'svg',
      { width: W, height: 18, viewBox: `0 0 ${W} 18`, role: 'img', 'aria-label': `${points(row.difference)}` },
      s('line', { class: 'axis', x1: 8, x2: W - 8, y1: 9, y2: 9 }),
      s('line', { class: 'ref', x1: W / 2, x2: W / 2, y1: 1, y2: 17 }),
      row.ci95 ? s('line', { class: 'ci', x1: x(row.ci95[0]), x2: x(row.ci95[1]), y1: 9, y2: 9 }) : null,
      row.difference == null ? null : s('circle', { class: 'dot', cx: x(row.difference), cy: 9, r: 4.5 }),
    );
    return h(
      'tr',
      null,
      label,
      h('td', { class: 'num' }, pct(row.error_rate_a)),
      h('td', { class: 'num' }, pct(row.error_rate_b)),
      h('td', { class: 'num' }, h('b', null, points(row.difference))),
      h('td', { class: 'num' }, row.ci95 ? `[${points(row.ci95[0])}, ${points(row.ci95[1])}]` : t('na')),
      h('td', { class: 'num' }, pvalue(row.p_value)),
      h('td', { class: 'num' }, `${row.blocks} / ${row.utterances}`),
      h('td', null, chart),
      h('td', null, h('span', { class: `verdict${strong ? ' yes' : ''}` }, verdict)),
    );
  });
  panel.append(
    h(
      'div',
      { class: 'scroll-x' },
      h(
        'table',
        null,
        h(
          'thead',
          null,
          h(
            'tr',
            null,
            h('th', null, c.group),
            h('th', { class: 'num' }, `A: ${runA.name}`),
            h('th', { class: 'num' }, `B: ${runB.name}`),
            h('th', { class: 'num' }, c.diff),
            h('th', { class: 'num' }, c.ci),
            h('th', { class: 'num' }, c.p),
            h('th', { class: 'num' }, c.n),
            h('th', null, c.chart, h('div', { class: 'faint' }, t('pp_scale', Math.round(limit * 100)))),
            h('th', null, c.verdict),
          ),
        ),
        h('tbody', null, rows),
      ),
    ),
  );
  main.append(allPairs());
}

function allPairs() {
  const group = D.groups[state.group] || D.groups[0];
  const runs = D.runs.map((run, i) => ({ run, i })).filter(({ run }) => runRow(run, group));
  const cells = new Map();
  let limit = 0;
  for (const { i: a } of runs) {
    for (const { i: b } of runs) {
      if (a === b) continue;
      const pair = pairFor(a, b);
      const row = pair && pair.rows.find((r) => r.language === group.language && r.reference_type === group.reference_type);
      cells.set(`${a},${b}`, row || null);
      if (row && row.difference != null) limit = Math.max(limit, Math.abs(row.difference));
    }
  }
  const head = h('tr', null, h('th', null, 'A \\ B'), runs.map(({ run }) => h('th', { class: 'run' }, breakable(run.name))));
  const body = runs.map(({ run, i: a }) =>
    h(
      'tr',
      null,
      h('td', null, h('span', { class: 'runname' }, run.name), ' ', supportChip(run, group.language)),
      runs.map(({ run: other, i: b }) => {
        if (a === b) return h('td', { class: 'pc self' });
        const row = cells.get(`${a},${b}`);
        if (!row || row.difference == null) return h('td', { class: 'pc na', title: t('refused') }, t('na'));
        const clear = row.ci95 && (row.ci95[1] < 0 || row.ci95[0] > 0);
        const share = limit ? Math.min(1, Math.abs(row.difference) / limit) : 0;
        const hue = row.difference < 0 ? 'var(--better)' : 'var(--worse)';
        return h(
          'td',
          {
            class: `pc${clear ? ' clear' : ''}`,
            style: `background: color-mix(in oklab, ${hue} ${Math.round(share * 42)}%, var(--surface))`,
            title: `${run.name} − ${other.name}: ${points(row.difference)} · p ${pvalue(row.p_value)}`,
            tabindex: 0,
            onclick: () => pickPair(a, b),
            onkeydown: (e) => e.key === 'Enter' && pickPair(a, b),
          },
          points(row.difference),
          clear ? h('sup', null, '*') : null,
        );
      }),
    ),
  );
  return h(
    'section',
    { class: 'panel' },
    h('div', { class: 'panel-head' }, h('h2', null, t('all_pairs')), languageTabs()),
    h('p', { class: 'lede' }, t('all_pairs_lede')),
    h('div', { class: 'legend' }, h('span', null, h('i', { class: 'sw better' }), t('row_better')), h('span', null, h('i', { class: 'sw worse' }), t('col_better')), h('span', null, '*', ' ', t('clear_difference'))),
    group.reference_type === 'mandarin_rendering' ? h('p', { class: 'note' }, `${langName(group.language)}: ${t('rendering_note')}`) : null,
    h('div', { class: 'scroll-x' }, h('table', { class: 'pairs' }, h('thead', null, head), h('tbody', null, body))),
  );
}

function pickPair(a, b) {
  update({ pairA: a, pairB: b });
  window.scrollTo(0, 0); // the chosen pair's table is at the top of the view
}

function languageTabs() {
  return h(
    'div',
    { class: 'seg', role: 'group', 'aria-label': t('f.language') },
    D.groups.map((g, gi) =>
      h('button', { class: 'btn', 'aria-pressed': String(gi === state.group), onclick: () => update({ group: gi }) }, `${langName(g.language)} ${g.language}`),
    ),
  );
}

// ---------- error sources ----------

function renderErrors(main) {
  const group = D.groups[state.group] || D.groups[0];
  const runs = D.runs.map((run, i) => ({ run, i, row: runRow(run, group) })).filter((entry) => entry.row);
  if (!runs.some((entry) => entry.i === state.focus) && runs.length) state.focus = runs[0].i;
  main.append(
    h(
      'div',
      { class: 'pairbar' },
      languageTabs(),
      h('span', { class: 'grow' }),
      h('label', { class: 'muted' }, `${t('focus')} `, h('select', { onchange: (e) => update({ focus: Number(e.target.value) }) }, runs.map(({ run, i }) => h('option', { value: i, selected: i === state.focus ? true : null }, run.name)))),
    ),
  );
  if (group.reference_type === 'mandarin_rendering') main.append(h('p', { class: 'notice' }, `${langName(group.language)}: ${t('rendering_note')}`));
  main.append(
    h('div', { class: 'cols' }, composition(group, runs), concentration(group, runs)),
    h('div', { style: 'height:20px' }),
    episodes(group, runs),
    h('div', { class: 'cols' }, lengths(group, runs), runaway(group, runs)),
  );
}

function composition(group, runs) {
  const max = niceMax(Math.max(...runs.map(({ row }) => row.error_rate || 0)));
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  const rows = runs.map(({ run, row }) => {
    const parts = [
      ['s', row.substitutions],
      ['d', row.deletions],
      ['i', row.insertions],
    ].filter(([, count]) => count > 0);
    const track = h(
      'div',
      { class: 'track' },
      parts.map(([cls, count]) => {
        const share = count / row.reference_length;
        const show = (e) => tip.show(e, run.name, [{ key: keySwatch(cls), value: pct(share), label: t(`sdi.${cls}`) }]);
        return h('i', {
          class: `seg ${cls}`,
          style: `width: ${(share / max) * 100}%`,
          tabindex: 0,
          'aria-label': `${t(`sdi.${cls}`)} ${pct(share)}`,
          onpointermove: show,
          onpointerleave: tip.hide,
          onfocus: show,
          onblur: tip.hide,
        });
      }),
      h('span', { class: 'hval' }, pct(row.error_rate)),
    );
    return [h('div', { class: 'hname' }, run.name, ' ', rowChips(run, row, group.language)), h('div', { class: 'hbar' }, track)];
  });
  const axis = h(
    'div',
    { class: 'hbar' },
    h('div', { class: 'track axisrow' }, ticks.map((tick) => h('span', { style: `left: ${tick * 100}%` }, `${Math.round(tick * max * 100)}%`))),
  );
  const table = h(
    'table',
    { class: 'small' },
    h('thead', null, h('tr', null, h('th', null, t('col.model')), h('th', { class: 'num' }, 'S'), h('th', { class: 'num' }, 'D'), h('th', { class: 'num' }, 'I'), h('th', { class: 'num' }, t('total')))),
    h(
      'tbody',
      null,
      runs.map(({ run, row }) =>
        h(
          'tr',
          null,
          h('td', null, run.name),
          [row.substitutions, row.deletions, row.insertions].map((count) => h('td', { class: 'num' }, pct(count / row.reference_length))),
          h('td', { class: 'num' }, h('b', null, pct(row.error_rate))),
        ),
      ),
    ),
  );
  return h(
    'section',
    { class: 'panel' },
    h('h2', null, t('composition')),
    h('p', { class: 'lede' }, t('composition_lede')),
    h('div', { class: 'legend' }, ['s', 'd', 'i'].map((cls) => h('span', null, keySwatch(cls), t(`sdi.${cls}`)))),
    h('div', { class: 'hchart', role: 'img', 'aria-label': t('composition') }, rows, h('div'), axis),
    table,
  );
}

function episodes(group, runs) {
  const list = group.episodes;
  let max = 0;
  for (const { row } of runs) {
    for (const e of list) {
      const tally = row.anatomy.episodes[e.id];
      if (tally && tally[1]) max = Math.max(max, tally[0] / tally[1]);
    }
  }
  const head = h(
    'tr',
    null,
    h('th', null, t('episode')),
    h('th', { class: 'num' }, t('clips_n')),
    runs.map(({ run }) => h('th', { class: 'run' }, breakable(run.name))),
  );
  const body = list.map((e) =>
    h(
      'tr',
      null,
      h('td', null, episodeLabel(e), ' ', h('span', { class: 'mono faint' }, e.id)),
      h('td', { class: 'num' }, e.clips),
      runs.map(({ run, i, row }) => {
        const tally = row.anatomy.episodes[e.id];
        if (!tally || !tally[1]) return h('td', { class: 'hc na' }, t('na'));
        const rate = tally[0] / tally[1];
        return h(
          'td',
          {
            class: 'hc',
            style: heatStyle(rate, max),
            title: `${run.name} · ${episodeLabel(e)} · ${pct(rate)} · ${tally[2]}`,
            tabindex: D.clips ? 0 : null,
            onclick: D.clips ? () => openEpisode(group, e.id, i) : null,
            onkeydown: D.clips ? (ev) => ev.key === 'Enter' && openEpisode(group, e.id, i) : null,
          },
          pct(rate),
        );
      }),
    ),
  );
  return h(
    'section',
    { class: 'panel' },
    h('div', { class: 'panel-head' }, h('h2', null, t('episodes')), h('span', { class: 'scale' }, '0%', h('i', { style: `background: linear-gradient(90deg, color-mix(in oklab, var(--seq) 8%, var(--surface)), var(--seq))` }), pct(max, 0))),
    h('p', { class: 'lede' }, t('episodes_lede')),
    h('div', { class: 'scroll-x' }, h('table', { class: 'heat' }, h('thead', null, head), h('tbody', null, body))),
  );
}

function breakable(name) {
  return h('span', { class: 'rn' }, name.split(/(?<=[-_/])/).flatMap((part, i) => (i ? [h('wbr'), part] : [part])));
}

function openEpisode(group, block, run) {
  go('clips', { language: group.language, episode: block, run, preset: 'all', sort: `r${run}`, dir: -1, page: 0, open: null });
}

function lineChart({ series, xs, xLabel, yMax, focus, reference, ticks, height = 220, label }) {
  const W = 460;
  const left = 40;
  const bottom = 26;
  const plotW = W - left - 12;
  const plotH = height - bottom - 8;
  const X = (k) => left + (xs.length === 1 ? plotW / 2 : (k / (xs.length - 1)) * plotW);
  const Y = (v) => 8 + plotH - (Math.min(v, yMax) / yMax) * plotH;
  const svg = s('svg', { width: W, height, viewBox: `0 0 ${W} ${height}`, class: 'chart', role: 'img', 'aria-label': label });
  for (let k = 0; k <= 4; k++) {
    const v = (k / 4) * yMax;
    svg.append(s('line', { class: k ? 'grid' : 'axis', x1: left, x2: left + plotW, y1: Y(v), y2: Y(v) }));
    svg.append(s('text', { x: left - 6, y: Y(v) + 4, 'text-anchor': 'end' }, `${Math.round(v * 100)}%`));
  }
  (ticks || xs.map((_, k) => k)).forEach((k) => {
    svg.append(s('text', { x: X(k), y: height - 8, 'text-anchor': k === 0 ? 'start' : k === xs.length - 1 ? 'end' : 'middle' }, xs[k]));
  });
  if (reference) svg.append(s('path', { class: 'ref', d: reference.map((v, k) => `${k ? 'L' : 'M'}${X(k)},${Y(v)}`).join('') }));
  const ordered = [...series.filter((x) => x.index !== focus), ...series.filter((x) => x.index === focus)];
  for (const line of ordered) {
    const d = line.values.map((v, k) => (v == null ? null : `${X(k)},${Y(v)}`));
    let path = '';
    let pen = false;
    d.forEach((point) => {
      if (point == null) {
        pen = false;
        return;
      }
      path += `${pen ? 'L' : 'M'}${point}`;
      pen = true;
    });
    svg.append(s('path', { class: `line${line.index === focus ? ' focus' : ''}`, d: path }));
    if (line.index === focus && xs.length <= 12)
      line.values.forEach((v, k) => v != null && svg.append(s('circle', { class: 'dot', cx: X(k), cy: Y(v), r: 4 })));
  }
  const cross = s('line', { class: 'cross', y1: 8, y2: 8 + plotH, visibility: 'hidden' });
  svg.append(cross);
  const hit = s('rect', { class: 'hit', x: left, y: 0, width: plotW, height: plotH + 8 });
  hit.addEventListener('pointermove', (e) => {
    const box = svg.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    const k = Math.max(0, Math.min(xs.length - 1, Math.round(((px - left) / plotW) * (xs.length - 1))));
    cross.setAttribute('x1', X(k));
    cross.setAttribute('x2', X(k));
    cross.setAttribute('visibility', 'visible');
    const rows = [...series]
      .filter((line) => line.values[k] != null)
      .sort((p, q) => q.values[k] - p.values[k])
      .map((line) => ({ key: keyLine(line.index === focus ? '' : 'other'), value: pct(line.values[k]), label: line.name }));
    tip.show(e, `${xLabel} ${xs[k]}`, rows);
  });
  hit.addEventListener('pointerleave', () => {
    cross.setAttribute('visibility', 'hidden');
    tip.hide();
  });
  svg.append(hit);
  return svg;
}

function binLabels() {
  const edges = D.length_edges;
  return edges.map((edge, k) => (k ? `${edges[k - 1]}–${edge}` : `<${edge}`)).concat(`≥${edges[edges.length - 1]}`);
}

function lengths(group, runs) {
  const labels = binLabels();
  const series = runs.map(({ run, i, row }) => ({
    index: i,
    name: run.name,
    values: row.anatomy.lengths.map(([errors, n]) => (n ? errors / n : null)),
  }));
  const yMax = niceMax(Math.max(...series.flatMap((x) => x.values.filter((v) => v != null))));
  const focusRow = runs.find((entry) => entry.i === state.focus);
  const table = h(
    'table',
    { class: 'small' },
    h('thead', null, h('tr', null, h('th', null, t('col.model')), labels.map((label) => h('th', { class: 'num' }, `${label} ${t('seconds')}`)))),
    h(
      'tbody',
      null,
      h('tr', null, h('td', { class: 'muted' }, t('clips_n')), (focusRow ? focusRow.row : runs[0].row).anatomy.lengths.map(([, , clips]) => h('td', { class: 'num muted' }, clips))),
      series.map((line) => h('tr', null, h('td', null, line.name), line.values.map((v) => h('td', { class: 'num' }, pct(v))))),
    ),
  );
  return h(
    'section',
    { class: 'panel' },
    h('h2', null, t('length')),
    h('p', { class: 'lede' }, t('length_lede')),
    h('div', { class: 'legend' }, h('span', null, keyLine(''), focusRow ? focusRow.run.name : ''), h('span', null, keyLine('other'), t('others'))),
    lineChart({ series, xs: labels, xLabel: t('seconds'), yMax, focus: state.focus, label: t('length') }),
    h('details', null, h('summary', { class: 'small muted' }, t('length')), table),
  );
}

function concentration(group, runs) {
  const points = runs[0].row.anatomy.curve.length;
  const xs = Array.from({ length: points }, (_, k) => `${Math.round((k / (points - 1)) * 100)}%`);
  const series = runs.map(({ run, i, row }) => ({ index: i, name: run.name, values: row.anatomy.curve }));
  const reference = Array.from({ length: points }, (_, k) => k / (points - 1));
  const focusRow = runs.find((entry) => entry.i === state.focus);
  const table = h(
    'table',
    { class: 'small' },
    h('thead', null, h('tr', null, h('th', null, t('col.model')), h('th', { class: 'num' }, t('half')), h('th', { class: 'num' }, t('top10')), h('th', { class: 'num' }, t('perfect')))),
    h(
      'tbody',
      null,
      runs.map(({ run, row }) =>
        h(
          'tr',
          null,
          h('td', null, run.name),
          h('td', { class: 'num' }, t('of_clips', pct(row.anatomy.half, 0))),
          h('td', { class: 'num' }, t('of_errors', pct(row.anatomy.top10, 0))),
          h('td', { class: 'num' }, pct(row.anatomy.perfect, 0)),
        ),
      ),
    ),
  );
  return h(
    'section',
    { class: 'panel' },
    h('h2', null, t('concentration')),
    h('p', { class: 'lede' }, t('concentration_lede')),
    h('div', { class: 'legend' }, h('span', null, keyLine(''), focusRow ? focusRow.run.name : ''), h('span', null, keyLine('other'), t('others')), h('span', null, keyLine('ref'), '1:1')),
    lineChart({ series, xs, xLabel: '', yMax: 1, focus: state.focus, reference, ticks: [0, 10, 20, 30, 40].filter((k) => k < points), label: t('concentration') }),
    table,
  );
}

function runaway(group, runs) {
  const rule = D.runaway;
  return h(
    'section',
    { class: 'panel' },
    h('h2', null, t('runaway')),
    h('p', { class: 'lede' }, t('runaway_lede', rule.ratio, rule.extra)),
    h(
      'table',
      { class: 'small' },
      h('thead', null, h('tr', null, h('th', null, t('col.model')), h('th', { class: 'num' }, t('runaway_n')), h('th', { class: 'num' }, t('runaway_share')), h('th', { class: 'num' }, t('runaway_ins')), D.clips ? h('th', null) : null)),
      h(
        'tbody',
        null,
        runs.map(({ run, i, row }) =>
          h(
            'tr',
            null,
            h('td', null, run.name, ' ', rowChips(run, row, group.language)),
            h('td', { class: 'num' }, h('b', null, row.anatomy.runaway)),
            h('td', { class: 'num' }, pct(row.anatomy.runaway / row.utterances)),
            h('td', { class: 'num' }, pct(row.anatomy.runaway_insertions, 0)),
            D.clips
              ? h('td', null, row.anatomy.runaway ? h('button', { class: 'btn', onclick: () => go('clips', { language: group.language, episode: '', run: i, preset: 'runaway', sort: `r${i}`, dir: -1, page: 0, open: null }) }, t('view')) : null)
              : null,
          ),
        ),
      ),
    ),
  );
}

// ---------- clips ----------

function clipState() {
  if (!state.clips) state.clips = { language: '', episode: '', flag: '', run: 0, min: 0, preset: 'all', sort: null, dir: -1, page: 0, open: null };
  return state.clips;
}

function filteredClips() {
  const f = clipState();
  const c = D.clips;
  const runClips = D.runs[f.run].clips;
  const out = [];
  for (let i = 0; i < c.id.length; i++) {
    if (f.language && c.language[i] !== f.language) continue;
    if (f.episode && c.block[i] !== f.episode) continue;
    if (f.flag === 'none' && c.flag[i]) continue;
    if (f.flag === 'any' && !c.flag[i]) continue;
    if (f.flag && f.flag !== 'none' && f.flag !== 'any' && c.flag[i] !== f.flag) continue;
    if (f.min > 0 && !(runClips.rate[i] >= f.min)) continue;
    if (f.preset === 'disagree' && c.spread[i] == null) continue;
    if (f.preset === 'allwrong' && !(c.count[i] > 1 && c.min[i] >= 0.5)) continue;
    if (f.preset === 'runaway' && !runClips.runaway[i]) continue;
    out.push(i);
  }
  const sort = f.sort || { all: null, disagree: 'spread', allwrong: 'min', runaway: `r${f.run}` }[f.preset];
  if (sort) {
    const value = sortValue(sort);
    const dir = f.sort ? f.dir : -1;
    out.sort((p, q) => {
      const a = value(p);
      const b = value(q);
      if (a == null && b == null) return p - q;
      if (a == null) return 1;
      if (b == null) return -1;
      return a < b ? -dir : a > b ? dir : p - q;
    });
  }
  return out;
}

function sortValue(key) {
  const c = D.clips;
  if (key === 'spread') return (i) => c.spread[i];
  if (key === 'min') return (i) => c.min[i];
  if (key === 'dur') return (i) => c.duration[i];
  if (key === 'id') return (i) => c.id[i];
  const run = D.runs[Number(key.slice(1))].clips;
  return (i) => run.rate[i];
}

function renderClips(main) {
  const f = clipState();
  const c = D.clips;
  const languages = LANGS.filter((code) => c.language.includes(code));
  const episodes = D.groups.filter((g) => !f.language || g.language === f.language).flatMap((g) => g.episodes);
  const flags = [...new Set(c.flag.filter(Boolean))].sort();
  const set = (changes) => {
    Object.assign(f, { page: 0 }, changes);
    render();
  };
  const select = (label, value, options, onchange) =>
    h(
      'label',
      null,
      label,
      h('select', { onchange: (e) => onchange(e.target.value) }, options.map(([v, text]) => h('option', { value: v, selected: String(v) === String(value) ? true : null }, text))),
    );
  const filters = h(
    'div',
    { class: 'filters' },
    select(t('f.language'), f.language, [['', t('f.all')], ...languages.map((code) => [code, `${langName(code)} ${code}`])], (v) => set({ language: v, episode: '' })),
    select(t('f.episode'), f.episode, [['', t('f.all')], ...episodes.map((e) => [e.id, episodeLabel(e)])], (v) => set({ episode: v })),
    select(t('f.flag'), f.flag, [['', t('f.all')], ['none', t('f.none')], ['any', t('f.any')], ...flags.map((flag) => [flag, t(`flags.${flag}`) || flag])], (v) => set({ flag: v })),
    select(t('f.run'), f.run, D.runs.map((run, i) => [i, run.name]), (v) => set({ run: Number(v), sort: f.sort && f.sort.startsWith('r') ? `r${v}` : f.sort })),
    select(t('f.min'), f.min, [0, 0.1, 0.2, 0.3, 0.5, 0.75, 1].map((v) => [v, v ? `${Math.round(v * 100)}%` : t('f.all')]), (v) => set({ min: Number(v) })),
    select(t('f.preset'), f.preset, Object.keys(STR.zh.presets).map((key) => [key, t(`presets.${key}`)]), (v) => set({ preset: v, sort: null })),
    h('button', { class: 'btn', onclick: () => { state.clips = null; render(); } }, t('f.reset')),
  );
  const list = filteredClips();
  const pages = Math.max(1, Math.ceil(list.length / PAGE));
  f.page = Math.min(f.page, pages - 1);
  const slice = list.slice(f.page * PAGE, (f.page + 1) * PAGE);
  const sortHead = (key, label, cls) => {
    const active = f.sort === key;
    return h(
      'th',
      {
        class: `sortable ${cls || ''}`,
        'aria-sort': active ? (f.dir > 0 ? 'ascending' : 'descending') : null,
        tabindex: 0,
        onclick: () => set({ sort: key, dir: active ? -f.dir : -1 }),
        onkeydown: (e) => e.key === 'Enter' && set({ sort: key, dir: active ? -f.dir : -1 }),
      },
      label,
    );
  };
  const cc = t('col_clip');
  const many = D.runs.length > 1;
  const head = h(
    'tr',
    null,
    sortHead('id', cc.clip),
    c.hasFlagged ? h('th', null, cc.flag) : null,
    many ? h('th', null, t('models')) : null,
    sortHead(`r${f.run}`, breakable(D.runs[f.run].name), 'num run'),
    many ? [sortHead('spread', cc.spread, 'num'), sortHead('min', cc.min, 'num')] : null,
    sortHead('dur', cc.dur, 'num'),
  );
  const rateText = (rate) => (rate == null ? t('na') : Number.isFinite(rate) ? pct(rate, 0) : '∞');
  const body = slice.map((i) =>
    h(
      'tr',
      {
        'aria-selected': f.open === i ? 'true' : null,
        tabindex: 0,
        onclick: () => openClip(i),
        onkeydown: (e) => e.key === 'Enter' && openClip(i),
      },
      h(
        'td',
        null,
        h('div', null, episodeLabel(D.episodeInfo.get(c.block[i]) || { programme: c.block[i] }), ' ', h('span', { class: 'faint' }, clock(c.start[i]))),
        h('div', { class: 'cid' }, `${c.language[i]} · ${c.id[i]}`),
      ),
      c.hasFlagged ? h('td', null, c.flag[i] ? h('span', { class: 'chip warn', title: c.scored[i] ? t('cleared') : t('excluded') }, t(`flags.${c.flag[i]}`) || c.flag[i]) : null) : null,
      many
        ? h(
            'td',
            null,
            h(
              'span',
              { class: 'cells', 'aria-label': D.runs.map((run) => `${run.name} ${rateText(run.clips.rate[i])}`).join(', ') },
              D.runs.map((run, ri) => {
                const rate = run.clips.rate[i];
                return h('i', {
                  class: `${rate == null ? 'none' : ''}${ri === f.run ? ' on' : ''}`,
                  style: rate == null ? null : heatStyle(Math.min(rate, 1), 1),
                  title: `${run.name}: ${rateText(rate)}${run.clips.runaway[i] ? ` (${t('runaway_badge')})` : ''}`,
                });
              }),
            ),
          )
        : null,
      h('td', { class: 'rc' }, h('b', null, rateText(D.runs[f.run].clips.rate[i])), D.runs[f.run].clips.runaway[i] ? h('span', { class: 'faint', title: t('runaway_badge') }, ' ↻') : null),
      many ? [h('td', { class: 'num' }, c.spread[i] == null ? t('na') : pct(c.spread[i], 0)), h('td', { class: 'num' }, c.min[i] == null ? t('na') : pct(c.min[i], 0))] : null,
      h('td', { class: 'num' }, c.duration[i] == null ? t('na') : c.duration[i].toFixed(1)),
    ),
  );
  const pager = h(
    'div',
    { class: 'pager' },
    h('button', { class: 'btn', disabled: f.page === 0 ? true : null, onclick: () => set({ page: f.page - 1 }) }, t('prev')),
    h('span', null, t('page', f.page + 1, pages)),
    h('button', { class: 'btn', disabled: f.page >= pages - 1 ? true : null, onclick: () => set({ page: f.page + 1 }) }, t('next')),
  );
  main.append(
    h(
      'section',
      { class: 'panel' },
      h('div', { class: 'panel-head' }, h('h2', null, t('clips')), h('span', { class: 'muted', id: 'matching' }, t('matching', list.length))),
      h('p', { class: 'lede' }, t('clips_lede')),
      c.hasFlagged ? null : h('p', { class: 'note' }, t('flagged_off')),
      filters,
      h(
        'div',
        { class: 'cliplayout' },
        h('div', null, h('div', { class: 'scroll-x' }, h('table', { class: 'cliptable' }, h('thead', null, head), h('tbody', null, body))), pager),
        h('div', { class: 'detail', id: 'detail' }, f.open == null ? h('p', { class: 'empty' }, t('pick')) : clipDetail(f.open, list)),
      ),
    ),
  );
}

function clock(seconds) {
  if (seconds == null) return '';
  const total = Math.floor(seconds);
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`;
}

function openClip(i) {
  clipState().open = i;
  render();
  const detail = document.getElementById('detail');
  if (detail && window.matchMedia('(max-width: 1180px)').matches) detail.scrollIntoView({ block: 'start' });
}

function clipDetail(i, list) {
  const c = D.clips;
  const position = list.indexOf(i);
  const step = (delta) => {
    const next = list[position + delta];
    if (next == null) return;
    const f = clipState();
    f.page = Math.floor((position + delta) / PAGE);
    openClip(next);
  };
  const audio = h('audio', { controls: true, preload: 'none', src: c.audio[i] });
  const audioError = h('p', { class: 'audioerr', hidden: true }, t('audio_error', c.audio[i]));
  audio.addEventListener('error', () => {
    audioError.hidden = false;
  });
  const lang = textLang(c.language[i]);
  const info = D.episodeInfo.get(c.block[i]);
  const blocks = D.runs.map((run) => modelBlock(run, i, lang));
  const anyRaw = D.runs.some((run) => run.clips.raw);
  const scoredRef = scoredReference(i);
  return h(
    'div',
    null,
    h(
      'div',
      { class: 'panel-head' },
      h('h3', null, info ? episodeLabel(info) : c.block[i], ' ', h('span', { class: 'faint' }, clock(c.start[i]))),
      h('span', { class: 'grow' }),
      h('button', { class: 'btn', disabled: position <= 0 ? true : null, onclick: () => step(-1), title: 'k' }, t('prev_clip')),
      h('button', { class: 'btn', disabled: position < 0 || position >= list.length - 1 ? true : null, onclick: () => step(1), title: 'j' }, t('next_clip')),
    ),
    h(
      'div',
      { class: 'chips' },
      h('span', { class: 'chip mono' }, c.id[i]),
      h('span', { class: 'chip' }, `${langName(c.language[i])} ${c.language[i]}`),
      c.duration[i] != null ? h('span', { class: 'chip' }, `${c.duration[i].toFixed(1)} ${t('seconds')}`) : null,
      c.flag[i] ? h('span', { class: 'chip warn' }, `${t(`flags.${c.flag[i]}`) || c.flag[i]} · ${c.scored[i] ? t('cleared') : t('excluded')}`) : null,
    ),
    audio,
    audioError,
    h('div', { class: 'small muted' }, t('reference')),
    h('p', { class: 'reftext', lang }, c.reference[i]),
    scoredRef ? [h('div', { class: 'small muted', style: 'margin-top:8px' }, t('scored_ref')), h('p', { class: 'reftext', lang }, scoredRef)] : null,
    h('div', { class: 'legend', style: 'margin-top:12px' }, h('span', null, keySwatch('s'), t('sdi.s')), h('span', null, keySwatch('d'), t('sdi.d')), h('span', null, keySwatch('i'), t('sdi.i'))),
    h('div', { class: 'small muted' }, t('output')),
    anyRaw ? null : h('p', { class: 'note' }, t('no_raw')),
    blocks,
  );
}

const LATIN = /[\p{Script=Latin}\p{N}'’]/u;
function needsSpace(previous, next) {
  if (!previous || !next) return false;
  return LATIN.test(previous[previous.length - 1]) && LATIN.test(next[0]);
}

function scoredReference(i) {
  for (const run of D.runs) {
    const encoded = run.clips.a[i];
    if (!encoded) continue;
    const [ops, tokens] = encoded;
    let k = 0;
    let text = '';
    let previous = null;
    for (const op of ops) {
      let ref = null;
      if (op === '=' || op === 'D') ref = tokens[k++];
      else if (op === 'S' || op === '~') {
        ref = tokens[k++];
        k++;
      } else k++;
      if (ref == null) continue;
      if (needsSpace(previous, ref)) text += ' ';
      text += ref;
      previous = ref;
    }
    return text;
  }
  return null;
}

function renderAlignment(encoded, lang) {
  const [ops, tokens] = encoded;
  const out = h('p', { class: 'align', lang });
  let k = 0;
  let previous = null;
  let plain = '';
  const flush = () => {
    if (plain) out.append(plain);
    plain = '';
  };
  for (const op of ops) {
    let ref = null;
    let hyp = null;
    if (op === '=') ref = hyp = tokens[k++];
    else if (op === 'S' || op === '~') {
      ref = tokens[k++];
      hyp = tokens[k++];
    } else if (op === 'D') ref = tokens[k++];
    else hyp = tokens[k++];
    const shown = hyp ?? ref;
    const space = needsSpace(previous, shown) ? ' ' : '';
    previous = shown;
    if (op === '=') {
      plain += space + hyp;
      continue;
    }
    plain += space;
    flush();
    if (op === 'S') out.append(h('ruby', { class: 'tok s' }, hyp, h('rt', null, ref)));
    else if (op === '~') out.append(h('span', { class: 'tok x', title: ref }, hyp));
    else if (op === 'D') out.append(h('del', { class: 'tok d' }, ref));
    else out.append(h('ins', { class: 'tok i' }, hyp));
  }
  flush();
  return out;
}

function modelBlock(run, i, lang) {
  const r = run.clips;
  const head = h('div', { class: 'block-head' }, h('span', { class: 'runname' }, run.name), supportChip(run, D.clips.language[i]));
  if (r.s[i] == null) return h('div', { class: 'block' }, head, h('p', { class: 'small faint' }, t('not_in_run')));
  const rate = r.rate[i];
  append(head, [
    h('span', { class: 'rate' }, Number.isFinite(rate) ? pct(rate) : '∞'),
    h('span', { class: 'small muted' }, `S ${r.s[i]} · D ${r.d[i]} · I ${r.i[i]} · ${t('tokens', r.h[i], r.n[i], t(`unit.${D.clips.language[i] === 'en' ? 'wer' : 'cer'}`))}`),
    r.runaway[i] ? h('span', { class: 'chip warn' }, t('runaway_badge')) : null,
    r.p[i] === 1 ? h('span', { class: 'chip warn' }, t('status_missing')) : null,
    r.p[i] === 2 ? h('span', { class: 'chip warn' }, t('status_failed')) : null,
  ]);
  const raw = r.raw && r.raw[i] != null ? h('details', { class: 'raw' }, h('summary', null, t('raw')), h('p', { lang }, r.raw[i])) : null;
  return h('div', { class: 'block' }, head, renderAlignment(r.a[i], lang), raw);
}

document.addEventListener('keydown', (e) => {
  if (state.view !== 'clips' || !D || !D.clips) return;
  if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
  if (e.key !== 'j' && e.key !== 'k') return;
  const f = clipState();
  const list = filteredClips();
  const position = f.open == null ? -1 : list.indexOf(f.open);
  const next = list[e.key === 'j' ? position + 1 : Math.max(0, position - 1)];
  if (next == null) return;
  f.page = Math.floor(list.indexOf(next) / PAGE);
  openClip(next);
});

// ---------- start ----------

(async function start() {
  try {
    const saved = JSON.parse(localStorage.getItem('twasr-report') || 'null');
    if (saved) Object.assign(state, { ui: saved.ui === 'en' ? 'en' : 'zh', theme: saved.theme === 'dark' ? 'dark' : 'light' });
    else state.theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  } catch (_) {
    state.theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  const view = location.hash.slice(1);
  if (['overview', 'pairs', 'errors', 'clips'].includes(view)) state.view = view;
  try {
    D = prepare(await loadData());
  } catch (error) {
    document.getElementById('app').replaceChildren(h('p', { class: 'fallback' }, `This browser could not read the report data: ${error}. Use a current Chrome, Firefox, Edge or Safari.`));
    return;
  }
  if (D.runs.length > 1) state.pairB = 1;
  render();
  document.documentElement.dataset.ready = String(Math.round(performance.now()));
})();
