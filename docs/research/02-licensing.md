# 02 — Licensing and distribution

Survey date: 2026-12-25. Scope: who owns the source material, what comparable datasets do, Taiwan law, distribution options, licence recommendation.

This is a research summary, not legal advice. Nobody was contacted.

**Claim labels.** `[V]` = verified this session against the cited URL (or by a direct probe, described where used). `[I]` = inferred from verified facts; my reading. `[G]` = guess or recollection not re-checked. Where a fact comes only from a search-result snippet and the page itself could not be opened, it is marked `[V-snippet]`.

---

## 0. Bottom line

1. **The "Common Voice-like" plan is not viable for this source material.** Common Voice is CC0 because every contributor dedicates their own recording. A third party cannot put CC0 or CC-BY on clips cut from PTS / 公視台語台 / 客家電視 / TaiwanPlus programmes: the broadcasters' own terms reserve all rights, and only a rights holder can grant a Creative Commons licence. Being non-profit does not change that.
2. **All 37 videos in `dataset/sources.yaml` carry the standard YouTube licence**, not CC-BY (probed today).
3. **Every existing Taiwanese broadcast-derived speech corpus is closed**: MATBN (公視新聞), HAT-Broadcast (客家電視/電台), NER-Trs (教育電台) are all licensed by agreement, with no redistribution. The government's own Taiwan Tongues sample datasets use Common Voice and synthetic speech, not broadcast audio.
4. **Taiwan has no text-and-data-mining exception, infringement is criminal as well as civil, and there is a 2025 precedent** of a state-funded news agency (中央社) filing a criminal complaint against a student who shared a free dataset.
5. **Recommended route**: build the openly redistributable benchmark from clean-licensed audio (e), ask the broadcasters and 客委會 for written permission in parallel (d), and until permission arrives treat broadcaster material as an IDs-plus-timestamps reconstruction track (c) rather than hosted audio.

---

## 1. Who owns the broadcasts and subtitles, and what the broadcasters say

### 1.1 Terms of use

| Source | What the terms say | Label |
|---|---|---|
| 公視 main site | 「所有登載影音暨平面內容…均由公視基金會或其他權利人依法擁有其智慧財產權」; 「除基於善意宣傳與非商業合理使用並獲公視基金會同意之外，任何人不得逕自使用、修改、重製、公開播送、改作、散布…」; violators owe damages including legal fees. No clause on crawling, data mining, AI, Creative Commons or open data. | [V] https://www.pts.org.tw/zh_tw/about/terms |
| 公視新聞網 (PNN) | Same three clauses, word for word. | [V] https://news.pts.org.tw/service/2025-07-29 |
| TaiwanPlus | Footer "Copyright © 2026 PTS. All rights reserved." Content is "for information and non-commercial purposes only"; "You may only use Content for your own personal and private use"; you may not "modify, adapt, merge, edit, copy, archive, reproduce, sell, publish, transmit, perform, distribute, display, create derivative work of, or in any way exploit" it. No permission procedure stated. | [V] https://taiwanplus.com/copyright |
| 客家電視台 | The site is a JavaScript app; no copyright page could be retrieved (`/copyright`, `/terms`, `/privacy` return 404; the bundle contains only a cookie/privacy notice). Terms unknown. | [V] probe of https://www.hakkatv.org.tw/ ; content unknown |
| PeoPo 公民新聞 | Footer "Copyright © 2024-2026 Public Television Service Foundation. All Rights Reserved." Platform rules: uploaders license PTS (2.3); 「本平台推廣創用CC，使用者可直接選擇CC授權方式」(2.4); otherwise no use without authorisation (4.1). So CC applies per item, chosen by the citizen reporter, and covers citizen-reporter content, not PTS programmes. | [V] https://www.peopo.org/ , https://www.peopo.org/about/regulation/P1-1.htm |

Reading of the PTS clause `[I]`: the wording requires *both* non-commercial fair use *and* PTS's consent. It cannot override statutory fair use, but it tells you PTS's stated position: ask first.

"其他權利人" matters `[I]`: programmes contain commissioned productions, interviewees' speech, performers, and licensed music. PTS's own contracts note that some rights are managed by collecting societies ([V-snippet] PTS contract annex, https://stag-about.pts.org.tw/cp/non_drama/article/attachment/2022/1647483831w.pdf). Even PTS may not be able to sub-license everything in a clip.

### 1.2 Who operates what

- 公視基金會 is a 財團法人 funded by government donation; the competent authority is 文化部 (公共電視法 §2, §3). [V] https://6laws.net/6law/law/公共電視法.htm (the official law.moj.gov.tw page code was not located; text read from this mirror, latest amendment 民國115年1月16日).
- PTS's own footer lists 公視台語台, 客家電視台, 中華電視公司 and TaiwanPlus (「國際影音平台」) under 公廣集團. [V] https://www.pts.org.tw/
- 客家電視台 programme production has been commissioned by 客委會 to 公視基金會 through yearly procurement contracts. [V-snippet] Control Yuan report https://cybsbox.cy.gov.tw/CYBSBoxSSL/edoc/download/64302. Who holds the copyright in Hakka TV programmes (客委會 or 公視基金會) depends on those contracts and is **unknown** `[I]`.

### 1.3 公共電視法: no open-licence obligation

Verified provisions (same mirror URL as above):

- §12-1: cable and multimedia platforms must carry PTS channels free, and doing so "不構成侵害著作權". This is a must-carry immunity for platform operators, nothing more.
- §38: local-language programmes 「應以地方語言製播，並附中文字幕」. This is probably why Taigi and Hakka programmes carry Mandarin subtitles `[I]`.
- §42: the station must keep a library of programmes 「供公眾閱覽」 (viewing, not reuse).
- §11: public access to the station.

Nothing in the Act puts PTS output in the public domain or under an open licence `[I]`. 著作權法 §9 excludes only laws, official documents and similar from copyright, and §50 covers works published in the name of a 機關 or 公法人; PTS is a foundation, so neither applies `[I]`.

### 1.4 Creative Commons or open-data programmes at PTS

- No PTS-run Creative Commons or open-content programme for broadcast programmes was found. Several searches returned nothing; absence is not proof. `[I]`
- `info.pts.org.tw` 「公開資訊」 is corporate transparency, not content licensing. [V] footer of https://www.pts.org.tw/
- PeoPo is the only place where CC is offered, per item, by uploaders (above).

### 1.5 YouTube licence field (direct probe)

Method: `yt-dlp 2023.12.30 --skip-download --print license`, metadata only, run 2026-12-25. Control: Blender's Big Buck Bunny (`aqz-KE-bpKQ`) returned "Creative Commons Attribution license (reuse allowed)", so the field extracts correctly; `NA` means standard YouTube licence.

| Draft group | Channel(s) | Videos probed | Licence |
|---|---|---|---|
| 台語 | 公視台語台 台灣記事簿 | 10 / 10 | all standard |
| 客語 | 客家新聞 Hakka News (8), 客家電視 HakkaTV (1) | 9 / 9 | all standard |
| 繁體中文 | 公共電視-我們的島 | 10 / 10 | all standard |
| 英文 | TaiwanPlus (3), CONNECTED on TaiwanPlus (5) | 8 / 8 | all standard |

`[V]` by probe: none of the 37 draft videos is CC-BY.

One exception elsewhere `[V]` by probe: the PTS talk-show channel **`@PTSTalk`** (「尖鋒對話 PTSTalk」, about 209k subscribers, description links to the official 有話好說 site) has **older 有話好說 episodes marked CC-BY**: 15 distinct videos seen (e.g. `TA1QcJHN7fU`, `ZgwKyvqZyoM`, `hGCISl0A_us`, `o82tUd-_Bv4`), and the six whose dates were checked were uploaded between August 2017 and April 2018. The three December 2026 uploads on the same channel (`xtqxKXgOoQ4`, `hSloMEnD6z0`, `LcehDQuMSus`) are standard licence. The six checked videos showed no uploaded subtitle track. Whether the CC-BY tick was a deliberate PTS decision is unknown `[I]`; guests and third-party footage inside those episodes are not necessarily cleared by it.

Warning `[V]` by probe: YouTube's CC filter is full of mislabelled uploads. A search for 「台語」 with the CC filter returned 三立 variety-show clips and KTV music videos re-uploaded by third parties as "CC-BY". A CC-BY flag is only as good as the uploader's rights. YouTube itself says only content you can license may be marked CC BY ([V] https://support.google.com/youtube/answer/2797468).

### 1.6 Can a third party put CC0 or CC-BY on a derivative? **No.**

- CC0 can only be applied by the "Affirmer… to the extent that he or she is an owner of Copyright and Related Rights in the Work". [V] https://creativecommons.org/publicdomain/zero/1.0/legalcode.en
- CC: "You should not apply a license to material that you do not own or that you are not authorized to license." [V] https://creativecommons.org/faq/
- Cutting, resampling and aligning clips does not create a new right that displaces the broadcaster's; reproduction, public transmission and adaptation are the rights holder's exclusive rights (著作權法 §22, §26-1, §28). [V] https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=J0070017 ; application to this case `[I]`.
- A wrong CC0/CC-BY tag would also mislead every downstream user into believing they have rights they do not. `[I]`

What the owner *can* license: their own code, their own segmentation metadata, their own normalisation rules, and transcripts they wrote themselves of audio they are allowed to use (section 5).

Subtitles `[I]`: the CC subtitles are PTS's text. For Taigi and Hakka programmes they are a Mandarin rendering of the speech, which is closer to a translation than a transcript, so they are protected text in their own right, and a "normalised reference" derived from them is a copy of that text.

---

## 2. How existing speech datasets handle this

### 2.1 International

| Dataset | Source | What is redistributed | Licence / terms | Gating, takedown | Label |
|---|---|---|---|---|---|
| GigaSpeech | Audiobooks, podcasts, YouTube (10,000 h transcribed) | Audio + transcripts | Repo tag apache-2.0, but Terms of Access: "SpeechColab does not own the copyright of the audio files"; "only for non-commercial research and educational purposes" | HF gated plus Google Form; contact email, no formal takedown procedure stated | [V] https://huggingface.co/datasets/speechcolab/gigaspeech , https://github.com/SpeechColab/GigaSpeech |
| YODAS | YouTube, CC-marked videos only (369,510 h, 149 languages) | Audio + captions | Tag cc-by-4.0; card says original content "released under CC BY 3.0" (mismatch unexplained) | Not gated; removal by email to a Google Group | [V] https://huggingface.co/datasets/espnet/yodas |
| People's Speech | archive.org uploads with CC licences (30,000+ h) | Audio + transcripts | CC-BY and CC-BY-SA subsets | Contact email only | [V] https://huggingface.co/datasets/MLCommons/peoples_speech |
| VoxPopuli | European Parliament recordings | Audio (via download scripts) | Audio CC0, pointing to the Parliament's legal notice; code and models CC BY-NC 4.0 | None | [V] https://github.com/facebookresearch/voxpopuli |
| VoxCeleb | YouTube interviews | Originally URLs + timestamps; audio by request form | Metadata CC BY-SA 4.0 | The VoxCeleb1 page now says URLs/timestamps, audio and identity metadata are no longer available from the site; separate privacy notice | [V] https://www.robots.ox.ac.uk/~vgg/data/voxceleb/ , https://www.robots.ox.ac.uk/~vgg/data/voxceleb/vox1.html |
| WenetSpeech | YouTube and podcasts (22,400+ h) | Audio + labels | OpenSLR lists CC BY 4.0; download needs a password obtained by application form | Application form; no takedown text found | [V] https://www.openslr.org/121/ , https://github.com/wenet-e2e/WenetSpeech |
| Earnings-22 | Public earnings calls (119 h) | Audio + transcripts in the repo | CC BY-SA 4.0 | None stated | [V] https://github.com/revdotcom/speech-datasets/tree/main/earnings22 , https://arxiv.org/abs/2203.15591 |
| TED-LIUM 3 | TED talks | Audio + transcripts | CC BY-NC-ND 3.0, inherited from TED's own licence | None | [G] (OpenSLR and HF pages failed to load today) |
| AISHELL-1 | Commissioned read speech, 400 speakers | Audio + transcripts | Apache 2.0 | None needed | [V] https://www.openslr.org/33/ |
| MAGICDATA | Commissioned read speech, 755 h, 1,080 speakers | Audio + transcripts | CC BY-NC-ND 4.0 | None needed | [V] https://www.openslr.org/68/ |
| FLEURS | Commissioned read speech | Audio + transcripts | CC-BY-4.0. Chinese configs are `cmn_hans_cn` and `yue_hant_hk` only: **no Taiwan Mandarin, Hokkien or Hakka** | None | [V] https://huggingface.co/datasets/google/fleurs |
| ML-SUPERB | 143 languages from Common Voice, VoxPopuli, FLEURS, MLS and others | Re-packaged subsets | "All corpora are with either Creative Commons, MIT, GNU, or Free-BSD licenses" | A 1.5 h Taiwanese Hokkien set was contributed to the **hidden** test set | [V] https://arxiv.org/html/2305.10615 , https://arxiv.org/abs/2312.06668 |

Pattern `[I]`: datasets that host other people's broadcast or YouTube audio either (i) restrict themselves to material the uploader marked CC (YODAS, People's Speech), (ii) rely on a source that itself grants reuse (VoxPopuli, TED-LIUM), or (iii) host it anyway behind a research-only gate while disclaiming ownership (GigaSpeech, WenetSpeech). Group (iii) are large institutional projects outside Taiwan; none of them claims the audio is CC0.

### 2.2 Taiwan-specific

| Dataset | Source | Redistribution and licence | Label |
|---|---|---|---|
| **MATBN 公視新聞語料** | 198 one-hour PTS news shows, 2001–2003, recorded in the PTS studio | Distributed by ACLCLP on DVD for a fee under a signed agreement: "scientific research purposes only", no reproduction to a third party, no merchantable product. The agreement names National Chiao Tung University as rights owner. | [V] https://www.aclclp.org.tw/doc/matbn_brief_e.pdf , https://www.aclclp.org.tw/doc/matbn_edu_agr_e.pdf |
| **HAT 臺灣客語語音資料庫** (客委會) | Read speech: 四縣 396 h, 海陸 300 h; TTS 60 h + 60 h; **HAT-ASR-Sixian-Broadcast 280 h recorded from Hakka TV and radio** | ACLCLP agreement, non-exclusive, for research and development, commercial and non-commercial; **no sub-licensing; 「禁止…轉售、出版、發布、分享」** | [V] https://www.aclclp.org.tw/doc/hat_brief_c.pdf , https://www.aclclp.org.tw/doc/hat_agr_inst_c.pdf |
| **TAT-Vol1/Vol2 台灣台語語料** | Read speech, 200 speakers, about 50 h per volume (×6 microphones) | Copyright 國立臺北科技大學; ACLCLP agreement: academic, education or public-interest use only, no transfer to third parties | [V] https://www.aclclp.org.tw/doc/tat_vol.pdf , https://www.aclclp.org.tw/doc/tat_brief_c.pdf |
| TAT-MOE / 教育部台灣台語語音語料庫 | About 200 h × 6 channels | Opened for application in August 2024 via NAER's 「台灣台語語料庫應用檢索系統」; **actual licence terms not found** | [V] https://udn.com/news/story/6885/8187918 , https://sites.google.com/nycu.edu.tw/fsw/home/tat-phase-i ; terms unverified |
| NER-Trs-Vol1 (FSR-2018) | National Education Radio archive | "Non-Commercial Use Only"; ACLCLP contract: academic research only, no third parties | [V-snippet] https://sites.google.com/nycu.edu.tw/fsw/home/challenge-2018 , https://www.aclclp.org.tw/doc/ner_agr_e.pdf |
| FSR-2020 (Taiwanese ASR) | TAT-Vol1 (about 41 h train, 5 h pilot, 10 h final test) | TAT released under a non-commercial licence. A participant paper also mentions a 公視台語 training corpus; its terms were not found. | [V] https://arxiv.org/pdf/2104.04221 ; PTS part [V-snippet] |
| 公視台語台 × 陽明交大 | Plan (2023) to take 6,000 h of 台語台 programmes and build a 3,000 h corpus over four years, via a 教育部 project, 「參公視臺語台合作」 | Release terms not stated | [V] https://news.pts.org.tw/article/635590 |
| **Common Voice 28.0** (2026-12-04) | Volunteer read speech | CC0. zh-TW 132.01 h recorded / **77.95 h validated**, 2,348 speakers; nan-tw 24.32 h / **21.1 h validated**, 303 speakers; en 2,777 h validated. **No Hakka locale** in the release file. | [V] https://raw.githubusercontent.com/common-voice/cv-dataset/main/datasets/scripted-speech/cv-corpus-28.0-2026-12-04.json |
| **Taiwan Tongues ASR-CE datasets** (數發部數位產業署) | zh-TW, en, Hokkien: selected from **Common Voice 22.0**. Hakka: **all AI-synthesised** speech, text written by the team | cc0-1.0, ungated; Common Voice no-re-identification condition repeated; Hakka card requires keeping the "AI-synthesised" label | [V] https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-hokkien , https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-hakka , https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-zhtw-sample , https://huggingface.co/datasets/adi-gov-tw/Taiwan-Tongues-ASR-CE-dataset-en-sample |
| MinSpeech (HF mirror) | "copyrighted TV drama content" | Tag cc-by-nc-sa-4.0; gated: non-commercial research only, do not redistribute raw audio | [V] https://huggingface.co/datasets/NickWeng/minspeech |
| VoxHakka | Scraped 教育部 Hakka dictionary, 客委會 exam bank, 講客電台 (140 h after cleaning) | Model CC BY 4.0; **data "not available for redistribution"** | [V] https://arxiv.org/html/2409.01548 |

Three things stand out `[I]`:

1. The exact thing the draft proposes (PTS broadcast audio turned into an ASR corpus) was done in 2001–2003 as MATBN, with PTS's cooperation, and has been closed and research-only for twenty years.
2. 客委會 has already cleared 280 h of Hakka broadcast audio (HAT-Broadcast). A licensed route for Hakka exists; it forbids re-sharing, so a public benchmark needs a separate grant.
3. The open samples 數發部 publishes in the same four languages (Hugging Face cards, updated December 2026) use Common Voice and synthetic Hakka rather than broadcast audio. That is consistent with broadcast audio not being clearable as CC0 even for the government.

---

## 3. Taiwan law and YouTube terms

### 3.1 Legal facts

著作權法, all [V] https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=J0070017 :

- §22 reproduction, §26-1 public transmission and §28 adaptation are exclusive rights of the author.
- §9(1)(4): only 「單純為傳達事實之新聞報導所作成之語文著作」 is excluded from protection. That is the plain text of a factual news item, not the video, audio, narration, commentary or documentary.
- §52: quotation 「為報導、評論、教學、研究或其他正當目的之必要，在合理範圍內」.
- §62: 「政治或宗教上之公開演說、裁判程序及中央或地方機關之公開陳述，任何人得利用之」.
- §65(2): four factors — purpose and character (commercial or non-profit educational), nature of the work, amount used, effect on the potential market and current value.
- §91(1) and §92: unauthorised reproduction, public transmission or adaptation carries up to three years' imprisonment and/or a fine up to NT$750,000. §88: civil damages.
- §100: these offences are prosecuted **only on complaint** (告訴乃論), with a narrow exception for whole-work paid piracy.

Text-and-data-mining status:

- "Taiwan's Copyright Act contains no statutory exception for text and data mining or for AI training"; fair use is decided case by case under §65. TIPO's letter of 2023-06-16 treats feeding works into a model as reproduction unless fair use applies. [V] Chambers AI & IP 2026, Taiwan (Lee, Tsai & Partners), https://chambers.com/practice-guides/guides/ai-intellectual-property/taiwan/trends-and-developments
- 人工智慧基本法 passed third reading on 2025-12-23. [V] https://cna.com.tw/news/aipl/202512230036.aspx . It "does not itself create any copyright exception for text and data mining"; it requires a review of related laws within two years. [V] Chambers, same URL.
- TIPO held a public hearing on a generative-AI copyright guideline draft in 2026 that still "建議取得授權" for training use. [V-snippet] https://wantrich.chinatimes.com/news/20260805900006-420101 (page returned 403).

Cases:

- **中央社 v. NTU PhD student (2025).** The student shared `fineweb-zhtw`, a free Traditional-Chinese dataset filtered from a public Hugging Face dataset, containing about 140,000 CNA articles from 2011–2021. CNA filed a **criminal complaint**, saying it did not know the publisher's identity and did not send a takedown first. [V] https://www.bnext.com.tw/article/83821/ntu-phd-student-sued-by-cna-for-ai-training-dataset . Reported as settled. [V] https://www.twreporter.org/a/taiwan-sovereign-ai-zhtw-llm-copyright-conflict
- **法源 v. Lawsnote.** First instance (2025): founders sentenced to four and two years, about NT$105 million damages. [V-snippet] https://www.mirrormedia.mg/story/20250706inv007 . Appeal (智慧財產及商業法院, 2026-12-03, 114年度刑智上訴字第25號): all acquitted, because statutory-history data lacked originality, not because scraping was fair use; still appealable. [V] https://technews.tw/2026/12/05/lawsnote-found-not-guilty-on-all-charges-in-appeal-trial/
- 數發部 said it has not held licensing talks with CNA or public media for the sovereign AI corpus because it has no budget for fees. [V] twreporter, same URL.

YouTube Terms of Service (Taiwan version, effective 2022-01-05), [V] https://www.youtube.com/static?template=terms :

- You may not 「存取、重製、下載、發布、傳輸、播送…本『服務』的任何部分或任何『內容』」 unless expressly authorised by the Service or with prior written permission from YouTube and the rights holder.
- No access by 「任何自動化工具 (如機器人、殭屍網路或網路爬蟲)」 except public search engines or with written permission.
- The licence other users get from an uploader is limited to use 「經由本『服務』的功能」 such as playback and embedding.

Hugging Face: IP complaints go to dmca@huggingface.co; a confirmed claim disables the repository; counter-notice is possible. [V] https://huggingface.co/content-policy . Gating can collect username, email and custom fields, with automatic or manual approval. [V] https://huggingface.co/docs/hub/datasets-gated

### 3.2 My reading (not legal fact)

- **Downloading for private evaluation** breaches YouTube's terms (a contract matter, enforced by account or IP blocking) and is a reproduction under §22. For non-profit research on a small amount, a §65 fair-use argument is reasonable. Risk: low. `[I]`
- **Publishing clips on Hugging Face** adds public transmission (§26-1) of whole segments of creative programmes to anyone. Gating and "research only" wording do not create a licence; they only improve the fair-use posture and show good faith. `[I]`
- **§65 factors applied to hosted clips** `[I]`: (1) non-profit evaluation favours the owner; (2) documentaries and news magazines are creative works, which weighs against; (3) a benchmark of a few hours is small relative to PTS's output but may use most of each selected episode; (4) clips do not substitute for watching the programme, but a licensing market for exactly this use exists (MATBN, HAT-Broadcast, TAT via ACLCLP), which weakens the "no market harm" argument.
- **§9(1)(4) does not help**: it covers bare factual news text, not audio or video. The twreporter piece reports the same view from practitioners. `[I]` plus [V] twreporter.
- **§62 may help for a different source**: speech in the Legislative Yuan and public statements by agencies. It does not cover PTS programmes. `[I]`
- **Enforcement reality**: prosecution needs a complaint from the rights holder. PTS is a public-service body and may well prefer a conversation to a complaint, but the CNA case shows a state-funded media organisation going straight to a criminal complaint against an individual sharing a free dataset. Treat it as possible, not hypothetical. `[I]`
- **Voices are personal data**: interviewees and members of the public appear in these programmes. Redistribution outside the broadcast context raises 個資法 and personality-rights questions independent of copyright. `[I]`, not researched.
- **A dataset on a personal Hugging Face account** puts the exposure on the owner personally. `[I]`

---

## 4. Distribution options, ranked

Contamination note that applies to all options `[I]`: PTS and Hakka TV videos with subtitles are public on YouTube, so large web-trained models may already have seen them, whatever this project does. What the project controls is whether it publishes *aligned clip-reference pairs*, which make targeted training on the test set trivial.

| Rank | Option | Legal risk | Reproducibility cost | Contamination |
|---|---|---|---|---|
| 1 | **(e) Clean-licensed sources** as the public, redistributable core | Low, if each source's licence is recorded and honoured; residual risk from mislabelled CC uploads | Lowest: audio is hosted, results are exactly reproducible | High for Common Voice (its splits are common training data); moderate for freshly cut CC-BY talks; mitigated with a hidden split |
| 1 (parallel) | **(d) Written permission / partnership** | Lowest once granted; none while asking | Low after grant; calendar time and uncertainty before | Best: could include unpublished or held-back material and an agreed hidden test set |
| 2 | **(c) IDs + timestamps + reconstruction script** for broadcaster material | Low to moderate. No audio is transmitted by the project. Risk rises if full subtitle-derived references are published (that is PTS's text). Each user breaches YouTube ToS when rebuilding. | High: videos get deleted or re-edited, captions change, download tools break, and different users end up with different test sets | Same public audio; publishing references leaks labels |
| 3 | **(b) HF gated, research-only, takedown channel** with broadcaster clips | Moderate to high in Taiwan. It is still unauthorised reproduction and public transmission; criminal exposure exists on complaint; CNA precedent. Gating and prompt takedown reduce but do not remove it. | Low while it stays up; a takedown ends the benchmark overnight | Gate slows scraping; approved users can still train on it |
| 4 | **(a) Open redistribution** of broadcaster clips under CC0/CC-BY | High, and the licence tag would be false | Low until removed | Worst: open, aligned, and labelled as free to use |

### 4.1 Option (e): concrete candidates

Mandarin (Taiwan):

| Candidate | Licence | Size | Notes | Label |
|---|---|---|---|---|
| Common Voice zh-TW | CC0 | 77.95 h validated | Read speech; heavily used for training | [V] CV 28.0 JSON (URL above) |
| g0v.tw 台灣零時政府 YouTube | CC-BY on all 6 sampled videos (summit talks 2014–2020, 30–90 min each) | Unknown total | Spontaneous talks, some English sessions; no guaranteed human captions | [V] by probe (`kFftUb1gYtQ`, `7YMu-K66jHA`, …) |
| COSCUP 開源人年會 YouTube | CC-BY on all 6 sampled (2012–2026) | Unknown, large | Tech talks, Mandarin with English code-switching | [V] by probe (`fSpwH1rIBF0`, `xTbANsB2qUo`, …) |
| SITCON 學生計算機年會 YouTube | CC-BY on all 6 sampled | Unknown | Student talks | [V] by probe |
| PDIS channel + archive.tw transcripts | 2 sampled PDIS videos CC-BY; archive.tw transcripts "released under CC0" unless noted (2,089 conversation records) | Unknown hours | Audrey Tang talks and interviews in Mandarin **and English**, with human transcripts under CC0: the best-documented rights chain found | [V] probe (`bo8y8KERB6A`, `k-ld2INMOjQ`), https://archive.tw/ |
| `@PTSTalk` 有話好說 2017–2018 | CC-BY on 15 sampled episodes, about 1 h each | Unknown | Real PTS talk-show audio; no subtitle track seen; third-party footage inside episodes is a residual risk | [V] by probe (section 1.5) |
| 立法院 proceedings | Website declaration: free, non-exclusive, sub-licensable, attribution required; some audiovisual works excluded where the agency says so. §62 covers public statements by agencies. | Very large | Whether IVOD video falls under the declaration is **not confirmed**; 公報 gives near-verbatim text. Includes some Taigi and Hakka speech. | [V] https://www.ly.gov.tw/Pages/List.aspx?nodeid=10772 ; IVOD status `[I]` |

Taiwanese Hokkien:

| Candidate | Licence | Size | Notes | Label |
|---|---|---|---|---|
| Common Voice nan-tw | CC0 | 21.1 h validated, 303 speakers | Mostly single words and short phrases | [V] CV 28.0 JSON; "mostly single words" [V-snippet] Mozilla Data Collective listing |
| 教育部臺灣台語常用詞辭典 audio | CC BY-ND 3.0 TW for 「文字、音檔內容」 | Not checked | ND means files should be used unmodified; cutting or resampling is arguably adaptation | [V] https://sutian.moe.edu.tw/zh-hant/piantsip/pankhuan-singbing/ ; ND consequence `[I]` |
| 台語做伙教 T&P YouTube | CC-BY on 4 sampled videos | Small; poetry recitation and teaching | Individual creator; confirm with them | [V] by probe |
| TAT-Vol1/2, TAT-MOE | Academic non-commercial, no transfer / terms unknown | 50 h per volume / about 200 h | Cannot be re-hosted. Usable only as "bring your own licence" tracks, or by asking NTUT / 教育部 for a benchmark grant | [V] ACLCLP agreement (above) |

Hakka (the hardest language to source cleanly):

| Candidate | Licence | Size | Notes | Label |
|---|---|---|---|---|
| 客委會「各年度認證教材詞彙及音檔」 | 政府資料開放授權條款 v1 (compatible with CC BY 4.0) | Three download bundles (基礎/初級, 中級/中高級, 高級); size not checked | Read vocabulary and sentences for certification | [V] https://data.gov.tw/dataset/176002 ; CC BY 4.0 compatibility [V-snippet] https://opendata.culture.tw/cms/7650923 |
| 客委會「臺灣客語語料庫：出版品或採錄品」 | 政府資料開放授權條款 v1 | Text (written and spoken transcripts), five accents | Text only as far as the listing shows | [V] https://data.gov.tw/dataset/176307 |
| Frank Huang -黃六 YouTube | CC-BY on 8 sampled videos (海陸 readings and lessons, 2–23 min) | Small | Individual creator; confirm | [V] by probe |
| HAT (客委會) | Licensed, commercial use allowed, **no sharing** | 396 h + 300 h + 280 h broadcast | Needs a specific grant from 客委會 to publish a test subset | [V] ACLCLP agreement (above) |
| Taiwan Tongues Hakka sample | CC0 | 1K–10K clips, 1.58 GB | Synthetic speech; unsuitable as a real-speech benchmark | [V] HF card (above) |
| Common Voice | — | none | No Hakka locale in release 28.0 | [V] CV 28.0 JSON |

English (Taiwan context):

| Candidate | Licence | Notes | Label |
|---|---|---|---|
| PDIS / archive.tw English interviews | CC-BY video, CC0 transcripts | Taiwan-accented and international English | [V] as above |
| g0v summit English sessions | CC-BY | Mixed accents | [V] by probe (`rVmDTjJrIhw`) |
| Common Voice en | CC0, 2,777 h validated | No Taiwan-accent subset confirmed | [V] CV 28.0 JSON; accent subset not checked |
| TaiwanPlus | All rights reserved, personal use only | Needs permission | [V] https://taiwanplus.com/copyright |

Costs of (e) `[I]`: CC-BY conference talks lack verified human captions, so references must be transcribed by the project (that also makes the references the project's own work). The domain shifts from broadcast news and documentary to talks and read speech. Hakka coverage will be thin without 客委會.

### 4.2 Option (d): who to ask and what precedent exists

- **公視基金會** (公視, 公視台語台, TaiwanPlus, and operationally 客家電視). Precedents: MATBN; the 2023 台語台 × 陽明交大 cooperation; CC-BY 有話好說 uploads. No published licensing desk for research corpora was found. `[I]`
- **客家委員會** for Hakka: already owns a cleared 280 h broadcast corpus and publishes open data under OGDL. The most realistic single ask is permission to publish a few hours of HAT as a public test set. `[I]`
- **教育部 / 國教院** for TAT-MOE; **NTUT / ACLCLP** for TAT.
- **數發部數位產業署**: already publishing CC0 samples in the same four languages and inviting feedback through GitHub issues ([V] HF cards). A natural ally; it has said it lacks budget for licence fees ([V] twreporter).

A request for a **small, fixed, evaluation-only test set** (a few hours per language, named episodes, attribution, takedown on request) is a much smaller ask than a training corpus. `[I]`

### 4.3 Options (b) and (c) if used for broadcaster material

If (c) `[I]`:
- Publish video ID, start and end times, and a checksum of the expected text; rebuild references on the user's machine from the caption track with a pinned normaliser. Avoid shipping the subtitle text itself.
- Pin a snapshot date and report how many clips were retrievable in each run. Expect decay; VoxCeleb has withdrawn its URL lists ([V] vox1 page).
- State plainly that fetching is the user's responsibility under YouTube's terms.

If (b) `[I]`: manual approval, research-only terms with custom fields, a named takedown contact with a response-time promise, per-clip source attribution, short clips rather than whole episodes, an organisation account rather than a personal one, and a plan for what the leaderboard does if the repository is disabled. This follows GigaSpeech and MinSpeech, and it remains unauthorised in Taiwan until permission exists.

---

## 5. Recommended licences

| Layer | Recommendation | Why |
|---|---|---|
| Repo code (pipelines, metric scripts, normalisers, plugin/skill) | **Apache-2.0** (MIT also fine) | Standard for ASR tooling; explicit patent grant; GigaSpeech and WenetSpeech tooling use it ([V] repos above) |
| Project-authored annotations: segment boundaries, split definitions, normalisation tables, and transcripts the project wrote itself for clean-licensed audio | **CC BY 4.0** (or CC0 if maximum reuse is the goal) | The owner holds these rights and can grant them |
| References derived from broadcaster subtitles | **No licence granted.** Do not publish the text without permission; under option (c) rebuild locally | It is the broadcaster's text `[I]` |
| Audio, clean sources | **Pass through each source's licence, per clip**: CC0 for Common Voice (keep the no-re-identification condition), CC BY with title/author/URL/licence for YouTube CC-BY items, OGDL v1 attribution for 客委會 data, CC BY-ND files unmodified or left out | A single dataset-wide tag would be wrong. Record whether a YouTube item is CC BY 3.0 or 4.0: YouTube's help page links CC BY 4.0 while YODAS describes its sources as CC BY 3.0 ([V] both URLs above) |
| Audio, broadcaster | **Not hosted** until written permission; then whatever the grant says (ask for CC BY-NC 4.0 or an evaluation-only licence with attribution) | Sections 1 and 3 |
| Hugging Face card | `license: other`, with a per-subset licence table, an attribution manifest, a takedown contact, and no top-level CC0 tag | Avoids misleading downstream users |

Keep a `SOURCES` manifest with, for every clip: source URL, uploader, licence string as observed, and the date observed. CC licences are irrevocable for copies obtained while the licence was offered, so the observation date is the evidence. `[I]`

---

## 6. Decisions only the owner can make

1. Whether to approach 公視基金會, 客家委員會, 教育部/國教院 and 數發部, and in what order. (No contact was made.)
2. Whether benchmark v1 may ship without PTS/Hakka TV audio, accepting a domain shift toward talks and read speech and thin Hakka coverage.
3. Risk appetite for a gated research-only release of broadcaster clips before permission, given the CNA precedent.
4. Whether the dataset lives on a personal account or under an organisation.
5. Whether to keep a hidden test split, and who holds it.
6. Budget for human transcription of CC-BY talks and for recording new Hakka and Taigi speech.

## 7. Gaps and things not verified

- 客家電視台 site terms could not be read; copyright ownership between 客委會 and 公視基金會 for Hakka TV programmes is unknown.
- NAER 台灣台語語料庫應用檢索系統 licence terms were not found.
- TED-LIUM licence is from memory; source pages failed to load.
- Whether 立法院 IVOD video is covered by the site's open declaration is unconfirmed.
- Sizes of the CC-BY YouTube channels and of the 客委會 audio bundles were not measured; licence checks were on samples of 4–13 videos per channel, not whole channels.
- The official law.moj.gov.tw page for 公共電視法 was not located; text was read from a mirror.
- Items marked `[V-snippet]` rest on search-result summaries.
- The YouTube probe used an old yt-dlp build; the licence field was validated against one known CC-BY control.
