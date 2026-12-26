<p align="center">
  <img src="assets/icon/icon-navy-512.png" width="128" alt="Taiwan ASR Benchmark">
</p>

# Taiwan ASR Benchmark

給台灣語音辨識生態共用的評測基準：用同一批資料、同一套計分方式，驗證任何語音辨識引擎在**台語、客語、繁體中文、英文**上的表現。

- **評測結果**：[taiwan-asr-benchmark.pages.dev](https://taiwan-asr-benchmark.pages.dev/)，20 個語音辨識模型在四種語言上的初步結果。
- **資料集**：[open-taiwan-speech/taiwan-asr-benchmark](https://huggingface.co/datasets/open-taiwan-speech/taiwan-asr-benchmark)（Hugging Face，需申請，自動核准，僅限研究用途）。
- **聯絡**：[Threads @miblue119](https://www.threads.com/@miblue119) 或 miblue119@gmail.com。

排行榜尚未發布，進度見 [`docs/plan.md`](docs/plan.md)。

## 評測內容

| 語言 | 任務 | 主指標 |
| --- | --- | --- |
| 繁體中文 | 逐字轉寫 | 字元錯誤率（CER） |
| 英文 | 逐字轉寫 | 詞錯誤率（WER） |
| 台語 | 語音 → 華語文字 | CER，並列 chrF |
| 客語 | 語音 → 華語文字 | CER，並列 chrF |

台語與客語的參考答案來自電視字幕，是華語語意而非台文／客語漢字逐字稿，分數應以此理解。

## 安裝

```bash
git clone https://github.com/open-taiwan-speech/Taiwan-ASR-Benchmark
cd Taiwan-ASR-Benchmark
uv sync
uv run twasr --version
```

需要 Python 3.11 以上與 [uv](https://docs.astral.sh/uv/)。

## 用 coding agent 評測

在自己引擎的 repo 裡開 Claude Code 或 Codex，裝上 twasr plugin，說「幫我用 Taiwan ASR Benchmark 評測這個引擎」就行。agent 會安裝工具、取得資料、替引擎寫 adapter、先用少量片段驗證，再跑完整份資料、計分、產生報告，並說明分數的意義與限制。

```bash
# Claude Code
claude plugin install twasr --marketplace open-taiwan-speech/Taiwan-ASR-Benchmark
# Codex
codex plugin marketplace add open-taiwan-speech/Taiwan-ASR-Benchmark && codex plugin add twasr@taiwan-asr-benchmark
```

安裝後開新的 session。plugin 的內容、規則與狀態見 [`plugins/twasr/README.md`](plugins/twasr/README.md)。

## 使用方式

1. 確認手上的資料就是評測資料，再寫出引擎要讀的 manifest：

	```bash
	twasr check-data data
	twasr manifest data -o manifest.jsonl
	```

	`twasr check-data` 逐段比對 id、參考答案的雜湊、計分狀態與音檔格式，只印出 id 與數量，不印文字。`twasr manifest` 加上 `--per-language 5` 會寫出每種語言 5 段、涵蓋長短片段的冒煙測試 manifest。

2. 讓引擎讀 `manifest.jsonl`，寫出 `predictions.jsonl` 與 `run.json`。可以自己寫，也可以交給 `twasr run` 呼叫引擎。格式見 [`docs/adapter-contract.md`](docs/adapter-contract.md)。

	```bash
	twasr run manifest.jsonl -o runs/my-engine \
		--python my_engine:transcribe \
		--model-id my-org/my-model --model-revision v1.2.0 --access open-weights
	```

3. 對照資料集計分：

	```bash
	twasr score runs/my-engine --dataset data -o scores/my-engine
	```

	終端機會列出每個語言的錯誤率、以「集」為區塊的 95% 區間、替換／刪除／插入數、計分句數、缺漏與失敗的預測數。只跑了部分片段時，加上 `--manifest` 指定該次用的 manifest。

4. 比較兩個引擎：

	```bash
	twasr compare scores/engine-a scores/engine-b
	```

	兩次計分的句子、參考答案或 normalizer 版本不同時，`twasr compare` 會拒絕比較。

5. 產生報告，逐句看各引擎的輸出：

	```bash
	twasr report scores/engine-a scores/engine-b --dataset data --raw runs/engine-a runs/engine-b
	```

	寫出單一 HTML 檔，直接從硬碟開啟，不需伺服器也不連網。預設檔名 `twasr-report.private.html` 含參考答案與辨識結果全文，只能留在本機；`--shareable` 只保留分數與圖表，可以分享。說明見 [`docs/adapter-contract.md`](docs/adapter-contract.md#view-runs-in-a-report)。

	給一般讀者看的成果頁用 `twasr announce scores/* --dataset data -o index.html`：只有分數與圖表，文字由文案檔決定，每個數字與論斷都在建置時核對。說明見 [`docs/announce.md`](docs/announce.md)。

`twasr score` 寫出兩個檔案：

| 檔案 | 內容 | 可否公開 |
| --- | --- | --- |
| `summary.public.json` | 分數、計數、模型與資料集識別資訊，不含任何文字 | 可以公開、提交到 git |
| `private/utterances.private.jsonl` | 每句正規化後的參考答案、辨識結果與對齊 | 不可公開。內容近似節目逐字稿，只能留在本機 |

`private/` 資料夾內附 `.gitignore`，`git add` 不會收進它。資料集複核標為不計分（`"scored": false`）的片段預設不計分，`--include-excluded` 可一併計分，用來看排除的影響。

## 資料來源與權利

音檔與字幕取自公共電視、公視台語台、客家電視與 TaiwanPlus 公開播出的節目，節目內容版權屬各電視台所有。每一支來源影片的連結與權利資訊記錄在 [`dataset/sources.yaml`](dataset/sources.yaml)。資料集是小型評測集，僅供研究與評測使用，不得再散布或用於訓練模型，取得方式見 [`dataset/README.md`](dataset/README.md)。

參考答案是各節目的字幕，未經人工校對。

權利人對本專案如有任何疑問或要求，請來信 miblue119@gmail.com，將盡速處理。

## 授權

程式碼以 [Apache-2.0](LICENSE) 授權。資料不適用此授權，見上節。

## 參與

開發流程與規範見 [`AGENTS.md`](AGENTS.md)。
