---
pretty_name: Taiwan ASR Benchmark results
license: other
viewer: false
tags:
- benchmark
- evaluation
${gating}
---

# Taiwan ASR Benchmark results

[中文](#中文) · [English](#english)

## 中文

這個 repo 存放各模型在 [Taiwan ASR Benchmark](https://huggingface.co/datasets/${dataset_repo}) 上的逐句辨識結果與計分檔，包括參考模型與社群投稿。好的引擎輸出幾乎就是節目的逐字稿，所以這些檔案與資料集同樣申請制、條款相同：只用於研究與評測，不再散布，不用於訓練或調整模型。公開的只有分數與統計數字（`summary.public.json`），排行榜由維護者重新計分產生。

目前還沒有任何結果，排行榜上線後才會放入。

### 目錄結構

每次執行放在以模型與資料集版本命名的資料夾：

```text
<model>/<dataset revision>/
    run.json                                          模型 id 與 revision、解碼設定、硬體
    predictions.jsonl                                 每個片段一行 {"id", "text"}，twasr run 的輸出
    summary.public.json                               分數與統計，twasr score 的輸出
    private/utterances.private.jsonl                  每句正規化後的參考答案、辨識結果與對齊
    include-excluded/summary.public.json              加上 --include-excluded 的計分
    include-excluded/private/utterances.private.jsonl
```

- `<model>`：參考模型用 GitHub repo `adapters/models/` 中的名稱，例如 `whisper-large-v3`；社群投稿用投稿時登記的名稱。
- `<dataset revision>`：資料集版本，例如 `${revision}`。它是資料集 repo 的 tag，也是 `twasr score` 寫進 `summary.public.json` 的 `dataset.rebuild_manifest.revision`。只放 `matches` 為 true 的結果。

`summary.public.json` 記錄 `predictions.jsonl` 與 `private/utterances.private.jsonl` 的 SHA-256，`twasr compare` 與排行榜會核對。重新計分：

```bash
uv run twasr score <model>/<dataset revision> --dataset data -o rescored/<model>
```

### 下架

權利人可寄信到 miblue119@gmail.com，或在 ${github}/issues 開 issue，7 天內處理。節目被撤下時，所有結果檔中該節目片段的每一行都會刪除，受影響的 `summary.public.json` 一併刪除、待重新計分，repo 歷史也會壓縮，舊內容無法再取得。

已撤下的節目：

${withdrawn_zh}

## English

This repository holds per-utterance model outputs and scored files on [Taiwan ASR Benchmark](https://huggingface.co/datasets/${dataset_repo}), from reference runs and community submissions. A good engine's output is close to a transcript of the programme, so these files are gated under the dataset's own terms: research and evaluation only, no redistribution, no training or tuning of any model. Only scores and counts (`summary.public.json`) are public, and the leaderboard is rescored by the maintainers from these files.

It holds no results yet. The leaderboard work will fill it.

### Layout

Each run has a folder named by model and dataset revision:

```text
<model>/<dataset revision>/
    run.json                                          model id and revision, decoding settings, hardware
    predictions.jsonl                                 one {"id", "text"} line per clip, as twasr run writes it
    summary.public.json                               scores and counts, as twasr score writes it
    private/utterances.private.jsonl                  normalised reference, hypothesis and alignment per clip
    include-excluded/summary.public.json              scored with --include-excluded
    include-excluded/private/utterances.private.jsonl
```

- `<model>`: for reference runs, the model's name in `adapters/models/` of the GitHub repository, such as `whisper-large-v3`; for community runs, the name in the submission.
- `<dataset revision>`: the dataset revision, such as `${revision}`. It is a tag of the dataset repository and the `dataset.rebuild_manifest.revision` that `twasr score` writes into `summary.public.json`. Only results whose `matches` is true belong here.

`summary.public.json` records the SHA-256 of `predictions.jsonl` and of `private/utterances.private.jsonl`, which `twasr compare` and the leaderboard check. To rescore:

```bash
uv run twasr score <model>/<dataset revision> --dataset data -o rescored/<model>
```

### Takedown

Rights holders can write to miblue119@gmail.com or open an issue at ${github}/issues. Requests are handled within 7 days. When a programme is withdrawn, every line on its clips is deleted from every results file, the summaries that change are deleted until they are scored again, and the history of this repository is squashed so the old content cannot be retrieved.

Withdrawn so far:

${withdrawn_en}
