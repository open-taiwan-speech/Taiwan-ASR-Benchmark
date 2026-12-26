# 01 — Source probe: candidate YouTube videos and their CC subtitles

Survey date: 2026-12-25. Scope: the 37 videos the owner chose for v1, now registered in `dataset/sources.yaml`: 10 台語, 9 客語, 10 繁體中文, 8 英文. Metadata and subtitles only; one 60 s audio slice for a timing check.

Labels: **[measured]** = read directly from yt-dlp output, subtitle files or a script result. **[inferred]** = a conclusion drawn from measured data. **[guess]** = a plausible but unverified judgement.

## TL;DR

- All 37 videos are public and probe cleanly. Every one has a **manual** (uploader-provided) subtitle track. No `license` field is set on any of them, so all use the standard YouTube licence, not CC-BY. [measured]
- Totals: 12.16 h of video, 10.56 h covered by subtitle cues, 14,828 cues across the primary tracks. [measured]
- **台語 and 客語 subtitles are Mandarin renderings of meaning, not verbatim 台文漢字 / 客語漢字 transcripts.** Confidence: high for 台語, high for 客語 (see the evidence section). That means the CC text cannot serve as a verbatim Taigi/Hakka reference. At best it is a "speech → Mandarin text" (speech-translation-like) target.
- The English group is all TaiwanPlus. Hosts and most guests are native or international English speakers, with some Taiwanese guests. The manual English subs are edited (disfluencies removed, grammar fixed) rather than verbatim, especially for non-native speakers (one video: WER 0.54 between auto captions and manual subs). [measured / inferred]
- The 繁體中文 group is all one programme (公視《我們的島》). The subtitles are clean, Traditional, mostly unpunctuated Mandarin. [measured]

## Method and reproducibility

- `/mnt/HDD1/miniconda3/bin/yt-dlp` is version 2023.12.30. It now returns **only storyboard images** (no audio formats) because of `HTTP Error 400: Precondition check failed` on the player API. Metadata and subtitle lists still came back. [measured] To get formats, I installed yt-dlp **2026.12.12** into a throw-away venv at `/tmp/claude-1000/s/626861372087/scratchpad/venv` (no system change) and ran it with `--js-runtimes node`. No bot checks, no BLOCKED videos. DNS was fine (no 10.0.0.1). [measured]
- Scripts (all under `/tmp/claude-1000/s/626861372087/scratchpad/probe/`):
  - `fetch_meta.sh` — `-J` metadata plus manual subs (`--write-subs --sub-langs all --sub-format vtt`, no auto subs), plus flat playlist listings. URL list: `urls.tsv`.
  - `analyze.py` — parses VTT, computes the per-track stats, and writes `results.json` and `summary.txt`. Script detection uses OpenCC with a Big5-encodability filter. Run it with `/mnt/HDD1/miniconda3/bin/python -I`.
  - `make_tables.py` — builds the tables below (`tables.md`).
  - `en_compare.py` — WER of YouTube `en-orig` auto captions against the manual English track.
  - `align_check.py` — faster-whisper large-v3 run on a 60 s slice: language ID plus the offset between each cue start and the nearest ASR word onset. Output: `align_raw.txt`.
- Raw files: metadata JSON in `.../scratchpad/meta/`, manual subtitles in `.../scratchpad/subs/` (56 VTT files), English auto captions in `.../scratchpad/autosubs/`, the audio slice in `.../scratchpad/audio/`.
- "Primary track" means `zh-TW`/`zh` for the Chinese-script groups and `en`/`en-US` for English. Extra tracks (e.g. `zh-Hant` on English videos, 12 translated tracks on `wN3ZJPyOJdA`) appear in the table but are not counted in the totals.

## Per-language aggregate [measured]

| lang | videos | videos w/ manual subs | total hours | subtitled hours | cues |
|---|---|---|---|---|---|
| taigi | 10 | 10 | 1.97 | 1.85 | 2824 |
| hakka | 9 | 9 | 2.79 | 2.53 | 4397 |
| mandarin | 10 | 10 | 4.11 | 3.25 | 4895 |
| english | 8 | 8 | 3.28 | 2.94 | 2712 |
| **all** | 37 | 37 | 12.16 | 10.56 | 14828 |

(Total hours = sum of video durations. Subtitled hours = union of primary-track cue intervals. Cues = primary track only.)

Programme mix [measured]:
- 台語: all 10 are 公視台語台《台灣記事簿》 (episodes 328–376, 11–13 min each). They come from playlist `PLMt640I3vwlWeuVEk34PJVOkm7vb6_dbd` on the channel 公視台語台 台灣記事簿, **786 items**.
- 客語: 8 are 客家新聞《客家新聞雜誌》 segments (episodes 1022–1025). 1 is 客家電視《誰來作客》 EP76 (48.7 min). That one comes from playlist `PLzgAweye8Ud6rvvoxqcQ6Dq7FIWfXOk6i` on the channel 客家電視 HakkaTV, **127 items**. Three of the 客語 videos are segments of one episode (1024: 乖乖 strike), and two are from episode 1022.
- 繁體中文: all 10 are 公共電視《我們的島》 (episodes 1375–1387). Environmental documentary with narration plus field interviews.
- 英文: 3 are `TaiwanPlus` channel (Cover to Cover, Sustainable Footprints, a book interview) and 5 are `CONNECTED on TaiwanPlus` (news-talk / explainer).
- Upload dates run from 2025-12-17 to 2026-12-23. All are `not_live`. The `live_chat` "subtitle" on 3 videos is only a premiere chat replay. I moved it aside; it is not a caption. [measured]

## Audio on offer [measured]

- Every video offers the standard YouTube audio ladder: `251` opus 48 kHz ~104–135 kbps (best), `250`/`249` opus 48 kHz ~50–70 kbps, `140` AAC-LC 44.1 kHz 129 kbps, `139` HE-AAC 22.05 kHz ~49 kbps, plus `-drc` variants. **No lossless audio, and none above 48 kHz.** All of it is lossy, so a benchmark "original" is best defined as `251` opus decoded and resampled to 16 kHz mono. [inferred]
- **Multi-language audio tracks (YouTube auto-dubbing):**
  - `3W2YrUfMxIY` (18 audio languages) and `E_cGvcUsyaI` (21 languages). Here `en-US` is flagged "original (default)".
  - `Lqvxe7WCLHI` and `pX48VUVOTD4` (客語) carry an extra **English dub**. Their original track is labelled `zh-Hant` "Chinese (Traditional) original", so YouTube mislabels Hakka audio as Chinese.
  - A download script must select the original track explicitly (e.g. `-f "ba[format_note*=original]/ba"`), or it may fetch a synthetic dub. [measured / inferred]
- YouTube `language` metadata: `None` on all 台語 and 我們的島 videos, `zh-Hant` on some 客語 videos, `en`/`en-US` on English. Auto captions: none on 台語 or 繁中. `en-orig` auto captions exist on 6 of 9 客語 videos, which means YouTube treated them as English (probably via the dub or the default language), so they are useless. English videos do have `en-orig` auto captions. [measured / inferred]

## Per-video table [measured]

Column notes:
- "cues w/ punct" counts cues containing any of `，。、？！；：「」…,.?!;:()`.
- "arabic / CJK numerals" = cues containing an Arabic digit / a CJK numeral character (一二三…十百千萬兩; this over-counts words like 一起 and 一定).
- "overlap / >12cps / >10s" = overlapping cues / cues faster than 12 characters per second (meaningful only for CJK; English letter rate is naturally higher) / cues longer than 10 s.
- The "simplified-only chars" column is empty for every Chinese track. I counted characters that OpenCC converts s→t and that cannot be encoded in Big5. Raw OpenCC output flagged 台/吃/群/里 etc., but those are false positives.

| lang | video | avail | channel | upload | dur s | license | manual subs (primary +others) | auto-caption orig | audio (251 opus / 140 aac) | cues | subtitled s | med cue s | med cue chars | cues w/ punct (types) | cues w/ arabic / CJK numerals | cues w/ Latin | spk-label cues | sfx cues | overlap / >12cps / >10s | simplified-only chars | programme, episode |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| taigi | [KRKnBpB00UU](https://youtu.be/KRKnBpB00UU) | public | 公視台語台 台灣記事簿 | 20261221 | 708 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/110k | 303 | 693.3 | 2.24 | 10 | 7 (「」) | 26/60 | 3 | 0 | 0 | 0/0/0 | - | 台灣記事簿 第376集 |
| taigi | [im1Pao8X05k](https://youtu.be/im1Pao8X05k) | public | 公視台語台 台灣記事簿 | 20261102 | 650 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/104k | 234 | 593.2 | 2.4 | 9.0 | 8 (()「」) | 8/39 | 1 | 0 | 0 | 0/0/0 | - | 台灣記事簿 第369集 |
| taigi | [byfTL4L2GYY](https://youtu.be/byfTL4L2GYY) | public | 公視台語台 台灣記事簿 | 20260526 | 663 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/98k | 269 | 595.6 | 2.14 | 9 | 16 (().「」) | 23/55 | 1 | 0 | 0 | 0/0/0 | - | 台灣記事簿 第346集 |
| taigi | [zyQy2cHhrhw](https://youtu.be/zyQy2cHhrhw) | public | 公視台語台 台灣記事簿 | 20260127 | 678 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/107k | 281 | 650.7 | 2.3 | 9 | 1 (()) | 12/27 | 0 | 0 | 0 | 0/0/0 | - | 台灣記事簿 第329集 |
| taigi | [i_e65cD7p7A](https://youtu.be/i_e65cD7p7A) | public | 公視台語台 台灣記事簿 | 20260308 | 774 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/111k | 332 | 735.6 | 2.1 | 10.0 | 16 (()「」) | 7/51 | 3 | 0 | 0 | 0/0/0 | - | 台灣記事簿 第335集 |
| taigi | [CS9gbgFOjDI](https://youtu.be/CS9gbgFOjDI) | public | 公視台語台 台灣記事簿 | 20260118 | 723 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/105k | 296 | 693.7 | 2.27 | 9.0 | 1 (()) | 50/47 | 1 | 0 | 0 | 0/0/0 | - | 台灣記事簿 第328集 |
| taigi | [A7MWY9lOn3E](https://youtu.be/A7MWY9lOn3E) | public | 公視台語台 台灣記事簿 | 20260616 | 676 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/112k | 260 | 630.8 | 2.3 | 10.0 | 3 (「」) | 2/68 | 1 | 0 | 0 | 0/1/0 | - | 台灣記事簿 第349集 |
| taigi | [YenAKXjslWk](https://youtu.be/YenAKXjslWk) | public | 公視台語台 台灣記事簿 | 20260503 | 811 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/106k | 274 | 740.0 | 2.64 | 10.0 | 3 (()「」) | 12/75 | 0 | 0 | 0 | 0/0/0 | - | 台灣記事簿 第343集 |
| taigi | [xR-j-YZKLqE](https://youtu.be/xR-j-YZKLqE) | public | 公視台語台 台灣記事簿 | 20260512 | 673 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/113k | 291 | 626.2 | 2.07 | 9 | 5 (()（）) | 10/56 | 0 | 0 | 0 | 0/0/0 | - | 台灣記事簿 第344集 |
| taigi | [E5UG2XFAvDw](https://youtu.be/E5UG2XFAvDw) | public | 公視台語台 台灣記事簿 | 20260721 | 740 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/116k | 284 | 708.0 | 2.37 | 10.0 | 2 (()「」) | 17/40 | 3 | 0 | 0 | 0/0/0 | - | 台灣記事簿 第354集 |
| hakka | [nn7WZCnIeNg](https://youtu.be/nn7WZCnIeNg) | public | 客家新聞 Hakka News | 20261121 | 1147 | none (std YouTube) | zh-TW | en-orig | 140:mp4a.40.2/44100Hz/129k/zh-Hant; 251:opus/48000Hz/107k/zh-Hant | 461 | 1060.2 | 2.13 | 9 | 34 (().、「」) | 49/85 | 4 | 0 | 0 | 0/0/0 | - | 客家新聞雜誌 第1024集 |
| hakka | [pX48VUVOTD4](https://youtu.be/pX48VUVOTD4) | public | 客家電視 HakkaTV | 20251217 | 2920 | none (std YouTube) | zh | - |  | 1669 | 2734.8 | 1.53 | 6 | 0 () | 4/234 | 3 | 0 | 0 | 0/3/0 | - | 誰來作客 EP76 |
| hakka | [Lqvxe7WCLHI](https://youtu.be/Lqvxe7WCLHI) | public | 客家新聞 Hakka News | 20261204 | 956 | none (std YouTube) | zh-TW | en-orig |  | 380 | 811.1 | 1.97 | 8.0 | 9 (()、「」) | 4/84 | 0 | 0 | 0 | 0/0/0 | - | 客家新聞雜誌 第1025集 |
| hakka | [qn6eBu5p8zk](https://youtu.be/qn6eBu5p8zk) | public | 客家新聞 Hakka News | 20261121 | 886 | none (std YouTube) | zh-TW | en-orig | 140:mp4a.40.2/44100Hz/129k/zh-Hant; 251:opus/48000Hz/109k/zh-Hant | 313 | 802.5 | 2.47 | 9 | 35 ((),.、「」) | 52/45 | 5 | 0 | 0 | 0/0/0 | - | 客家新聞雜誌 第1024集 |
| hakka | [Rfyuzu1Zgj8](https://youtu.be/Rfyuzu1Zgj8) | public | 客家新聞 Hakka News | 20261121 | 948 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/109k | 340 | 877.3 | 2.42 | 9.0 | 28 ((),.、「」) | 41/36 | 0 | 0 | 0 | 0/0/0 | - | 客家新聞雜誌 第1024集 |
| hakka | [zCo8jLSZbw8](https://youtu.be/zCo8jLSZbw8) | public | 客家新聞 Hakka News | 20261113 | 853 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/102k | 300 | 737.7 | 2.27 | 9.0 | 15 (()、) | 25/48 | 0 | 0 | 0 | 0/0/0 | - | 客家新聞雜誌 第1023集 |
| hakka | [Q0Do_tJmsX8](https://youtu.be/Q0Do_tJmsX8) | public | 客家新聞 Hakka News | 20261107 | 481 | none (std YouTube) | zh-TW | en-orig | 140:mp4a.40.2/44100Hz/129k/zh-Hant; 251:opus/48000Hz/107k/zh-Hant | 169 | 427.7 | 2.5 | 9 | 20 (()、「」) | 5/23 | 0 | 0 | 0 | 0/0/0 | - | 客家新聞雜誌 第1022集 |
| hakka | [F8QY8oPtM-Y](https://youtu.be/F8QY8oPtM-Y) | public | 客家新聞 Hakka News | 20261106 | 896 | none (std YouTube) | zh-TW | en-orig | 140:mp4a.40.2/44100Hz/129k/zh-Hant; 251:opus/48000Hz/111k/zh-Hant | 367 | 800.1 | 2.0 | 9 | 28 (()、「」) | 9/59 | 6 | 0 | 0 | 0/1/0 | - | 客家新聞雜誌 第1022集 |
| hakka | [vGs003-AZZ0](https://youtu.be/vGs003-AZZ0) | public | 客家新聞 Hakka News | 20261107 | 974 | none (std YouTube) | zh-TW | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/107k | 398 | 842.7 | 1.8 | 7.0 | 23 (()、「」) | 26/77 | 1 | 0 | 0 | 0/0/0 | - | 客家新聞雜誌 第1022集 |
| mandarin | [LHg1No31S8Y](https://youtu.be/LHg1No31S8Y) | public | 公共電視-我們的島 | 20261215 | 2092 | none (std YouTube) | zh | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/115k | 762 | 1592.3 | 1.97 | 9.0 | 17 (().) | 12/134 | 1 | 0 | 0 | 0/1/0 | - | 我們的島 第1387集 |
| mandarin | [V-QgQZ1nV_4](https://youtu.be/V-QgQZ1nV_4) | public | 公共電視-我們的島 | 20261210 | 1212 | none (std YouTube) | zh | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/101k | 395 | 923.9 | 2.27 | 10 | 0 () | 0/68 | 1 | 0 | 0 | 0/0/0 | - | 我們的島 第1386集 |
| mandarin | [CyDnQAoT1vc](https://youtu.be/CyDnQAoT1vc) | public | 公共電視-我們的島 | 20261208 | 1366 | none (std YouTube) | zh | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/101k | 372 | 971.5 | 2.47 | 10.0 | 18 ('()) | 3/63 | 49 | 0 | 0 | 0/0/0 | 祢 | 我們的島 第1386集 |
| mandarin | [KdyS5_POtCA](https://youtu.be/KdyS5_POtCA) | public | 公共電視-我們的島 | 20261124 | 738 | none (std YouTube) | zh | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/99k | 256 | 567.1 | 2.14 | 9.0 | 5 ((),.:) | 10/42 | 2 | 0 | 0 | 0/1/0 | - | 我們的島 第1384集 |
| mandarin | [9wj_XpKIyV0](https://youtu.be/9wj_XpKIyV0) | public | 公共電視-我們的島 | 20261110 | 1998 | none (std YouTube) | zh | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/101k | 651 | 1667.0 | 2.5 | 10 | 40 (()「」) | 51/124 | 1 | 0 | 0 | 0/0/0 | - | 我們的島 第1382集 |
| mandarin | [6FuNkDAf5mo](https://youtu.be/6FuNkDAf5mo) | public | 公共電視-我們的島 | 20261201 | 1545 | none (std YouTube) | zh | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/106k | 483 | 1186.3 | 2.37 | 10 | 1 (()) | 1/111 | 3 | 0 | 0 | 0/0/0 | - | 我們的島 第1385集 |
| mandarin | [gsHb2m1Zll4](https://youtu.be/gsHb2m1Zll4) | public | 公共電視-我們的島 | 20261116 | 2845 | none (std YouTube) | zh | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/106k | 936 | 2274.7 | 2.24 | 9.0 | 23 (().) | 7/183 | 2 | 0 | 0 | 0/1/0 | - | 我們的島 第1383集 |
| mandarin | [olDyDWVZ0Uw](https://youtu.be/olDyDWVZ0Uw) | public | 公共電視-我們的島 | 20260921 | 1360 | none (std YouTube) | zh | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/117k | 481 | 1146.8 | 2.3 | 10 | 10 (().) | 45/91 | 0 | 0 | 0 | 0/0/0 | - | 我們的島 第1376集 |
| mandarin | [w92wxoJ0ydI](https://youtu.be/w92wxoJ0ydI) | public | 公共電視-我們的島 | 20260929 | 944 | none (std YouTube) | zh | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/109k | 316 | 795.7 | 2.47 | 10.0 | 2 (()「」) | 4/69 | 1 | 0 | 0 | 0/0/0 | - | 我們的島 第1377集 |
| mandarin | [vA7BJAxuSbc](https://youtu.be/vA7BJAxuSbc) | public | 公共電視-我們的島 | 20260915 | 702 | none (std YouTube) | zh | - | 140:mp4a.40.2/44100Hz/129k; 251:opus/48000Hz/97k | 243 | 562.7 | 2.27 | 10 | 8 (().) | 11/50 | 1 | 0 | 0 | 0/0/0 | - | 我們的島 第1375集 |
| english | [wN3ZJPyOJdA](https://youtu.be/wN3ZJPyOJdA) | public | TaiwanPlus | 20260122 | 1410 | none (std YouTube) | en-US +de-DE,es-US,fr-FR,id,it,ja,ml,nl-NL,pl,pt-BR,uk,zh-Hant | en-orig | 140:mp4a.40.2/44100Hz/129k/en; 251:opus/48000Hz/118k/en | 319 | 1288.9 | 3.96 | 47 | 288 ("'(),.:?…) | 12/0 | 319 | 3 | 0 | 0/146/0 | - | Cover to Cover |
| english | [3W2YrUfMxIY](https://youtu.be/3W2YrUfMxIY) | public | TaiwanPlus | 20260228 | 1440 | none (std YouTube) | en-US | en-orig |  | 370 | 1322.1 | 3.47 | 44.0 | 331 (!"',.:?…) | 32/0 | 370 | 8 | 0 | 0/231/0 | - | Cover to Cover |
| english | [E_cGvcUsyaI](https://youtu.be/E_cGvcUsyaI) | public | TaiwanPlus | 20260730 | 1620 | none (std YouTube) | en-US | ar-orig, bn-orig, nl-NL-orig, en-orig, fr-FR-orig, de-DE-orig, iw-orig, hi-orig, id-orig, it-orig, ja-orig, ko-orig, ml-orig, pl-orig, pt-BR-orig, pa-orig, ru-orig, es-US-orig, ta-orig, te-orig, uk-orig |  | 432 | 1593.1 | 3.4 | 33.0 | 413 ("',.:?) | 44/0 | 432 | 0 | 0 | 0/112/1 | - | Sustainable Footprints |
| english | [iLLkF_TAgPE](https://youtu.be/iLLkF_TAgPE) | public | CONNECTED on TaiwanPlus | 20260828 | 1620 | none (std YouTube) | en +zh-Hant | en-orig | 140:mp4a.40.2/44100Hz/129k/en; 251:opus/48000Hz/116k/en | 350 | 1415.6 | 3.94 | 49.0 | 316 (',.:?) | 4/0 | 350 | 0 | 0 | 0/186/0 | - | The Chain Maker |
| english | [KLg6i7_dcK4](https://youtu.be/KLg6i7_dcK4) | public | CONNECTED on TaiwanPlus | 20261116 | 2076 | none (std YouTube) | en | en-orig | 140:mp4a.40.2/44100Hz/129k/en; 251:opus/48000Hz/112k/en | 309 | 1781.8 | 6.0 | 77 | 288 ("',.?) | 34/0 | 309 | 0 | 0 | 0/180/6 | - | T-Flash EP11 |
| english | [T0OfjoNCLlg](https://youtu.be/T0OfjoNCLlg) | public | CONNECTED on TaiwanPlus | 20261120 | 401 | none (std YouTube) | en | en-orig | 140:mp4a.40.2/44100Hz/129k/en; 251:opus/48000Hz/113k/en | 56 | 286.0 | 5.28 | 71.5 | 52 ("'(),.?) | 8/0 | 56 | 0 | 0 | 0/42/0 | - | T-Flash |
| english | [KXJFMTp-bZA](https://youtu.be/KXJFMTp-bZA) | public | CONNECTED on TaiwanPlus | 20261209 | 1620 | none (std YouTube) | en +zh-Hant | en-orig | 140:mp4a.40.2/44100Hz/129k/en; 251:opus/48000Hz/117k/en | 424 | 1350.9 | 3.04 | 39.0 | 365 (',.:?) | 27/0 | 424 | 0 | 0 | 0/256/0 | - | The Chain Maker |
| english | [tbV6UGvVApQ](https://youtu.be/tbV6UGvVApQ) | public | CONNECTED on TaiwanPlus | 20261223 | 1620 | none (std YouTube) | en +zh-Hant | en-orig | 140:mp4a.40.2/44100Hz/129k/en; 251:opus/48000Hz/113k/en | 452 | 1537.0 | 3.27 | 38.0 | 355 (',.:?) | 13/0 | 452 | 0 | 0 | 0/182/0 | - | The Chain Maker |

## Subtitle characteristics (aggregate) [measured unless marked]

- **Script:** every Chinese track is Traditional. Zero simplified-only characters across all `zh`/`zh-TW`/`zh-Hant` tracks, apart from one 双 and one 祢 in translated tracks. Both 台 and 臺 occur (客家新聞 uses 臺, 公視 uses 台), so normalisation must fold 台/臺. [measured / inferred]
- **Punctuation:**
  - 台語 and 繁中 tracks have almost **no sentence punctuation**. Phrases are separated by a space and the cue boundary. The only marks are 「」 quotes and `()`.
  - 客家新聞 adds 、 and 「」, plus `/` line breaks (multi-line cues).
  - English tracks are fully punctuated and cased.
- **Parentheses are editorial.** They are used three ways. The examples are invented to show each kind; they are not quoted from the captions.
  - Inserted words not spoken, such as a conjunction, a year or a verb the speaker left out: `我們(其實)明天要`, `去年(2019)收了兩百斤`, `她後來也去(念書)`.
  - Glosses of an English acronym or word, a music term, or a Taigi word: `GPS(衛星定位)`, `Crema(油脂層)`, `「菜頭」(蘿蔔)`.
  - Whole cues in parens, probably off-screen voice or an implied question: `(那你們後來呢)`.

  That is 3–38 parenthetical cues per video, most in 我們的島 (`9wj_XpKIyV0`: 38). They need a rule: drop the bracketed content, or keep it only when spoken. [measured / inferred]
- **Numbers:** Arabic digits dominate for years, money and quantities (invented examples of the shapes seen: `2019年`, `12.5億元`, `150公里`, `3成`). Chinese numerals appear in fixed expressions and sometimes for the same kind of quantity: `YenAKXjslWk` writes the same number of years in digits at 00:02:21 and in Chinese numerals at 00:02:51 (an invented pair of the same kind: `每35年換一次` and `每三十五年就換一次`). Mixed usage inside one video means numeral normalisation is mandatory. [measured / inferred]
- **Latin / code-switching:** rare in 台語/客語/繁中 primary tracks (0–6 cues per video). The exception is `CyDnQAoT1vc` (49 cues, Amis place name `Fata'an`). Acronyms appear (`A3`, `AI`, `RC`, `SEM`, `ART`). [measured]
- **Speaker labels:** none in any Chinese primary track. English TaiwanPlus tracks use `- ` dash turn markers in two-speaker cues (`3W2YrUfMxIY`, `wN3ZJPyOJdA`). There are no names. [measured]
- **Sound-effect tags** such as (音樂), [掌聲] or ♪: **zero** in all primary tracks. Music and b-roll are simply left uncaptioned or covered by abutting cues. Note that the en-orig *auto* captions do carry `[music]`. [measured]
- **Timing:**
  - No overlapping cues and no zero-length cues anywhere. Median cue length is 1.5–2.6 s (CJK) and 3.0–6.0 s (English). Median 9–10 CJK characters per cue (6 in 誰來作客). CJK reading speed is a median of ~4 chars/s.
  - **Cues are back-to-back:** the share of cue pairs with a gap under 50 ms is 94% (台語), 87% (客語), 86% (繁中) and 59% (English). Cue boundaries are display boundaries, not speech boundaries, so pauses, music and b-roll get absorbed into neighbouring cues.
  - The last cue ends **after** the media end on `Rfyuzu1Zgj8` (+11 s), `vGs003-AZZ0` (+6.5 s) and `T0OfjoNCLlg` (+2 s). [measured]
- **Coverage:** subtitled time divided by duration is 94% for 台語, 91% for 客語, 79% for 繁中 and 90% for English. Because cues abut, "subtitled hours" overstates speech hours. [measured / inferred]

## The critical question: are 台語 / 客語 subtitles verbatim?

### Verdict

- **台語 (公視台語台《台灣記事簿》): Mandarin rendering, not 台文漢字.** Confidence **high (~90%)**.
- **客語 (客家新聞雜誌, 誰來作客): Mandarin rendering, not 客語漢字.** Confidence **high (~85%)**. It is slightly lower than for 台語 because I did not run audio on a Hakka video, so the share of Mandarin-speaking interviewees there is unknown.

### Evidence 1 — dialect-marker counts across all primary tracks [measured]

| marker set | 台語 tracks (10) | 客語 tracks (9) | 繁中 tracks (10, control) |
|---|---|---|---|
| Taigi-specific 毋 佮 欲 遮 遐 啥物 咧 佇 矣 袂 恁 攏 按怎 這馬 囝 予 閣 伊 | 2 hits in 2,824 cues (閣 ×1, 伊 ×1, both in `E5UG2XFAvDw`) | 予 ×1; 毋 ×2 (both in a sung lyric) | 遮 ×1, 佇 ×1, 閣 ×4, 予 ×1 (similar noise level) |
| Hakka-specific 𠊎 佢 麼个 个 摎 吂 冇 | 0 | 0 (毋 ×2, only in a sung lyric) | 0 |
| Mandarin function words 的 / 了 / 我們 / 沒有 / 什麼 | e.g. `KRKnBpB00UU`: 的 94, 了 33, 我們 14, 沒有 32, 什麼 11 | e.g. `pX48VUVOTD4`: 的 355, 了 79, 我們 134, 沒有 56, 什麼 64, 說 203 | same order of magnitude |

The 台語 and 客語 tracks are statistically indistinguishable from the Mandarin control. Verbatim 台文 would be full of 毋/袂/佇/咧/攏/伊/予/啥物, and verbatim 客語 would be full of 𠊎/佢/个/毋/摎/麼个. Instead the text uses 不/不會/在/都/他/給/什麼 and 我/他/的. [inferred from measured counts]

### Evidence 2 — the same channel writes 台文漢字 in its descriptions, but not in its subtitles [measured]

Every 台語 video description has a Mandarin paragraph, then `---`, then a 台文漢字 paragraph. The subtitles follow the Mandarin register. For `KRKnBpB00UU`:
- The two paragraphs tell the same story. The 台文 one uses Taigi function words such as 佇, 予, 佮 and 毋 where the Mandarin one uses 在 and 被; the subtitles of the same video use none of them.
- The video title also carries a 台文 form of the episode name.

The channel therefore has 台文 writing capacity and deliberately subtitles in Mandarin. [inferred]

### Evidence 3 — audio check on a 台語 video (`KRKnBpB00UU`, 100–160 s) [measured, interpretation inferred]

- Whisper language ID: `zh` 0.85 / 0.88 (it has no Taigi class). Whisper large-v3 forced to `zh` produced text with **CER 0.39** against the subtitles. That is far too high for Mandarin audio with a verbatim reference. [measured]
- The divergences are phonetic traces of Taigi under a Mandarin subtitle [inferred]. In five cues the subtitle has the Mandarin meaning while Whisper wrote Mandarin characters that sound like the Taigi words the speaker said:
  - 00:02:27.579: the Taigi adverb 隨 sûi "immediately".
  - 00:02:26.244: Taigi 紙 tsuá "paper".
  - 00:01:49.140: Taigi 冬 tang "year".
  - 00:01:56.147: a year read digit by digit in Taigi (jī-khòng-it-pat).
  - 00:02:18.903: a phrase about a criminal case, which came out as an unrelated Mandarin title.

  An invented example of the pattern, not taken from the audio: the speaker says Taigi 歸工 kui-kang "all day", the subtitle writes Mandarin 整天, and a Mandarin-only model writes 規公, which matches neither.
- **Timing is good.** Median offset between cue start and the nearest ASR word onset is −0.01 s, mean absolute 0.25 s, and 27 of 28 cues fall within ±0.4 s. The 28th straddles the slice start. [measured] Cue *timing* is usable for segmentation; cue *text* is not a Taigi transcript.

### 台語 cue lines that show the pattern (`zh-TW` track, timestamps from the VTT) [measured]

The cues are cited by video and start time; read them in the video's caption track. Between them they use Mandarin words (年, 我們, 沒有, 什麼, 很, 在, 為什麼) where spoken Taigi uses 冬, 阮 or 咱, 無, 啥物, 真, 佇 and 為啥物. An invented example of the rendering, not taken from the captions: the speaker says 我毋知影, and the subtitle reads 我不知道.

1. `KRKnBpB00UU` 00:01:49.140, 00:02:07.525 and 00:02:23.007.
2. `YenAKXjslWk` 00:02:47.000 and 00:02:56.009 (the second also writes a number in digits).
3. `i_e65cD7p7A` 00:01:58.066 and `byfTL4L2GYY` 00:04:16.055.
4. `i_e65cD7p7A` 00:08:48.400. A Taigi word is kept only when the word itself is the topic (an episode about 鹿港腔): it stands in 「」 with a Mandarin gloss in parentheses.
5. `E5UG2XFAvDw` 00:06:31.991. A rare leak of Taigi grammar (resumptive 伊); 1 of 2,824 cues.

### 客語 cue lines that show the pattern [measured]

Between them these cues use Mandarin words (我, 我們, 不, 怎麼, 跟, 下午) where spoken Hakka uses 𠊎, 𠊎兜, 毋, 仰般, 摎 and 下晝. An invented example, not taken from the captions: the speaker says 𠊎毋知, and the subtitle reads 我不知道.

1. `nn7WZCnIeNg` 00:02:31.084 (a two-line cue with a quoted clause in 「」) and 00:02:56.876.
2. `Q0Do_tJmsX8` 00:02:50.099 (a word in parentheses that was not spoken) and 00:02:51.934.
3. `vGs003-AZZ0` 00:02:12.662.
4. `pX48VUVOTD4` 00:01:55.198 and 00:01:58.051 (one sentence over three cues).
5. `Lqvxe7WCLHI` 00:01:34.594. A Hakka music term kept with a Mandarin gloss in parentheses.
6. Exception: `vGs003-AZZ0` 00:09:48.851 and 00:09:52.454. A **sung** Hakka 山歌 lyric is transcribed verbatim in 客語漢字, with 毋 in both lines; spoken Hakka is not.

### What I could not determine

- How much of the speech in each 台語/客語 video is actually Taigi/Hakka versus Mandarin. Interviewees on these programmes often answer in Mandarin, and those parts would be verbatim Mandarin under the same track. [guess: the narrator is in the programme language, interviewees are mixed] Settling this needs per-segment language ID with a Taigi/Hakka-capable model (none installed here).
- The reverse risk for the control group: 我們的島 interviews with farmers and elders may contain Taigi speech that is subtitled in Mandarin. [guess] I did not test it.

## English group [measured / inferred]

- All 8 videos are TaiwanPlus (3 `TaiwanPlus`, 5 `CONNECTED on TaiwanPlus`). All have **manual** English subs (`en` or `en-US`). 4 also have a manual `zh-Hant` translation track, and `wN3ZJPyOJdA` has 12 translated tracks. [measured]
- **Accent [inferred/guess]:** these are not primarily "Taiwan-accented English".
  - Hosts and analysts on CONNECTED and the book/history interviews are largely native or international English speakers. `3W2YrUfMxIY`'s guest is Chris Horton, a US journalist.
  - Taiwanese speakers do appear as guests. `E_cGvcUsyaI` features 簡又新. His speech as the auto captions render it from 00:02:17 drops articles and verb agreement, clearly L2 Taiwanese English.
  - Accent per speaker would need tagging.
- **Verbatimness [measured]:** WER of YouTube auto captions against the manual track is 0.035 (`KLg6i7_dcK4`, scripted narration), 0.142 (`3W2YrUfMxIY`, conversational) and **0.542** (`E_cGvcUsyaI`, L2 guest). For the L2 guest, the manual track rewrites speech into grammatical English: in the cue at 00:02:32.886 it drops the hedges and fillers the guest said (the auto captions have them near 00:02:35) and repairs the grammar of his sentence. An invented example of the same edit, not taken from the video: the speech "actually the price is, how to say, a little bit more higher" captioned as "The price is somewhat higher." So manual subs are close to verbatim for scripted speech and **edited/clean** for spontaneous L2 speech. [inferred]
- `KLg6i7_dcK4` subs contain HTML `&nbsp;` entities and 2-line, 6-second cues (median 77 characters). They need unescaping. [measured]

## Risks for using these as ASR ground truth

1. **台語/客語 references are Mandarin translations, not transcripts** (high confidence). Scoring a Taigi ASR system that outputs 台文漢字 or POJ/Tâi-lô against them would be meaningless. Scoring "speech → Mandarin text" output is possible, but it is a speech-translation task and needs a semantic or lenient metric, not CER. The owner's brief expected Mandarin text as the output for Taigi and Hakka too, which matches this data only if the benchmark explicitly defines the task as Taigi/Hakka speech → Mandarin text. [inferred] `docs/plan.md` adopts that definition (decision D5).
2. **Mixed-language audio under one track.** 台語/客語 programmes very likely contain Mandarin interviews, and 繁中 programmes may contain Taigi. Language labels per video are not language labels per utterance. [guess, partly supported by the ASR slice]
3. **Editorial insertions and glosses in parentheses**, plus 「」 quotes and `/` line breaks. These need deterministic cleaning rules, and some inserted words were never spoken. [measured]
4. **Display-oriented segmentation.** 86–94% of CJK cues abut the next one, so segments include pauses and music. Timing for 台語 was within ±0.4 s on the sample, so re-segmenting with forced alignment or VAD is feasible. 3 videos have cues running past the media end. [measured]
5. **Edited English subs.** Disfluencies are removed and L2 grammar is corrected. WER against them penalises faithful ASR. [measured / inferred]
6. **Narrow domain and few programmes.** Each language comes from one or two programme series (台灣記事簿, 客家新聞雜誌, 我們的島, TaiwanPlus), there are 4–10 videos per language, and 2–4 h per language. Several 客語 items are segments of the same episode, so speakers (anchors and narrators) repeat across items. Splits must be grouped by episode and speaker. [measured / inferred]
7. **Auto-dubbed audio tracks** exist on 4 videos (including 2 客語). A naive download may fetch synthetic English/Spanish/etc. audio. Select the `original` track. [measured]
8. **Licence:** no video carries Creative Commons. All use the standard YouTube licence. Redistribution of audio and subtitles needs separate permission (covered by the licensing worker). [measured: `license` field is null on all 37]
9. **Lossy audio only.** The best available is opus ~110–130 kbps at 48 kHz or AAC 129 kbps at 44.1 kHz. That is fine for 16 kHz ASR, but there is no "original" lossless master. [measured]
10. **Numeral and character variants** (digits and Chinese numerals for the same number in one video, 台/臺, 峰/峯 in names) require normalisation before CER. [measured]
11. **Tooling drift:** the conda yt-dlp (2023.12.30) silently returns no audio formats. Pin a current yt-dlp plus a JS runtime (node 20 worked with `--js-runtimes node`, with a deprecation warning) in the benchmark's build scripts. [measured]
