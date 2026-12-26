# 04 — Candidate engines (open models and APIs)

Survey slice: which ASR engines the Taiwan ASR Benchmark v1 should run, how to run them, and what can go wrong.
Checked live on 2026-12-25 against the Hugging Face Hub API, model cards, GitHub repos and papers. No weights were downloaded.

Labels used on every claim:

- **[V]** verified, with the URL next to it (or in the row's source list)
- **[I]** inferred from verified facts (the reasoning is given)
- **[G]** guess; check before relying on it
- **[M]** measured on 2026-12-26 by running the model on this project's clips on one RTX 3090: the 20 smoke clips (5 per language) unless the claim names other clips; details in §9

"VRAM" figures marked [I] are parameter count × 2 bytes (bf16/fp16) plus 1–4 GB of activations at batch 1–8. They are estimates, not measurements. §9 lists the measured peaks.

---

## 0. Summary

- **All 10 draft ids exist under exactly those names** [V] (`https://huggingface.co/api/models/<id>`). Only `OpenFormosa/blackbear-asr` is gated, with `gated: auto`: you fill in a form, approval is automatic, and you agree to an Acceptable Use Policy. Its weights stay Apache-2.0 [V] (https://huggingface.co/OpenFormosa/blackbear-asr).
- **The draft points at the wrong Taiwan Tongues repo for inference.** `adi-gov-tw/Taiwan-Tongues-ASR-CE-pretrained-v1.0` is the transformers checkpoint meant for further fine-tuning. The card itself sends inference users to `adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0` (CTranslate2 / faster-whisper) [V] (https://huggingface.co/adi-gov-tw/Taiwan-Tongues-ASR-CE-pretrained-v1.0). Its licence was changed from "TRAIL v0.1" to Apache-2.0 on 2026-12-16 (commit `44a55e62fe`) [V] (https://huggingface.co/api/models/adi-gov-tw/Taiwan-Tongues-ASR-CE-pretrained-v1.0/commits/main). Pin a revision on or after that commit.
- **No model on the list writes Taigi or Hakka in their own orthography** (台語漢字 / 客語漢字) by design.
  - The Taiwan-specific models (Breeze-ASR-26, BlackBear, Taiwan Tongues) output a **Mandarin rendering in Han characters**, i.e. a translation [V for Breeze-26 and BlackBear; M for all three].
  - The general models have no Taigi or Hakka language at all. Whisper, Breeze-ASR-25 and Cohere Transcribe 2 [V] will produce Mandarin-ish Han text or garbage [I].
  - Qwen3-ASR lists "Minnan language" as a supported Chinese dialect [V]. It outputs Simplified script, and on Taigi audio it writes Minnan wording rather than a Mandarin rendering [M].
  - Meta Omnilingual ASR has `nan_Latn` and `hak_Latn` only, so it writes romanised output [V].
  - The benchmark's reference convention (Mandarin translation vs 台語漢字 vs 台羅) therefore decides who can score at all. This is the metrics worker's call, but the model side forces it.
- **Contamination:**
  - BlackBear-ASR's training data is undisclosed. Its card reports a "公開臺語劇測試集，去掉與訓練字幕重複的句子" (a public Taigi-drama test set, minus the sentences that also appear in the training subtitles), which implies its training data includes **Taigi TV drama subtitles** [I]. That is exactly our planned source domain (PTS / 民視 / YouTube Taigi drama).
  - Taiwan Tongues ASR CE (moda/Taiwan Mobile) has **undisclosed** training data for the released model. The government statement says only that the published sample corpora were not used [V].
  - Breeze-ASR-26 is trained on 10k h of *synthetic* Taigi. The source text and the TTS training data are not disclosed [V/I].
  - Whisper, Qwen3-ASR and Cohere: web-scale data, undisclosed, so treat them as possibly contaminated [I].
  - Only Breeze-ASR-25 fully lists its data: synthetic Mandarin, CV17-en and NTU ML2021. It is clean with respect to PTS and Hakka TV [V].
- **Breeze-ASR-26 has an open, unanswered bug report**: 320/1259 tensors in the published safetensors are all zero and the model outputs empty text [V that the report exists] (https://huggingface.co/MediaTek-Research/Breeze-ASR-26/discussions/4). Other users report working Taigi output from the same repo (discussions #3 and #5, and the BlackBear and Guā-hâng comparisons) [V]. Smoke-test it before trusting any number. **Update: the report does not reproduce** at revision `7b992682e7`: 0 of 1,259 tensors are all zero and the model transcribes Taigi sensibly [M] (§9).
- **MINNASR, BlackBear's best Taigi system, cannot be found anywhere public** [V]; it is not testable until OpenFormosa says what it is. SenseVoice-Small is worth adding for Mandarin and English only. The one new model that writes Mandarin for Minnan audio, ASLP's WS-Min-ASR, has no licence and was trained on online drama with OCR'd subtitles (§10) [V].
- **Everything in the draft fits a single RTX 3090 (24 GB)** [I, now M]. The largest in the draft is Qwen3-ASR-1.7B at about 2.35 B parameters including the audio encoder (~5 GB bf16). Of the additions in §4, MiMo-V2.5-ASR peaks at 18.6 GB and FireRedASR2-LLM at 17.4 GB [M].

---

## 1. Draft roster, model by model

### 1.1 `adi-gov-tw/Taiwan-Tongues-ASR-CE-pretrained-v1.0` (數發部數產署, built and maintained by 台灣大哥大)

| Item | Finding |
|---|---|
| Exists / gated | Yes, not gated [V] (https://huggingface.co/api/models/adi-gov-tw/Taiwan-Tongues-ASR-CE-pretrained-v1.0). Created 2025-10-01, last modified 2026-12-16. |
| Licence | Apache-2.0 since 2026-12-16; it was "TRAIL v0.1" before [V] (commit list above). The GitHub repo is also Apache-2.0 [V] (https://github.com/adi-gov-tw/Taiwan-Tongues-ASR-CE). Apache-2.0 places no limit on benchmarking or publishing results [I]. |
| Sibling for inference | `adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0`: CTranslate2 `model.bin`, 3.09 GB, Apache-2.0 [V] (https://huggingface.co/adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0). The card's short links `…/Taiwan-Tongues-ASR-CE` and `…-pretrained` 307-redirect to the `-v1.0` repos [V]. These two are the only models in the org; there is **no separate Hakka- or Taigi-specific Taiwan Tongues model** [V] (https://huggingface.co/api/models?author=adi-gov-tw). |
| Architecture / size | Whisper large-v2 fine-tune (`WhisperForConditionalGeneration`, 32+32 layers, d_model 1280, vocab 51865, 80 mel bins) [V] (config.json). Safetensors 3.22 GB fp16 [V]. The card's file list says `model.bin` while the repo actually holds `model.safetensors`, so the card is stale [V]. |
| VRAM / 3090 | The GitHub README recommends ≥10 GB VRAM for GPU inference (RTX 3080 / 4070 Ti class) [V] (README "建議硬體規格"). It fits a 3090 [I]; measured peak 3.8 GB in float16 [M]. |
| Languages | Card tags `zh, nan, hak, en` [V]. The vocabulary has **no `<|nan|>` or `<|hak|>` token**; `lang_to_id` holds the stock Whisper languages only, so of interest just `<|zh|>`/`<|en|>` [V] (generation_config.json, added_tokens.json). The repo's own `evaluate_asr.py` hard-codes `language="zh"` for every input [V] (https://github.com/adi-gov-tw/Taiwan-Tongues-ASR-CE/blob/main/evaluate_asr.py). Hakka 腔調: not stated anywhere [V that it is absent]. |
| Output script for Taigi/Hakka | Not documented. The Hakka sample corpus has Mandarin sentences as transcripts of synthetic Hakka audio (e.g. "你要不要幫我買點飲料？") [V] (https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-hakka-sample/blob/main/test.tsv), so the model most likely outputs **Mandarin translation in Han characters** [I]. Simplified vs Traditional: the official post-processing runs OpenCC `s2tw`, which suggests raw output can be Simplified [I]. **Measured: raw output is Traditional** for Mandarin, Taigi and Hakka audio, and Taigi and Hakka come out as Mandarin renderings [M]. |
| Inference recipe | `faster-whisper` on the CT2 repo: `WhisperModel(path, device="cuda", compute_type="float16")`, then `model.transcribe(audio, language="zh", vad_filter=True, beam_size=5, condition_on_previous_text=True, initial_prompt="")` [V] (evaluate_asr.py). Requirements: `faster-whisper>=0.9.0`, `transformers>=5,<6`, Python ≥3.10, CUDA 12.4 torch and cuDNN 9 [V] (requirements.txt, README). Long-form is handled by faster-whisper's VAD and 30 s windows. The official script then applies phrase replacement, s2tw, cn2an (Chinese numerals to Arabic), NFKC, punctuation stripping and lowercasing [V]. **For the leaderboard, keep the raw output and apply our own normaliser.** |
| Training data | **Not disclosed** for the released model. The 2026-12-04 moda statement says the HF sample corpora (Common Voice 22.0 for zh/nan/en, in-house TTS for Hakka) were *not* used for model training; the real training corpus has not been published [V] (https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-hakka-sample, file 說明(2026-12-04 2200).md; https://www.ithome.com.tw/news/181049). The Hakka TTS was partly trained on 客委會「臺灣客語語音資料庫」 [V]. **Contamination: unknown, so flag it** [I]. |
| Self-reported results | None on the card, the GitHub README or the sample datasets [V]. |

### 1.2 `openai/whisper-large-v2`, `openai/whisper-large-v3`, `openai/whisper-large-v3-turbo`

| Item | Finding |
|---|---|
| Exists / gated / licence | All exist and are ungated [V]. v2 and v3 are Apache-2.0; v3-turbo is **MIT** [V] (HF API). No benchmarking restriction [I]. |
| Size | v2 1.543 B, v3 1.543 B (128 mel bins), turbo 0.809 B (v3 pruned to 4 decoder layers) [V] (HF API safetensors totals; turbo card). About 3.1 / 3.1 / 1.6 GB in fp16. They fit a 3090 easily [I]. |
| Languages | 99 languages including `zh` and `en`. **No `nan`, no `hak`** [V] (card language list; there is no such token). Taigi or Hakka audio forced to `zh` gives Mandarin-like Han text with frequent translation or hallucination [I]. Script: Whisper's `zh` output mixes Simplified and Traditional and depends on the prompt [I]. With no prompt, all three wrote Traditional on the Mandarin smoke clips; only turbo on Hakka audio came out mixed [M]. A Traditional `initial_prompt` is commonly used, but it counts as a dataset-agnostic "mode prompt" only if applied identically everywhere [I]. |
| Recipe | transformers `pipeline("automatic-speech-recognition")`, `generate_kwargs={"language": "zh", "task": "transcribe"}`. Batching via `batch_size`; long-form via sequential decoding (default) or `chunk_length_s=30`; `return_timestamps=True/"word"` [V] (https://huggingface.co/openai/whisper-large-v3). The 30 s input window is inherent [V]. Alternative: faster-whisper / CTranslate2, which open_asr_leaderboard also has (`ctranslate2/run_eval.py`) [V]. |
| Training data | v2: 680k h of weakly supervised web audio. v3: 1 M h weakly labelled plus 4 M h pseudo-labelled by v2 [V] (v3 card). Sources are not disclosed. They are widely believed to include YouTube [G], so treat them as **possibly contaminated** for YouTube-hosted Taiwan TV [I]. |
| Taiwan results | Not on the OpenAI cards. Third-party results: Breeze-ASR-25 card has CommonVoice16-zh-TW WER 9.84 (v2) and 8.95 (v3) [V]; Qwen3-ASR paper has CV-zh-tw 7.84 (v3) [V]; Breeze Taigi paper has v2 baselines on its Taigi PSA set [V]. |

### 1.3 `MediaTek-Research/Breeze-ASR-26` (a.k.a. BreezeASR-Taigi)

| Item | Finding |
|---|---|
| Exists / gated / licence | Exists, not gated, Apache-2.0 [V] (https://huggingface.co/MediaTek-Research/Breeze-ASR-26). Created 2025-11-28; README last changed 2026-04-21. |
| Architecture / size | Whisper large-v2 fine-tune, 1.543 B params, stored as **fp32** in two shards (6.17 GB) [V] (HF tree). About 3.1 GB in fp16; fits a 3090 [I]. |
| Languages | Card: `nan`, `zh` [V]. Taigi in, **Mandarin Chinese characters out** ("outputs Mandarin Chinese character transcriptions … rather than native Taigi orthography (台語正字)") [V]. A Taigi-to-Taibun version is "under development" [V]. Hakka: none. English: not targeted. Code-switching Taigi↔Mandarin is in the synthetic data [V]. Simplified vs Traditional: not stated. The benchmark it ships uses Traditional Mandarin references [I]; measured output is Traditional. English audio mostly comes out translated into Mandarin [M]. |
| Recipe | The card gives **no code** [V]. The generation config is stock Whisper with language not forced (`forced_decoder_ids [[1, None], [2, 50359]]`) [V], so use the Breeze-ASR-25 transformers recipe with `language="zh", task="transcribe"` [I]. The weights show what the fine-tune used: after `<|startoftranscript|>` the model predicts a second `<|startoftranscript|>` (mean P 0.988 to 0.9996 per language, 60 preview clips each), then `<|zh|>` (P 1.00 among language tokens, English clips included), then `<|transcribe|>` (P(translate) 0.00), so every training example was tagged `zh`/`transcribe` with a doubled start token [M]. The same probe shows why leaving the language open fails: Transformers detects the language after a single start token, where all 99 language tokens together hold under 1%, so it often picks an unrelated token [M]. `training_args.bin` names the run `output_translate_5000hr`; the probe shows this is not Whisper's translate task [M]. Long audio: split to ≤30 s clips; one community benchmark measured per-clip decoding as faster and stabler [V] (discussion #3). CT2/ONNX INT8 community builds exist at `weemed/Breeze-ASR-26-edge` [V that it is cited in discussion #3; repo not opened]. |
| **Known issue** | Discussion #4 (2026-09-14, no maintainer reply): "320 / 1259 tensors all-zero; encoder layers 11–19 fully zeroed; outputs empty transcriptions" with a reproduction script [V] (https://huggingface.co/MediaTek-Research/Breeze-ASR-26/discussions/4). Other users report usable output: BlackBear's table, Guā-hâng ASR's "Breeze-ASR-26 alone 63.5% SER", and an FP16 conversion [V]. Unresolved, so **run a 5-clip smoke test before any full run** [I]. **Done: not reproduced** at `7b992682e7` (0 of 1,259 tensors all zero; encoder layers 11 to 19 hold trained weights) [M]. Both shards match the Hub's LFS sha256 for that revision, still `main` on 2026-12-26 with weights unchanged since 2025-11-28 [V]; no tensor holds NaN or Inf, and every encoder and decoder layer differs from large-v2 by 4 to 7% [M]. |
| Training data | About 10,000 h of **synthetic** Taigi ("Taigi-synthetic-speech"). Text source and TTS training data are not disclosed [V] (card; arXiv 2603.19259 §4.1). **Contamination: unknown** [I]. If the TTS voices or text came from broadcast subtitles, test sentences could overlap textually [G]. |
| Self-reported | Taigi ASR Benchmark: 30 Executive Yuan PSA clips (行政院廣播公共服務音檔, ~30 s each) with Mandarin references. CER 30.13 (Breeze-26), 30.70 (教育部台語輸入法), 32.11 (雅婷逐字稿), 32.52 (Gemini 3 Flash), 49.99 (Breeze-ASR-25) [V]. Normalisation: numbers (五千 vs 5000), punctuation and sentence breaks, English case, nothing more specific [V] (arXiv 2603.19259 §3.3). Note: the PSA packages also contain **Hakka** versions with official scripts [V]. That is a ready-made Hakka/Taigi/Mandarin parallel source for the data worker. |

### 1.4 `MediaTek-Research/Breeze-ASR-25`

| Item | Finding |
|---|---|
| Exists / gated / licence | Exists, not gated, Apache-2.0 [V] (https://huggingface.co/MediaTek-Research/Breeze-ASR-25). The repo also carries optimizer/scheduler state (`optimizer.bin` 3.6 GB); download only `*.safetensors` and `*.json` [V]. ONNX variant `MediaTek-Research/Breeze-ASR-25-onnx-250806` is MIT [V]. GitHub: https://github.com/mtkresearch/Breeze-ASR-25 [V]. |
| Architecture / size | Whisper large-v2 fine-tune, 1.543 B, 3.09 GB [V], so the weights are stored in 16-bit (bf16) [M]. Fits a 3090 [I]. |
| Languages | Taiwan Mandarin and Mandarin–English code-switching (intra- and inter-sentential) [V]. No Taigi or Hakka [V]. On Taigi it scored CER ~50 against Mandarin references [V] (Breeze-26 card). Script: Traditional is the stated aim ("強化繁體中文情境辨識能力") [V]. |
| Recipe | transformers `WhisperForConditionalGeneration` + `AutomaticSpeechRecognitionPipeline(chunk_length_s=0)`, `return_timestamps=True` [V] (card). Long-form subtitles via the GitHub repo [V]. |
| Training data | Fully listed: ODC Synth (10k h synthetic Mandarin, FineWeb2 text + BreezyVoice TTS), CommonVoice17-EN (1,738 h), NTUML2021 (11 h) [V]. **No broadcast or YouTube TV data, so clean** [I]. |
| Self-reported | WER on CommonVoice16-zh-TW 7.97; ASCEND, CSZS-zh-en, ML-lecture-2021-long, and Formosa-Go/Show/Course/General, FormosaSpeech [V] (card; arXiv 2506.11130). Normalisation: not stated on the card [V]. |

### 1.5 `Qwen/Qwen3-ASR-1.7B` and `Qwen/Qwen3-ASR-0.6B`

| Item | Finding |
|---|---|
| Exists / gated / licence | Both exist, ungated, Apache-2.0 [V] (https://huggingface.co/Qwen/Qwen3-ASR-1.7B). Transformers-native mirrors `Qwen/Qwen3-ASR-1.7B-hf` and `-0.6B-hf` (Apache-2.0, 2026-06-26) [V]. open_asr_leaderboard uses the `-hf` ids pinned to commits [V] (transformers/submit_jobs_qwen3asr.sh). |
| Architecture / size | LALM: AuT audio encoder + Qwen3 LM, from Qwen3-Omni [V] (arXiv 2601.21337). Safetensors totals 2.35 B (1.7B) and 0.94 B (0.6B) [V]. About 4.7 / 1.9 GB bf16; fits a 3090, and vLLM needs `gpu_memory_utilization` tuning [I]. |
| Languages | 30 languages + 22 Chinese dialects, **including "Minnan language"**. Also "Fujian" accent, Cantonese and Wu [V] (card). No Hakka [V]. Taigi output script: not documented. Trained mainly for mainland-style Simplified output [I]. Qwen reports CV-zh-tw, which suggests they score with a script-insensitive normaliser [I]. Language is auto-detected or forced via `language="Chinese"` [V]. **"Minnan" is not a value the `language` argument accepts**: Taigi is decoded as `Chinese`, the output is Simplified, and Hakka audio is sometimes auto-detected as Cantonese [M]. |
| Recipe | `pip install -U qwen-asr` (pins `transformers==4.57.6`; `[vllm]` extra pins `vllm==0.14.0`) [V] (https://github.com/QwenLM/Qwen3-ASR/blob/main/pyproject.toml). `Qwen3ASRModel.from_pretrained(..., dtype=bf16, max_inference_batch_size=32, max_new_tokens=256)` then `.transcribe(audio=[...], language=[...])`. vLLM backend via `Qwen3ASRModel.LLM(...)`. Timestamps via `forced_aligner="Qwen/Qwen3-ForcedAligner-0.6B"` (≤5 min, 11 languages) [V]. Single input up to **20 min / 1200 s** [V] (paper Table 1). Raise `max_new_tokens` for long audio; the leaderboard uses 512 [V]. |
| Training data | AuT encoder pretrained on ~40 M hours of pseudo-labelled ASR data, mostly zh/en. Sources are not disclosed [V] (paper §3). **Contamination: unknown** [I]. |
| Self-reported Taiwan | **CV-zh-tw CER: 1.7B 3.77, 0.6B 5.59**, vs GPT-4o-Transcribe 6.32, Gemini-2.5-Pro 7.31, Doubao 4.06, Whisper-large-v3 7.84 [V] (card table, paper Table A.2). Normalisation: not specified on the card [V that it is absent]. |

### 1.6 `CohereLabs/cohere-transcribe-2.0`

| Item | Finding |
|---|---|
| Exists / gated / licence | Exists (released 2026-12-04), ungated, Apache-2.0 [V] (https://huggingface.co/CohereLabs/cohere-transcribe-2.0). Nano sibling `CohereLabs/cohere-transcribe-2.0-nano` is 0.456 B, ungated, Apache-2.0 [V]. Predecessor `cohere-transcribe-03-2026` is gated `auto` [V]. |
| Architecture / size | FastConformer encoder + light Transformer decoder (GQA), 2 B params (2.147 B), trained from scratch; timestamp heads (Bayes-risk CTC + BCE) [V]. About 4.3 GB bf16; fits a 3090 [I]. |
| Languages | 14: ar, de, el, en, es, fr, it, ja, ko, nl, pl, pt, vi, **zh (Mandarin)** [V]. **No Taigi, no Hakka, no Cantonese** [V]. Script for zh: not stated [V]. Mainland-trained, so Simplified is likely [G]; measured Simplified [M]. With no `language` given the model detects the language itself [M]. There is no free-form prompting, so a Traditional-script prompt is impossible [V] ("No unstructured prompting"). |
| Recipe | `transformers>=5.27.0`, Python ≥3.11. `processor.apply_transcription_request(audio, language="zh")` then `model.generate`, `processor.decode(..., audio_chunk_index=...)`. Audio over 35 s is split automatically at quiet points [V]. Batch = list of audio [V]. Word timestamps via `return_alignment_logits=True` [V]. `transcript_mode` is `verbatim` (default) or `clean` [V]. vLLM serving via `CohereLabs/cohere-transcribe-2.0-vllm` [V]. |
| Training data | Not disclosed on the card [V that it is absent]. **Contamination: unknown** [I]. |
| Self-reported | FLEURS zh CER 6.84; Open ASR Leaderboard EN avg 4.97 [V]. No Taiwan sets [V]. A third-party Hakka fine-tune of the Nano (`twmht/cohere-transcribe-2.0-nano-hakka-zh-tw`) exists [V that the id exists], so the architecture can be adapted. |

### 1.7 `OpenFormosa/blackbear-asr` (BlackBear-ASR 台灣黑熊)

| Item | Finding |
|---|---|
| Exists / gated / licence | Exists (2026-11-28). **Gated `auto`**: an access form plus agreement to the AUP (https://openformosa.com/acceptable-use/); approval is automatic. Code, docs and weights are Apache-2.0 [V] (https://huggingface.co/OpenFormosa/blackbear-asr; https://github.com/OpenFormosa/blackbear-asr). The AUP does not mention benchmarking or publishing results; its ASR rules are about non-consensual recording and surveillance [V via WebFetch of the AUP; the page is marked draft, 2026-11-28]. |
| Architecture / size | Streaming acoustic encoder trained from scratch (220 M; 50/25/12.5 Hz stages, 640 ms chunks, 0 ms lookahead) + bridge + **Barbet 1B** Mamba/attention hybrid LM (1.12 B), fully fine-tuned. Weights are the average of the last 4 checkpoints, about 5.4 GB [V]. **Peak ~5.4 GB VRAM at bf16, batch 1, ≤30 s**; ≥8 GB recommended [V] (GitHub README). Fits a 3090 [I]; measured peak 6.4 GB [M]. The package's metadata omits `einops`, which its kernels import [M]. A CTC "flash" variant `OpenFormosa/blackbear-flash-asr` (48 M, gated auto) exists [V]. |
| Languages | Taiwan Mandarin (with punctuation); Taigi with `language="nan"` gives **"中文字幕（不是臺語漢字或臺羅）"**, i.e. Mandarin subtitles [V]. Hakka: "實驗功能…結果不可靠" (experimental, unreliable), and its references were Mandarin translations [V]; it has its own setting, `language="hak"` [M]. Whole-sentence English or Japanese: unusable (CV en 49.0%, ja 44.4%); English words inside a sentence work [V]. Script: Traditional (Taiwan-oriented card) [I]; measured Traditional [M]. |
| Recipe | `git clone https://github.com/OpenFormosa/blackbear-asr && pip install -e .` (Python ≥3.12). `BlackBearASR.from_pretrained("OpenFormosa/blackbear-asr").transcribe(path, language="nan"/"auto", punctuation=False, hotwords=[...], draft=...)`. `asr.stream()` for streaming [V]. **Keep segments ≤30 s; split long audio first. No timestamps, no diarisation** [V]. Batch processing is covered in tutorial 04 [V that the tutorial exists]. Greedy decoding with a repetition guard [V]. |
| Training data | **"訓練資料的內容與來源不公開"** (content and sources not disclosed) [V]. The card's "臺語劇（未見）" row is "公開臺語劇測試集，去掉與訓練字幕重複的句子" (a public Taigi-drama test set, minus the sentences that also appear in the training subtitles) [V]. So the training set contains Taigi drama audio/subtitles that overlap a public drama test set [I]. **High contamination risk for any PTS / 民視 / YouTube Taigi drama test data** [I]. |
| Self-reported | Own Mandarin set 5.28; own Taigi→Mandarin-subtitle set 15.62; ML2021 8.82; CV22 zh-TW 9.17; FormosaSpeech 11.85; unseen Taigi drama 46.71 (best: Breeze-ASR-26 35.05); Taigi+English 19.16 [V]. Normalisation: same normaliser for all 12 systems, plus a "連續重複只算一次" (consecutive repeats counted once) post-process. Each system uses its official default decoding [V]. The comparison names **MiMo-V2.5-ASR** and **"MINNASR"** as winners on two rows [V]. MINNASR could not be found on HF or the web [V that the search was empty]; §10.1 repeats the search on 2026-12-26. |

---

## 2. Comparison table (draft roster plus the strongest additions)

Params from HF safetensors metadata where available. "3090?" means fits 24 GB at bf16/fp16 for batch inference.

| Model (HF id) | Licence / gate | Arch | Params | 3090? | Mandarin (TW) | Taigi | Hakka | Taigi/Hakka output | Default zh script | Runtime | Long-form | Train data disclosed | Broadcast-contam. risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0 (CT2) / -pretrained-v1.0 (HF) | Apache-2.0 since 2026-12-16 / open [V] | Whisper-L-v2 FT | 1.55 B | Yes [V] ≥10 GB | Yes [V] | Claimed [V] | Claimed [V] | Mandarin Han [M] | Traditional [M] | faster-whisper (CT2) / transformers | VAD + 30 s windows [V] | No [V] | Unknown [I] |
| openai/whisper-large-v2 | Apache-2.0 / open | Whisper | 1.54 B | Yes | Yes | No token [V] | No [V] | Mandarin-ish / garbage [I] | Traditional without a prompt [M] | transformers, CT2 | 30 s window; chunk/sequential [V] | Partly (680k h web) | Possible [I] |
| openai/whisper-large-v3 | Apache-2.0 / open | Whisper | 1.54 B | Yes | Yes | No [V] | No [V] | same [I] | Traditional without a prompt [M] | transformers, CT2 | same | Partly | Possible [I] |
| openai/whisper-large-v3-turbo | **MIT** / open | Whisper, 4-layer dec | 0.81 B | Yes | Yes | No [V] | No [V] | same [I] | Traditional without a prompt; mixed on Hakka audio [M] | transformers, CT2 | same | Partly | Possible [I] |
| MediaTek-Research/Breeze-ASR-26 | Apache-2.0 / open | Whisper-L-v2 FT | 1.54 B (fp32 files) | Yes | Yes (users report no regression) [V] | **Yes** [V] | No | **Mandarin Han (translation)** [V] | Traditional [M] | transformers / CT2 builds | ≤30 s clips [V] | Synthetic, source undisclosed [V] | Unknown [I] |
| MediaTek-Research/Breeze-ASR-25 | Apache-2.0 / open | Whisper-L-v2 FT | 1.54 B | Yes | **Yes, + zh-en CS** [V] | No (CER ~50) [V] | No | Mandarin-ish [I] | Traditional [V] | transformers | pipeline chunking [V] | **Yes, fully** [V] | Clean [I] |
| Qwen/Qwen3-ASR-1.7B (-hf) | Apache-2.0 / open | LALM (AuT + Qwen3) | 2.35 B | Yes | Yes, CV-zh-tw 3.77 [V] | "Minnan" dialect [V], no setting for it [M] | No [V] | Minnan wording in Simplified Han, not a Mandarin rendering [M] | Simplified [M] | qwen-asr (tf 4.57.6) / vLLM 0.14 / tf-native -hf | ≤20 min [V] | No (40 M h pseudo) [V] | Unknown [I] |
| Qwen/Qwen3-ASR-0.6B (-hf) | Apache-2.0 / open | LALM | 0.94 B | Yes | Yes, CV-zh-tw 5.59 [V] | "Minnan" [V] | No | as above | Simplified [M] | as above | ≤20 min [V] | No | Unknown |
| CohereLabs/cohere-transcribe-2.0 | Apache-2.0 / open | FastConformer AED | 2.15 B | Yes | zh only [V] | **No** [V] | **No** [V] | n/a | Simplified [M] | transformers ≥5.27 / vLLM | auto-split >35 s [V] | No [V] | Unknown |
| OpenFormosa/blackbear-asr | Apache-2.0 / **gated auto + AUP** [V] | Streaming enc + Barbet-1B LM | ~1.34 B (5.4 GB) | Yes, 5.4 GB peak [V], 6.4 GB measured [M] | Yes [V] | **Yes** [V] | Experimental, own `hak` setting [V, M] | **Mandarin Han subtitles** [V] | Traditional [M] | own package `blackbear_ice` (Py ≥3.12) | ≤30 s, split first [V] | **No** [V] | **High** (Taigi drama subtitles) [I] |
| XiaomiMiMo/MiMo-V2.5-ASR | MIT / open [V] | LALM | 7.62 B | Yes, 18.6 GB peak in bf16 [M] | Yes [V] | "Hokkien" native [V], no tag for it [M] | Not listed | Taigi wording in Simplified Han, not a Mandarin rendering [M] | Simplified [M] | own repo, flash-attn 2.7.4 (prebuilt wheel), Py 3.12 [V, M] | ≤30 s tested | No | Unknown |
| FunAudioLLM/Fun-ASR-Nano-2512 (-hf) | Apache-2.0 / open [V] | LALM | 0.83 B | Yes | Yes [V] | "Min" dialect [V], no setting for it [M] | **"Hakka" dialect** [V], no setting for it [M] | Han, mainland [I]; Taigi output mixes in Taigi characters [M] | Simplified [M] | funasr / transformers -hf (the -hf checkpoint alone suffices [M]) | unknown | No | Unknown |
| FireRedTeam/FireRedASR2-AED | Apache-2.0 / open [V] | AED | 1.18 B [M] | Yes, 5.6 GB peak [M] | Yes [V] | "Minnan" listed [V], but none of the vendor's 19 dialect test sets is Minnan [V] | Not listed [V] | Hokkien wording in Simplified Han; lower-case, no punctuation [M] | Simplified [M] | own repo (FireRedASR2S) | ≤60 s [V] |
| FireRedTeam/FireRedASR2-LLM | Apache-2.0 / open [V] | Encoder + Qwen2-7B LLM (LoRA) | 8.52 B [M] | Only in bf16: 17.4 GB peak; the vendor's fp32 recipe needs 34 GB [M] | Yes [V] | as AED | Not listed [V] | as AED [M] | Simplified [M] | own repo (FireRedASR2S) | ≤40 s [V] | No | Unknown |
| hf-audio/omniasr-ctc-7b-v2 (Meta Omnilingual) | Apache-2.0 / open [V] | wav2vec2 CTC | 6.51 B | Yes (~13 GB) [I] | `cmn_Hant` [V] | **`nan_Latn`** [V] | **`hak_Latn`** [V] | **Romanised only** [V] | n/a | transformers | CTC; chunk | Partly (paper) | Unknown |
| formospeech/whisper-large-v2-taiwanese-hakka-v1 | **CC-BY-NC-4.0 / gated manual** [V] | Whisper-L-v2 FT | 1.54 B | Yes | n/a | n/a | **Yes** (card unreadable, gated) | unknown [G] Hakka Han | unknown | transformers | 30 s | unknown | Unknown |
| NUTN-KWS/Whisper-Taiwanese-model-v0.5 | **CC-BY-NC-4.0** / open [V] | Whisper-v3-turbo FT | 0.81 B | Yes | n/a | **Yes** (~90 h, 教材 + 教育部辭典) [V] | No | Han, mostly Mandarin with some Taigi characters; unusable on broadcast speech [M] | Traditional [M] | transformers, `language="zh"` [V] | 30 s | Yes, roughly [V] | Low [I] |
| NUTN-KWS/Whisper-Taiwanese-Hakka-model-v0.2.6 | **CC-BY-NC-4.0** / open [V] | Whisper-v3-turbo FT | 0.81 B | Yes | n/a | No | **Yes** (~1700 h incl. synthetic) [V] | Hakka orthography in Han, not a Mandarin rendering; loops on most broadcast clips [M] | Traditional [M] | transformers, `language="zh"` [V] | 30 s | Roughly [V] | Unknown |
| nvidia/nemotron-3.5-asr-streaming-0.6b | **OpenMDW-1.1** (Linux Foundation; no restriction on use or on publishing results) / open [V] | Cache-aware FastConformer RNN-T (streaming) [V] | 0.6 B | Yes, 3.7 GB peak [M] | `zh-CN` only [V] | No [V] | No [V] | n/a | Simplified [M] | transformers (5.27 used) | streaming; whole clip encoded in 1.12 s chunks [M] | Partly (public sets plus an undisclosed NVIDIA set) [V] | Unknown |

---

## 3. Contamination flags (vs. PTS / 公視台語台 / 客家電視台 / YouTube Taiwan TV)

| Engine | Flag | Basis |
|---|---|---|
| OpenFormosa/blackbear-asr | **HIGH** | Training sources undisclosed. The card reports deduplicating a public Taigi-drama test set against "訓練字幕" (training subtitles), so its training set includes Taigi drama subtitles [V text, I conclusion]. Taigi drama on YouTube and PTS is exactly our source domain. |
| adi-gov-tw Taiwan Tongues | **UNKNOWN, ask moda** | Real training corpus undisclosed; dataset-provenance controversy in Dec 2026 [V] (https://www.ithome.com.tw/news/181049). |
| Breeze-ASR-26 | **UNKNOWN (text side)** | Synthetic audio, so no broadcast audio overlap is likely [I]. But the text corpus and the TTS training data are undisclosed [V]. If subtitles were used as TTS text, our references could have been seen [G]. |
| Whisper v2 / v3 / turbo | **POSSIBLE** | Web audio, sources undisclosed [V]. YouTube is widely assumed [G]. |
| Qwen3-ASR, MiMo, Fun-ASR, FireRedASR2, Cohere | **UNKNOWN** | Undisclosed industrial corpora [V that they are absent]. |
| Breeze-ASR-25 | **CLEAN** | Fully listed synthetic + CV + NTUML [V]. |
| NUTN Taiwanese (Taigi) | Low | 教材 + 教育部辭典 + custom, ~90 h [V]. |
| NUTN Taiwanese Hakka | **UNKNOWN** | ~1700 h including synthetic speech; sources not itemised [V]. |
| Nemotron 3.5 ASR streaming | **UNKNOWN** | Public sets plus an undisclosed proprietary NVIDIA set [V]. |
| Fine-tunes of Whisper (Breeze, Taiwan Tongues, NUTN) | Note | The flags above judge the fine-tuning data only. Every one of these also inherits the Whisper base, which is flagged POSSIBLE. |
| Any engine vs. **Common Voice** | Note | If we add CV nan-tw / zh-TW as control sets: Taiwan Tongues, Guā-hâng and many community fine-tunes trained on CV [V], and Qwen/Breeze report CV-zh-tw [V]. |

Mitigation (for the data and metrics workers): date-gate test audio to after each model's release date (BlackBear 2026-11-28, Cohere 2.0 2026-12-04, Breeze-26 2025-11-28, Taiwan Tongues 2025-10-01), and publish a per-model "release date vs. test-clip date" column [I].

---

## 4. Proposed additions (each id verified to exist on 2026-12-25 via `https://huggingface.co/api/models/<id>`)

### 4.1 Worth adding: Taiwan-specific or claims Min Nan / Hakka

| Id | Why | Notes |
|---|---|---|
| `adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0` | The actual inference build of the draft's Taiwan Tongues entry | Run this rather than (or alongside) `-pretrained-v1.0` [V]. |
| `Qwen/Qwen3-ASR-1.7B-hf`, `Qwen/Qwen3-ASR-0.6B-hf` | Transformers-native, already used by open_asr_leaderboard | Easier to fold into one runner [V]. |
| `CohereLabs/cohere-transcribe-2.0-nano` | 0.46 B, same features | Cheap Mandarin and English baseline [V]. |
| `XiaomiMiMo/MiMo-V2.5-ASR` (MIT, 7.6 B) | Claims native **Hokkien** [V]; BlackBear's comparison ranks it best on Mandarin [V] | Needs its own repo, flash-attn 2.7.4 and Python 3.12. ~16 GB bf16 is tight on a 3090 [I]; measured 18.6 GB, and it fits [M]. The vendor links a prebuilt flash-attn wheel, so nothing has to be compiled [M]. Needs `XiaomiMiMo/MiMo-Audio-Tokenizer` too [V]. |
| `FunAudioLLM/Fun-ASR-Nano-2512` / `-hf` (Apache-2.0, 0.83 B) | Claims Min and **Hakka** dialects plus 26 accents [V] | Mainland Hakka/Minnan varieties; outputs Simplified [I]. The only open general model claiming Hakka in Han script [V]. |
| `FireRedTeam/FireRedASR2-AED` (Apache-2.0) | Strong Mandarin; 20+ dialects/accents **including Minnan** (no Hakka); avg CER 11.67 on 19 dialect benchmarks [V] (https://github.com/FireRedTeam/FireRedASR2S) | Runs through the FireRedASR2S repo. `FireRedTeam/FireRedASR2-LLM` is also listed there [V]; it is 8.52 B parameters and runs on 24 GB only in bf16 [M]. |
| `FunAudioLLM/SenseVoiceSmall` (FunASR model licence v1.1, commercial OK) | Community-expected Mandarin baseline; very fast; best non-speech rejection in BlackBear's test (83.1%) [V] | zh/en/ja/ko/yue only [V]. |
| `funasr/paraformer-zh` (Apache-2.0) | Classic Mandarin baseline people expect | zh/en [V]; needs the funasr runtime. |
| `hf-audio/omniasr-ctc-7b-v2` (Meta Omnilingual, Apache-2.0, 6.5 B) | Only open model with **`nan` and `hak` codes** [V] | Outputs `nan_Latn` / `hak_Latn` romanisation only. Its training hours are tiny: nan 25.1 h, hak 19.4 h [V] (https://github.com/facebookresearch/omnilingual-asr/blob/main/per_language_results_table_7B_llm_asr.csv). Only useful if we add a 台羅/拼音 track. |
| `NUTN-KWS/Whisper-Taiwanese-model-v0.5` (CC-BY-NC-4.0) | Academic Taigi model (台南大學 / TAIDE / 國網) | NC licence: fine for a non-commercial benchmark [I]. |
| `NUTN-KWS/Whisper-Taiwanese-Hakka-model-v0.2.6` (CC-BY-NC-4.0) | Open Taiwan **Hakka** model (~1700 h) | Same notes. |
| `formospeech/whisper-large-v2-taiwanese-hakka-v1` (CC-BY-NC-4.0, **gated manual**) | Most-downloaded Taiwan Hakka model (10k/month) [V] | Needs approval; card unreadable without login. |
| `OpenFormosa/blackbear-flash-asr` (48 M CTC, gated auto) | On-device variant | Optional. |
| `Ryanjelly/gua-hang-taigi-asr` (Apache-2.0, LoRA on Breeze-26) | Only open Taigi model producing **Tâi-lô** | For a romanisation track only [V]. |

Also seen but **not recommended for v1**: `voxmosa/hakka-zipformer-round3-5-bpe6000` (gated manual), `nailyzero/qwen3-ASR-1.7b-hakka` (梅州 Hakka, 499 utterances, no licence) [V], `twmht/cohere-transcribe-2.0-nano-hakka-zh-tw` (2 downloads) [V], `andybi7676/cool-whisper` (CC-BY-NC-SA, gated manual) [V], and many small Whisper Taigi fine-tunes (`thomas0104/*`, `TSukiLen/*`, `linshoufan/*`) [V].

### 4.2 Requested families that cannot do Taigi or Hakka (or zh at all)

| Id | Licence | zh? | Verdict |
|---|---|---|---|
| `nvidia/canary-1b-v2`, `nvidia/parakeet-tdt-0.6b-v3`, `moondream/parakeet-ultra` | CC-BY-4.0 | **No** (25 European languages) [V] | Skip; English-only lane at most. |
| `nvidia/canary-qwen-2.5b` | CC-BY-4.0 | No (en) [V] | Skip. |
| `kyutai/stt-2.6b-en`, `kyutai/stt-1b-en_fr` | CC-BY-4.0 | No [V] | Skip. |
| `ibm-granite/granite-speech-3.3-8b` / `-2b` | Apache-2.0 | No (en, fr, de, es, pt) [V] | Skip. |
| `mistralai/Voxtral-Mini-3B-2507`, `Voxtral-Small-24B-2507` | Apache-2.0 | No zh on card (en, fr, de, es, it, pt, nl, hi) [V] | Skip (24B does not fit a 3090 anyway [I]). |
| `mistralai/Voxtral-Mini-4B-Realtime-2602` | Apache-2.0 | **zh yes** (13 languages) [V] | Optional Mandarin streaming baseline. |
| `microsoft/Phi-4-multimodal-instruct` | MIT | zh audio yes [V] | Optional; 5.6 B. |
| `google/gemma-3n-E4B-it` | Gemma terms, **gated manual** [V] | not on card | Superseded by Gemma 4. |
| `google/gemma-4-E4B-it` | Apache-2.0, open [V] | audio yes; languages not on card [V] | Optional; on the OAL multilingual track [V]. |
| `microsoft/VibeVoice-ASR` / `-HF` | MIT | zh yes; 60-min single pass + diarisation [V] | Optional long-form contender (8.3 B, ~17 GB [I]). |
| `zai-org/GLM-ASR-Nano-2512` | MIT | zh, en, Cantonese and "other dialects" [V] | Optional. |
| `facebook/mms-1b-all` | **CC-BY-NC-4.0** | zh (cmn) only; no nan or hak [V] | Skip (superseded by Omnilingual). |

---

## 5. Commercial APIs

Checked live on 2026-12-25 (vendor docs, pricing pages and terms). Prices are list prices for batch work, converted to US$ per audio hour. **No major vendor offers a `nan-TW` or `hak-TW` speech-to-text locale** [V]. Azure's `nan-CN` exists only as a TTS voice locale [V].

| Vendor / model | zh-TW | Taigi | Hakka | Output script | US$/audio-h | Publishing-benchmark restriction | Retention / training on uploads |
|---|---|---|---|---|---|---|---|
| OpenAI `gpt-transcribe` (also `gpt-4o-transcribe`, `gpt-4o-mini-transcribe`) | Accepts `zh-tw` [V] | No [V] | No [V] | Not documented | 0.27 (4o 0.36, mini 0.18) [V] | None found; the Sharing & Publication Policy welcomes research [V] | Not trained on; zero-retention eligible [V] |
| Azure AI Speech (batch / fast / LLM Speech) | `zh-TW` Traditional [V] | No [V] | No [V] | Traditional [V] | Batch 0.18; Fast/LLM 0.36 [V] (Azure Retail Prices API) | "Competitive Benchmarking": only bites if the publisher offers a competing service; then Microsoft may demand replication info and test your product [V] | Fast: nothing stored; batch: your storage, TTL [V] |
| Microsoft MAI-Transcribe-2 / 2.5 | No (zh Simplified only) [V] | No | No | Simplified [V] | MAI-2 0.54 [V]; 2.5 price not found | Same Microsoft clause | Same [V] |
| Google Cloud STT Chirp 3 / Chirp 2 | `cmn-Hant-TW` [V] | No [V] | No [V] | Traditional [I] | 0.96 standard; 0.18 dynamic batch [V] | **Service Terms §7: allowed only if you yourself run it, publish full replication info, and let Google benchmark your products** [V] | Not used for training without permission [V] |
| Google Gemini API `gemini-transcribe-1` (stable, model card 2026-12-10); `gemini-3.5-transcribe` now previous-generation | Not listed (only `cmn-Hans-CN`) [V] | No | No | Traditional not guaranteed [I] | ~0.19 (3.5 ~0.30) [V, token-derived] | None in Gemini API terms [V] | **Free tier: human review and used for training. Paid: not used** [V] |
| ElevenLabs `scribe_v3` | No ("Mandarin Chinese (zho)") [V] | No [V] | No [V] | Not documented | 0.20 [V] | None found [V] | **Trains by default; opt out in account settings** [V] |
| Deepgram Nova-3 | `zh-TW` / `zh-Hant` [V] | No [V] | No [V] | Traditional [I] | 0.258 mono / 0.312 multi [V] | **Prohibited**: ToS §2.4 "use or access our Services or any Output for competitive purposes, including model training, benchmarking and other competitive analysis" [V] (https://deepgram.com/terms) | Trains by default; `mip_opt_out=true` [V] |
| AssemblyAI `assemblyai-stt-3-7` / Universal-2 | `zh` only [V] | No | No | Not documented | 0.21 (U-2 0.15) [V] | **Prohibited**: ToS §2.4(f) "engage in competitive analysis or benchmarking" [V] (https://www.assemblyai.com/legal/terms-of-service) | Licensed for training; free users cannot opt out [V] |
| Speechmatics (Standard / Enhanced / Melia 1 / Oak 1, `cmn`) | "Global Mandarin" incl. Taiwan; Traditional output selectable [V] | No [V] | No [V] | **Traditional or Simplified, selectable** [V] | 0.45 / 0.75 / 0.24 / 0.30 [V] | None found [V] | Not used unless you opt in [V] |
| Mistral `voxtral-small-transcribe-3-1` / `-mini-…-3-1` | "Chinese" [V] | No | No | Not documented | 0.24 / 0.21 [V] | None found [V] | Not used except opt-in products [V] |
| Alibaba `qwen3-asr-flash` (+ `-filetrans`) | Mandarin, no TW variant [V] | **Yes: 闽南语 under `zh`** [V] | No [V] | Simplified [I] | ~0.12 [V] | None in paid terms; **console-trial outputs may not be shown to third parties** [V] | "Never uses your data for model training" [V] |
| Alibaba `qwen-audio-3.1-asr-flash` ("Qwen3.1 ASR Flash") | 港台 Mandarin accent [V] | **Yes: 闽南语** [V] | **Yes: 客家话** [V] | Simplified [I] | Token-priced ($0.15 in / $0.47 out per 1M tokens); per-hour not computed | Same | Same |
| Yating 雅婷 (Taiwan AI Labs) `asr-zh-tw-std` | Yes [V] | **Partial**: Mandarin+Taigi mixed speech, no Taigi-only model [V] | No [V] | Traditional Han [V] | TWD 144 ≈ US$4.5 (+5% tax) [V price, G conversion] | No explicit benchmark clause; §3(b)(vii) bars building competing products [V] | **§6(b): perpetual, irrevocable licence to use and publish submitted content** [V] (https://developer.yating.tw/files/terms-of-service.pdf) |
| 台灣大哥大 + 長問科技 myVoca | Yes [V] | Yes [V] | Yes, 四縣/海陸 [I] | Unknown | No public price; enterprise trial only [V] | Unknown | Unknown |

Sources: https://developers.openai.com/api/docs/pricing ; https://openai.com/policies/sharing-publication-policy/ ; https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=stt ; https://www.microsoft.com/licensing/terms/product/ForallOnlineServices/all ; https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages ; https://cloud.google.com/terms/service-terms ; https://aistudio.google.com/docs/models/gemini-transcribe-1 ; https://aistudio.google.com/docs/terms ; https://elevenlabs.io/docs/overview/capabilities/speech-to-text ; https://elevenlabs.io/terms-of-use ; https://developers.deepgram.com/docs/models-languages-overview ; https://deepgram.com/terms ; https://www.assemblyai.com/legal/terms-of-service ; https://docs.speechmatics.com/speech-to-text/languages ; https://www.speechmatics.com/terms-and-conditions ; https://docs.mistral.ai/inference/pricing ; https://legal.mistral.ai/terms/commercial-terms-of-service ; https://help.aliyun.com/zh/model-studio/asr-model ; https://help.aliyun.com/en/model-studio/bailian-service-notes ; https://developer.yating.tw/zh-TW/pricing ; https://www.techbang.com/posts/128350-myvoca-multi-lang-speech-ai . The Deepgram and AssemblyAI clauses were re-checked by a second fetch [V].

Notes:
- Not verified: the output script for OpenAI, ElevenLabs, AssemblyAI, Mistral and Qwen; the MAI-Transcribe-2.5 price; the per-hour price of Qwen 3.1; myVoca terms. Cyberon 賽微, Chunghwa Telecom and 客委會 have no public self-serve ASR API that we could find [I]. 意藍, Acer and NCHC were not searched.
- Rough budget [I]: a 10-hour v1 test set across 8 APIs at ≤$1/h costs < US$100; Yating ≈ US$45.

---

## 6. How hf-audio/open_asr_leaderboard structures evaluation (to mirror)

Repo: https://github.com/huggingface/open_asr_leaderboard (Apache-2.0, last push 2026-12-23) [V].

**Layout** [V] (repo tree):
- **One folder per runtime family, not per model:** `transformers/`, `nemo_asr/`, `ctranslate2/`, `granite/`, `kyutai/`, `phi/`, `cohere/`, `speechbrain/`, `espnet/`, `tensorrtllm/`, and ~40 vendor-specific folders. Each has a `run_eval.py` (plus `run_eval_ml.py` for multilingual) and one or more `submit_jobs_<model>.sh`.
- `api/`: `run_eval.py`, `run_eval_ml.py`, `run_api.sh`, `run_api_ml.sh`, `run_api_longform.sh`, `Dockerfile`, and `providers/<vendor>_provider.py`. There are 40 providers, including openai, gemini, microsoft_azure, elevenlabs, assemblyai, speechmatics, mistral, soniox, revai, zoom.
- `normalizer/`: `normalizer.py` (English, Whisper-style), `chinese_normalizer.py`, `data_utils.py` (dataset loading), `eval_utils.py` (manifest writing and scoring), `model_ids.py`.
- `requirements/requirements_<family>.txt`, pinned per family. `scripts/` holds `submit_utils.sh` (shared dataset lists and pins), `rescore_all.py`, `open_results_pr.py`, `prepare_urgent2024.py` (template for adding a dataset). `benchmark_fitting/` checks whether models overfit the references.

**How a model is added** [V] (README; `.github/PULL_REQUEST_TEMPLATE.md`):
1. Pick or extend a family folder. Copy `transformers/run_eval.py` if the model needs custom code; it must batch, use `normalizer/data_utils.py` for loading and manifest writing, and **save un-normalised outputs**.
2. Add `submit_jobs_<model>.sh` listing `"model_id <commit-sha>"` pairs (revision **pinned**), a pinned container image `cr.hf.co/hf-audio/open-asr-leaderboard-<family>:<tag>`, dataset configs from `scripts/submit_utils.sh`, and per-dataset batch sizes.
3. Jobs run on HF Jobs `h200` (one job per model × dataset) and write to an HF Storage Bucket. The script syncs results back and prints a CSV.
4. Rules: the same decoding hyper-parameters on every dataset; prompts only as a dataset-agnostic "mode" switch (no dataset names or vocab lists); warm-up must not use test data; report total params, licence, encoder/decoder type and a training-data disclosure link; ensembles are flagged.
5. API models: add `api/providers/<api>_provider.py` implementing `APIProvider.transcribe(model_variant, audio_file_path, sample, use_url, language, prompt) -> str` and registered with `@register("<prefix>")`. Then add a `MODEL_CONFIGS` line (`"<prefix>/<variant> <max_workers>"`) in `run_api.sh` and pass the key into `docker run`. The vendor must report RTFx > 1, handle clips up to 125 s, and **promise not to train on, log or retain the evaluation audio** (private sets).

**Manifest / output format** [V] (`normalizer/eval_utils.py::write_manifest`): one JSONL per run at `results/MODEL_<model-id>_DATASET_<dataset-path>_<dataset-name>_<split>.jsonl`. One line per utterance:

```json
{"audio_filepath": "...", "duration": 4.21, "time": 0.083, "text": "<raw reference>", "pred_text": "<raw hypothesis>", "...extra_fields": "..."}
```

Scoring happens later (`score_manifest` writes `<manifest>.score.json`). Because raw `text`/`pred_text` are stored, a normaliser change only needs `scripts/rescore_all.py`, not re-inference [V]. RTFx = Σduration / Σtime.

**Chinese handling there, and why we must diverge** [V] (`normalizer/chinese_normalizer.py`): CER for `zh`; NFKC, then **OpenCC `t2s` (Traditional to Simplified)**, lowercasing, bracket-tag removal, removing spaces next to Han, Arabic numbers to Chinese numerals via `wetext`, then stripping punctuation. For a Taiwan benchmark we would likely mirror the structure but convert to **Traditional (s2twp or t2tw)** or score script-insensitively, and handle 台語漢字 variants (the metrics worker's call). This is a recommendation [I].

Suggested mirror for us [I]: `runners/{transformers,ctranslate2,qwen_asr,funasr,blackbear,api}/run_eval.py`, one `models/<id>.yaml` per engine (id, revision SHA, runner, language arg, prompt, batch size, chunking), the same JSONL manifest fields plus `lang`, `accent` and `source_date`, and a single scorer that can be rerun.

---

## 7. Recommended v1 roster

### 7.1 Run locally on one RTX 3090 (24 GB)

| # | Engine | Runner | Lanes to report | Caveat |
|---|---|---|---|---|
| 1 | `MediaTek-Research/Breeze-ASR-26` | transformers Whisper, `language="zh"`, ≤30 s clips | Taigi (Mandarin-ref), Mandarin | Zero-weights report not reproduced [M] |
| 2 | `MediaTek-Research/Breeze-ASR-25` | transformers Whisper | Mandarin, code-switch, English | Clean data; the control model |
| 3 | `adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0` (CT2) | faster-whisper, `language="zh"`, VAD, beam 5 | all four | Pin revision ≥ `44a55e62fe`-era (Apache); contamination unknown |
| 4 | `openai/whisper-large-v3` | transformers / CT2 | Mandarin, English (Taigi/Hakka as "out-of-language" reference) | |
| 5 | `openai/whisper-large-v3-turbo` | same | same | MIT |
| 6 | `openai/whisper-large-v2` | same | same | Base of Breeze and Taiwan Tongues, so it gives the fine-tune delta |
| 7 | `Qwen/Qwen3-ASR-1.7B-hf` | transformers-native (or qwen-asr/vLLM) | Mandarin, English, Taigi ("Minnan") | Convert output s2tw before scoring; the `qwen-asr` package with the non-`-hf` repos is what was run [M] |
| 8 | `Qwen/Qwen3-ASR-0.6B-hf` | same | same | |
| 9 | `CohereLabs/cohere-transcribe-2.0` | transformers ≥5.27, `language="zh"`/`"en"` | Mandarin, English only | No Taigi or Hakka by design |
| 10 | `OpenFormosa/blackbear-asr` | own package, `language="nan"`/`"auto"` | Mandarin, Taigi | **Gated auto + AUP; HIGH contamination flag, so publish with an asterisk** |
| 11 | `FunAudioLLM/Fun-ASR-Nano-2512-hf` | transformers | Mandarin, Taigi ("Min"), **Hakka** | Mainland dialect training |
| 12 | `XiaomiMiMo/MiMo-V2.5-ASR` | own repo | Mandarin, Taigi ("Hokkien") | 7.6 B, 18.6 GB peak [M] |
| 13 | `NUTN-KWS/Whisper-Taiwanese-Hakka-model-v0.2.6` | transformers | Hakka | CC-BY-NC |
| 14 | `NUTN-KWS/Whisper-Taiwanese-model-v0.5` | transformers | Taigi | CC-BY-NC |
| 15 | `FunAudioLLM/SenseVoiceSmall` | funasr | Mandarin, English | Speed reference; pin `3a2c3f2061`, 0.94 GB, new `funasr` adapter needed (§10.2) |

Stretch for v1.1: `FireRedTeam/FireRedASR2-AED`, `formospeech/whisper-large-v2-taiwanese-hakka-v1` (after approval), `microsoft/VibeVoice-ASR` (long-form), `hf-audio/omniasr-ctc-7b-v2` (romanisation track only), `CohereLabs/cohere-transcribe-2.0-nano`, `chienhsinlin/helioslm-asr-tw-v6m` (existing Whisper adapter; Taigi output in Taigi characters; §10.3).

### 7.2 Needs API key and budget

| Engine | Lanes | Condition |
|---|---|---|
| Alibaba `qwen3-asr-flash` and `qwen-audio-3.1-asr-flash` | Mandarin, **Taigi**, **Hakka (3.1)**, English | Paid API only (not the console trial); s2tw before scoring |
| Google Cloud Chirp 3 (`cmn-Hant-TW`) | Mandarin, English | Our own team must run it, and we must publish full replication details (§7) |
| Google `gemini-transcribe-1` | Mandarin, English (Taigi/Hakka by prompt, out of spec) | **Paid tier only** |
| OpenAI `gpt-transcribe` (+ `gpt-4o-transcribe` as legacy reference) | Mandarin, English | 25 MB per file, so chunk long audio |
| Azure Speech `zh-TW` batch / fast | Mandarin, English | Fine unless the operator sells competing ASR |
| ElevenLabs `scribe_v3` | Mandarin, English | Opt out of training first |
| Speechmatics (Enhanced, Traditional output) | Mandarin, English | — |
| Mistral `voxtral-small-transcribe-3-1` | Mandarin, English | — |
| Yating 雅婷 `asr-zh-tw-std` | Mandarin, Taigi-mixed | **Only with a written data agreement** (perpetual content licence in its ToS); it is the de-facto local commercial reference and the Breeze Taigi paper already scores it |
| myVoca (台灣大哥大 / 長問) | all four | Only if an enterprise trial and publication permission are granted |

**Skip unless written permission is obtained:** Deepgram and AssemblyAI. Both ToS explicitly forbid benchmarking or competitive analysis [V].

### 7.3 Skip for v1, with reason

| Engine | Reason |
|---|---|
| `adi-gov-tw/Taiwan-Tongues-ASR-CE-pretrained-v1.0` as the headline entry | Fine-tuning checkpoint; benchmark the `-v1.0` CT2 inference build instead (optionally both, to check they match) [V/I] |
| NVIDIA Canary / Parakeet / parakeet-ultra / canary-qwen | No Chinese [V] |
| Kyutai STT | en/fr only [V] |
| IBM Granite speech 3.3 | No Chinese [V] |
| Voxtral Mini 3B / Small 24B (2507) | No zh on card [V]; 24B does not fit a 3090 [I] |
| `facebook/mms-1b-all` | NC licence; no nan/hak; superseded [V] |
| Meta Omnilingual (main track) | Romanised nan/hak only (`*_Latn`) [V]; keep for a possible 台羅 track |
| `google/gemma-3n-E4B-it` | Gated manual; superseded by Gemma 4 [V] |
| Phi-4-multimodal, Gemma-4-E4B, GLM-ASR-Nano, Voxtral-Realtime | Not Taiwan-relevant enough for v1; revisit if the Mandarin lane needs more coverage [I] |
| Deepgram Nova-3, AssemblyAI | ToS forbid benchmarking or competitive analysis [V] |
| "MINNASR" | Named in BlackBear's comparison (Taigi 7.81, Mandarin 8.03 on its private sets) but not found on the Hub, GitHub or the web on 2026-12-26 [V that the searches were empty]. Ask OpenFormosa what it is (§10.1) |
| `ASLP-lab/WS-Min-ASR` | Writes Mandarin for Minnan audio, but no licence is stated and its training data is online drama and archival TV with OCR'd subtitles, a high contamination risk [V data, I risk]. Revisit once ASLP gives a licence and sources (§10.3) |
| `justin0711/LFM3-Omni-2B-Taigi`, `iNLP-Lab/Myna-Hokkien`, `Rayantion26/JINGSI-Taiyu-STT-Preview` | Custom code and Taigi-character output; Singapore Hokkien at 35 B; a one-video preview (§10.3) [V] |
| Small community Whisper Taigi fine-tunes | Tiny data, unclear licences and maintenance [V that they exist] |

---

## 8. Open items before running

1. ~~Breeze-ASR-26 zero-tensor report: confirm or refute with a 5-clip smoke test; record the commit SHA (`7b992682e7` is the current head) [V].~~ Refuted at `7b992682e7` [M]; see §9.
2. Request BlackBear access (auto-approve) and formospeech Hakka access (manual).
3. Ask moda / 台灣大哥大 for Taiwan Tongues training-data provenance; ask MediaTek for the Taigi synthetic text sources; ask OpenFormosa which Taigi dramas were used.
4. Decide the Taigi/Hakka reference convention (Mandarin translation vs 漢字 vs 台羅) with the metrics worker. It decides which engines are scoreable per lane.
5. The Hakka 腔調 (四縣 / 海陸 / 大埔 / 饒平 / 詔安) is **not stated by any model card** reviewed [V that it is absent]. Record 腔調 per test clip so per-accent breakdowns are possible later.

---

## 9. Corrections from running the models (2026-12-26)

Sections 1 to 8 were written before any weights were downloaded. The adapters PR then ran 17 open-weight models through `twasr run` on 20 real clips (5 per language, 5 to 30 s) on one RTX 3090. What that changed is marked **[M]** above and collected here. The pinned revisions, decoding settings and per-model caveats are in `adapters/models/<name>.toml`; `uv run python -m adapters list` prints them.

These are observations from a smoke run, not benchmark results. Script and wording were judged against broadcaster captions that no human has verified.

| Model | What the survey said | What running it showed |
|---|---|---|
| Taiwan Tongues ASR CE (`-v1.0`, CT2) | Raw output may be Simplified [I]; Taigi/Hakka output form "most likely" Mandarin [I]; ≥10 GB recommended | Raw output is Traditional for Mandarin, Taigi and Hakka audio. Taigi and Hakka come out as Mandarin renderings. Peak 3.8 GB in float16. |
| Breeze-ASR-26 | Open report of 320 all-zero tensors and empty output | Not reproduced at `7b992682e7`: 0 of 1,259 tensors are all zero, and every smoke clip returned text. Output is Traditional. English audio mostly comes out translated into Mandarin. On all 583 English preview clips the language sent changes what comes out, not the score: `en` gives English text for 110 clips (97.6% WER), `zh` for none (100.5%), no language for 61 (102.1%), and neither difference is measurable. Those WERs are over the 546 scored English clips of the preview dataset state of 2026-12-26, before version 0.3.0, which scores English on 476. The fine-tune tagged every example `zh` after a doubled start token, so Transformers' language detection picks unrelated languages for this model (registry entries `breeze-asr-26-en-as-zh` and `breeze-asr-26-autodetect`). |
| Breeze-ASR-25 | Storage precision not stated | Weights are stored in bf16. |
| Whisper large-v2, large-v3, large-v3-turbo | `zh` output mixes scripts [I] | With no prompt, all three wrote Traditional on the Mandarin clips. Turbo on Hakka audio was mixed. Greedy decoding without temperature fallback looped on one clip each (v2 on Mandarin, v3 and turbo on Hakka). |
| BlackBear-ASR | Hakka experimental; script Traditional [I]; peak 5.4 GB [V] | Hakka has its own setting, `language="hak"`. Output is Traditional. Peak 6.4 GB. The package metadata omits `einops`. |
| Qwen3-ASR 1.7B and 0.6B | "Minnan" supported [V]; Simplified [I]; output conventions [G] | `language` accepts no Minnan value: Taigi is decoded as `Chinese`. Output is Simplified. Taigi audio comes out as Minnan wording, not a Mandarin rendering, so it loses against Mandarin references on wording as well as errors. Hakka audio is sometimes detected as Cantonese when the language is not forced. |
| Cohere Transcribe 2.0 | Simplified likely [G] | Simplified confirmed. With no language given, the model detects it. |
| Fun-ASR-Nano-2512 | Min and Hakka dialects claimed [V] | The only accepted languages are zh, en and ja: Min and Hakka have no setting. The `-hf` checkpoint runs on Transformers alone. Output is Simplified; Taigi output mixes in Taigi characters. |
| FireRedASR2-AED | ~1 B parameters [G]; long-form unknown | 1.18 B parameters, 5.6 GB peak. The vendor's limit is 60 s. Output is Simplified, lower-case and unpunctuated. Hokkien comes out as Hokkien wording. The vendor lists Minnan, but none of its 19 dialect test sets is Minnan. |
| FireRedASR2-LLM | Mentioned only in passing | 8.52 B parameters. The vendor's fp32 recipe needs 34 GB; its own half-precision switch (bf16) brings the peak to 17.4 GB. On 10 clips, bf16 on GPU and fp32 on CPU gave the same text for 9 and differed by 2 characters on the tenth. The vendor's limit is 40 s. |
| MiMo-V2.5-ASR | ~16 GB, tight [I]; flash-attn a risk; script unknown | 18.6 GB peak in bf16, which fits. The vendor links a prebuilt flash-attn 2.7.4 wheel. Output is Simplified; Taigi comes out as Taigi wording. The vendor code picks its instruction at random from 22 phrasings, so a deterministic run must fix one. The weights are stored in fp32 (32 GB on disk), which makes a cold load slow. |
| NUTN Whisper-Taiwanese v0.5 and Hakka v0.2.6 | Output form unknown [G] | Both cards tag only `en` and `zh`. On broadcast speech both are unusable even in their own language: the Taigi model writes short, mostly unrelated Han text, and the Hakka model writes Hakka orthography and falls into repetition on 16 of 20 clips. float32, the card's own pipeline call and 10 s pieces did not change that. |
| Nemotron 3.5 ASR streaming 0.6B | No entry | `nvidia/nemotron-3.5-asr-streaming-0.6b`, 0.6 B parameters, 3.7 GB peak. The licence is the Linux Foundation's OpenMDW-1.1, not an NVIDIA licence: it grants use without restriction and places no obligation on outputs, so benchmark results may be published. Mandarin is offered only as `zh-CN`, output is Simplified, and there is no Taigi or Hakka. |

Two things follow for scoring:

- Qwen3-ASR, FireRedASR2 and MiMo write Taigi in its own wording. Against Mandarin-rendering references they are penalised for wording, not only for recognition errors, and the leaderboard should say so next to their Taigi numbers.
- Decoding recipes differ by family because each model runs with its vendor's default: Taiwan Tongues uses beam 5 with temperature fallback and VAD, the Transformers Whisper models decode greedily with no fallback.

---

## 10. MINNASR, SenseVoice-Small and Taigi/Hakka models released since 2026-06-26 (checked 2026-12-26)

The owner asked whether "Mina ASR" has been tested. BlackBear-ASR's card names MINNASR as the best of 12 systems on its private Taigi set and SenseVoice-Small as the best other system at rejecting audio with no speech. This section was checked live on 2026-12-26 against the Hub API, GitHub and arXiv. Nothing was downloaded or run, so there is no [M] here. Download sizes are sums of the Hub API's file metadata.

### 10.1 MINNASR

| Item | Finding |
|---|---|
| What BlackBear reports | Card at revision `fb9e3fb4b2fa596eb7222d17755205b800ac83ce` (gated, read with an accepted token), main table row: `\| 臺語→中文字幕（自建） \| 錄音未出現在訓練資料中 \| 1,000 筆／2.64 h \| 15.62 \| 3 \| MINNASR 7.81 \|` [V] (https://huggingface.co/OpenFormosa/blackbear-asr). The repo's chart adds MINNASR's other in-house score, **8.03 on the Mandarin set**, beside Breeze-ASR-26 at 8.29 (Taigi) and 9.25 (Mandarin), and says "7 of 12 systems shown" [V] (https://github.com/OpenFormosa/blackbear-asr/blob/fc18503c56f8f8668d902cc4343d59a85517bfd8/assets/results-en.png). |
| The test set | The card says: "兩個自建測試集不公開。它們的參考答案是既有逐字稿，並以其他辨識器交叉核對後保留，所以對參與核對的系統（國語：Qwen3-ASR、Breeze-ASR-25；臺語：Breeze-ASR-26）較有利。" (Both in-house sets are private. Their references are existing transcripts kept after cross-checking with other recognisers, which favours the systems used for the check.) Also: "臺語的參考答案是中文字幕，不是臺語漢字。" (Taigi references are Mandarin captions, not Taigi characters.) Every system used its official default decoding, with one normaliser and a "連續重複只算一次" post-process [V] (card). |
| What it is | **Not found.** The card does not name the 11 other systems, MINNASR's maker, how it was run, or whether it is open or an API [V]. Empty results on 2026-12-26 for: Hub models, Spaces and datasets searched for `minnasr`, `minn-asr`, `minnan-asr`, `mina-asr`, `minasr` [V] (`https://huggingface.co/api/models?search=…`); GitHub repository, code and issue search for `MINNASR` [V]; BlackBear's GitHub issues #21–#50 and its Hub discussions [V]; an exact-phrase web search [V]. The GitHub user `MinnaSR` is an unrelated account created in 2017 with no repositories [V] (https://github.com/MinnaSR). |
| Output form | Mandarin text for Taigi audio: 7.81% against Mandarin-caption references is impossible for a model that writes Taigi characters or romanisation [I]. Hakka and English: unknown. |
| Candidates for what it could be | `sennsennsennshuu/CN-MultiDialect-Minnan-ASR` is ruled out because it writes toneless Tâi-lô, which cannot score 7.81 against Mandarin captions [I] (https://github.com/sennsennsennshuu/CN-MultiDialect-Minnan-ASR). ASLP's `Qwen3-ASR-WSM-Mandarin` (§10.3) writes Mandarin for Minnan audio, so it fits the output form, but nothing links the two names [G]. It could also be a private or commercial system [G]. |
| How far to trust 7.81 | One number on a private set of 1,000 clips that only BlackBear's authors hold, with no interval [V]. Taigi references were kept after cross-checking against Breeze-ASR-26, which scored 8.29 [V], so the set is tilted toward systems that agree with Breeze-26 [I]. It shows MINNASR is strong on that set, not how it ranks on broadcast Taigi [I]. |
| Add? | **No, not now.** There is nothing to download or call, and AGENTS.md forbids reporting a score we did not run. Ask OpenFormosa what MINNASR is (an issue on https://github.com/OpenFormosa/blackbear-asr) and revisit if it turns out to be public. |

### 10.2 SenseVoice-Small (`FunAudioLLM/SenseVoiceSmall`)

BlackBear means this repo: its card writes "SenseVoice-Small", the name the FunAudioLLM paper uses for this checkpoint [V] (arXiv 2407.04051). It was already in §4.1 and in §7.1 as #15, but has no registry entry in `adapters/models/`.

| Item | Finding |
|---|---|
| Maker / revision | Alibaba's FunAudioLLM / FunASR team. Head `3a2c3f2061d13149951b81310803041396fd224f` (2026-12-24, a licence-wording commit). `model.pt` is unchanged since 2024-07-04 (commit `2b05887414`) [V] (`https://huggingface.co/api/models/FunAudioLLM/SenseVoiceSmall/paths-info/main`). |
| Licence | FunASR Model License v1.1 plus a SenseVoiceSmall clarification: "Commercial use is permitted." §2.2 requires credit to the source and authors and keeping the SenseVoiceSmall name. No clause mentions benchmarks or publishing results [V] (https://huggingface.co/FunAudioLLM/SenseVoiceSmall/blob/3a2c3f2061d13149951b81310803041396fd224f/MODEL_LICENSE.md). §4.2 ends the licence for "unjustified denigration, malicious smearing, or baseless insults"; a measured score with a published method is none of these [I]. §6 lets Alibaba revise the terms at any time [V], so record the licence revision with the run [I]. |
| Architecture / size | Non-autoregressive, encoder-only, 234 M parameters [V] (arXiv 2407.04051, model table). `model.pt` is 936,291,369 bytes, so the weights are stored in fp32 [I]. Fits a 3090 many times over [I]. |
| Languages | zh, yue, en, ja, ko [V] (card: "This release supports Mandarin, Cantonese, English, Japanese and Korean"). `language` takes `"auto"`, `"zh"`, `"en"`, `"yue"`, `"ja"`, `"ko"`, `"nospeech"` [V] (https://github.com/QwenAudio/SenseVoice/blob/8ecb39aac774c9875f9a08d8d0670d55adefa0df/README.md). **No Taigi, no Hakka** [V]. Per the registry rule, `nan-TW` and `hak-TW` would get `zh` and be marked `unsupported` [I]. |
| Output form | Raw text starts with language, emotion and event tags such as `<\|en\|>` [V] (card). Mandarin comes out in Simplified characters and without punctuation when `use_itn=False` [V, third-party] (https://huggingface.co/chung223/SenseVoiceSmall-zh-TW-CodeSwitch). The vendor's recipe sets `use_itn=True`, which adds punctuation and numerals [V]. The adapter would have to drop the `<\|…\|>` tags, as the Qwen adapter returns the text without the `language X<asr_text>` wrapper (`adapters/qwen_asr.py`) [I]. |
| Recipe | `pip install funasr torch torchaudio`; `AutoModel(model=<snapshot path>, device="cuda:0", disable_update=True)`, then `model.generate(input=path, language=…, use_itn=True)`. One pass handles up to 30 s; longer audio needs `fsmn-vad`, which benchmark clips (5 to 30 s) do not [V] (card). FunASR has SenseVoice built in (`funasr/models/sense_voice/`), so no vendor checkout is needed [V] (https://github.com/modelscope/FunASR/tree/main/funasr/models/sense_voice). Latest `funasr` is 1.4.30 (2026-12-21) [V] (https://pypi.org/project/funasr/). Untested whether it installs into the `hf` environment without changing its pins [G]; otherwise a new `funasr` environment. |
| Training data | About 300,000 h across the 5 languages; sources not disclosed [V] (arXiv 2407.04051, "Training Set for SenseVoice"). Contamination: **unknown** [I]. |
| Published scores | AISHELL-1/2, WenetSpeech, LibriSpeech and Common Voice against Whisper, as charts on the card [V]. No Taiwan set [V]. BlackBear: 83.1% of 480 no-speech clips left empty, best of the 11 other systems [V]. Our benchmark has no no-speech clips, so that strength does not show up in our numbers [I]. |
| Download | Files the recipe reads (`model.pt`, `config.yaml`, `am.mvn`, `chn_jpn_yue_eng_ko_spectok.bpe.model`, `configuration.json`): **936,682,164 bytes (0.94 GB)**. The whole repo is 944,008,175 bytes [V] (Hub tree API). `hf download FunAudioLLM/SenseVoiceSmall --revision 3a2c3f2061d13149951b81310803041396fd224f` |
| Add? | **Yes, low priority, Mandarin and English lanes only.** It is widely used (70,758 downloads in the last 30 days [V], Hub API), very fast, permissively licensed, and readers will ask for it. It adds nothing on Taigi or Hakka. It needs a new adapter family (`funasr`) and maybe a new environment. |

### 10.3 Taigi and Hakka ASR models released since 2026-06-26 that the survey missed

Searched on 2026-12-26: the Hub API with `filter=nan`, `filter=hak`, each combined with `filter=automatic-speech-recognition`, plus `search=` for taigi, hakka, taiwanese, hokkien, minnan, tailo, suisiann and sensevoice, sorted by `createdAt` (the `language=` parameter is ignored by the API and returns every model) [V]. GitHub repository search for minnan, taigi, hakka and taiwanese ASR [V]. arXiv for Hokkien, Hakka, Taigi, Minnan and "Taiwanese" with speech [V]. Format conversions of models already listed (CT2, GGML, MLX, ONNX and fp16 copies of Breeze-26, BlackBear and Taiwan Tongues) are left out.

| Id | Maker | Created | Size | Licence | Taigi / Hakka output | Worth adding? |
|---|---|---|---|---|---|---|
| `ASLP-lab/WS-Min-ASR` (folders `Qwen3-ASR-WSM-Mandarin`, `Qwen3-ASR-WSM-Min`, `FireRedASR2-AED-WSM`) | ASLP@NPU with Nanjing Univ., Xiamen Univ., the WeNet community and others [V] (https://github.com/ASLP-lab/WenetSpeech-Min-Repo) | 2026-10-17 | Qwen3-ASR-1.7B fine-tunes, bf16, 4.7 GB per folder [V] | **None stated**: no licence in the card or the GitHub repo; only a WeNet licence file in the FireRed folder [V] | **WSM-Mandarin writes Mandarin for Minnan audio**, our reference convention; WSM-Min writes Minnan characters; FireRed writes both [V] (card). Hakka: none | **Most relevant find, but not for v1 as it stands.** (1) No licence. (2) **High contamination risk** [I]: trained on WenetSpeech-Min, 10,000 h "collected from diverse online media", 54.7% drama, with "challenging archival television material", and Mandarin references taken from "OCR-extracted and normalized subtitles" [V] (repo README; arXiv 2609.36834). The region is not stated [V]; Taiwanese Taigi drama is likely part of online Minnan drama [G]. Self-reported Mandarin-output CER on its own WS-Min set: 42.56 [V]. It loads with `qwen-asr`, so the existing `qwen` environment and adapter would likely work [I]. Download for WSM-Mandarin per the card's patterns: 4,714,474,445 bytes: `hf download ASLP-lab/WS-Min-ASR --revision a7013001554ed48aabcb788b0d38aaca3ef3667d --include "Qwen3-ASR-WSM-Mandarin/*.safetensors" "Qwen3-ASR-WSM-Mandarin/*.json" "Qwen3-ASR-WSM-Mandarin/*.txt" "Qwen3-ASR-WSM-Mandarin/*.jinja"`. Ask ASLP for a licence and the source list first. |
| `ASLP-lab/CN-MultiDialect-ASR` | ASLP@NPU, Nexdata [V] | 2026-08-08 | 2.35 B [V] | Apache-2.0 [V] | Minnan is one of its dialects, written as Minnan characters, not Mandarin [I]; WS-Min Minnan CER 18.59 [V]. Hakka: not listed [V] | Optional, like Qwen3-ASR: on Taigi it would lose on wording against Mandarin references [I]. Sources of its ~100k h are not itemised [V]. |
| `chienhsinlin/helioslm-asr-tw-v6m` and `-v5` | Individual (HeliosLM) [V] | 2026-11-05 | 1.55 B, Whisper-large-v3 fine-tune, 3.09 GB [V] | Apache-2.0 [V] | Taigi in **Taigi Han characters**, no Tâi-lô; Mandarin in Traditional [V]. Hakka: none | **Stretch, cheap.** Runs with the existing `whisper_hf` adapter, `language="zh"` [I]. Trained only on public data (Common Voice 27 zh-TW and nan-tw, FLEURS, AISHELL-1), so contamination is low [V data, I flag]. Self-reported CV27 zh-TW CER 5.42 (v6m) / 5.10 (v5) [V]. Its Taigi characters will lose against Mandarin references [I]. |
| `justin0711/LFM3-Omni-2B-Taigi` | Individual [V] | 2026-12-18 | 2.17 B, LFM3-Omni fine-tune, custom code [V] | LFM Open License v1.0: commercial use only below US$10 M annual revenue; no benchmark clause [V] (repo `LICENSE`) | Taigi in **教育部 Taigi characters** [V] | Skip for v1: custom code, Taigi-character output, trained and tested only on the Taiwan Tongues Common Voice sample and SuiSiann [V]. |
| `iNLP-Lab/Myna-Hokkien` | SUTD iNLP Lab [V] | 2026-07-21 | 35.3 B (Qwen3-Omni), 70.6 GB [V] | Apache-2.0 [V] | **Singapore** Hokkien speech-to-speech [V] | Skip: wrong variety, and 70 GB does not fit 24 GB in bf16 [I]. |
| `Rayantion26/JINGSI-Taiyu-STT-Preview` | Individual [V] | 2026-09-06 | LoRA on MERaLiON-3-3B-ASR [V] | MERaLiON-3 Public Licence [V] | Taigi to subtitle text; 346 clips from one video; "presentation preview only" [V] | Skip. |
| `sennsennsennshuu/CN-MultiDialect-Minnan-ASR` (GitHub) | Individual [V] | 2026-10-18 | LoRA on CN-MultiDialect-ASR [V] | Apache-2.0 [V] | **Toneless Tâi-lô** [V] | Romanisation track only. The git repo holds no weights [V]. |
| `chung223/SenseVoiceSmall-zh-TW-CodeSwitch` | Individual [V] | 2026-12-21 | SenseVoiceSmall fine-tune, fp16 [V] | FunASR licence [V] | None: zh and en only [V] | Only if SenseVoice is added and a Taiwan Mandarin variant is wanted. |
| `voxmosa/hakka-zipformer-round3-streaming-onnx` | Voxmosa [V] | 2026-11-26 | 364 MB [V] | Apache-2.0 tag, **gated manual** [V] | Hakka; card unreadable without approval [V] | Same status as the non-streaming round 3 model in §4.1. |
| `hf-audio/omniasr-llm-{300m,1b,3b,7b}-v2` | Meta, converted by HF [V] | 2026-11-13 | 0.3 to 7.8 B [V] | Apache-2.0 [V] | Tagged `nan` and `hak`; romanised like the CTC model in §4.1 [I] | Romanisation track only. |
| `twmht/tw-lid-cmn-nan-hak` | Individual [V] | 2026-12-08 | n/a | n/a | Language identification for Mandarin, Taigi and Hakka, not ASR [V] | Not a reference model; might help dataset checks. |

Also seen and skipped: `wei0828/wav2vec2-bert-taiwanese-asr-base` (no card), `LeeYuCheng/gemma-asr-taiwanese` (empty template card), `tecxmate/SkyTecx-models` (GGML builds of Breeze-25/26 and others, no new weights), `sivasub987/kiku-asr-teacher-175m` (Singapore, "research-preview" licence), `nphearum/PsarAI-Whisper-Turbo-Asia` (CC-BY-NC-4.0, 56 languages), and Teochew models (`GingerH/CSY-Teochew-ASR-Edge`, `teochew-gonghang/Qwen3_ASR_Teochew_pinyin`) [V that they exist]. Released before the window and also missing from §4: `justinchuby/SenseVoiceSmall-Hakka` (2026-05-04, no licence stated) and `formospeech/cohere-transcribe-03-2026-taiwanese-hakka` (2026-04-09, CC-BY-NC-4.0, gated manual) [V].

Papers since 2026-06-26 with Taigi or Hakka ASR results: arXiv 2612.10578 (LSCoT-ASR, Qwen3-ASR-0.6B with LoRA, TAT-MOE CER 12.48), 2609.18194 (T-SANDHI, Whisper with tone-sandhi streams, TAT-MOE) and 2608.29239 (SAMA-ASR, 30 h each of Taigi and Hakka) [V]. None of their abstracts mentions released weights [V].

---

## Sources (primary)

- HF API model metadata: `https://huggingface.co/api/models/<id>` for every id above (queried 2026-12-25)
- https://huggingface.co/adi-gov-tw/Taiwan-Tongues-ASR-CE-pretrained-v1.0 ; https://huggingface.co/adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0 ; https://github.com/adi-gov-tw/Taiwan-Tongues-ASR-CE ; https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-hakka-sample ; https://www.ithome.com.tw/news/181049
- https://huggingface.co/openai/whisper-large-v2 ; https://huggingface.co/openai/whisper-large-v3 ; https://huggingface.co/openai/whisper-large-v3-turbo
- https://huggingface.co/MediaTek-Research/Breeze-ASR-26 ; https://arxiv.org/abs/2603.19259 ; https://huggingface.co/MediaTek-Research/Breeze-ASR-26/discussions/3 ; …/discussions/4
- https://huggingface.co/MediaTek-Research/Breeze-ASR-25 ; https://arxiv.org/abs/2506.11130
- https://huggingface.co/Qwen/Qwen3-ASR-1.7B ; https://github.com/QwenLM/Qwen3-ASR ; https://arxiv.org/abs/2601.21337
- https://huggingface.co/CohereLabs/cohere-transcribe-2.0
- https://huggingface.co/OpenFormosa/blackbear-asr ; https://github.com/OpenFormosa/blackbear-asr ; https://openformosa.com/acceptable-use/
- https://huggingface.co/XiaomiMiMo/MiMo-V2.5-ASR ; https://huggingface.co/FunAudioLLM/Fun-ASR-Nano-2512 ; https://huggingface.co/FireRedTeam/FireRedASR2-AED ; https://huggingface.co/FunAudioLLM/SenseVoiceSmall
- https://huggingface.co/hf-audio/omniasr-ctc-7b-v2 ; https://github.com/facebookresearch/omnilingual-asr
- https://huggingface.co/NUTN-KWS/Whisper-Taiwanese-model-v0.5 ; https://huggingface.co/NUTN-KWS/Whisper-Taiwanese-Hakka-model-v0.2.6 ; https://huggingface.co/Ryanjelly/gua-hang-taigi-asr
- https://github.com/huggingface/open_asr_leaderboard (README, PULL_REQUEST_TEMPLATE.md, normalizer/eval_utils.py, normalizer/chinese_normalizer.py, transformers/run_eval.py, api/providers/__init__.py)
- §10 (queried 2026-12-26): https://huggingface.co/OpenFormosa/blackbear-asr (revision `fb9e3fb4b2`) ; https://github.com/OpenFormosa/blackbear-asr (`assets/results-en.png` at `fc18503c56`) ; https://huggingface.co/FunAudioLLM/SenseVoiceSmall (revision `3a2c3f2061`, `MODEL_LICENSE.md`) ; https://arxiv.org/abs/2407.04051 ; https://github.com/QwenAudio/SenseVoice ; https://pypi.org/project/funasr/ ; https://huggingface.co/ASLP-lab/WS-Min-ASR ; https://github.com/ASLP-lab/WenetSpeech-Min-Repo ; https://arxiv.org/abs/2609.36834 ; https://huggingface.co/ASLP-lab/CN-MultiDialect-ASR ; https://github.com/sennsennsennshuu/CN-MultiDialect-Minnan-ASR ; https://huggingface.co/chienhsinlin/helioslm-asr-tw-v6m ; https://huggingface.co/justin0711/LFM3-Omni-2B-Taigi ; https://huggingface.co/iNLP-Lab/Myna-Hokkien ; https://huggingface.co/Rayantion26/JINGSI-Taiyu-STT-Preview ; https://huggingface.co/chung223/SenseVoiceSmall-zh-TW-CodeSwitch ; https://arxiv.org/abs/2612.10578 ; https://arxiv.org/abs/2609.18194 ; https://arxiv.org/abs/2608.29239 ; Hub search API `https://huggingface.co/api/models?filter=nan&filter=automatic-speech-recognition&sort=createdAt` (and `filter=hak`)
