---
pretty_name: Taiwan ASR Benchmark
license: other
license_name: taiwan-asr-benchmark-terms
license_link: https://huggingface.co/datasets/${dataset_repo}#terms-of-access
language:
- nan
- hak
- zh
- en
task_categories:
- automatic-speech-recognition
size_categories:
- 1K<n<10K
tags:
- taiwanese-hokkien
- taigi
- hakka
- taiwan-mandarin
- benchmark
- evaluation
configs:
- config_name: nan-TW
  data_files:
  - split: test
    path:
    - nan-TW/metadata.jsonl
    - nan-TW/audio/*.flac
- config_name: hak-TW
  data_files:
  - split: test
    path:
    - hak-TW/metadata.jsonl
    - hak-TW/audio/*.flac
- config_name: zh-TW
  data_files:
  - split: test
    path:
    - zh-TW/metadata.jsonl
    - zh-TW/audio/*.flac
- config_name: en
  data_files:
  - split: test
    path:
    - en/metadata.jsonl
    - en/audio/*.flac
${gating}
---

# Taiwan ASR Benchmark

[中文](#中文) · [English](#english)

## 中文

Taiwan ASR Benchmark 是一個小型評測集，評測語音辨識引擎在臺灣四種語言上的表現：台語（`nan-TW`）、客語（`hak-TW`）、臺灣華語（`zh-TW`）與英語（`en`）。第 ${dataset_version} 版有 ${clips} 個片段、共 ${hours} 小時，切自 ${videos} 集公共電視體系在 YouTube 公開的節目，參考答案是各台自己的字幕。它只有測試集，只供研究與評測，不可用來訓練任何模型，也不可再散布。

### 來源與權利

音檔與字幕取自財團法人公共電視文化事業基金會（公視，含其 TaiwanPlus 頻道）與客家電視在 YouTube 公開的節目，權利屬於這些權利人。每個片段都記錄來源影片與它在影片中的位置（`source_video_id`、`start`、`end`），連結是 `https://www.youtube.com/watch?v=<source_video_id>&t=<start>s`（`start` 取整數秒）；全部來源影片列在〈來源影片〉。

${programmes_zh}

${rights_notes_zh}

本專案對這些音檔與字幕不主張任何權利，也不授予任何權利。沒有任何 Creative Commons 或其他開放授權適用於它們，所以授權標籤是 `other`：下面的〈取用條款〉是取得資料的唯一條件。GitHub repo 的 Apache-2.0 授權只涵蓋程式碼，不涵蓋這份資料。各節目的權利資訊以 GitHub repo 的 `dataset/sources.yaml` 為準。

### 權利人聯絡

節目內容版權屬各電視台所有。權利人對本資料集如有任何疑問或要求，請來信 miblue119@gmail.com，將盡速處理。

### 取用條款

資料採申請制。申請表要填姓名、單位與用途，並逐條勾選以下條款，送出後自動核准：

1. 只用於研究與評測。
2. 不用來訓練或調整任何模型，包括微調、調適、蒸餾，以及用它挑選訓練資料或超參數。
3. 不以任何形式再散布音檔、參考答案，或模型對這些音檔的辨識結果，部分內容也不行。
4. 節目從本資料集移除，或權利人要求時，刪除你的副本。

核准是給個人的，同事要用請各自申請。Hugging Face 會把申請者的帳號與 email 提供給發布者。

### 發布者

發布者是 Welly Lan，臺灣的個人 AI 語音工程師。本專案自費進行，與任何受評模型的開發者都沒有關係。計分工具 `twasr`、切出這些片段的程式，以及參考模型的結果都在 <${github}>。

### 看分數之前

- 參考答案是電視台的字幕，沒有人對照音檔校對過，之後也不會（`verification: caption_only`）。本資料集上的每個分數，都是對未經校對的字幕算出來的。
- 台語與客語的參考答案是華語轉寫，不是逐字稿（`reference_type: mandarin_rendering`）。在這兩個語言上的分數衡量的是「語音 → 華語文字」，混合了辨識與翻譯，不能當成一般的轉寫正確率。
- 英語字幕有些地方經過編修。Sustainable Footprints 的字幕是改寫而不是聽寫，維護者在 2026-12-26 決定整集不計分：它的 ${footprints_clips} 個片段中有 ${footprints_scored} 個計分。
- 片段依字幕時間切開。兩集客語節目的字幕時間有疑慮但維持原切法，片段頭尾可能多出或少了字（見〈字幕時間〉）。
- ${excluded} 個片段被自動檢查或維護者標記，預設不計分。自動標記中約有 ${false_alarm_share} 是誤判。

### 內容

${languages_zh}

每集是一支來源影片。時數是音檔長度。計分片段是 `scored` 為 true 的片段，分數只算這些。

指標：英語用 WER，其餘用 CER；台語與客語另附 chrF。各語言分開報告，沒有跨語言總分。所有分數都是對未經校對的電視台字幕計算。計分方式（正規化版本 `${normaliser_version}`）見 GitHub repo 的 `docs/scoring.md`。

```text
dataset.json                 這份資料的版本
<config>/metadata.jsonl      每個片段一筆記錄
<config>/audio/<id>.flac     16 kHz、單聲道、16 位元 FLAC
```

| 欄位 | 意思 |
| --- | --- |
| `id` | 片段 id：`<影片 id>_<開始毫秒>_<結束毫秒>` |
| `file_name` | 音檔路徑，相對於 `metadata.jsonl` |
| `text` | 參考答案：清理後的字幕，未正規化 |
| `text_raw` | 字幕原文 |
| `language` | 節目的語言 config |
| `reference_type` | `verbatim`（逐字）或 `mandarin_rendering`（華語轉寫） |
| `scored` | 是否計分 |
| `flag`、`review`、`spoken_language` | 不計分的原因、由誰判定（`auto` 自動、`manual` 維護者）、實際聽到的語言 |
| `has_code_switch` | 參考答案在漢字節目中含拉丁字母，或在英語節目中含漢字 |
| `duration`、`source_video_id`、`start`、`end` | 片段長度，以及在來源影片中的位置（秒） |
| `channel`、`programme`、`episode`、`publish_date`、`genre` | 來源節目 |
| `rights_holder`、`license` | 權利人與 YouTube 上的授權標示 |
| `verification`、`num_verifiers` | 一律 `caption_only` 與 0：沒有人工校對 |
| `cleaning_version` | 字幕清理規則的版本 |

其餘欄位（`speaking_style`、`speaker_role`、`accent`、`reference_edited`、`norm_version`）目前都是空值或 false，保留給之後的版本。

### 參考答案怎麼來的

每支影片的參考答案取自電視台隨影片上傳的字幕，從不使用 YouTube 自動字幕。程式丟掉標示為音樂的字幕，去掉音效標記與編輯加註的括號，標點、數字與文字保持原樣；結果是 `text`，字幕原文是 `text_raw`。接著把相鄰字幕合併成 5 到 30 秒的片段，片段不跨過被丟掉的字幕或超過 1 秒的停頓，再依字幕時間切出音檔。片段的參考答案是中點落在片段內的字幕。參考答案沒有任何一個字是人打的、改的或校對過的。

每個片段都有 `reference_type`：

- `verbatim`（華語節目我們的島、獨立特派員、公視P#新聞實驗室與英語節目）：字幕本意是照說的寫，但會省略口頭禪與重說，部分英語字幕也經過潤飾。
- `mandarin_rendering`（台語與客語節目）：電視台用華語為台語、客語發音的節目上字幕。參考答案用華語說出講者用台語或客語說的話，用詞、語序與數字寫法都可能與語音不同。這些片段的 CER 是引擎輸出的華語文字與電視台華語轉寫之間的距離：越低越好，但它不是台語或客語詞彙辨識正確的比例。輸出台語或客語漢字、或羅馬字的引擎，無論聽得多準，分數都會很差。

### 字幕時間

字幕可能整條比語音早或晚。一個只看音量、不用模型也不看字幕文字的量測（`dataset/timing.py`）在第 0.2.0 版找出四條偏差 250 毫秒以上的字幕。一次試驗把這四支影片校正前後各切一次，在兩種切法上共執行 26 次引擎，只有在試驗前寫定的規則於每一種解讀下都成立時才校正。本版以 `dataset/sources.yaml` 的 `caption_timing` 校正這些影片：

${timing_zh}

另外兩集客語節目的字幕也量到偏差，但試驗不支持校正：客家新聞雜誌 `nn7WZCnIeNg` 與誰來作客 `pX48VUVOTD4`。它們維持字幕給的切法，`sources.yaml` 註明字幕時間有疑慮。在它們的片段上，引擎可能因為片段頭尾多出或少了參考答案沒有的字而被扣分。試驗設計與結論見 GitHub repo 的 `docs/research/06-caption-timing-trial.md`。

### 哪些片段計分

每個片段都留在資料集裡。檢查認為有疑慮的片段保留音檔與參考答案，帶著標記，預設不計分。各語言、各原因的數量：

${exclusions_zh}

- `markup`：參考答案含有沒人說出的文字，例如字幕時間碼、標籤或字型私用字元。
- `repeated_cue`：一句字幕與前一句一字不差。可能真的說了兩次，也可能字幕重複顯示。
- `language_mismatch`：說的不是節目的語言，實際語言見 `spoken_language`。
- `reference_mismatch`：參考答案與語音對不上，例如模型幾乎聽不到語音，或字幕是改寫而非聽寫。
- `boundary_mismatch`：字詞跨過切點。在兩句字幕相接的切點，兩個無關的模型都在參考答案的同一端少了或多了字。只用於華語與英語節目。

維護者的標記（`review: manual`）把 Sustainable Footprints 整集排除，因為它的字幕是改寫的。`markup` 與 `repeated_cue` 只看字幕。另外三種比對模型的辨識結果：Whisper large-v3 與 Qwen3-ASR-1.7B，台語節目另加 Breeze-ASR-26。規則與門檻見 GitHub repo 的 `dataset/README.md`。

### 標記準不準

準確度是讀模型辨識結果判斷的，不是聽音檔，判斷時的標記數是「檢查時標記數」。之後維護者接手了 Sustainable Footprints 的標記，兩支重新切過的影片也重新標記，所以本版的數量可能不同。

${precision_zh}

把各列的比例套到本版的自動標記，${excluded_auto} 個中約 ${false_alarms} 個（${false_alarm_share}）是誤判。找出台語節目中華語片段的規則大約對一半：讀了 ${taigi_rule_read} 個，${taigi_rule_real} 個確實是華語或混雜華語（${taigi_rule_share}）。門檻偏向寧可錯殺：好片段被誤排除只會讓計分集變小，混進其他語言的片段卻會污染整個語言的分數。

檢查抓不到：

- 混雜其他語言、但大部分仍是節目語言的片段；
- 編修過但大部分字詞仍在語音中的字幕，例如我們的島省略口頭禪與重說的字幕；
- 字幕中個別錯字或漏字；
- 只有一個模型聽到的跨切點字詞，以及台語、客語節目中所有跨切點的字詞；
- 台語、客語參考答案中仍是華語的錯誤，因為華語轉寫可以每個字都與模型不同；
- 背景音樂、多人同時說話，以及沒有任何檢查會看的畫面文字。

### 使用方式

下載全部，或只下載一個語言（先在本頁同意條款）：

```bash
hf auth login
hf download ${dataset_repo} --repo-type dataset --revision ${version_tag} --local-dir data
hf download ${dataset_repo} --repo-type dataset --revision ${version_tag} --local-dir data --include "nan-TW/*" --include dataset.json
```

用 twasr 檢查、產生清單、執行引擎與計分。在 GitHub repo 的目錄下先 `uv sync`，`data` 是上面下載的資料夾。`--cmd` 是任何會印出辨識文字的指令，`{audio}` 與 `{language}` 會被替換；這裡的 `my-asr` 只是範例：

```bash
uv run twasr check-data data
uv run twasr manifest data -o runs/manifest.jsonl
uv run twasr run runs/manifest.jsonl -o runs/my-engine --cmd "my-asr --language {language} {audio}" --model-id my-engine --model-revision 1.0 --access private --dataset-revision ${version_tag}
uv run twasr validate runs/manifest.jsonl runs/my-engine
uv run twasr score runs/my-engine --dataset data -o results/my-engine
```

`twasr score` 只算 `scored` 為 true 的片段，寫出 `summary.public.json`（分數與統計，可以公開）與 `private/`（正規化後的文字與對齊，不可公開）。參考模型的執行方式見 GitHub repo 的 `adapters/README.md`。

用 `datasets` 讀取（解碼音訊需要 `torchcodec`）：

```python
from datasets import load_dataset

ds = load_dataset("${dataset_repo}", "nan-TW", split="test", revision="${version_tag}")
scored = ds.filter(lambda clip: clip["scored"])
```

### 來源影片

${sources_zh}

### 版本

這份資料是第 ${dataset_version} 版。它的 commit 有兩個 tag：`${version_tag}` 是公布分數時要註明的名稱；`${revision}` 是重建清單的版本，清單的 SHA-256 是 `${revision_sha256}`，`twasr score` 會把它寫進每個結果檔，計分用的參考答案與清單不符時也會發出警告。一個版本對應一組固定的片段、參考答案與計分狀態，任何改動都是新版本。舊版本以 tag 保留，可以照樣下載，除非應權利人要求而移除。

同樣的片段可以用 GitHub repo 的程式從公開影片重建，重建時會逐句核對參考答案的雜湊值。下載與重建的兩份資料若都通過 `twasr check-data`，參考答案就完全相同。本 repo 的音檔是上傳這一版時那次建置的檔案（ffmpeg ${ffmpeg}）。用相同 ffmpeg 版本重建，音檔位元組相同；換一個 ffmpeg 版本，同樣的聲音可能編碼成不同的位元組。

| 版本 | Tag | 片段 | 計分片段 | 改動 |
| --- | --- | ---: | ---: | --- |
| 0.4.0 | `${version_tag}`、`${revision}` | 3,938 | 3,363 | 新增 49 支 2026 年上傳的影片，每支只取字幕中 12 分鐘的一段，由 `dataset/select.py` 依固定種子的規則從各台頻道的清單抽出。建置後未通過檢查的影片換成備選影片：字幕時間需要校正或沒有單一偏移能對齊、不到一半的片段是節目的語言，或英語字幕偏離語音。標記準確度新增一列判讀：英語節目中聽到華語（`language_mismatch`）。0.3.0 的 2,179 個片段不變，音檔逐位元組相同。 |
| 0.3.0 | `v0.3.0`、`v0.3.0-69c5a33c` | 2,179 | 1,817 | 兩支影片校正字幕時間後重切：客家新聞雜誌 `F8QY8oPtM-Y`（43 個片段）與台灣記事簿 `CS9gbgFOjDI`（43 → 39 個片段），片段 id 全部換新並重新標記。新增 `boundary_mismatch` 標記，排除 The Chain Maker 的 19 個片段。維護者把 Sustainable Footprints（`E_cGvcUsyaI`，88 個片段）整集排除。英語計分片段 546 → 476，台語片段 371 → 367。其餘 2,097 個片段的音檔逐位元組相同。 |
| 0.2.0 | `v0.2.0`、`v0.2.0-a1f2a846` | 2,183 | 1,887 | 第一次上傳。 |

### 結果

各模型的分數記在 [GitHub repo](${github}) 的模型登記檔（`adapters/models/`），也列在結果頁。模型對這些音檔的逐句辨識結果不公開，公開的只有分數與統計數字。這些分數都是對未經校對的電視台字幕計算，台語與客語的分數衡量的是華語轉寫。

## English

Taiwan ASR Benchmark is a small evaluation set for speech recognition in four languages spoken in Taiwan: Taiwanese Hokkien or Taigi (`nan-TW`), Hakka (`hak-TW`), Taiwan Mandarin (`zh-TW`) and English (`en`). Version ${dataset_version} holds ${clips} clips, ${hours} hours of audio, cut from ${videos} episodes that Taiwan's public broadcasters published on YouTube, with the broadcasters' own captions as references. It is a test set only, for research and evaluation. It is not for training any model, and it is not to be redistributed.

### Source and rights

The audio and captions come from programmes that the Public Television Service Foundation (PTS, 公視), including its TaiwanPlus channel, and Hakka TV (客家電視) published on YouTube, and they belong to those rights holders. Every clip records its source video and its place in it (`source_video_id`, `start`, `end`), which link to `https://www.youtube.com/watch?v=<source_video_id>&t=<start>s`, with `start` in whole seconds. Every source video is listed under [Source videos](#source-videos).

${programmes_en}

${rights_notes_en}

This project claims no rights in the audio or the captions and grants none. No Creative Commons or other open licence applies to them, which is why the licence tag is `other`: the [terms of access](#terms-of-access) below are the only conditions of access. The Apache-2.0 licence of the GitHub repository covers its code, not this data. The rights information of each programme lives in `dataset/sources.yaml` of the GitHub repository.

### Rights holder contact

Programme content belongs to the respective broadcasters. Rights holders with any question or request about this dataset can write to miblue119@gmail.com; requests are handled promptly.

### Terms of access

Access is by request. The form asks for your name, affiliation and intended use, and for a tick against each of these terms. Access is then granted automatically.

1. Use the dataset only for research and evaluation.
2. Do not use the dataset to train or tune any model. That includes fine-tuning, adaptation, distillation, and choosing training data or hyperparameters with it.
3. Do not redistribute the audio, the references, or model transcripts of the audio, in whole or in part.
4. Delete your copy when a programme is removed from the dataset or a rights holder asks.

Access is personal. Colleagues request their own. Hugging Face shares each requester's username and email with the publisher.

### Publisher

Published by Welly Lan, an individual AI speech engineer in Taiwan. The project is self-funded and has no relationship with the maker of any model it evaluates. The scoring toolkit `twasr`, the pipeline that cut these clips, and the results of reference models are at <${github}>.

### Before you read a score

- The references are the broadcasters' captions. No person has checked them against the audio, and none will (`verification: caption_only`). Every score on this dataset is a score against unverified captions.
- Taigi and Hakka references are Mandarin renderings of the speech, not transcripts (`reference_type: mandarin_rendering`). A score in those two languages measures speech to Mandarin text, so it mixes recognition with translation. Do not report it as plain transcription accuracy.
- English captions are edited in places. The captions of Sustainable Footprints are rewritten rather than transcribed, so the maintainer left that episode out of scoring on 2026-12-26: ${footprints_scored} of its ${footprints_clips} clips are scored.
- Clips are cut at caption times. Two Hakka episodes whose caption timing is suspect keep their cut, so a clip may start or end with a word too many or too few (see [Caption timing](#caption-timing)).
- ${excluded} clips are flagged by automatic checks or by the maintainer and left out of scoring by default. About ${false_alarm_share} of the automatic exclusions are false alarms.

### Contents

${languages_en}

Each episode is one source video. Hours are audio duration. Scored clips are those with `scored` true, the only ones a score counts.

Scored clips use WER for English and CER otherwise, with chrF beside CER for Taigi and Hakka. Each language is reported on its own, with no cross-language total. Every score is computed against the broadcasters' unverified captions. Scoring, with normaliser `${normaliser_version}`, is described in `docs/scoring.md` of the GitHub repository.

```text
dataset.json                 the version of this copy
<config>/metadata.jsonl      one record per clip
<config>/audio/<id>.flac     16 kHz mono 16-bit FLAC
```

| Field | Meaning |
| --- | --- |
| `id` | Clip id: `<video id>_<start ms>_<end ms>` |
| `file_name` | Audio path, relative to `metadata.jsonl` |
| `text` | The reference: the cleaned caption, not normalised |
| `text_raw` | The caption as published |
| `language` | The programme's language config |
| `reference_type` | `verbatim` or `mandarin_rendering` |
| `scored` | Whether the clip counts towards a score |
| `flag`, `review`, `spoken_language` | Why it is not scored, who decided (`auto` or `manual`, the maintainer), and the language heard |
| `has_code_switch` | The reference holds Latin letters in a Han-script programme, or Han characters in an English one |
| `duration`, `source_video_id`, `start`, `end` | Length, and position in the source video in seconds |
| `channel`, `programme`, `episode`, `publish_date`, `genre` | The source programme |
| `rights_holder`, `license` | The rights holder and the licence YouTube shows |
| `verification`, `num_verifiers` | Always `caption_only` and 0: nobody checked the reference |
| `cleaning_version` | The version of the caption cleaning rules |

The other fields (`speaking_style`, `speaker_role`, `accent`, `reference_edited`, `norm_version`) are null or false for now, kept for later versions.

### How the references were made

Each video's references come from the caption track its broadcaster uploaded with it. YouTube's automatic captions are never used. The pipeline drops cues marked as music, removes sound tags and editorial brackets, and keeps punctuation, numbers and script as captioned: the result is `text`, and the caption as published is `text_raw`. It then merges consecutive cues into clips of 5 to 30 seconds that never cross a dropped cue or a pause longer than 1 second, and cuts the audio at those caption times. A clip's reference is the text of the cues whose midpoint lies inside it. No word of a reference was typed, corrected or checked by a person.

Every clip carries `reference_type`:

- `verbatim` (the Mandarin programmes 我們的島, 獨立特派員 and 公視P#新聞實驗室, and the English programmes): the captions are meant to be what was said, though editors leave out fillers and false starts, and some English captions are tidied.
- `mandarin_rendering` (the Taigi and Hakka programmes): the broadcasters caption Taigi and Hakka speech in Mandarin. The reference says in Mandarin what the speaker said in Taigi or Hakka, and its words, word order and number formats may all differ from the speech. A CER on these clips is the distance between an engine's Mandarin text and the broadcaster's Mandarin rendering. Lower is better, but it is not the share of Taigi or Hakka words recognised, and an engine that writes Taigi or Hakka characters, or romanisation, scores badly however well it hears.

### Caption timing

A caption track can run ahead of or behind its speech as a whole. A measurement from loudness alone, with no model and no caption text (`dataset/timing.py`), found four tracks off by 250 ms or more in version 0.2.0. A trial cut those four videos with and without a correction, ran engines on both cuts (26 runs in all), and applied a correction only where a rule fixed before the runs held in every reading. This version cuts these videos with a correction, recorded as `caption_timing` in `dataset/sources.yaml`:

${timing_en}

Two more Hakka tracks measured off their speech, but the trial did not support correcting them: 客家新聞雜誌 `nn7WZCnIeNg` and 誰來作客 `pX48VUVOTD4`. They keep the cut their captions give, with a note in `sources.yaml` that their timing is suspect. On their clips, an engine may be charged for a word at the start or end that the audio holds and the reference does not, or the reverse. The trial's design and verdict are in `docs/research/06-caption-timing-trial.md` of the GitHub repository.

### Which clips are scored

Every clip stays in the dataset. A clip the checks doubt keeps its audio and reference, carries its flag, and is left out of scoring by default. By language and reason:

${exclusions_en}

- `markup`: the reference holds text nobody said, such as caption timing, tags or a private-use glyph of the broadcaster's font.
- `repeated_cue`: a caption cue repeats the one before it word for word. The speaker may have said it twice, or the captions may show one utterance twice.
- `language_mismatch`: the speech is not in the programme's language. `spoken_language` says which it is.
- `reference_mismatch`: the reference does not follow the speech, for example the models hear almost no speech, or the captions are rewritten rather than transcribed.
- `boundary_mismatch`: words cross the cut. Where two captions touch, two unrelated models both leave out, or both add, words at the same end of the reference. Mandarin and English programmes only.

The maintainer's rows (`review: manual`) exclude the whole of Sustainable Footprints, whose captions are rewritten. `markup` and `repeated_cue` come from the captions alone. The other three compare each reference with transcripts by Whisper large-v3 and Qwen3-ASR-1.7B, and by Breeze-ASR-26 for Taigi programmes. The rules and thresholds are in `dataset/README.md` of the GitHub repository.

### How good the flags are

Precision was measured by reading model transcripts, not by listening, on the flags of the time ("Flagged when read"). Since then the maintainer has taken over the flags of Sustainable Footprints and the two re-cut videos were flagged again, so this version's counts can differ.

${precision_en}

Applying each row's rate to the automatic flags of this version, about ${false_alarms} of the ${excluded_auto} automatic exclusions (${false_alarm_share}) are false alarms. The rule that finds Mandarin in Taigi programmes is right about half the time: of ${taigi_rule_read} read, ${taigi_rule_real} were Mandarin or mixed with Mandarin (${taigi_rule_share}). The thresholds favour catching problems: a good clip wrongly excluded only makes the scored set smaller, while a clip in another language left in corrupts a language's score.

The checks miss:

- clips that mix languages but are mostly in the programme's language;
- edited captions that keep most of their words in the speech, such as 我們的島 captions without the speaker's fillers;
- single wrong or missing words in a caption;
- a word across a cut that only one of the two models hears, and every such cut in a Taigi or Hakka programme;
- any error in a Taigi or Hakka reference that is still in Mandarin, since a rendering can differ from any model's output in every word;
- background music, overlapping speakers and on-screen text, which no check looks for.

### Use

Download everything, or one language, after you accept the terms on this page:

```bash
hf auth login
hf download ${dataset_repo} --repo-type dataset --revision ${version_tag} --local-dir data
hf download ${dataset_repo} --repo-type dataset --revision ${version_tag} --local-dir data --include "nan-TW/*" --include dataset.json
```

Check the copy, write a manifest, run an engine and score it with twasr, from a checkout of the GitHub repository after `uv sync`, with `data` the folder downloaded above. `--cmd` is any command that prints the transcript, with `{audio}` and `{language}` filled in; `my-asr` stands for your own:

```bash
uv run twasr check-data data
uv run twasr manifest data -o runs/manifest.jsonl
uv run twasr run runs/manifest.jsonl -o runs/my-engine --cmd "my-asr --language {language} {audio}" --model-id my-engine --model-revision 1.0 --access private --dataset-revision ${version_tag}
uv run twasr validate runs/manifest.jsonl runs/my-engine
uv run twasr score runs/my-engine --dataset data -o results/my-engine
```

`twasr score` scores only the clips whose `scored` is true. It writes `summary.public.json`, with scores and counts, safe to share, and `private/`, with normalised texts and alignments, never to publish. How each reference model is run is in `adapters/README.md` of the GitHub repository.

Load it with `datasets`, which needs `torchcodec` to decode the audio:

```python
from datasets import load_dataset

ds = load_dataset("${dataset_repo}", "nan-TW", split="test", revision="${version_tag}")
scored = ds.filter(lambda clip: clip["scored"])
```

### Source videos

${sources_en}

### Versions

This copy is dataset version ${dataset_version}. Its commit carries two tags: `${version_tag}`, the name to cite with a score, and `${revision}`, the revision of the rebuild manifest whose SHA-256 is `${revision_sha256}`. `twasr score` writes that revision into every summary, and warns when the scored references differ from the manifest. A version names one set of clips, references and scoring statuses, and any change to them is a new version. Earlier versions stay downloadable by their tags unless removed at a rights holder's request.

The same clips can be rebuilt from the public videos with the pipeline in the GitHub repository, which checks every reference against the manifest's hashes. A download and a rebuild that both pass `twasr check-data` hold the same references. The audio files here are those of the build this version was uploaded from (ffmpeg ${ffmpeg}). A rebuild with the same ffmpeg version writes the same bytes; another version may encode the same sound into different bytes.

| Version | Tags | Clips | Scored | Changes |
| --- | --- | ---: | ---: | --- |
| 0.4.0 | `${version_tag}`, `${revision}` | 3,938 | 3,363 | 49 videos added, all uploaded in 2026, each cut to a 12-minute window of its captions, drawn by a seeded rule from a survey of the broadcasters' channels (`dataset/select.py`). Videos that failed a check after the build were replaced by reserves: their caption timing needed a correction or fit no single offset, fewer than half their clips were in the programme's language, or their English captions departed from the speech. A new flag reading: Mandarin heard in an English programme (`language_mismatch`). The 2,179 clips of 0.3.0 are unchanged, their audio byte for byte. |
| 0.3.0 | `v0.3.0`, `v0.3.0-69c5a33c` | 2,179 | 1,817 | Two videos re-cut with corrected caption timing: 客家新聞雜誌 `F8QY8oPtM-Y` (43 clips) and 台灣記事簿 `CS9gbgFOjDI` (43 → 39 clips), all with new ids and flagged again. New flag `boundary_mismatch`, which excludes 19 clips of The Chain Maker. The maintainer excluded Sustainable Footprints (`E_cGvcUsyaI`, 88 clips) whole. English scored 546 → 476, Taigi clips 371 → 367. The other 2,097 clips keep their audio byte for byte. |
| 0.2.0 | `v0.2.0`, `v0.2.0-a1f2a846` | 2,183 | 1,887 | First upload. |

### Results

Per-model scores are in the model registry of the [GitHub repository](${github}) (`adapters/models/`) and on the results page. Model outputs on this audio are not published; only scores and counts are. Those scores are computed against unverified broadcaster captions, and in Taigi and Hakka they measure Mandarin renderings.
