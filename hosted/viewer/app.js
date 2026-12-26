'use strict';
// The public results viewer (hosted/README.md, Public results viewer). It reads data/index.json and
// data/clips.json on load, and one clip's caption and outputs from data/text/<video>/<clip>.json when the clip
// opens. Every request goes to this site. Text from the data is inserted as text nodes or attribute values,
// never as HTML.

const LANGS = ['zh-TW', 'nan-TW', 'hak-TW', 'en'];
const PAGE = 50;
const SORTS = ['sample', 'high', 'low', 'spread', 'agree'];
const SHOWS = ['marked', 'written', 'differ'];
// A clip shows first the two lowest and the highest full-set figure among the models that list its language, and
// this model, which many readers know (STR.rule says so on the page).
const KNOWN = 'whisper-large-v3';
const GUIDE = [0.1, 0.5, 0.9];
const STORE = 'twasr-results';

const STR = {
  zh: {
    site: '台灣語音辨識評測',
    title: '逐句比較：模型寫了什麼',
    notice: [
      '每個語言隨機抽出 {0} 句。結果報告的分數用全部句子計算，不是只用這些句子。',
      '參考答案是電視台的字幕，沒有經過人工校對。',
      '台語、客語是和華語字幕比較：標出的是與華語字幕不同的地方。',
    ],
    notice_short: '字幕未經人工校對・每個語言隨機 {0} 句',
    nav: { list: '逐句', about: '關於這些資料' },
    to_results: '回到結果報告',
    repository: 'GitHub 原始碼',
    dark: '深色',
    ui_group: '介面語言',
    all_languages: '全部',
    models_count: '{0} 個模型＋{1} 個實驗設定',
    episode: '集數',
    all_episodes: '全部集數',
    model: '模型的數字',
    no_model: '各模型的中位數',
    sort: '排序',
    sorts: { sample: '抽樣順序', high: '數字由高到低', low: '數字由低到高', spread: '模型間分歧最大', agree: '模型間最一致' },
    spread_formula: '分歧＝列出支援這一句語言的模型（不含實驗設定）在這一句的數字，第 75 百分位減第 25 百分位（四分位距），單位是百分點。',
    spread_label: '分歧（百分點）',
    rank: '第 {0}',
    guide_head: '從這三句開始',
    guide_note: '把這個語言的句子依各模型數字的中位數排序，取第 10、50、90 百分位的三句。',
    guide: ['第 10 百分位・模型普遍與字幕差異較小', '第 50 百分位・居中', '第 90 百分位・模型普遍與字幕差異較大'],
    page: '第 {0} / {1} 頁',
    prev: '上一頁',
    next: '下一頁',
    median: '中位數',
    figure: { cer: '錯誤率', wer: '錯誤率', rendering: '與華語字幕的差異' },
    figure_short: { cer: '錯誤率', wer: '錯誤率', rendering: '與字幕差異' },
    over_100: '模型多寫的字也算進去，所以數字可以超過 100%。',
    back: '← 清單',
    position: '{0} / {1}',
    position_label: '第 {0} 句，共 {1} 句',
    prev_clip: '上一句',
    next_clip: '下一句',
    play: '▶ 播放這一句（{0}–{1}）',
    play_note: '播放範圍約略：從電視台的 YouTube 影片播放。',
    play_title: '電視台 YouTube 頻道上的原始影片',
    source: '來源：{0}・{1}（{2}）',
    caption: { verbatim: '電視台字幕', mandarin_rendering: '華語字幕（非逐字稿）' },
    caption_note: '字幕沒有經過人工校對。',
    rendering_note: '台語、客語的參考答案是華語字幕，不是逐字稿；標出的是與華語字幕不同的地方，常常是同一句話的不同說法。',
    outputs: '各模型寫了什麼',
    modes: { all: '各模型', compare: '比較兩個模型' },
    rule: '預設列出：在全部句子上，列出支援{0}的模型中數字最低的兩個與最高的一個，加上 Whisper large-v3；依這一句的數字排列。',
    named_rule: '列出連結指定的模型，依這一句的數字排列。',
    same_group: '{0} 個模型寫法相同',
    legend: { s: '寫成別的字', d: '少了', i: '多了', x: '拼法不同，算相同' },
    legend_head: { verbatim: '與字幕不同之處', mandarin_rendering: '與華語字幕不同之處' },
    legend_fold: '標記說明',
    rendering_short: '標出的是與華語字幕不同的地方。',
    shorter: '字幕比說出來的話短時，字幕省略的字也會被標記。',
    script_note: '比對時繁簡視為相同；模型輸出一律以台灣繁體顯示，原始寫法見「原始輸出」。',
    counts: '寫成別的字 {0}・少了 {1}・多了 {2}・字幕 {3} {4}',
    unit: { cer: '字', wer: '詞' },
    raw: '原始輸出',
    simplified: '原始輸出為簡體',
    support: { unsupported: '不在支援語言內', experimental: '實驗性支援' },
    experiment: '實驗設定',
    same_as: '這裡的每一句，輸出都與 {0} 完全相同。',
    not_run: '沒有跑這個語言：{0}',
    missing: '沒有輸出，以空白計分',
    failed: '執行失敗，以空白計分',
    show_more: '顯示其他 {0} 個模型',
    show_less: '收起其他模型',
    show_experiments: '也顯示 {0} 個實驗設定',
    hide_experiments: '隱藏實驗設定',
    pick: '模型 {0}',
    shows_group: '顯示方式',
    shows: { marked: '對照字幕', written: '模型原文', differ: '只看兩者不同' },
    differ_note: '框起來的是兩個模型寫得不一樣的地方；空框表示另一個模型在這裡多寫了字。',
    identical: '這兩個模型在這一句寫得完全一樣。',
    no_output: '沒有輸出。',
    not_run_here: '這個模型沒有跑這個語言。',
    aria: {
      s: '寫成「{0}」，字幕是「{1}」',
      d: '少了「{0}」',
      i: '多了「{0}」',
      x: '「{0}」，字幕寫作「{1}」，算相同',
      dif: '與另一個模型不同：「{0}」',
      gap: '另一個模型在這裡多寫了「{0}」',
    },
    loading: '載入中…',
    text_error: '無法載入這一句的文字：{0}',
    retry: '重試',
    copy: '複製這個畫面的連結',
    copied: '已複製',
    about_head: '讀數字之前',
    about: [
      '參考答案是電視台上傳到 YouTube 的字幕，沒有經過人工校對。字幕和實際說的話不同時，差異也會算在模型上。',
      '台語、客語的參考答案是華語字幕，不是台語或客語的逐字稿。這兩個語言的數字是「與華語字幕的差異」，不是轉寫正確率。',
      '華語、英語的數字是錯誤率：華語以字計，英語以詞計。模型多寫的字也算進去，所以數字可以超過 100%。',
      '這個頁面不為模型排名。各模型在全部句子上的分數在結果報告。',
    ],
    sample_head: '這些句子怎麼來的',
    sample: '每個語言從計分的句子裡隨機抽出 {0} 句，共 {1} 句。各集抽出的句數與該集的句數成比例，每集至少一句。抽樣只用固定的亂數種子（{2}）和句子編號決定，與任何模型的表現無關。',
    sources_head: '節目來源',
    sources_note: '每一列是一集節目，數字是這裡收錄的句數。',
    lang_count: '{0} 句',
    published: '上架日期',
    youtube: 'YouTube',
    generated: '產生於 {0}・計分正規化 {1}',
    copyright: '節目內容版權屬各電視台所有。',
    contact: '聯絡 {0}',
    errors: {
      clip: ['找不到片段「{0}」。', 'There is no clip "{0}".'],
      model: ['連結裡的模型「{0}」不在這裡。', 'The link names a model "{0}" that is not here.'],
      language: ['連結裡的語言「{0}」不在這裡，請改用 zh-TW、nan-TW、hak-TW 或 en。', 'The link names a language "{0}" that is not here; use zh-TW, nan-TW, hak-TW or en.'],
      no_run: ['{0} 沒有跑{1}，所以沒有數字。', '{0} was not run on {2}, so it has no figures.'],
      sort: ['連結裡的排序「{0}」不在這裡，請改用 sample、high、low、spread 或 agree。', 'The link names an order "{0}" that is not here; use sample, high, low, spread or agree.'],
      show: ['連結裡的顯示方式「{0}」不在這裡，請改用 marked、written 或 differ。', 'The link names a view "{0}" that is not here; use marked, written or differ.'],
    },
    load_error: '無法載入資料：{0}',
    na: '–',
  },
  en: {
    site: 'Taiwan ASR Benchmark',
    title: 'Clip by clip: what each model wrote',
    notice: [
      '{0} clips drawn at random per language. The results report scores every clip, not only these.',
      'The references are broadcaster captions; no person has checked them.',
      'Taigi and Hakka are compared with Mandarin captions: a mark shows where a model differs from the Mandarin caption.',
    ],
    notice_short: 'Captions unchecked · {0} random clips each',
    nav: { list: 'Clips', about: 'About this data' },
    to_results: 'Back to results report',
    repository: 'Source on GitHub',
    dark: 'Dark',
    ui_group: 'Language of the page',
    all_languages: 'All',
    models_count: '{0} models + {1} experiment settings',
    episode: 'Episode',
    all_episodes: 'All episodes',
    model: 'Figures of',
    no_model: 'Median of the models',
    sort: 'Order',
    sorts: { sample: 'Sample order', high: 'Highest first', low: 'Lowest first', spread: 'Most disagreement', agree: 'Most agreement' },
    spread_formula: 'Disagreement = the interquartile range of the clip\u2019s figures across the models that list its language, experiments excluded: the 75th minus the 25th percentile, in percentage points.',
    spread_label: 'spread (points)',
    rank: '#{0}',
    guide_head: 'Start with these three',
    guide_note: 'The language\u2019s clips ordered by the median figure across models; these are the 10th, 50th and 90th percentile.',
    guide: ['10th percentile · models generally closer to the caption', '50th percentile · the middle', '90th percentile · models generally further from the caption'],
    page: 'Page {0} of {1}',
    prev: 'Previous',
    next: 'Next',
    median: 'median',
    figure: { cer: 'error rate', wer: 'error rate', rendering: 'difference from the Mandarin caption' },
    figure_short: { cer: 'error rate', wer: 'error rate', rendering: 'diff. from caption' },
    over_100: 'Extra words a model writes count too, so a figure can exceed 100%.',
    back: '← List',
    position: '{0} / {1}',
    position_label: 'Clip {0} of {1}',
    prev_clip: 'Previous',
    next_clip: 'Next',
    play: '▶ Play this clip ({0}–{1})',
    play_note: 'The range is approximate; it plays from the broadcaster\u2019s YouTube video.',
    play_title: 'The original video on the broadcaster\u2019s YouTube channel',
    source: 'Source: {0} · {1} ({2})',
    caption: { verbatim: 'Broadcaster caption', mandarin_rendering: 'Mandarin caption (not a transcript)' },
    caption_note: 'No person has checked the caption.',
    rendering_note: 'Taigi and Hakka references are Mandarin captions, not transcripts; a mark shows where a model differs from the Mandarin caption, often a different way of saying the same thing.',
    outputs: 'What each model wrote',
    modes: { all: 'All models', compare: 'Compare two' },
    rule: 'Shown first: on the full set, the two lowest and the highest figures among the models that list {0}, plus Whisper large-v3, ordered by this clip\u2019s figure.',
    named_rule: 'The models the link names, ordered by this clip\u2019s figure.',
    same_group: '{0} models wrote exactly the same',
    legend: { s: 'different word', d: 'missing', i: 'extra', x: 'spelt differently, counted as the same' },
    legend_head: { verbatim: 'Where a model differs from the caption', mandarin_rendering: 'Where a model differs from the Mandarin caption' },
    legend_fold: 'How to read the marks',
    rendering_short: 'A mark shows where a model differs from the Mandarin caption.',
    shorter: 'Where the caption is shorter than what was said, the words it leaves out are marked too.',
    script_note: 'Matching treats Traditional and Simplified as the same; outputs are shown in Taiwan Traditional, and Raw output shows what the model wrote.',
    counts: 'different {0} · missing {1} · extra {2} · caption {3} {4}',
    unit: { cer: 'characters', wer: 'words' },
    raw: 'Raw output',
    simplified: 'written in Simplified',
    support: { unsupported: 'not among its languages', experimental: 'experimental support' },
    experiment: 'experiment setting',
    same_as: 'On every clip here, its output is identical to {0}.',
    not_run: 'Not run on this language: {0}',
    missing: 'No output: scored as empty',
    failed: 'The run failed: scored as empty',
    show_more: 'Show {0} more models',
    show_less: 'Hide the other models',
    show_experiments: 'Also show {0} experiment settings',
    hide_experiments: 'Hide experiment settings',
    pick: 'Model {0}',
    shows_group: 'View',
    shows: { marked: 'Against the caption', written: 'As written', differ: 'Only differences' },
    differ_note: 'Outlined: where the two models wrote something different. An empty box is where the other model wrote more.',
    identical: 'The two models wrote exactly the same on this clip.',
    no_output: 'No output.',
    not_run_here: 'This model was not run on this language.',
    aria: {
      s: 'wrote "{0}", the caption has "{1}"',
      d: 'missing "{0}"',
      i: 'extra "{0}"',
      x: '"{0}", the caption spells it "{1}", counted as the same',
      dif: 'differs from the other model: "{0}"',
      gap: 'the other model writes "{0}" here',
    },
    loading: 'Loading…',
    text_error: 'Could not load this clip\u2019s text: {0}',
    retry: 'Retry',
    copy: 'Copy a link to this view',
    copied: 'Copied',
    about_head: 'Before reading a figure',
    about: [
      'The references are the captions the broadcasters uploaded to YouTube; no person has checked them. Where a caption departs from the speech, the difference counts against the model.',
      'Taigi and Hakka references are Mandarin captions, not Taigi or Hakka transcripts. Their figure is the difference from the Mandarin caption, not transcription accuracy.',
      'For Mandarin and English the figure is the error rate, by character for Mandarin and by word for English. Extra words a model writes count too, so a figure can exceed 100%.',
      'This page does not rank the models. Each model\u2019s score on every clip is in the results report.',
    ],
    sample_head: 'How these clips were chosen',
    sample: '{0} scored clips per language, {1} in all, drawn at random. Each episode gives clips in proportion to its size, and at least one. Only a fixed seed ({2}) and the clip ids decide the draw, never how a model did.',
    sources_head: 'Programmes',
    sources_note: 'One row per episode; the number is how many of its clips are here.',
    lang_count: '{0} clips',
    published: 'Uploaded',
    youtube: 'YouTube',
    generated: 'Generated {0} · scoring normaliser {1}',
    copyright: 'Programme content © the respective broadcasters.',
    contact: 'Contact {0}',
    errors: {},
    load_error: 'Could not load the data: {0}',
    na: '–',
  },
};
STR.en.errors = STR.zh.errors;
const LANG_NAMES = {
  zh: { 'zh-TW': '華語', 'nan-TW': '台語', 'hak-TW': '客語', en: '英語' },
  en: { 'zh-TW': 'Mandarin', 'nan-TW': 'Taigi', 'hak-TW': 'Hakka', en: 'English' },
};
// The language of a model's output line, with the script, so that Han text is set in a Traditional Chinese font.
const NARROW = window.matchMedia('(max-width: 699px)');
const OUTPUT_LANG = { 'zh-TW': 'zh-Hant-TW', 'nan-TW': 'nan-Hant-TW', 'hak-TW': 'hak-Hant-TW', en: 'en' };

const state = {
  ui: 'zh',
  theme: 'light',
  themeChosen: false, // the reader picked a theme; otherwise it follows the system's
  view: 'list', // list, clip, compare or about
  hash: '',
  language: '', // the list's language; '' for all
  episode: '',
  model: null, // the run whose figures the list shows
  sort: 'sample',
  page: 0,
  clip: null, // the open clip's index
  named: null, // run indices a #clip link names, shown instead of the default ones
  more: false, // the clip shows every model, not only the first ones
  experiments: false,
  pair: [], // the two runs a compare view shows; filled from the clip's first models when the link names fewer
  show: 'marked',
  problems: [], // [key, ...args] of each part of the address that names nothing here
  noticeOpen: true,
  legendOpen: true, // on a narrow screen the legend folds to one line, open on a reader's first visit only
  listY: 0, // where the list was scrolled when a clip opened from it
};
let D = null;

function lookup(path, ui = state.ui) {
  return path.split('.').reduce((node, key) => (node == null ? node : node[key]), STR[ui]);
}
function t(path, ...args) {
  const value = lookup(path);
  return typeof value === 'string' ? fill(value, args) : value;
}
function fill(text, args) {
  return text.replace(/\{(\d)\}/g, (_, i) => String(args[Number(i)]));
}
// Like t, but an argument may be an element, such as a link.
function tNodes(path, ...args) {
  return lookup(path)
    .split(/(\{\d\})/)
    .map((part) => (/^\{\d\}$/.test(part) ? args[Number(part[1])] : part));
}
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value == null || value === false) continue;
    if (key.startsWith('on')) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value === true ? '' : String(value));
  }
  for (const kid of kids.flat(Infinity)) if (kid != null && kid !== false) el.append(kid instanceof Node ? kid : String(kid));
  return el;
}
function safeUrl(url) {
  try {
    return new URL(url).protocol === 'https:' ? url : null;
  } catch (_) {
    return null;
  }
}
function outLink(url, ...kids) {
  return h('a', { href: url, target: '_blank', rel: 'noopener noreferrer' }, ...kids);
}
// A link inside the page: it has an address to open or copy, and a click changes the view without reloading.
function viewLink(props, changes, ...kids) {
  return h('a', { ...props, onclick: (e) => (e.preventDefault(), changes()) }, ...kids);
}
const langName = (code) => LANG_NAMES[state.ui][code] || code;
const pct = (x) => (x == null ? t('na') : Number.isFinite(x) ? `${(x * 100).toFixed(x >= 1 ? 0 : 1)}%` : '∞');
const points = (x) => (x == null ? t('na') : (x * 100).toFixed(1));
const captionLang = (language) => (language === 'en' ? 'en' : 'zh-Hant-TW');
function clock(seconds) {
  if (seconds == null) return '';
  const total = Math.floor(seconds);
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`;
}
function referenceType(language) {
  return (D.languages[language] || {}).reference_type || 'verbatim';
}
function figureKey(language) {
  return referenceType(language) === 'mandarin_rendering' ? 'rendering' : (D.languages[language] || {}).metric || 'cer';
}
// Both languages at once, for a message about the address, which the reader may not have chosen.
function bilingual(key, args) {
  const [zh, en] = STR.zh.errors[key];
  return `${fill(zh, args)} ${fill(en, args)}`;
}
// Linear interpolation between the closest ranks of a sorted list.
function quantile(sorted, p) {
  if (!sorted.length) return null;
  const x = (sorted.length - 1) * p;
  const lo = Math.floor(x);
  return sorted[lo] + (sorted[Math.ceil(x)] - sorted[lo]) * (x - lo);
}

async function getJson(path) {
  const response = await fetch(path, { credentials: 'omit' });
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response.json();
}

function prepare(index, file) {
  const c = file.clips;
  const n = c.id.length;
  if (file.runs.length !== index.runs.length) throw new Error('data/clips.json and data/index.json name different runs');
  c.index = new Map(c.id.map((id, i) => [id, i]));
  c.text = new Map(); // clip id -> its caption, alignments and raw outputs, once loaded
  index.runs.forEach((run, r) => {
    const counts = file.runs[r];
    Object.assign(run, counts);
    run.rate = c.id.map((_, i) => {
      if (counts.s[i] == null) return null;
      const errors = counts.s[i] + counts.d[i] + counts.i[i];
      return c.n[i] ? errors / c.n[i] : errors ? Infinity : 0;
    });
  });
  // A clip's median and spread are over the models that list its language and are not experiments.
  c.median = new Array(n);
  c.spread = new Array(n);
  for (let i = 0; i < n; i++) {
    const rates = index.runs
      .filter((run) => !run.experiment && supports(run, c.language[i]) && Number.isFinite(run.rate[i]))
      .map((run) => run.rate[i])
      .sort((a, b) => a - b);
    c.median[i] = quantile(rates, 0.5);
    c.spread[i] = rates.length ? quantile(rates, 0.75) - quantile(rates, 0.25) : null;
  }
  index.guide = {};
  for (const language of LANGS) {
    const order = c.id.map((_, i) => i).filter((i) => c.language[i] === language && c.median[i] != null);
    order.sort((p, q) => c.median[p] - c.median[q] || p - q);
    if (order.length >= GUIDE.length) index.guide[language] = GUIDE.map((p) => order[Math.round(p * (order.length - 1))]);
  }
  index.clips = c;
  index.models = index.runs.filter((run) => !run.experiment).length;
  index.settings = index.runs.length - index.models;
  return index;
}
function supports(run, language) {
  return run.support[language] !== 'unsupported';
}
function ran(run, language) {
  return D.clips.language.some((code, i) => code === language && run.s[i] != null);
}

function loadText(i) {
  const c = D.clips;
  const id = c.id[i];
  if (!c.text.has(id)) {
    const job = getJson(`data/text/${encodeURIComponent(c.block[i])}/${encodeURIComponent(id)}.json`);
    job.catch(() => c.text.delete(id));
    c.text.set(id, job);
  }
  return c.text.get(id);
}

// Addresses: #clips, #clips/<language>, #clips/<language>/<model>, #clips/all/<model>, each with an optional
// ?sort=<order>; #clip/<id>, #clip/<id>/<model>,<model>; #compare/<id>/<model>,<model>[/<view>]; #about.
// A language matches in any case; a model is named as on the page or by its engine.

function findRun(name) {
  const wanted = name.toLowerCase();
  return D.runs.findIndex((run) => run.name.toLowerCase() === wanted || (run.engine || '').toLowerCase() === wanted);
}
function findLanguage(name) {
  return LANGS.find((code) => code.toLowerCase() === name.toLowerCase()) || null;
}
function namedRuns(text) {
  const names = text ? text.split(',').filter(Boolean) : [];
  for (const name of names) if (findRun(name) < 0) state.problems.push(['model', name]);
  return [...new Set(names.map(findRun).filter((r) => r >= 0))];
}

function route() {
  const [path, query = ''] = location.hash.slice(1).split('?');
  const [head, first = '', second = '', third = ''] = path.split('/').map((part) => decodeURIComponent(part));
  state.hash = location.hash;
  state.problems = [];
  if (head === 'clip' || head === 'compare') {
    const i = D.clips.index.get(first);
    if (i == null) {
      state.problems.push(['clip', first]);
      Object.assign(state, { view: 'list', clip: null });
      return;
    }
    const found = namedRuns(second);
    const language = D.clips.language[i];
    // An address that names a clip opens it in a list of its own language, unless the list it came from has it.
    if (state.language !== language || !listOf().includes(i)) Object.assign(state, { language, episode: '', model: null, sort: 'sample' });
    if (found.some((r) => D.runs[r].experiment)) state.experiments = true;
    if (head === 'clip') {
      Object.assign(state, { view: 'clip', clip: i, named: found.length ? found : null, more: false, pair: [] });
      return;
    }
    if (third && !SHOWS.includes(third)) state.problems.push(['show', third]);
    Object.assign(state, { view: 'compare', clip: i, pair: found.slice(0, 2), show: SHOWS.includes(third) ? third : 'marked' });
    return;
  }
  if (head === 'about') {
    state.view = 'about';
    return;
  }
  Object.assign(state, { view: 'list', clip: null, page: 0, episode: '', model: null, sort: 'sample' });
  if (head !== 'clips') return;
  const language = first && first.toLowerCase() !== 'all' ? findLanguage(first) : '';
  if (language == null) state.problems.push(['language', first]);
  state.language = language || '';
  if (second) {
    const r = findRun(second);
    if (r < 0) state.problems.push(['model', second]);
    else Object.assign(state, { model: r, sort: 'high' });
    if (r >= 0 && D.runs[r].experiment) state.experiments = true;
  }
  const sort = new URLSearchParams(query).get('sort');
  if (sort && !SORTS.includes(sort)) state.problems.push(['sort', sort]);
  else if (sort) state.sort = sort;
}

function runNames(runs) {
  return runs.map((r) => encodeURIComponent(D.runs[r].name)).join(',');
}
function listHash() {
  const model = state.model == null ? '' : `/${encodeURIComponent(D.runs[state.model].name)}`;
  const sort = state.sort === (state.model == null ? 'sample' : 'high') ? '' : `?sort=${state.sort}`;
  if (!state.language && !model) return `#clips${sort}`;
  return `#clips/${state.language || 'all'}${model}${sort}`;
}
function clipHash(i) {
  return `#clip/${encodeURIComponent(D.clips.id[i])}${state.named ? `/${runNames(state.named)}` : ''}`;
}
function compareHash(i, pair, show = state.show) {
  return `#compare/${encodeURIComponent(D.clips.id[i])}/${runNames(pair)}${show === 'marked' ? '' : `/${show}`}`;
}
function currentHash() {
  if (state.view === 'clip') return clipHash(state.clip);
  if (state.view === 'compare') return compareHash(state.clip, state.pair);
  return state.view === 'about' ? '#about' : listHash();
}
function setHash(hash, replace = false) {
  state.hash = hash;
  if (location.hash === hash) return;
  history[replace ? 'replaceState' : 'pushState'](null, '', hash);
}
function onAddress() {
  if (location.hash === state.hash) return;
  const from = state.view;
  route();
  Object.assign(state, { noticeOpen: false, legendOpen: false });
  render();
  window.scrollTo(0, state.view === 'list' && from !== 'list' ? state.listY : 0);
}

// Every change goes through here: the address follows the state, as a new history entry when the reader moves to
// another clip or view (`move`), in place otherwise.
function update(changes, move = false) {
  Object.assign(state, changes);
  if (move) Object.assign(state, { noticeOpen: false, legendOpen: false });
  save();
  setHash(currentHash(), !move);
  render();
  if (move) window.scrollTo(0, 0);
}
function save() {
  try {
    localStorage.setItem(STORE, JSON.stringify({ ui: state.ui, theme: state.themeChosen ? state.theme : null, seen: true }));
  } catch (_) {
    // storage can be off; the choice then lasts for this visit
  }
}
function openClip(i, changes = {}) {
  state.listY = window.scrollY;
  update({ view: 'clip', clip: i, named: null, pair: [], more: false, problems: [], ...changes }, true);
}
function backToList() {
  update({ view: 'list', clip: null, problems: [] }, true);
  window.scrollTo(0, state.listY);
}

// The clips the list shows, in its order: the language and episode chosen, by sample order, by a figure, or by
// how much the models disagree on the clip.
function listOf() {
  const c = D.clips;
  const out = [];
  for (let i = 0; i < c.id.length; i++) {
    if (state.language && c.language[i] !== state.language) continue;
    if (state.episode && c.block[i] !== state.episode) continue;
    if (state.model != null && D.runs[state.model].s[i] == null) continue;
    out.push(i);
  }
  if (state.sort === 'sample') return out;
  const spread = state.sort === 'spread' || state.sort === 'agree';
  const value = (i) => (spread ? c.spread[i] : state.model == null ? c.median[i] : D.runs[state.model].rate[i]);
  const dir = state.sort === 'high' || state.sort === 'spread' ? -1 : 1;
  return out.sort((p, q) => {
    const a = value(p);
    const b = value(q);
    if (a == null || b == null) return (a == null) - (b == null) || p - q;
    return a === b ? p - q : a < b ? -dir : dir;
  });
}

function renderList(main) {
  const c = D.clips;
  const languages = LANGS.filter((code) => c.language.includes(code));
  const tabs = h(
    'div',
    { class: 'tabs', role: 'group', 'aria-label': t('nav.list') },
    ['', ...languages].map((code) => {
      const count = code ? c.language.filter((x) => x === code).length : c.id.length;
      return h(
        'button',
        { class: 'tab', 'aria-pressed': String(state.language === code), onclick: () => update({ language: code, episode: '', page: 0 }) },
        code ? langName(code) : t('all_languages'),
        h('span', { class: 'count' }, count),
      );
    }),
  );
  const episodes = Object.entries(D.sources)
    .filter(([video]) => c.block.includes(video) && (!state.language || c.language[c.block.indexOf(video)] === state.language))
    .sort((p, q) => (p[1].programme || '').localeCompare(q[1].programme || '') || (p[1].published || '').localeCompare(q[1].published || ''));
  const select = (label, value, options, onchange) =>
    h('label', null, h('span', null, label), h('select', { onchange: (e) => onchange(e.target.value) }, options.map(([v, text]) => h('option', { value: v, selected: String(v) === String(value) ? true : null }, text))));
  const visible = D.runs.map((run, r) => [r, run]).filter(([r, run]) => state.experiments || !run.experiment || state.model === r);
  const filters = h(
    'div',
    { class: 'filters' },
    select(t('episode'), state.episode, [['', t('all_episodes')], ...episodes.map(([video, s]) => [video, episodeName(s)])], (v) => update({ episode: v, page: 0 })),
    select(t('sort'), state.sort, SORTS.map((key) => [key, t(`sorts.${key}`)]), (v) => update({ sort: v, page: 0 })),
    select(t('model'), state.model == null ? '' : state.model, [['', t('no_model')], ...visible.map(([r, run]) => [r, run.name])], (v) => update({ model: v === '' ? null : Number(v), page: 0 })),
    experimentsToggle(),
  );
  const list = listOf();
  const pages = Math.max(1, Math.ceil(list.length / PAGE));
  state.page = Math.min(state.page, pages - 1);
  const run = state.model == null ? null : D.runs[state.model];
  const unrun = run ? (state.language ? [state.language] : languages).filter((code) => !ran(run, code)) : [];
  const spread = state.sort === 'spread' || state.sort === 'agree';
  const rows = list.slice(state.page * PAGE, (state.page + 1) * PAGE).map((i, k) => clipRow(i, run, spread ? state.page * PAGE + k + 1 : null));
  const guide = state.language && !state.episode && state.page === 0 ? D.guide[state.language] : null;
  main.append(
    h('div', { class: 'listhead' }, tabs, filters),
    h(
      'div',
      null,
      unrun.map((code) => h('p', { class: 'notice', role: 'status' }, bilingual('no_run', [run.name, LANG_NAMES.zh[code], LANG_NAMES.en[code]]))),
      guide
        ? h(
            'section',
            { class: 'guide', 'aria-labelledby': 'guide-head' },
            h('h2', { id: 'guide-head' }, t('guide_head')),
            h('p', { class: 'note' }, t('guide_note')),
            h('ol', { class: 'cliplist' }, guide.map((i, k) => clipRow(i, null, null, t('guide')[k]))),
          )
        : null,
      spread ? h('p', { class: 'note formula' }, t('spread_formula')) : null,
      rows.length ? h('ol', { class: 'cliplist' }, rows) : null,
      pages > 1
        ? h(
            'div',
            { class: 'pager' },
            h('button', { class: 'btn', disabled: state.page === 0 ? true : null, onclick: () => update({ page: state.page - 1 }) }, t('prev')),
            h('span', null, t('page', state.page + 1, pages)),
            h('button', { class: 'btn', disabled: state.page >= pages - 1 ? true : null, onclick: () => update({ page: state.page + 1 }) }, t('next')),
          )
        : null,
    ),
  );
}

function episodeName(source) {
  return [source.programme, source.episode ? `#${source.episode}` : null].filter(Boolean).join(' ');
}

function clipRow(i, run, rank, tag) {
  const c = D.clips;
  const source = D.sources[c.block[i]] || {};
  const key = figureKey(c.language[i]);
  const spread = rank != null;
  const value = spread ? points(c.spread[i]) : run ? (run.s[i] == null ? t('na') : pct(run.rate[i])) : pct(c.median[i]);
  const label = spread ? t('spread_label') : run ? t(`figure_short.${key}`) : `${t('median')} ${t(`figure_short.${key}`)}`;
  return h(
    'li',
    null,
    viewLink(
      { class: spread ? 'row ranked' : tag ? 'row tagged' : 'row', href: `#clip/${encodeURIComponent(c.id[i])}` },
      () => openClip(i),
      spread ? h('span', { class: 'rank' }, t('rank', rank)) : null,
      tag ? h('span', { class: 'tag' }, tag) : null,
      h('span', { class: 'lead', lang: captionLang(c.language[i]) }, c.lead[i]),
      h('span', { class: 'meta' }, state.language ? null : h('span', { class: 'chip' }, langName(c.language[i])), ` ${episodeName(source)} · ${clock(c.start[i])}`),
      h('span', { class: 'fig' }, h('b', null, value), h('span', null, label)),
    ),
  );
}

function experimentsToggle() {
  const count = D.runs.filter((run) => run.experiment).length;
  if (!count) return null;
  return h('button', { class: 'btn quiet', 'aria-pressed': String(state.experiments), onclick: () => update({ experiments: !state.experiments }) }, state.experiments ? t('hide_experiments') : t('show_experiments', count));
}

function renderClip(main) {
  const i = state.clip;
  const c = D.clips;
  const list = listOf();
  const position = list.indexOf(i);
  const step = (delta) => list[position + delta] != null && update({ clip: list[position + delta], more: false, problems: [] }, true);
  main.append(
    h(
      'div',
      { class: 'clipbar' },
      viewLink({ class: 'btn', href: listHash() }, backToList, t('back')),
      h('span', { class: 'pos' }, position >= 0 ? [h('span', { 'aria-hidden': 'true' }, t('position', position + 1, list.length)), h('span', { class: 'sr' }, t('position_label', position + 1, list.length))] : null),
      h('button', { class: 'btn', disabled: position <= 0 ? true : null, onclick: () => step(-1), title: 'k' }, t('prev_clip')),
      h('button', { class: 'btn', disabled: position < 0 || position >= list.length - 1 ? true : null, onclick: () => step(1), title: 'j' }, t('next_clip')),
    ),
    player(i),
    h('div', { id: 'cliptext', 'data-clip': c.id[i] }, clipText(i)),
    clipFacts(i),
  );
}

// The clip plays from the broadcaster's own YouTube video. Nothing is requested from YouTube until the reader
// clicks. The embed takes whole seconds, so it starts at the second before the clip and ends at the one after.
const VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;
function player(i) {
  const c = D.clips;
  const video = c.block[i];
  if (!VIDEO_ID.test(video) || c.start[i] == null || c.duration[i] == null) return null;
  const start = Math.floor(c.start[i]);
  const end = Math.ceil(c.start[i] + c.duration[i]);
  const box = h('div', { class: 'ytbox' });
  const play = h('button', { class: 'btn play', type: 'button' }, t('play', clock(start), clock(end)));
  play.addEventListener('click', () => {
    const src = `https://www.youtube-nocookie.com/embed/${video}?start=${start}&end=${end}&autoplay=1&rel=0&playsinline=1`;
    box.replaceChildren(h('iframe', { class: 'yt', src, title: t('play_title'), allow: 'autoplay; encrypted-media; picture-in-picture; fullscreen', allowfullscreen: true, referrerpolicy: 'strict-origin-when-cross-origin' }));
  });
  box.append(play);
  return h('div', { class: 'player' }, box, h('p', { class: 'note' }, t('play_note')));
}

function clipFacts(i) {
  const c = D.clips;
  const source = D.sources[c.block[i]] || {};
  const url = safeUrl(source.url);
  return h(
    'section',
    { class: 'facts' },
    h('h2', null, episodeName(source), ' ', h('span', { class: 'faint' }, clock(c.start[i]))),
    h('div', { class: 'meta' }, h('span', { class: 'chip' }, langName(c.language[i])), ' ', source.published || '', ' · ', c.duration[i] == null ? '' : `${c.duration[i].toFixed(1)} s`),
    url ? h('p', { class: 'credit' }, tNodes('source', source.channel || '', source.programme || '', outLink(url, t('youtube')))) : null,
    h('div', { class: 'actions' }, copyLink()),
  );
}

function copyLink() {
  const link = `${location.href.split('#')[0]}${currentHash()}`;
  const button = h('button', { class: 'btn' }, t('copy'));
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(link);
      button.textContent = t('copied');
    } catch (_) {
      const field = h('input', { type: 'text', readonly: true, value: link, class: 'linkfield', 'aria-label': t('copy') });
      button.replaceWith(field);
      field.select();
    }
  });
  return button;
}

function clipText(i) {
  const c = D.clips;
  const id = c.id[i];
  const job = loadText(i);
  const fillIn = (kids) => {
    const box = document.getElementById('cliptext');
    if (box && box.dataset.clip === id) box.replaceChildren(...[kids].flat(Infinity).filter(Boolean));
  };
  job.then(
    (text) => fillIn(textParts(i, text)),
    (error) => fillIn(h('p', { class: 'notice' }, t('text_error', error.message || error), ' ', h('button', { class: 'btn', onclick: () => fillIn(clipText(i)) }, t('retry')))),
  );
  return h('p', { class: 'loadstate', role: 'status' }, t('loading'));
}

// The runs a clip may show: experiments only when shown or named.
function visibleRuns() {
  const wanted = [...(state.named || []), ...state.pair];
  return D.runs.map((_, r) => r).filter((r) => state.experiments || !D.runs[r].experiment || wanted.includes(r));
}
// The first models of a clip (STR.rule), unless its link names others.
function defaultRuns(language) {
  if (state.named) return state.named;
  const listed = D.runs
    .map((_, r) => r)
    .filter((r) => !D.runs[r].experiment && supports(D.runs[r], language) && D.runs[r].rates[language] != null)
    .sort((p, q) => D.runs[p].rates[language] - D.runs[q].rates[language] || p - q);
  return [...new Set([...listed.slice(0, 2), findRun(KNOWN), listed[listed.length - 1]].filter((r) => r != null && r >= 0))];
}
// The runs that ran the clip, grouped by identical output and ordered by the clip's figure: the groups with a
// first model, the others, and the runs that did not run the clip's language.
function groupsOf(i, text) {
  const runs = visibleRuns();
  const byOutput = new Map();
  for (const r of runs.filter((r) => D.runs[r].s[i] != null)) {
    const key = JSON.stringify(text.a[r]);
    if (!byOutput.has(key)) byOutput.set(key, []);
    byOutput.get(key).push(r);
  }
  const wanted = defaultRuns(D.clips.language[i]);
  const groups = [...byOutput.values()]
    .map((g) => g.sort((p, q) => wanted.includes(q) - wanted.includes(p) || p - q))
    .sort((p, q) => D.runs[p[0]].rate[i] - D.runs[q[0]].rate[i] || p[0] - q[0]);
  const first = groups.filter((g) => g.some((r) => wanted.includes(r)));
  return { first, rest: groups.filter((g) => !first.includes(g)), unrun: runs.filter((r) => D.runs[r].s[i] == null) };
}
function comparePair(i, text) {
  const { first, rest } = groupsOf(i, text);
  const groups = [...first, ...rest];
  const candidates = [...groups.map((g) => g[0]), ...groups.flat()];
  const pair = [...state.pair];
  for (const r of candidates) if (pair.length < 2 && !pair.includes(r)) pair.push(r);
  return pair;
}

function textParts(i, text) {
  const c = D.clips;
  const language = c.language[i];
  const type = referenceType(language);
  if (state.view === 'compare' && state.pair.length < 2) {
    state.pair = comparePair(i, text);
    setHash(currentHash(), true);
  }
  const pair = state.view === 'compare' ? state.pair : comparePair(i, text);
  return [
    h('div', { class: 'pinned' }, h('h3', null, t(`caption.${type}`)), h('p', { class: 'caption', lang: captionLang(language) }, text.reference)),
    legendBox(language),
    h(
      'div',
      { class: 'seg modes', role: 'group', 'aria-label': t('outputs') },
      viewLink({ class: 'btn', href: `#clip/${encodeURIComponent(c.id[i])}`, 'aria-current': state.view === 'clip' ? 'true' : null }, () => update({ view: 'clip', pair: [] }), t('modes.all')),
      viewLink({ class: 'btn', href: compareHash(i, pair), 'aria-current': state.view === 'compare' ? 'true' : null }, () => update({ view: 'compare', pair }), t('modes.compare')),
    ),
    state.view === 'compare' ? compareParts(i, text) : allParts(i, text),
  ];
}

// The legend and what to know before reading the marks. A narrow screen folds them into one line with the four
// marks, so the first output starts on the first screen; the Taigi and Hakka caveat stays outside the fold.
function legendBox(language) {
  const type = referenceType(language);
  const sample = language === 'en' ? 'word' : '字';
  const item = (mark, key, letter) => h('span', null, mark, t(`legend.${key}`), letter ? h('span', { class: 'faint letter' }, letter) : null);
  const legend = h(
    'div',
    { class: 'legend' },
    h('span', { class: 'legend-head' }, t(`legend_head.${type}`)),
    item(h('ruby', { class: 'tok s', 'aria-hidden': 'true' }, sample, h('rt', null, sample)), 's', 'S'),
    item(h('span', { class: 'tok d', 'aria-hidden': 'true' }, sample), 'd', 'D'),
    item(h('span', { class: 'tok i', 'aria-hidden': 'true' }, sample), 'i', 'I'),
    item(h('span', { class: 'tok x', 'aria-hidden': 'true' }, sample), 'x', null),
  );
  const notes = [
    h('p', { class: 'note' }, type === 'mandarin_rendering' ? t('rendering_note') : `${t('shorter')} ${t('caption_note')}`),
    h('p', { class: 'note' }, t('over_100'), language === 'en' ? null : ` ${t('script_note')}`),
  ];
  if (!NARROW.matches) return h('div', { class: 'legendbox' }, legend, notes);
  const marks = h('span', { class: 'marks', 'aria-hidden': 'true' }, ['s', 'd', 'i', 'x'].map((key) => h('span', { class: `tok ${key}` }, sample)));
  return [
    type === 'mandarin_rendering' ? h('p', { class: 'note caveat' }, t('rendering_short')) : null,
    h('details', { class: 'legendbox fold', open: state.legendOpen ? true : null, ontoggle: (e) => (state.legendOpen = e.target.open) }, h('summary', null, t('legend_fold'), marks), legend, notes),
  ];
}

function allParts(i, text) {
  const language = D.clips.language[i];
  const { first, rest, unrun } = groupsOf(i, text);
  const hidden = rest.reduce((n, g) => n + g.length, 0);
  return [
    h('h3', null, t('outputs')),
    h('p', { class: 'note' }, state.named ? t('named_rule') : t('rule', langName(language))),
    first.map((g) => groupBlock(g, i, text)),
    hidden
      ? [
          h('button', { class: 'btn wide', 'aria-expanded': String(state.more), onclick: () => update({ more: !state.more }) }, state.more ? t('show_less') : t('show_more', hidden)),
          state.more ? rest.map((g) => groupBlock(g, i, text)) : null,
        ]
      : null,
    (state.more || !hidden) && unrun.length ? h('p', { class: 'note' }, t('not_run', unrun.map((r) => D.runs[r].name).join(state.ui === 'zh' ? '、' : ', '))) : null,
    h('div', { class: 'actions' }, experimentsToggle()),
  ];
}

function runChips(r, i) {
  const run = D.runs[r];
  const level = run.support[D.clips.language[i]];
  return [
    run.experiment ? h('span', { class: 'chip off' }, t('experiment')) : null,
    level === 'unsupported' || level === 'experimental' ? h('span', { class: 'chip off' }, t(`support.${level}`)) : null,
    run.p[i] === 1 ? h('span', { class: 'chip warn' }, t('missing')) : null,
    run.p[i] === 2 ? h('span', { class: 'chip warn' }, t('failed')) : null,
    run.simplified && run.simplified[i] ? h('span', { class: 'chip off' }, t('simplified')) : null,
  ];
}

// The clip's figure for one model, large, with a bar that fills at 100%; the number says it, so the bar is hidden
// from screen readers.
function figure(r, i) {
  const value = D.runs[r].rate[i];
  const fillBar = h('span');
  if (Number.isFinite(value)) fillBar.style.width = `${Math.min(value, 1) * 100}%`;
  return h(
    'div',
    { class: 'figure' },
    h('b', null, pct(value)),
    h('span', { class: 'label' }, t(`figure.${figureKey(D.clips.language[i])}`)),
    h('span', { class: value > 1 ? 'bar over' : 'bar', 'aria-hidden': 'true' }, fillBar),
  );
}

function counts(r, i) {
  const run = D.runs[r];
  const unit = t(`unit.${D.clips.language[i] === 'en' ? 'wer' : 'cer'}`);
  return h('div', { class: 'small faint' }, t('counts', run.s[i], run.d[i], run.i[i], D.clips.n[i], unit));
}

function rawDetails(r, i, text) {
  const raw = text.raw[r];
  if (raw == null) return null;
  const run = D.runs[r];
  const lang = run.simplified && run.simplified[i] ? 'zh-Hans' : OUTPUT_LANG[D.clips.language[i]];
  return h('details', { class: 'raw' }, h('summary', null, t('raw')), h('p', { lang }, raw));
}

function groupBlock(g, i, text) {
  const r = g[0];
  const run = D.runs[r];
  return h(
    'div',
    { class: 'block' },
    h('div', { class: 'block-head' }, h('div', { class: 'who' }, h('span', { class: 'runname' }, run.name), runChips(r, i)), figure(r, i)),
    g.length > 1
      ? h(
          'details',
          { class: 'same' },
          h('summary', null, t('same_group', g.length)),
          h(
            'ul',
            null,
            g.map((other) =>
              h(
                'li',
                null,
                h('div', { class: 'who' }, h('span', { class: 'runname' }, D.runs[other].name), runChips(other, i)),
                D.runs[other].same_as ? h('p', { class: 'note' }, t('same_as', D.runs[other].same_as)) : null,
                rawDetails(other, i, text),
              ),
            ),
          ),
        )
      : run.same_as
        ? h('p', { class: 'note' }, t('same_as', run.same_as))
        : null,
    alignment(text.a[r], D.clips.language[i]),
    counts(r, i),
    g.length > 1 ? null : rawDetails(r, i, text),
  );
}

function compareParts(i, text) {
  const pair = state.pair;
  const options = [...new Set([...visibleRuns().filter((r) => D.runs[r].s[i] != null), ...pair])];
  const picker = (side) =>
    h(
      'label',
      null,
      h('span', null, t('pick', side ? 'B' : 'A')),
      h(
        'select',
        {
          onchange: (e) => {
            const next = [...pair];
            next[side] = Number(e.target.value);
            update({ pair: next });
          },
        },
        options.map((r) => h('option', { value: r, selected: r === pair[side] ? true : null }, D.runs[r].experiment ? `${D.runs[r].name}（${t('experiment')}）` : D.runs[r].name)),
      ),
    );
  const shows = h(
    'div',
    { class: 'seg shows', role: 'group', 'aria-label': t('shows_group') },
    SHOWS.map((show) => viewLink({ class: 'btn', href: compareHash(i, pair, show), 'aria-current': state.show === show ? 'true' : null }, () => update({ show }), t(`shows.${show}`))),
  );
  const outputs = pair.map((r) => hypTokens(text.a[r]));
  const pairs = state.show === 'differ' ? diffPairs(outputs[0], outputs[1]) : null;
  const same = JSON.stringify(outputs[0]) === JSON.stringify(outputs[1]);
  return [
    h('div', { class: 'pickers' }, picker(0), picker(1)),
    shows,
    state.show === 'differ' ? h('p', { class: 'note' }, same ? t('identical') : t('differ_note')) : null,
    h(
      'div',
      { class: 'cols' },
      pair.map((r, side) => {
        const run = D.runs[r];
        const head = h('div', { class: 'block-head' }, h('div', { class: 'who' }, h('span', { class: 'runname' }, run.name), runChips(r, i)), run.s[i] == null ? null : figure(r, i));
        if (run.s[i] == null) return h('div', { class: 'block' }, head, h('p', { class: 'note' }, t('not_run_here')));
        const lang = OUTPUT_LANG[D.clips.language[i]];
        let body;
        if (state.show === 'marked') body = [alignment(text.a[r], D.clips.language[i]), counts(r, i)];
        else if (state.show === 'written') body = text.raw[r] ? h('p', { class: 'align', lang: run.simplified && run.simplified[i] ? 'zh-Hans' : lang }, text.raw[r]) : h('p', { class: 'note' }, t('no_output'));
        else body = differ(pairs, side, lang);
        return h('div', { class: 'block' }, head, body);
      }),
    ),
  ];
}

const LATIN = /[\p{Script=Latin}\p{N}'’]/u;
function needsSpace(previous, next) {
  return Boolean(previous && next) && LATIN.test(previous[previous.length - 1]) && LATIN.test(next[0]);
}
function joinTokens(tokens, previous = null) {
  let out = '';
  for (const token of tokens) {
    out += (needsSpace(previous, token) ? ' ' : '') + token;
    previous = token;
  }
  return out;
}

// What a model wrote, as the page shows it: the output side of its alignment ([ops, tokens] as the build wrote it).
function hypTokens(encoded) {
  if (!encoded) return [];
  const [ops, tokens] = encoded;
  const out = [];
  let k = 0;
  for (const op of ops) {
    if (op === 'S' || op === '~' || op === ':') k += 1;
    if (op !== 'D') out.push(tokens[k]);
    k += 1;
  }
  return out;
}

// The two outputs lined up by fewest edits, as [a, b] pairs where a token of one may face nothing in the other.
function diffPairs(a, b) {
  const cost = Array.from({ length: a.length + 1 }, (_, x) => {
    const row = new Uint16Array(b.length + 1);
    row[0] = x;
    return row;
  });
  for (let y = 0; y <= b.length; y++) cost[0][y] = y;
  for (let x = 1; x <= a.length; x++) {
    for (let y = 1; y <= b.length; y++) {
      cost[x][y] = Math.min(cost[x - 1][y] + 1, cost[x][y - 1] + 1, cost[x - 1][y - 1] + (a[x - 1] === b[y - 1] ? 0 : 1));
    }
  }
  const pairs = [];
  let x = a.length;
  let y = b.length;
  while (x || y) {
    if (x && y && cost[x][y] === cost[x - 1][y - 1] + (a[x - 1] === b[y - 1] ? 0 : 1)) pairs.push([a[--x], b[--y]]);
    else if (x && cost[x][y] === cost[x - 1][y] + 1) pairs.push([a[--x], null]);
    else pairs.push([null, b[--y]]);
  }
  return pairs.reverse();
}

// One side of a two-model comparison: its own output, each stretch where the two differ outlined, and an empty box
// where only the other model wrote something.
function differ(pairs, side, lang) {
  const out = h('p', { class: 'align', lang });
  const equal = (pair) => pair[0] != null && pair[0] === pair[1];
  let previous = null;
  let k = 0;
  while (k < pairs.length) {
    const start = k;
    if (equal(pairs[k])) {
      while (k < pairs.length && equal(pairs[k])) k++;
      const tokens = pairs.slice(start, k).map((pair) => pair[side]);
      out.append(joinTokens(tokens, previous));
      previous = tokens[tokens.length - 1];
      continue;
    }
    while (k < pairs.length && !equal(pairs[k])) k++;
    const mine = pairs.slice(start, k).map((pair) => pair[side]).filter((token) => token != null);
    const theirs = pairs.slice(start, k).map((pair) => pair[1 - side]).filter((token) => token != null);
    if (mine.length) {
      const shown = joinTokens(mine, previous);
      const lead = shown.startsWith(' ') ? ' ' : '';
      if (lead) out.append(lead);
      out.append(h('mark', { class: 'dif', role: 'img', 'aria-label': t('aria.dif', joinTokens(mine)) }, shown.slice(lead.length)));
      previous = mine[mine.length - 1];
    } else {
      out.append(h('mark', { class: 'dif gap', role: 'img', 'aria-label': t('aria.gap', joinTokens(theirs)) }));
    }
  }
  return out;
}

// One model's output, marked against the caption: [ops, tokens] as the build wrote them. Each mark carries what it
// means in words for screen readers.
function alignment(encoded, language) {
  const out = h('p', { class: 'align', lang: OUTPUT_LANG[language] });
  if (!encoded) return out;
  const [ops, tokens] = encoded;
  let k = 0;
  let previous = null;
  let plain = '';
  for (const op of ops) {
    let ref = null;
    let hyp = null;
    if (op === '=') ref = hyp = tokens[k++];
    else if (op === 'S' || op === '~' || op === ':') {
      ref = tokens[k++];
      hyp = tokens[k++];
    } else if (op === 'D') ref = tokens[k++];
    else hyp = tokens[k++];
    const shown = hyp ?? ref;
    const space = needsSpace(previous, shown) ? ' ' : '';
    previous = shown;
    if (op === '=' || op === ':') {
      plain += space + hyp;
      continue;
    }
    if (plain + space) out.append(plain + space);
    plain = '';
    if (op === 'S') out.append(h('ruby', { class: 'tok s', role: 'img', 'aria-label': t('aria.s', hyp, ref) }, hyp, h('rt', null, ref)));
    else if (op === '~') out.append(h('span', { class: 'tok x', role: 'img', 'aria-label': t('aria.x', hyp, ref), title: ref }, hyp));
    else if (op === 'D') out.append(h('del', { class: 'tok d', role: 'img', 'aria-label': t('aria.d', ref) }, ref));
    else out.append(h('ins', { class: 'tok i', role: 'img', 'aria-label': t('aria.i', hyp) }, hyp));
  }
  if (plain) out.append(plain);
  return out;
}

function renderAbout(main) {
  const c = D.clips;
  const counted = new Map();
  for (const video of c.block) counted.set(video, (counted.get(video) || 0) + 1);
  const sections = LANGS.filter((code) => c.language.includes(code)).map((language) => {
    const videos = Object.keys(D.sources)
      .filter((video) => counted.get(video) && c.language[c.block.indexOf(video)] === language)
      .sort((p, q) => (D.sources[p].programme || '').localeCompare(D.sources[q].programme || '') || (D.sources[p].published || '').localeCompare(D.sources[q].published || ''));
    return [
      h('h3', null, langName(language)),
      h(
        'ul',
        { class: 'sources' },
        videos.map((video) => {
          const source = D.sources[video];
          const url = safeUrl(source.url);
          return h(
            'li',
            null,
            h('span', null, episodeName(source)),
            h('span', { class: 'faint' }, source.published || ''),
            viewLink({ href: `#clips/${language}` }, () => update({ view: 'list', language, episode: video, model: null, sort: 'sample', page: 0 }, true), t('lang_count', counted.get(video))),
            url ? outLink(url, t('youtube')) : null,
          );
        }),
      ),
    ];
  });
  main.append(
    h('section', { class: 'panel' }, h('h2', null, t('about_head')), h('ul', { class: 'plain' }, t('about').map((line) => h('li', null, line)))),
    h('section', { class: 'panel' }, h('h2', null, t('sample_head')), h('p', null, t('sample', D.sample.per_language, D.sample.clips, D.sample.seed)), h('p', { class: 'small faint' }, t('generated', D.generated, D.normaliser_version))),
    h('section', { class: 'panel' }, h('h2', null, t('sources_head')), h('p', { class: 'note' }, t('sources_note')), sections),
  );
}

function render() {
  document.documentElement.lang = state.ui === 'zh' ? 'zh-Hant-TW' : 'en';
  document.documentElement.dataset.theme = state.theme;
  document.title = state.ui === 'zh' ? `${t('title')}｜${t('site')}` : `${t('title')} | ${t('site')}`;
  const links = D.links || {};
  const onClip = state.view === 'clip' || state.view === 'compare';
  const header = h(
    'header',
    { class: 'top' },
    h(
      'div',
      { class: 'topline' },
      h('div', { class: 'site' }, viewLink({ href: '#clips' }, () => update({ view: 'list', language: '', episode: '', model: null, sort: 'sample', page: 0, clip: null, problems: [] }, true), t('site'))),
      h(
        'div',
        { class: 'toggles' },
        h('div', { class: 'seg', role: 'group', 'aria-label': t('ui_group') }, ['zh', 'en'].map((code) => h('button', { class: 'btn', lang: code === 'zh' ? 'zh-Hant-TW' : 'en', 'aria-pressed': String(state.ui === code), onclick: () => update({ ui: code }) }, code === 'zh' ? '中文' : 'English'))),
        h('button', { class: 'btn', 'aria-pressed': String(state.theme === 'dark'), onclick: () => update({ theme: state.theme === 'dark' ? 'light' : 'dark', themeChosen: true }) }, t('dark')),
      ),
    ),
    onClip ? null : h('h1', null, t('title')),
  );
  const notice = h(
    'details',
    { class: 'notice-top', open: state.noticeOpen ? true : null, ontoggle: (e) => (state.noticeOpen = e.target.open) },
    h('summary', null, t('notice_short', D.sample.per_language)),
    h('ul', null, t('notice').map((line) => h('li', null, fill(line, [D.sample.per_language])))),
  );
  const nav = onClip
    ? null
    : h(
        'nav',
        { class: 'views' },
        ['list', 'about'].map((view) => viewLink({ href: view === 'list' ? listHash() : '#about', 'aria-current': state.view === view ? 'page' : null }, () => update({ view, clip: null, problems: [] }, true), t(`nav.${view}`))),
        h('span', { class: 'grow' }),
        h('span', { class: 'small faint' }, t('models_count', D.models, D.settings)),
      );
  const main = h('main', { id: 'main', class: onClip ? 'clip' : null });
  for (const [key, ...args] of state.problems) main.append(h('p', { class: 'notice bad', role: 'alert' }, bilingual(key, args)));
  ({ list: renderList, clip: renderClip, compare: renderClip, about: renderAbout })[state.view](main);
  const footer = h(
    'footer',
    { class: 'site' },
    h('p', null, t('copyright'), D.label ? [' ', h('span', { class: 'chip' }, D.label)] : null),
    h('p', null, tNodes('contact', h('a', { href: `mailto:${D.contact}` }, D.publisher)), ` · ${D.contact}`),
    h(
      'p',
      { class: 'links' },
      safeUrl(links.results) ? h('a', { href: links.results }, t('to_results')) : null,
      safeUrl(links.repository) ? outLink(links.repository, t('repository')) : null,
    ),
  );
  document.getElementById('app').replaceChildren(h('div', { class: 'shell' }, header, notice, nav, main, footer));
}

document.addEventListener('keydown', (e) => {
  const onClip = state.view === 'clip' || state.view === 'compare';
  if (!D || !onClip || e.altKey || e.ctrlKey || e.metaKey || e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
  if (e.key === 'Escape') return backToList();
  if (e.key !== 'j' && e.key !== 'k') return;
  const list = listOf();
  const next = list[list.indexOf(state.clip) + (e.key === 'j' ? 1 : -1)];
  if (next != null) update({ clip: next, more: false, problems: [] }, true);
});
window.addEventListener('hashchange', () => D && onAddress());
NARROW.addEventListener('change', () => D && render());
window.addEventListener('popstate', () => D && onAddress());

(async function start() {
  const dark = () => window.matchMedia('(prefers-color-scheme: dark)').matches;
  try {
    const saved = JSON.parse(localStorage.getItem(STORE) || 'null');
    const chosen = saved && (saved.theme === 'dark' || saved.theme === 'light');
    if (saved) Object.assign(state, { ui: saved.ui === 'en' ? 'en' : 'zh', theme: chosen ? saved.theme : dark() ? 'dark' : 'light', themeChosen: chosen, noticeOpen: !saved.seen, legendOpen: !saved.seen });
    else state.theme = dark() ? 'dark' : 'light';
  } catch (_) {
    state.theme = dark() ? 'dark' : 'light';
  }
  try {
    const [index, clips] = await Promise.all([getJson('data/index.json'), getJson('data/clips.json')]);
    D = prepare(index, clips);
  } catch (error) {
    document.getElementById('app').replaceChildren(h('p', { class: 'fallback' }, `${fill(STR.zh.load_error, [error])} ${fill(STR.en.load_error, [error])}`));
    return;
  }
  route();
  render();
  save();
  document.documentElement.dataset.ready = String(Math.round(performance.now()));
})();
