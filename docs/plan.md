# Taiwan ASR Benchmark 實作計畫

日期：2026-12-25。依據：owner 最初的構想草稿（未收進 repo；其中 37 支影片已登記在 `dataset/sources.yaml`）與 `docs/research/01`–`05` 五份調查。
本檔是計畫，不含實作。每個 PR 一個分支，經 pull request 併入 `main`（GitHub flow）。

## 目標

讓台灣社群能用同一套資料與計分方式，驗證任何語音辨識引擎在台語、客語、繁體中文、英文上的表現，並提供一份可信的參考排行榜。

## 目前狀態（2026-12-27）

每一條都附可查的依據：檔案路徑或指令。分數不寫在這裡，見 `docs/language-codes.md`、`docs/api-baselines.md` 與各 `adapters/models/*.toml`。公開 repo 之前的工作（pull request、留言與 commit 歷史）保存在私人封存中；下文提到的 PR 留言都在那裡，以變更的主旨指稱。

**已完成並已併入 `main`**

- 工具鏈（`src/twasr/`）：normalizer 與計分器（含計分規則的修正與獨立稽核後的修正，稽核見 `docs/reviews/2026-12-25-scorer-audit/`）、引擎介面與三種驅動方式（含 agent session 找到的 CLI 缺口）、`twasr score` 與 `twasr compare`、報告檢視器，以及 agent plugin（`plugins/twasr/`）。`uv run pytest -q`、`uv run ruff check`、`uv run ruff format --check` 在 `main` 上皆通過。
- 資料管線、來源登記，以及參考答案清理與可疑片段標記：`dataset/sources.yaml` 是權利資訊唯一的家，管線在 `dataset/`。
- **資料集 0.3.0**（處理字幕與音訊對不齊的片段）：字幕時間校正試驗之後，校正兩支影片並重切 82 段。版本號在 `dataset/sources.yaml` 的 `version` 與 `dataset/rebuild_manifest/params.json` 的 `dataset_version`；段數在 `dataset/rebuild_manifest/segments.jsonl`（2,179 行）。方法見 `dataset/README.md`〈Caption timing〉，試驗見 `docs/research/06-caption-timing-trial.md`。
- 資料集 0.3.0 已上傳 Hugging Face `open-taiwan-speech/taiwan-asr-benchmark`，申請制（gated）。上傳工具是 `dataset/push.py`，細節見下方步驟 5 的狀態。
- **資料集 0.4.0**（擴充來源）：新增 49 支 2026 年上傳的影片，每支只取字幕中 12 分鐘的一段，共 86 支影片、3,938 段（計分 3,363 段）、19.13 小時（計分 16.46 小時）；0.3.0 的 2,179 段與音檔不變。華語 1,070 段（計分 1,040）、21 支影片、3 個節目；英語 1,067 段（951）、21 支（20 支有計分片段）、4 個計分節目；台語 735 段（623）、20 支、2 個節目；客語 1,066 段（749）、24 支、3 個節目。新影片由 `dataset/select.py` 依固定種子從頻道清單抽出，建置後未通過檢查的影片換成備選，名單與原因在 `dataset/selection/0.4.0/replacements.tsv`。段數在 `dataset/rebuild_manifest/segments.jsonl`（3,938 行）。上傳 Hugging Face 待 owner 審查。
- 0.4.0 的預覽執行：結果頁的 20 個模型與 5 個實驗項目，0.3.0 的片段沿用 0.3.0 的輸出（逐行相同，過濾回 0.3.0 的片段後重算的分數與 0.3.0 的 `summary.public.json` 完全一致），新增的片段在 2026-12-26 至 27 以相同的模型版本、解碼設定與 adapter 程式另外執行，兩者拼起來。跨模型的語言檢查排除了 2 個新增片段（多數模型聽到的是華語），列在 `dataset/review.tsv`。結果頁與公開檢視器已建置但未部署，待 owner 審查。
- 17 個開放權重模型的 adapter 與登記表：`uv run python -m adapters list` 列出 25 筆，其中 17 筆是開放權重的參考模型、3 筆商用 API、5 筆標為實驗的項目。
- 三個商用 API 的 adapter 與 2026-12-26 預覽執行的紀錄：`adapters/models/{gpt-transcribe,gemini-transcribe-1,scribe-v3}.toml` 各有一筆 `[[api.runs]]`，細節見 `docs/api-baselines.md`。
- 17 個開放權重模型與 3 個 API 都已在 2026-12-26 的預覽資料上跑完整份資料。逐句結果的去向見 D11，所以 repo 裡看得到的是紀錄：三個 API 的 `[[api.runs]]`、`docs/api-baselines.md`、`docs/language-codes.md` 的完整執行表，以及 `docs/research/06-caption-timing-trial.md` 逐一列出的試驗執行。
- 資料集 0.3.0 的預覽分數已寫進登記表：25 個登記檔各有一筆 `[[results]]`，以 `python -m adapters record-result` 從 `summary.public.json` 寫入。0.4.0 的預覽分數也已用同一指令寫入，在 0.3.0 那筆旁邊各加一筆 0.4.0 的紀錄。
- 語言代碼送什麼、改變什麼（含依原廠的方式執行 Taiwan Tongues，以及 Breeze-ASR-26 如何處理英文）：`docs/language-codes.md`。
- 模型出處與釋出日期：25 個登記檔都有 `[provenance]`，`uv run python scripts/check_provenance.py` 可重查 Hub 上的日期。
- 模型調查的更正：`docs/research/04-models.md` 第 9 節，記錄實跑之後調查的哪些結論要改。
- 結果頁：`twasr announce` 從計分結果寫出一頁中英文、可分享的結果頁，只含分數與計數（`src/twasr/announce/`，說明見 `docs/announce.md`）。
- 線上報告的建置工具（`hosted/`，見 D11）：僅擁有者可看的完整報告（`hosted/preview.toml`），以及公開逐句檢視網站（`hosted/public.toml`），純靜態，每個語言抽 100 句。

**尚未釋出（分支存在）**

- 排行榜：計分管線、投稿流程與 Space，在 `feat/leaderboard` 分支，需你審查。
- 速度（RTFx）量測：在 `feat/speed-rtfx` 分支，已延後，見〈決定〉。

**決定**

- 速度（RTFx）量測在 2026-12-26 由 owner 延後。設計留在 `feat/speed-rtfx` 分支，該分支的 PR 在 2026-12-26 的留言記錄了停在哪裡：當天沒有任何計時執行，分支未動。
- 參考答案不做人工校對（D3，2026-12-25 owner 決定，`AGENTS.md` 同此日期）。每一句的 `verification` 一律 `caption_only`、`num_verifiers` 為 0，由 `dataset/build.py` 寫入（第 260 至 261 行），說明在 `dataset/README.md`〈Data directory layout〉。

**還沒做**

- 資料定版之後，每個模型要正式重跑一次。目前的預覽結果不是評測結果：0.3.0 的輸出是把預覽執行與 82 段重切片段的試驗執行拼起來的，沒有重跑任何模型（見 `docs/research/06-caption-timing-trial.md`〈Applied in 0.3.0〉，以及每個 `summary.public.json` 的 `run.notes`）。0.4.0 的這次執行同樣是拼起來的，不是正式重跑：0.3.0 的 2,179 段沿用 0.3.0 的輸出，只有新增的 1,759 段另外執行。
- 步驟 9（排行榜）與步驟 10（launch）的項目，以及下架演練。

## 調查後，草稿需要改的四件事

1. **不能替公視／客台的音檔掛上 CC0 類開放授權。** 公視保留所有權利，37 支草稿影片都是標準 YouTube 授權，台灣沒有資料探勘例外。改為申請制、研究限定、可下架，見「設計」。詳見 `research/02-licensing.md`。
2. **台語、客語字幕是華語語意，不是逐字稿。** 這兩個語言的任務實際上是「語音 → 華語文字」，單看 CER 會過嚴。詳見 `research/01-source-probe.md`、`research/03-methodology.md` 第 3 節。
3. **來源太集中。** 每個語言只有一到兩個節目，英文來源（TaiwanPlus）多為母語人士，不是台灣腔。
4. **草稿列的 Taiwan Tongues repo 是微調用的 checkpoint**，評測要改用 `adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0`。

## 設計

### 資料：同一批片段，兩種取得方式

2026-12-25 owner 決定：v1 的資料就是草稿的 37 支影片。授權風險已知悉（見 `research/02-licensing.md` 選項 b），以申請制、研究限定、可下架的方式處理。

| 取得方式 | 內容 | 位置 |
| --- | --- | --- |
| 申請制下載 | 切好的音檔、參考答案、每句的來源與時間 | Hugging Face `open-taiwan-speech/taiwan-asr-benchmark`，gated |
| 自行重建 | 37 個影片連結、每句起訖時間、答案雜湊值、重建腳本 | GitHub repo，公開 |

兩種方式必須產生同一份資料：重建腳本逐句核對雜湊，並回報取回幾句。Hugging Face 上的資料若被要求下架，重建方式仍然可用。

Hugging Face 資料集的條件：
- 申請時須填姓名、單位、用途，並同意：僅限研究與評測、不得再散布、不得用於訓練。
- 資料集卡載明著作權屬於公視、客家電視、TaiwanPlus，本專案未取得授權，權利人可隨時要求下架，並列出聯絡方式與處理時限。
- 授權標籤用 `other`，不掛任何 Creative Commons 授權。
- 每一句保留來源影片 ID 與時間，權利人要求時可以只撤掉特定節目。

每個來源在 `dataset/sources.yaml` 登記一次：網址、權利人、語言、參考答案型態。之後若加入乾淨授權的來源（Common Voice、CC-BY 演講）或取得書面授權，只需新增或修改登記，管線不變。這些擴充不在 v1 範圍。

### 任務與指標

| 語言 | config | 任務 | 主指標 | 並列 |
| --- | --- | --- | --- | --- |
| 繁體中文 | `zh-TW` | 逐字轉寫 | CER（漢字與英數詞混合計算） | 繁體正確度 |
| 英文 | `en` | 逐字轉寫 | WER | — |
| 台語 | `nan-TW` | 語音 → 華語文字 | CER | chrF |
| 客語 | `hak-TW` | 語音 → 華語文字 | CER | chrF |

- 各語言分開報告，不做跨語言總分。近似 95% 區間以「集」為區塊計算，比較兩個系統時另附符號翻轉檢定（見 `docs/scoring.md`）。
- 每一句的 `reference_type` 欄位標明參考答案是 `verbatim` 還是 `mandarin_rendering`，之後加入台文／客語漢字逐字稿時不必改結構。
- Normalization 九個步驟見 `research/03-methodology.md` 第 8 節，版本釘在 `twasr.normalize.__version__`，結果檔會記錄該版本。
- 音檔：16 kHz 單聲道 FLAC，以 audio folder 形式上傳（`<config>/metadata.jsonl` 加 `<config>/audio/<id>.flac`），不轉 Parquet：下載後的資料夾與重建結果同一格式，twasr 可直接檢查與執行，FLAC 也能逐檔與重建比對雜湊。片段 5–30 秒。原始文字照存，計分時才正規化。

### 引擎介面

引擎不需要 import 我們的程式。我們給 `manifest.jsonl`（不含答案），引擎寫回 `predictions.jsonl`（`{"id","text"}`）和 `run.json`。缺漏的 id 以空字串計分。規格見 `research/05-tooling.md` 第 9 節。

### Repo 結構

採用 `research/05-tooling.md` 第 8 節的樹狀結構：`src/twasr/`（CLI 與計分）、`dataset/`（建置管線）、`adapters/`（基準模型）、`plugins/twasr/`（Claude Code 與 Codex 共用的 skill）、`leaderboard/`、`AGENTS.md` 為主、`CLAUDE.md` 只引用它。

## 需要你決定的事

| # | 決定 | 我的建議 |
| --- | --- | --- |
| D1 | 37 支影片的片段如何提供 | **已決定**：Hugging Face 申請制加研究限定加下架管道，GitHub 另提供連結與重建腳本 |
| D9 | 下架聯絡方式與處理時限 | **已決定**：miblue119@gmail.com 加 GitHub issue，7 天內處理 |
| D10 | 申請是自動核准還是人工審核 | **已決定**：自動核准；必填欄位（姓名、單位、用途）與同意條款不可省 |
| D2 | 是否聯絡公視基金會、客委會、數發部請求授權 | 聯絡。只要求每語言數小時、僅供評測，是很小的請求；客委會最可能答應 |
| D3 | 誰來人工校對參考答案 | **已決定**：不做人工校對，以 YouTube 字幕為準。`verification` 一律為 `caption_only`，品質把關只靠自動標記，資料集卡與排行榜須明寫 |
| D4 | 計分時是否先轉簡體再比對 | **已決定**：轉換後比對，輸出簡體不扣分；繁體正確度僅為參考欄位。轉換只發生在計分器內部 |
| D5 | 台語／客語定義為「語音 → 華語文字」 | 接受，並在榜上明寫此限制 |
| D6 | 名稱不帶年份 | 用 `Taiwan-ASR-Benchmark`，以資料集版本號（`v1.0`）區分年度 |
| D7 | 商用 API | **已決定**：加入 Google `gemini-transcribe-1`、OpenAI `gpt-transcribe`、ElevenLabs `scribe_v3` |
| D11 | 逐句辨識結果放哪裡 | **已決定**：辨識結果近似節目逐字稿，不進 git。存於本機 `runs/`，上傳至申請制的 Hugging Face dataset，條款與主資料集相同。**2026-12-26 擁有者決定**：另以完整報告（逐句音檔、參考字幕、各模型輸出、來源與發現）上線於 Cloudflare Pages（`hosted/preview.toml`），加存取控制、僅擁有者可看。另有公開逐句檢視網站（`hosted/public.toml`，純靜態網站），每個語言從計分的句子隨機抽 100 句（依集分層、固定亂數種子，與模型表現無關），顯示參考字幕、本專案各次執行的輸出與對齊；不放音檔，聲音從電視台自己的 YouTube 影片播放。兩個網站都由磁碟上的檔案建置後直接部署，內容不進 git，適用 `dataset/README.md` 的下架流程。公開更多句子、音檔或其他執行的輸出，需要擁有者另行決定 |
| D8 | 圖示定稿 | 見 `assets/icon/` |

其餘可以在對應的 PR 審查時再定。

## 步驟順序與相依

```
1 scaffold
 ├─ 2 normalize+score ─┐
 ├─ 3 contract+cli ────┼─ 6 report ─┐
 └─ 4 source registry ─┴─ 5 dataset ┼─ 7 baselines ─ 9 leaderboard ─ 10 launch
                                    └─ 8 plugin ───────────────────┘
```

每一步是一個 PR。步驟 2、3、4 互相獨立，可平行。需要你審查才能合併的：步驟 5（參考答案品質）、步驟 9、步驟 10（公開）。

### 步驟 1 `chore/scaffold`（已併入）
- [x] 檔案：`pyproject.toml`、`uv.lock`、`.python-version`、`LICENSE`（Apache-2.0）、`AGENTS.md`、`CLAUDE.md`、`README.md`、`.github/workflows/ci.yml`、`.gitignore`
- [x] 變更：可安裝的空套件 `taiwan-asr-benchmark`，指令 `twasr --version`；Python ≥ 3.11
- [x] 驗證：全新 clone 後 `uv sync && uv run twasr --version` 成功（印出 `twasr 0.0.1`）；CI 綠燈

### 步驟 2 `feat/normalize-score`（已併入；計分規則的修正與獨立稽核後的修正也已併入）
- [x] 檔案：`src/twasr/normalize/`、`src/twasr/score.py`、`tests/`、`docs/scoring.md`（每個方法附引用）
- [x] 變更：四個語言的 normalizer；CER／WER／chrF；逐句與逐語言結果；信賴區間（已改為區塊 t 區間加符號翻轉檢定，見 `docs/scoring.md`〈Intervals〉）
- [x] 單元驗證：每個 normalization 步驟有黃金案例（`tests/test_normalize.py`、`test_han_numbers.py`、`test_script_fold.py`、`test_score.py`）
- [ ] 實測驗證：用我們的計分器重算一個公開數字。Whisper large-v3 在 Open ASR Leaderboard 某英文測試集的 WER，差距需在 0.1 個百分點內；不符就先查原因。目前只做到與釘住的 leaderboard 計分器在 LibriSpeech test-clean 上 S／D／I／N 相同；`docs/scoring.md`〈Measured score changes〉明寫這不等於重現對方公布的數字

### 步驟 3 `feat/contract-cli`（已併入；agent session 找到的 CLI 缺口也已補上）
- [x] 檔案：`src/twasr/contract.py`、`src/twasr/drivers/`、`src/twasr/cli.py`、`src/twasr/schemas/`、`docs/adapter-contract.md`
- [x] 變更：`twasr validate | run | score`；三種驅動方式（`drivers/python.py`、`openai_http.py`、`command.py`）
- [x] 單元驗證：缺 id 以空字串計分；重複 id 與格式錯誤會被拒絕
- [x] 實測驗證：這一步的 PR 留言（commit 主旨 `feat(contract): add engine contract, drivers and CLI`）記錄了在全新 venv 用 wheel 實跑三種驅動方式、固定字串假引擎與 OpenAI 形狀的 stub，中途 SIGKILL／SIGINT 後續跑輸出逐位元組相同，20 個格式錯誤的案例被 `twasr validate` 擋下

### 步驟 4 `feat/source-registry`（已併入；之後的資料品質修正也已併入：參考答案清理與可疑片段標記、字幕與音訊對不齊的片段）
- [x] 檔案：`dataset/sources.yaml`、`dataset/build.py`、`dataset/README.md`
- [x] 變更：登記表結構與驗證；下載（指定原始音軌）→ 依字幕切段 → 清理括號補字 → 輸出清單。以草稿 37 支影片產生完整片段與重建清單
- [x] 單元驗證：沒有權利人欄位的來源無法通過（`tests/test_registry.py`）；放進 GitHub 的重建清單不含字幕文字，只有雜湊（`tests/test_manifest.py` 會對任何漢字失敗）
- [ ] 實測驗證：在乾淨環境重建一次，回報 37 支中成功取回幾支、幾句。建置報告記錄 37 支全數取回；人工聽的部分已由 D3（不做人工校對）取代，改由 `dataset/flag.py` 的自動標記把關

### 步驟 5 `feat/dataset-v0`（依賴步驟 4；受 D3、D9、D10 影響；需你審查）
- [ ] 檔案：`dataset/card.md`、`dataset/push.py`、`dataset/rebuild_manifest/`
- [ ] 變更：人工校對參考答案；把 37 支影片的片段推上 `open-taiwan-speech/taiwan-asr-benchmark`，先 private，再開啟 gated 與申請欄位；重建清單放進 GitHub
- [x] 規模：依實測約為台語 1.9、客語 2.5、華語 3.3、英文 2.9 小時（有字幕的時數，清理後會略少）。資料集 0.3.0 實測為台語 1.85、客語 2.53、華語 3.15、英文 3.01 小時，合計 10.52 小時、2,179 段，計分 1,817 段（建置報告 `data/build_report.json` 的 `languages`）。資料集 0.4.0 實測為台語 3.60、客語 5.39、華語 4.81、英文 5.33 小時，合計 19.13 小時、3,938 段，計分 3,363 段、16.46 小時
- [ ] 實測驗證：`datasets.load_dataset` 能讀四個 config；每句都有 `source_video`、`start`、`end`、`rights_holder`、`reference_type`、`verification`
- [ ] 一致性驗證：在另一個乾淨環境用重建腳本產生資料，逐句雜湊與 Hugging Face 上的版本 100% 相同；同一個模型在兩份資料上的分數差距在信賴區間內
- [ ] 下架演練：從資料集移除單一節目的所有句子並升版本號，流程寫進 `dataset/README.md`
- [x] 字幕時間校正（資料集 0.3.0，2026-12-26 owner 授權依試驗結果套用）：`F8QY8oPtM-Y`（早 910 ms）與 `CS9gbgFOjDI`（每分鐘漂移 64 ms）依量測值校正後重切。`nn7WZCnIeNg`（早 590 ms）在計分片段上沒有改善，`pX48VUVOTD4`（晚 280 ms）未在每種計數方式下通過，兩者維持原切點，並在 `sources.yaml` 註記時間可疑。方法見 `dataset/README.md`〈Caption timing〉，試驗設計與每個引擎的結果見 `research/06-caption-timing-trial.md`

狀態（2026-12-26，`data/hf-upload` 已併入）：
- 已上傳到 private 的 `open-taiwan-speech/taiwan-asr-benchmark`：0.3.0 版 2,179 段、10.52 小時，tag `v0.3.0` 與 `v0.3.0-69c5a33c`；0.2.0 版（2,183 段）留在 tag `v0.2.0` 與 `v0.2.0-a1f2a846`。公開前已改寫 Hub 歷史：每版只剩一個 commit，資料卡都是目前的措辭，0.2.0 的資料卡標明已被 0.3.0 取代。另建 private 的 `open-taiwan-speech/taiwan-asr-benchmark-results`，只有 0.2.0 時的資料卡。上傳工具是 `dataset/push.py`，資料卡範本在 `dataset/card/`（不是 `dataset/card.md`）。
- Hub 上目前是 0.3.0；0.4.0 待 owner 審查後才上傳，指令見 `dataset/README.md`〈Publish to Hugging Face〉。
- 2026-12-26 已在 private 狀態下開啟申請制（自動核准，API 讀回 `gated: auto`）。轉為公開由你操作，步驟見 `dataset/README.md` 的 Going live。
- 「人工校對參考答案」已由 2026-12-25 的決定取代：參考答案是電視台字幕，不經人工校對；可疑片段由自動檢查排除。
- 一致性：同一版 ffmpeg 從快取原始檔重建，2,183 個 FLAC 與四個 metadata 檔逐位元組相同（實測）。不同 ffmpeg 版本或重新下載的原始檔未實測。
- 下架：`sources.yaml` 的 `withdrawn:` 加上 `dataset.push dataset --withdraw` 與 `dataset.push results --withdraw`，只在本機假 Hub 的測試中演練過。`dataset.push dataset --withdraw` 的壓縮歷史與重建 tag 已在真實 repo 上跑過一次（上述歷史改寫），刪除節目的部分沒有。

### 步驟 6 `feat/report-viewer`（已併入）
- [x] 檔案：`src/twasr/report/`
- [x] 變更：`twasr report` 產生單一 HTML：總表、逐句對齊（替換／插入／刪除上色）、本機音檔播放、依錯誤率排序與篩選；另有只含分數與圖表的 `--shareable`
- [x] 實測驗證：這一步的 PR（commit 主旨 `feat(report): add twasr report viewer`）以 Playwright 驅動 headless Chrome 152 與 Firefox，對 8 個 run、2,183 句的報告實測，開啟、翻頁、從 `file://` 播放 FLAC 皆正常，無 console error；當時資料集只有 2,179 段，沒有 3,000 句的報告可測（0.4.0 有 3,938 段）

### 步驟 7 `feat/baselines`（模型與 API 的 adapter、API 預覽執行的紀錄已併入；`leaderboard/` 仍在 `feat/leaderboard` 分支）
- [ ] 檔案：`adapters/` 已完成；`leaderboard/submissions/`、`leaderboard/results/` 在 `feat/leaderboard` 分支
- [x] 變更：本機可跑的模型各一個 adapter，在 RTX 3090 上跑完整份資料（17 個開放權重模型加 3 個 API，見上方〈目前狀態〉）。名單見 `research/04-models.md`
- [x] 前置檢查：Breeze-ASR-26 的 5 句冒煙結果記在 `adapters/models/breeze-asr-26.toml` 的 `[smoke]`；BlackBear 已取得權限，登記檔釘住 revision
- [ ] 實測驗證：每個模型的結果檔含模型 revision 與 normalizer 版本（`summary.public.json` 的 `run.model_revision` 與 `normaliser_version`，已確認）；「同一模型重跑兩次分數一致」只在三個 API 上量過，而且它們不是決定性的（見 `docs/api-baselines.md`〈Repeatability〉），開放權重模型尚未重跑驗證
- [x] 標註：BlackBear 的 `contamination` 為 `high`；不支援的語言在登記表標 `unsupported`，`uv run python -m adapters list` 可看

### 步驟 8 `feat/plugin`（已併入）
- [x] 檔案：`plugins/twasr/`、`.claude-plugin/marketplace.json`、`.agents/plugins/marketplace.json`
- [x] 變更：兩個 skill：`taiwan-asr-benchmark`（安裝、資料、adapter、執行、計分、報告）與 `taiwan-asr-benchmark-submit`。原訂四個 skill 合併的理由見 `plugins/twasr/README.md`
- [x] 實測驗證：這一步的 PR（commit 主旨 `feat(plugin): add twasr agent skills`）跑了 8 個 headless Claude Code session 與 2 個 Codex session，涵蓋 Python 函式與 OpenAI 相容端點、中英文與兩個對抗性要求；找到三個 skill 缺口並修好，第二輪確認。用的是合成資料與假引擎，不是評測資料

### 步驟 9 `feat/leaderboard`（依賴步驟 7；需你審查）
- [ ] 檔案：`leaderboard/space/`、`.github/workflows/score-submission.yml`、PR 範本
- [ ] 變更：投稿者把預測檔上傳到申請制的結果 dataset，PR 只附模型資訊與指向預測檔的位置；維護者端重新計分。Space 用純 Gradio 讀分數，先建成 private
- [ ] 下架：每句結果帶來源影片 ID，撤下某節目時，資料集與所有模型在該節目的結果一併移除
- [ ] 實測驗證：開一個測試投稿 PR，CI 產生的分數與本機一致；竄改過的預測檔（缺 id）被正確計分而非報錯

### 步驟 10 `docs/launch`（依賴全部；需你審查）
- [ ] 檔案：`README.md`、資料集卡、`docs/scoring.md`
- [ ] 變更：使用說明、限制聲明、引用格式、下架聯絡方式；把資料集與 Space 轉為公開
- [ ] 驗證：一位沒參與的人照 README 從零跑出一個模型的分數

## 尚未證實

- Hugging Face 上的資料未經權利人授權，可能被要求下架；屆時只剩重建方式可用。
- 公開測試集被拿去訓練的程度。v1 沒有隱藏測試集，榜單會標示每個模型的訓練資料揭露情況。
- 重建方式會隨影片下架而衰減，不同時間重建的人可能拿到不同的句子集合。
- ~~Qwen3-ASR 台語輸出是否為簡體、Taiwan Tongues 台語輸出型態，都還是推測，步驟 7 實跑才知道。~~ 已證實（模型 adapter 實跑，以及之後的模型調查更正）：Qwen3-ASR 給台語音檔會用簡體寫台語用字，Taiwan Tongues 的原始輸出是繁體、台語與客語都寫成華語轉寫。見 `docs/research/04-models.md` 第 9 節與 `docs/language-codes.md`；`uv run python -m adapters list` 的 `zh script` 欄也看得到。
- ~~瀏覽器播放本機音檔的行為未實測。~~ 已證實（步驟 6 的實測）：headless Chrome 152 與 Firefox 都能從 `file://` 播放報告連到的 FLAC，無 console error。
- 重建與下載兩種方式的音檔編碼差異：上傳資料集到 Hugging Face 的那次變更實測同一版 ffmpeg 從快取原始檔重建的 FLAC 與上傳版逐位元組相同；不同 ffmpeg 版本、以及重新下載的原始檔，仍未實測。
- 0.3.0 的字幕軌中，除 `nn7WZCnIeNg` 與 `pX48VUVOTD4` 外，未校正的字幕軌與語音的偏移都在 250 ms 以內或無法量測（兩支英文節目）。0.4.0 新增的字幕軌都以 `dataset.timing` 量過，量出需要校正、或沒有單一偏移能對齊的影片都換成備選；250 ms 以下的偏移是否影響分數，只有一個對照（`KRKnBpB00UU` 移 200 ms 無可測變化）。
