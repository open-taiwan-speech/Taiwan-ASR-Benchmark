'use strict';
// The public results viewer (hosted/README.md, Public results viewer). It reads data/index.json and
// data/clips.json on load, and one clip's caption and outputs from data/text/<video>/<clip>.json when the clip
// opens. Every request goes to this site. Text from the data is inserted as text nodes or attribute values,
// never as HTML.

const LANGS = ['zh-TW', 'nan-TW', 'hak-TW', 'en'];
const PAGE = 50;

const STR = {
  zh: {
    site: '台灣語音辨識評測',
    title: '逐句比較：模型寫了什麼',
    notice: [
      '每個語言隨機抽出 {0} 句。結果報告的分數用全部句子計算，不是只用這些句子。',
      '參考答案是電視台的字幕，沒有經過人工校對。',
      '台語、客語是和華語字幕比較：標出的是與華語字幕不同的地方。',
    ],
    nav: { list: '逐句', about: '關於這些資料' },
    to_results: '回到結果報告',
    repository: 'GitHub 原始碼',
    theme: { light: '亮', dark: '暗' },
    all_languages: '全部',
    lang_count: '{0} 句',
    models_count: '{0} 個模型＋{1} 個實驗設定',
    episode: '集數',
    all_episodes: '全部集數',
    model: '模型的數字',
    no_model: '各模型的中位數',
    sort: '排序',
    sorts: { sample: '抽樣順序', high: '數字由高到低', low: '數字由低到高' },
    matching: '{0} 句',
    page: '第 {0} / {1} 頁',
    prev: '上一頁',
    next: '下一頁',
    median: '中位數',
    figure: { cer: '錯誤率', wer: '錯誤率', rendering: '與華語字幕的差異' },
    figure_short: { cer: '錯誤率', wer: '錯誤率', rendering: '與字幕差異' },
    over_100: '模型多寫的字也算進去，所以數字可以超過 100%。',
    back: '← 清單',
    position: '第 {0} / {1} 句',
    prev_clip: '上一句',
    next_clip: '下一句',
    play: '▶ 播放這一句（{0}–{1}）',
    play_note: '從電視台的 YouTube 影片播放，播放範圍約略，前後可能多出半秒。',
    play_title: '電視台 YouTube 頻道上的原始影片',
    source: '來源：{0}・{1}（{2}）',
    caption: { verbatim: '電視台字幕', mandarin_rendering: '華語字幕（非逐字稿）' },
    caption_note: '字幕沒有經過人工校對。',
    rendering_note: '台語、客語的參考答案是華語字幕，不是逐字稿；標出的是與華語字幕不同的地方，常常是同一句話的不同說法。',
    outputs: '各模型寫了什麼',
    legend: { s: '寫成別的字', d: '少了', i: '多了', x: '拼法不同，算相同' },
    legend_head: { verbatim: '與字幕不同之處', mandarin_rendering: '與華語字幕不同之處' },
    shorter: '字幕比說出來的話短時，字幕省略的字也會被標記。',
    script_note: '比對時繁簡視為相同；模型輸出一律以台灣繁體顯示，原始寫法見「原始輸出」。',
    counts: '寫成別的字 {0}・少了 {1}・多了 {2}・字幕 {3} {4}',
    unit: { cer: '字', wer: '詞' },
    raw: '原始輸出',
    simplified: '原始輸出為簡體',
    support: { unsupported: '不在支援語言內', experimental: '實驗性支援' },
    experiment: '實驗設定',
    same_as: '每一句的輸出都與 {0} 完全相同。',
    not_run: '這個模型沒有跑這個語言。',
    missing: '沒有輸出，以空白計分',
    failed: '執行失敗，以空白計分',
    show_more: '顯示其他 {0} 個模型',
    show_less: '收起',
    show_experiments: '也顯示 {0} 個實驗設定',
    hide_experiments: '隱藏實驗設定',
    named: '連結指定的模型',
    loading: '載入中…',
    text_error: '無法載入這一句的文字：{0}',
    retry: '重試',
    copy: '複製這一句的連結',
    copied: '已複製',
    about_head: '讀數字之前',
    about: [
      '參考答案是電視台上傳到 YouTube 的字幕，沒有經過人工校對。字幕和實際說的話不同時，差異也會算在模型上。',
      '台語、客語的參考答案是華語字幕，不是台語或客語的逐字稿。這兩個語言的數字是「與華語字幕的差異」，不是轉寫正確率。',
      '華語、英語的數字是錯誤率：華語以字計，英語以詞計。模型多寫的字也算進去，所以數字可以超過 100%。',
      '這個頁面不排名，也不評選哪個模型最好。各模型在全部句子上的分數在結果報告。',
    ],
    sample_head: '這些句子怎麼來的',
    sample: '每個語言從計分的句子裡隨機抽出 {0} 句，共 {1} 句。各集抽出的句數與該集的句數成比例，每集至少一句。抽樣只用固定的亂數種子（{2}）和句子編號決定，與任何模型的表現無關。',
    sources_head: '節目來源',
    sources_note: '每一列是一集節目，數字是這裡收錄的句數。',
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
    nav: { list: 'Clips', about: 'About this data' },
    to_results: 'Back to results report',
    repository: 'Source on GitHub',
    theme: { light: 'Light', dark: 'Dark' },
    all_languages: 'All',
    lang_count: '{0} clips',
    models_count: '{0} models + {1} experiment settings',
    episode: 'Episode',
    all_episodes: 'All episodes',
    model: 'Figures of',
    no_model: 'Median of the models',
    sort: 'Order',
    sorts: { sample: 'Sample order', high: 'Highest first', low: 'Lowest first' },
    matching: '{0} clips',
    page: 'Page {0} of {1}',
    prev: 'Previous',
    next: 'Next',
    median: 'median',
    figure: { cer: 'error rate', wer: 'error rate', rendering: 'difference from the Mandarin caption' },
    figure_short: { cer: 'error rate', wer: 'error rate', rendering: 'diff. from caption' },
    over_100: 'Extra words a model writes count too, so a figure can exceed 100%.',
    back: '← List',
    position: 'Clip {0} of {1}',
    prev_clip: 'Previous',
    next_clip: 'Next',
    play: '▶ Play this clip ({0}–{1})',
    play_note: 'Plays from the broadcaster\u2019s YouTube video; the range is approximate and may run half a second over at each end.',
    play_title: 'The original video on the broadcaster\u2019s YouTube channel',
    source: 'Source: {0} · {1} ({2})',
    caption: { verbatim: 'Broadcaster caption', mandarin_rendering: 'Mandarin caption (not a transcript)' },
    caption_note: 'No person has checked the caption.',
    rendering_note: 'Taigi and Hakka references are Mandarin captions, not transcripts; a mark shows where a model differs from the Mandarin caption, often a different way of saying the same thing.',
    outputs: 'What each model wrote',
    legend: { s: 'different word', d: 'missing', i: 'extra', x: 'spelt differently, counted as the same' },
    legend_head: { verbatim: 'Where a model differs from the caption', mandarin_rendering: 'Where a model differs from the Mandarin caption' },
    shorter: 'Where the caption is shorter than what was said, the words it leaves out are marked too.',
    script_note: 'Matching treats Traditional and Simplified as the same; outputs are shown in Taiwan Traditional, and Raw output shows what the model wrote.',
    counts: 'different {0} · missing {1} · extra {2} · caption {3} {4}',
    unit: { cer: 'characters', wer: 'words' },
    raw: 'Raw output',
    simplified: 'written in Simplified',
    support: { unsupported: 'not among its languages', experimental: 'experimental support' },
    experiment: 'experiment setting',
    same_as: 'Its output is identical to {0} on every clip.',
    not_run: 'This model was not run on this language.',
    missing: 'No output: scored as empty',
    failed: 'The run failed: scored as empty',
    show_more: 'Show {0} more models',
    show_less: 'Show fewer',
    show_experiments: 'Also show {0} experiment settings',
    hide_experiments: 'Hide experiment settings',
    named: 'Models named in the link',
    loading: 'Loading…',
    text_error: 'Could not load this clip\u2019s text: {0}',
    retry: 'Retry',
    copy: 'Copy a link to this clip',
    copied: 'Copied',
    about_head: 'Before reading a figure',
    about: [
      'The references are the captions the broadcasters uploaded to YouTube; no person has checked them. Where a caption departs from the speech, the difference counts against the model.',
      'Taigi and Hakka references are Mandarin captions, not Taigi or Hakka transcripts. Their figure is the difference from the Mandarin caption, not transcription accuracy.',
      'For Mandarin and English the figure is the error rate, by character for Mandarin and by word for English. Extra words a model writes count too, so a figure can exceed 100%.',
      'This page ranks no model and names no best one. Each model\u2019s score on every clip is in the results report.',
    ],
    sample_head: 'How these clips were chosen',
    sample: '{0} scored clips per language, {1} in all, drawn at random. Each episode gives clips in proportion to its size, and at least one. Only a fixed seed ({2}) and the clip ids decide the draw, never how a model did.',
    sources_head: 'Programmes',
    sources_note: 'One row per episode; the number is how many of its clips are here.',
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

const state = {
  ui: 'zh',
  theme: 'light',
  view: 'list', // list, clip or about
  hash: '',
  language: '', // the list's language; '' for all
  episode: '',
  model: null, // the run whose figures the list shows
  sort: 'sample',
  page: 0,
  clip: null, // the open clip's index
  named: null, // run indices a #clip link names, shown first
  more: false, // the clip shows every model, not only the first ones
  experiments: false,
  problems: [], // [key, ...args] of each part of the address that names nothing here
};
let D = null;

// ---------- helpers ----------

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
const langName = (code) => LANG_NAMES[state.ui][code] || code;
const pct = (x) => (x == null ? t('na') : Number.isFinite(x) ? `${(x * 100).toFixed(x >= 1 ? 0 : 1)}%` : '∞');
// zh-Hant for text in Han characters, en for English: the caption of a Taigi or Hakka clip is Mandarin.
const textLang = (language) => (language === 'en' ? 'en' : 'zh-Hant-TW');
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

// ---------- data ----------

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
  // A clip's median is over the models that list its language and are not experiments.
  c.median = new Array(n);
  for (let i = 0; i < n; i++) {
    const rates = index.runs
      .filter((run) => !run.experiment && supports(run, c.language[i]) && run.rate[i] != null)
      .map((run) => run.rate[i])
      .sort((a, b) => a - b);
    const mid = rates.length >> 1;
    c.median[i] = rates.length ? (rates.length % 2 ? rates[mid] : (rates[mid - 1] + rates[mid]) / 2) : null;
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

// ---------- addresses ----------
// #clips, #clips/<language>, #clips/<language>/<model>, #clips/all/<model>, #clip/<id>, #clip/<id>/<model>,<model>
// and #about. A language matches in any case; a model is named as on the page or by its engine.

function findRun(name) {
  const wanted = name.toLowerCase();
  return D.runs.findIndex((run) => run.name.toLowerCase() === wanted || (run.engine || '').toLowerCase() === wanted);
}
function findLanguage(name) {
  return LANGS.find((code) => code.toLowerCase() === name.toLowerCase()) || null;
}

function route() {
  const parts = location.hash.slice(1).split('/').map((part) => decodeURIComponent(part));
  const [head, first = '', second = ''] = parts;
  state.hash = location.hash;
  state.problems = [];
  if (head === 'clip') {
    const i = D.clips.index.get(first);
    if (i == null) {
      state.problems.push(['clip', first]);
      Object.assign(state, { view: 'list', clip: null });
      return;
    }
    const named = second ? second.split(',').filter(Boolean) : [];
    for (const name of named) if (findRun(name) < 0) state.problems.push(['model', name]);
    const found = [...new Set(named.map(findRun).filter((r) => r >= 0))];
    const language = D.clips.language[i];
    // An address that names a clip opens it in a list of its own language, unless the list it came from has it.
    if (state.language !== language || !listOf().includes(i)) Object.assign(state, { language, episode: '', model: null, sort: 'sample' });
    Object.assign(state, { view: 'clip', clip: i, named: found.length ? found : null, more: false });
    if (found.some((r) => D.runs[r].experiment)) state.experiments = true;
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
}

function listHash() {
  const model = state.model == null ? '' : `/${encodeURIComponent(D.runs[state.model].name)}`;
  if (!state.language && !model) return '#clips';
  return `#clips/${state.language || 'all'}${model}`;
}
function clipHash(i) {
  const named = state.named ? `/${state.named.map((r) => encodeURIComponent(D.runs[r].name)).join(',')}` : '';
  return `#clip/${encodeURIComponent(D.clips.id[i])}${named}`;
}
function currentHash() {
  return state.view === 'clip' ? clipHash(state.clip) : state.view === 'about' ? '#about' : listHash();
}
function setHash(hash, replace = false) {
  state.hash = hash;
  if (location.hash === hash) return;
  history[replace ? 'replaceState' : 'pushState'](null, '', hash);
}
function onAddress() {
  if (location.hash === state.hash) return;
  route();
  render();
  window.scrollTo(0, 0);
}

// Every change goes through here: the address follows the state, as a new history entry when the reader moves to
// another clip or view (`move`), in place otherwise.
function update(changes, move = false) {
  Object.assign(state, changes);
  try {
    localStorage.setItem('twasr-results', JSON.stringify({ ui: state.ui, theme: state.theme }));
  } catch (_) {
    // storage can be off; the choice then lasts for this visit
  }
  setHash(currentHash(), !move);
  render();
  if (move) window.scrollTo(0, 0);
}

// ---------- the list ----------

// The clips the list shows, in its order: the language and episode chosen, by sample order or by the chosen
// model's figure.
function listOf() {
  const c = D.clips;
  const out = [];
  for (let i = 0; i < c.id.length; i++) {
    if (state.language && c.language[i] !== state.language) continue;
    if (state.episode && c.block[i] !== state.episode) continue;
    if (state.model != null && D.runs[state.model].s[i] == null) continue;
    out.push(i);
  }
  if (state.sort !== 'sample') {
    const value = (i) => (state.model == null ? c.median[i] : D.runs[state.model].rate[i]);
    const dir = state.sort === 'high' ? -1 : 1;
    out.sort((p, q) => {
      const a = value(p);
      const b = value(q);
      if (a == null || b == null) return (a == null) - (b == null) || p - q;
      return a === b ? p - q : a < b ? -dir : dir;
    });
  }
  return out;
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
    .filter(([video, source]) => c.block.includes(video) && (!state.language || c.language[c.block.indexOf(video)] === state.language))
    .sort((p, q) => (p[1].programme || '').localeCompare(q[1].programme || '') || (p[1].published || '').localeCompare(q[1].published || ''));
  const select = (label, value, options, onchange) =>
    h('label', null, h('span', null, label), h('select', { onchange: (e) => onchange(e.target.value) }, options.map(([v, text]) => h('option', { value: v, selected: String(v) === String(value) ? true : null }, text))));
  const visible = D.runs.map((run, r) => [r, run]).filter(([, run]) => state.experiments || !run.experiment || state.model === D.runs.indexOf(run));
  const filters = h(
    'div',
    { class: 'filters' },
    select(t('episode'), state.episode, [['', t('all_episodes')], ...episodes.map(([video, s]) => [video, episodeName(s)])], (v) => update({ episode: v, page: 0 })),
    select(t('model'), state.model == null ? '' : state.model, [['', t('no_model')], ...visible.map(([r, run]) => [r, run.name])], (v) => update({ model: v === '' ? null : Number(v), page: 0 })),
    select(t('sort'), state.sort, ['sample', 'high', 'low'].map((key) => [key, t(`sorts.${key}`)]), (v) => update({ sort: v, page: 0 })),
    experimentsToggle(),
  );
  const list = listOf();
  const pages = Math.max(1, Math.ceil(list.length / PAGE));
  state.page = Math.min(state.page, pages - 1);
  const run = state.model == null ? null : D.runs[state.model];
  const unrun = run ? (state.language ? [state.language] : languages).filter((code) => !ran(run, code)) : [];
  const rows = list.slice(state.page * PAGE, (state.page + 1) * PAGE).map((i) => clipRow(i, run));
  main.append(
    h('div', { class: 'listhead' }, tabs, filters),
    h(
      'div',
      null,
    unrun.map((code) => h('p', { class: 'notice', role: 'status' }, bilingual('no_run', [run.name, LANG_NAMES.zh[code], LANG_NAMES.en[code]]))),
    rows.length ? h('ol', { class: 'cliplist', start: state.page * PAGE + 1 }, rows) : null,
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

function clipRow(i, run) {
  const c = D.clips;
  const source = D.sources[c.block[i]] || {};
  const key = figureKey(c.language[i]);
  const value = run ? run.rate[i] : c.median[i];
  return h(
    'li',
    null,
    h(
      'a',
      { class: 'row', href: clipHash(i), onclick: (e) => (e.preventDefault(), update({ view: 'clip', clip: i, named: null, more: false, problems: [] }, true)) },
      h('span', { class: 'lead', lang: textLang(c.language[i]) }, c.lead[i]),
      h('span', { class: 'meta' }, state.language ? null : h('span', { class: 'chip' }, langName(c.language[i])), ` ${episodeName(source)} · ${clock(c.start[i])}`),
      h(
        'span',
        { class: 'fig' },
        h('b', null, run && run.s[i] == null ? t('na') : pct(value)),
        h('span', null, run ? t(`figure_short.${key}`) : `${t('median')} ${t(`figure_short.${key}`)}`),
      ),
    ),
  );
}

function experimentsToggle() {
  const count = D.runs.filter((run) => run.experiment).length;
  if (!count) return null;
  return h('button', { class: 'btn quiet', 'aria-pressed': String(state.experiments), onclick: () => update({ experiments: !state.experiments }) }, state.experiments ? t('hide_experiments') : t('show_experiments', count));
}

// ---------- one clip ----------

function renderClip(main) {
  const i = state.clip;
  const c = D.clips;
  const list = listOf();
  const position = list.indexOf(i);
  const step = (delta) => list[position + delta] != null && update({ clip: list[position + delta], more: false, problems: [] }, true);
  const source = D.sources[c.block[i]] || {};
  const url = safeUrl(source.url);
  main.append(
    h(
      'div',
      { class: 'clipbar' },
      h('a', { class: 'btn', href: listHash(), onclick: (e) => (e.preventDefault(), update({ view: 'list', clip: null, problems: [] }, true)) }, t('back')),
      h('span', { class: 'pos' }, position >= 0 ? t('position', position + 1, list.length) : ''),
      h('button', { class: 'btn', disabled: position <= 0 ? true : null, onclick: () => step(-1), title: 'k' }, t('prev_clip')),
      h('button', { class: 'btn', disabled: position < 0 || position >= list.length - 1 ? true : null, onclick: () => step(1), title: 'j' }, t('next_clip')),
    ),
    h(
      'div',
      { class: 'cliphead' },
      h('h2', null, episodeName(source), ' ', h('span', { class: 'faint' }, clock(c.start[i]))),
      h('div', { class: 'meta' }, h('span', { class: 'chip' }, langName(c.language[i])), ' ', source.published || '', ' · ', c.duration[i] == null ? '' : `${c.duration[i].toFixed(1)} s`),
    ),
    player(i),
    url ? h('p', { class: 'credit' }, tNodes('source', source.channel || '', source.programme || '', outLink(url, t('youtube')))) : null,
    h('div', { id: 'cliptext', 'data-clip': c.id[i] }, clipText(i)),
    h('div', { class: 'actions' }, copyLink(i)),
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

function copyLink(i) {
  const link = `${location.href.split('#')[0]}${clipHash(i)}`;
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

// The order of a clip's models: the ones its link names, then every other model; experiments only when shown.
function shownRuns() {
  const order = D.runs.map((_, r) => r).filter((r) => state.experiments || !D.runs[r].experiment || (state.named || []).includes(r));
  if (!state.named) return [order, []];
  return [state.named, order.filter((r) => !state.named.includes(r))];
}

function textParts(i, text) {
  const c = D.clips;
  const language = c.language[i];
  const type = referenceType(language);
  const lang = textLang(language);
  const [first, rest] = shownRuns();
  return [
    h('h3', null, t(`caption.${type}`)),
    h('p', { class: 'caption', lang }, text.reference),
    h('p', { class: 'note' }, type === 'mandarin_rendering' ? t('rendering_note') : t('caption_note')),
    h(
      'div',
      { class: 'legendbox' },
      h('div', { class: 'small' }, t(`legend_head.${type}`)),
      h(
        'div',
        { class: 'legend' },
        h('span', null, h('span', { class: 'tok s' }, '字'), t('legend.s'), h('span', { class: 'faint' }, ' S')),
        h('span', null, h('span', { class: 'tok d' }, '字'), t('legend.d'), h('span', { class: 'faint' }, ' D')),
        h('span', null, h('span', { class: 'tok i' }, '字'), t('legend.i'), h('span', { class: 'faint' }, ' I')),
        h('span', null, h('span', { class: 'tok x' }, language === 'en' ? 'ok' : '字'), t('legend.x')),
      ),
      h('p', { class: 'note' }, type === 'verbatim' ? t('shorter') : null, type === 'verbatim' ? ' ' : null, t('over_100')),
      language === 'en' ? null : h('p', { class: 'note' }, t('script_note')),
    ),
    h('h3', null, state.named ? t('named') : t('outputs')),
    first.map((r) => modelBlock(r, i, text)),
    rest.length
      ? [
          h('button', { class: 'btn wide', 'aria-expanded': String(state.more), onclick: () => update({ more: !state.more }) }, state.more ? t('show_less') : t('show_more', rest.length)),
          state.more ? rest.map((r) => modelBlock(r, i, text)) : null,
        ]
      : null,
    experimentsToggle(),
  ];
}

function modelBlock(r, i, text) {
  const run = D.runs[r];
  const c = D.clips;
  const language = c.language[i];
  const key = figureKey(language);
  const level = run.support[language];
  const head = h(
    'div',
    { class: 'block-head' },
    h('span', { class: 'runname' }, run.name),
    run.experiment ? h('span', { class: 'chip off' }, t('experiment')) : null,
    level === 'unsupported' || level === 'experimental' ? h('span', { class: 'chip off' }, t(`support.${level}`)) : null,
  );
  if (run.s[i] == null) return h('div', { class: 'block' }, head, h('p', { class: 'note' }, t('not_run')));
  append(head, [
    h('span', { class: 'figure' }, h('b', null, pct(run.rate[i])), ' ', h('span', { class: 'faint' }, t(`figure.${key}`))),
    run.p[i] === 1 ? h('span', { class: 'chip warn' }, t('missing')) : null,
    run.p[i] === 2 ? h('span', { class: 'chip warn' }, t('failed')) : null,
    run.simplified && run.simplified[i] ? h('span', { class: 'chip off' }, t('simplified')) : null,
  ]);
  const raw = text.raw[r];
  return h(
    'div',
    { class: 'block' },
    head,
    run.same_as ? h('p', { class: 'note' }, t('same_as', run.same_as)) : null,
    alignment(text.a[r], textLang(language)),
    h('div', { class: 'small faint' }, t('counts', run.s[i], run.d[i], run.i[i], c.n[i], t(`unit.${language === 'en' ? 'wer' : 'cer'}`))),
    raw != null ? h('details', { class: 'raw' }, h('summary', null, t('raw')), h('p', { lang: textLang(language) }, raw)) : null,
  );
}
function append(el, kids) {
  for (const kid of kids) if (kid) el.append(kid);
}

const LATIN = /[\p{Script=Latin}\p{N}'’]/u;
function needsSpace(previous, next) {
  return Boolean(previous && next) && LATIN.test(previous[previous.length - 1]) && LATIN.test(next[0]);
}

// One model's output, marked against the caption: [ops, tokens] as the build wrote them.
function alignment(encoded, lang) {
  const out = h('p', { class: 'align', lang });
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
    if (op === 'S') out.append(h('ruby', { class: 'tok s' }, hyp, h('rt', null, ref)));
    else if (op === '~') out.append(h('span', { class: 'tok x', title: ref }, hyp));
    else if (op === 'D') out.append(h('del', { class: 'tok d' }, ref));
    else out.append(h('ins', { class: 'tok i' }, hyp));
  }
  if (plain) out.append(plain);
  return out;
}

// ---------- about ----------

function renderAbout(main) {
  const c = D.clips;
  const counts = new Map();
  for (const video of c.block) counts.set(video, (counts.get(video) || 0) + 1);
  const sections = LANGS.filter((code) => c.language.includes(code)).map((language) => {
    const videos = Object.keys(D.sources)
      .filter((video) => counts.get(video) && c.language[c.block.indexOf(video)] === language)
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
            h('a', { href: `#clips/${language}`, onclick: (e) => (e.preventDefault(), update({ view: 'list', language, episode: video, model: null, sort: 'sample', page: 0 }, true)) }, t('lang_count', counts.get(video))),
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

// ---------- page ----------

function render() {
  document.documentElement.lang = state.ui === 'zh' ? 'zh-Hant-TW' : 'en';
  document.documentElement.dataset.theme = state.theme;
  document.title = state.ui === 'zh' ? `${t('title')}｜${t('site')}` : `${t('title')} | ${t('site')}`;
  const links = D.links || {};
  const header = h(
    'header',
    { class: 'top' },
    h(
      'div',
      { class: 'brand' },
      h('div', { class: 'site' }, t('site'), D.label ? h('span', { class: 'chip' }, D.label) : null),
      h('h1', null, t('title')),
    ),
    h(
      'div',
      { class: 'toggles' },
      h('div', { class: 'seg', role: 'group', 'aria-label': 'Language' }, ['zh', 'en'].map((code) => h('button', { class: 'btn', 'aria-pressed': String(state.ui === code), onclick: () => update({ ui: code }) }, code === 'zh' ? '中文' : 'English'))),
      h('div', { class: 'seg', role: 'group', 'aria-label': 'Theme' }, ['light', 'dark'].map((theme) => h('button', { class: 'btn', 'aria-pressed': String(state.theme === theme), onclick: () => update({ theme }) }, t(`theme.${theme}`)))),
    ),
  );
  const notice = h('ul', { class: 'notice-top' }, t('notice').map((line) => h('li', null, fill(line, [D.sample.per_language]))));
  const nav = h(
    'nav',
    { class: 'views' },
    ['list', 'about'].map((view) =>
      h('a', { href: view === 'list' ? listHash() : '#about', 'aria-current': state.view === view || (view === 'list' && state.view === 'clip') ? 'page' : null }, t(`nav.${view}`)),
    ),
    h('span', { class: 'grow' }),
    h('span', { class: 'small faint' }, t('models_count', D.models, D.settings)),
  );
  const main = h('main', { id: 'main' });
  for (const [key, ...args] of state.problems) main.append(h('p', { class: 'notice bad', role: 'alert' }, bilingual(key, args)));
  ({ list: renderList, clip: renderClip, about: renderAbout })[state.view](main);
  const footer = h(
    'footer',
    { class: 'site' },
    h('p', null, t('copyright')),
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
  if (!D || state.view !== 'clip' || e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
  if (e.key === 'Escape') return update({ view: 'list', clip: null, problems: [] }, true);
  if (e.key !== 'j' && e.key !== 'k') return;
  const list = listOf();
  const next = list[list.indexOf(state.clip) + (e.key === 'j' ? 1 : -1)];
  if (next != null) update({ clip: next, more: false, problems: [] }, true);
});
window.addEventListener('hashchange', () => D && onAddress());
window.addEventListener('popstate', () => D && onAddress());

(async function start() {
  try {
    const saved = JSON.parse(localStorage.getItem('twasr-results') || 'null');
    if (saved) Object.assign(state, { ui: saved.ui === 'en' ? 'en' : 'zh', theme: saved.theme === 'dark' ? 'dark' : 'light' });
    else state.theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  } catch (_) {
    state.theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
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
  document.documentElement.dataset.ready = String(Math.round(performance.now()));
})();
