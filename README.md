<p align="center">
  <img src="assets/icon/icon-navy-512.png" width="128" alt="Taiwan ASR Benchmark">
</p>

# Taiwan ASR Benchmark

給台灣語音辨識生態共用的評測基準：用同一批資料、同一套計分方式，驗證任何語音辨識引擎在**台語、客語、繁體中文、英文**上的表現。

> 開發中。資料集、排行榜與 agent plugin 尚未發布，進度見 [`docs/plan.md`](docs/plan.md)。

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

## 資料來源與權利

音檔與字幕取自公共電視、公視台語台、客家電視與 TaiwanPlus 的公開節目，著作權屬於各權利人，本專案未取得授權。資料僅供研究與評測使用，不得再散布或用於訓練。

參考答案是各節目的字幕，未經人工校對。

權利人如需下架，請來信 miblue119@gmail.com 或在本 repo 開 issue，我們會在 7 天內處理。

## 授權

程式碼以 [Apache-2.0](LICENSE) 授權。資料不適用此授權，見上節。

## 參與

開發流程與規範見 [`AGENTS.md`](AGENTS.md)。
