# Hosted full report

The full report shows every clip of the benchmark: the audio, the reference caption, each model's output aligned against it, the source (programme, episode, broadcaster, date, a YouTube link that starts at the clip), the dataset review flag and its evidence, and the written findings in `docs/findings.toml`. It is built by the same code as `twasr report`, in a third mode (`hosted`) that splits the page into files loaded on demand.

It holds the broadcasters' audio and captions and the models' near-verbatim transcripts. So the site is built from files on disk into a folder outside the repository and uploaded straight to Cloudflare Pages. None of it enters git (`AGENTS.md`). Only the owner can open it (D11 in `docs/plan.md`).

The same build also makes the public results viewer, a second site with no gate and no audio and a viewer of its own. See [Public results viewer](#public-results-viewer).

## Commands

Run from the repository root. `--config` defaults to `hosted/preview.toml`.

| Command | What it does |
| --- | --- |
| `uv run python -m hosted build` | Scores every finished run in the config's folders, in memory, and writes the site to `<out>/public`. Prints the runs used, the folders skipped and why, and whether each finding still holds. |
| `uv run python -m hosted deploy` | Uploads `<out>/public` behind the access gate, deletes every older deployment, and runs `verify`. On the first deploy it sets an access key and prints the sign-in link once. |
| `uv run python -m hosted publish` | `build`, then `deploy`. |
| `uv run python -m hosted verify` | Requests every kind of path (page, script, data, text, audio, folders) on every hostname of the deployment with no cookie, and fails unless each one is refused. |
| `uv run python -m hosted key` | Sets a new key, which signs everyone out, redeploys, and prints the new sign-in link once. |
| `uv run python -m hosted takedown VIDEO_ID ...` | Marks the videos' records `withdrawn` with today's date in `dataset/sources.yaml` and bumps its version, then rebuilds and redeploys without them, and checks by request that no hostname serves a file of theirs. Then follow the rest of the takedown procedure in `dataset/README.md`. Until the runs are redone on the new dataset version, the aggregate scores still count the removed clips. |
| `uv run python -m hosted withdraw` | Replaces the whole site with a page that has no content and deletes every other deployment. `publish` brings it back. |

`deploy`, `publish`, `takedown` and `withdraw` take `--branch NAME` to work on a preview branch (`NAME.<project>.pages.dev`) instead of production, for drills. `build` and `publish` take `--sample-per-language N`, which overrides the config's sample; 0 puts every clip on a gated site. A public site always shows a sample.

Deploying needs `wrangler login` or `CLOUDFLARE_API_TOKEN`. No token or key is written to disk by these commands or printed, except the sign-in link from `deploy` (first time) and `key`.

## Config

```toml
project = "twasr-report"          # Cloudflare Pages project; created on the first deploy
label = "preview 2026-12-26"      # shown in the page's header
dataset = "/path/to/_dataset/snapshot"   # the dataset the runs were made on
runs = ["/path/to/runs", "/path/to/runs-tt"]  # run folders, or folders of run folders
out = "/path/outside/the/repo"    # refused if inside the repository
findings = "docs/findings.toml"   # optional
contact = "miblue119@gmail.com"  # shown as the contact on every page
```

A folder in `runs` is either a run (it holds `run.json` and `predictions.jsonl`) or a folder of runs. Children whose names start with `_` or `.` are work folders and are ignored. A run is used only when it has a prediction for every clip in each language it attempted. A run that is still being written, or that covers only a sample, is skipped and reported. Runs are named by engine. When two runs share an engine, the folder names tell them apart.

**Adding variants.** Put finished variant runs, for example in `...-tt` or `...-b26`, in a folder listed in `runs`, then run `publish`.

**From preview to official.** Copy `preview.toml` to `official.toml`, point `dataset`, `runs` and `out` at the official runs, keep `project`, and run `publish --config hosted/official.toml`. The new deployment replaces the preview one, and the preview deployment is deleted.

## Findings

`docs/findings.toml` is a list of `[[finding]]` tables. Every number in it is a placeholder that the build computes from the runs, so nothing is typed by hand.

```toml
[[finding]]
id = "short-id"                     # page address #finding/short-id
title.en = "The claim"
title.zh = "主張"
text.en = "Whisper's CER is {rate whisper-large-v3 zh-TW}, {diff whisper-large-v3 breeze-asr-25 zh-TW} points ..."
text.zh = "..."                     # or text = "..." for one language
caveat.en = "What the number does not show."
numbers = [{ label = { en = "...", zh = "..." }, value = "rate whisper-large-v3 zh-TW" }]
checks = ["lowest whisper-large-v3 zh-TW"]   # the page warns when one stops holding
examples = [{ clip = "<clip id>", note = { en = "...", zh = "..." } }]
```

The facts and checks are defined in `src/twasr/report/findings.py`, which documents each one. A run is named as on the page. `@claimed` stands for every run whose model claims the language and gives the range across them. Example: `rate`, `ci`, `diff`, `diff_ci`, `clips <run> <lang> <class>` (classes `han`, `mostly_han`, `only_han`, `only_latin`, `empty`, `short`, `runaway`, joined with `+`), `part`, `length`, `without`, `adds`, `widens`, `nth`, `nth_run`, `shared`. A typo in a fact or run name stops the build. A check that no longer holds is a warning, and the finding shows a banner. The file is in git, so it must never quote a reference or an output.

## Access

Every request, on every hostname of the project, first passes through `gate/functions/_middleware.js`. That includes static files and deployment URLs. Without a valid session cookie:

- `/` and `*.html` redirect to the sign-in page.
- Everything else gets 401.
- Only `/__signin`, `/__signin.js` and `/robots.txt` answer.

The key is 32 random bytes, stored only as the Pages secret `TWASR_ACCESS_KEY`. It reaches the gate only in a POST body. The sign-in link carries it after `#`, which browsers never send. The session cookie is its expiry plus an HMAC of that expiry under the key: `Secure`, `HttpOnly`, `SameSite=Lax`, valid for 30 days, so a copied cookie stops working by then and `key` ends every session at once. If the key is missing, the gate serves nothing (503). The project is set to fail closed (`fail_open: false`), so if the daily Functions quota runs out, Pages answers with an error and does not serve the files without the gate ([Pages docs, Fail open / closed](https://developers.cloudflare.com/pages/functions/routing/#fail-open--closed)). The gate removes the `Access-Control-Allow-Origin: *` that Pages adds to static files.

**What it does not give.**

- It has one shared key, not per-person accounts.
- It keeps no record of who signed in.
- Anyone holding the link or the key gets in until `key` is run again. The link stays in the browser history (and any synced history) of everyone who opened it, and in the chat or mail it was sent through. To limit that, send the plain sign-in address and the key separately, and ask readers to paste the key into the form.
- Every request reaches the Function, refused ones included, because the Function is what refuses them. Nothing on `pages.dev` can turn a request away before it runs. So anyone flooding the site can use up the account's daily Workers quota. See Cost.

**Proper access control (the owner's step).** Cloudflare Access with email one-time PIN would replace the shared key. Setting it up needs Zero Trust, which these commands cannot do: wrangler's login has no Access permission, and the Zero Trust Free plan asks for payment details at signup even though it charges nothing for up to 50 users. If the owner chooses to:

1. In the dashboard, open **Zero Trust** and pick the Free plan.
2. Add a **self-hosted application** for `twasr-report.pages.dev` and another for `*.twasr-report.pages.dev`. Both are needed, or the deployment URLs stay open.
3. Give both an **Allow** policy that includes the email `miblue119@gmail.com`, with login by one-time PIN.

With Access in front, the gate can stay as a second lock.

**Headers.** Every response carries:

- `Content-Security-Policy`: `default-src 'none'`, scripts only from the site, no inline script, `frame-ancestors 'none'`
- `Referrer-Policy: no-referrer`, so a YouTube link does not reveal the clip URL
- `X-Robots-Tag: noindex, nofollow, noarchive`
- `nosniff`, `X-Frame-Options: DENY`, COOP and CORP `same-origin`, HSTS

The page makes no request to another site, has no analytics, and inserts every reference and output as text, never as HTML.

## Public results viewer

By owner decision of 2026-12-26 the clip view is public, at `twasr-results.pages.dev`, from `hosted/public.toml`. Publish it with:

```bash
uv run python -m hosted publish --config hosted/public.toml
```

**What is public.** For a random sample of 100 scored clips per language: the reference caption, each run's output aligned against it, its per-clip error rate, and a source credit (channel, programme, a YouTube link that starts at the clip). The scores count every clip, but the site names no clip outside the sample. Runs that do not list a language show their output too, marked as such.

**What is not.** Audio: a public config with `audio = true` is refused. Each clip plays instead in a YouTube player from `youtube-nocookie.com` that loads only when the reader clicks, with a plain link as fallback. Also not public: the text of clips outside the sample, the dataset review evidence, the findings, run notes, model provenance and contamination, the Overview, Pairs and Error-sources views, local paths and any token.

**The viewer.** `hosted/viewer/` holds the page, script and styles of the public site; `hosted/public.py` writes its data. It is not the report's page: none of the private or gated report's code or wording is in it. `python -m hosted build` fails, and writes nothing, unless every check in `hosted.public.check` passes:

- Every field of `data/index.json`, `data/clips.json` and each `data/text/<video>/<clip>.json` is on the written list, `FIELDS` in `hosted/public.py`. A new field has to be added there on purpose.
- No served file says anything about removal, permission, licences or terms, and none carries the private or gated report's wording, a path, a hash name, a token or the build account's name. Captions and model outputs (`TEXT_FIELDS`) are exempt, since they are the broadcast's and the model's text.
- No file names a clip outside the sample.
- For all clips times all runs, the S, D and I marks the page draws equal the scorer's counts, and the caption words shown equal the caption's length.
- On the output side of every comparison, no character is Simplified-only by the project's script tables (`twasr/normalize/script_chars.json`), and an output not written in Traditional shows only characters from its own OpenCC s2tw conversion. The raw output is shown as the model wrote it, with a chip when it is in Simplified.

Config keys of a public site, beside those above: `publisher` (the name the page shows), `index` (default false: `noindex` in the page, the headers and `robots.txt`; true lets search engines in), and `results`, the results report's address. "Back to results report" goes there, and the build reads the report page's `og:image` to use as the viewer's link-preview image. If the report is not published yet, the viewer has no preview image until the next build.

**The sample.** `sample_per_language = 100` in the config. Each language's 100 clips are spread over its episodes in proportion to their scored clips, at least one per episode, by largest remainder. Within an episode the clips come in the order of `sha256("twasr-public-sample-1:<clip id>")`. Nothing about any run is read, so no result can shape the sample, and the same dataset always gives the same 400 clips. The seed is `SEED` in `hosted/build.py`. The page says the clips are a sample and that the scores count every clip.

**Pages.** `data/index.json` and `data/clips.json` (together about 45 KB gzipped) load first. Each clip's text is a file of its own, `data/text/<video>/<clip>.json`, fetched when the clip opens. `hosted.js`, which the earlier public site served, is now a script that does nothing (`RETIRED` in `hosted/public.py`), so Pages' cache stops serving the old one; see "Why removed paths serve `{}`" under [Removing a video or the site](#removing-a-video-or-the-site).

**What a clip shows.** Each figure on the page is computed in the browser from `data/clips.json`: a model's figure on a clip is (S + D + I) / caption length. The clip list can be ordered by sample, by a figure, or by disagreement: the interquartile range of the clip's figures across the models that list its language, experiments excluded. The page prints that formula and each clip's rank. Each language's list opens with three clips, at the 10th, 50th and 90th percentile of the median figure across those models. A clip first shows a few models, chosen by a rule the page prints: the two lowest and the highest full-set figure among the models that list the clip's language, plus `whisper-large-v3` (`KNOWN` in `app.js`). The rest are behind a button. Models whose output is identical on the clip share one block, "N 個模型寫法相同". On screens narrower than 700 px the legend and its notes fold into one line, open on a reader's first visit only, so the first output starts on the first screen; for Taigi and Hakka the sentence that a mark is a difference from the Mandarin caption stays outside the fold. Experiments are hidden until the reader shows them. An experiment whose output is identical to a model's on every clip of the site says so (`repeats` in `hosted/public.py`). Two-model mode shows two chosen models side by side: marked against the caption, as written, or with only the stretches where the two differ outlined.

**Deep links.** `#clips/<language>` opens the list filtered to a language. `#clips/<language>/<model>` also shows and sorts by that model's figure. `#clips/all/<model>` does the same over every language. Any of these takes `?sort=sample|high|low|spread|agree`. `#clip/<clip id>` opens one clip. `#clip/<clip id>/<model>,<model>` shows those models instead of the default ones, and the rest behind a button. `#compare/<clip id>/<model>,<model>` opens two-model mode, and `/written` or `/differ` after the models picks the view. A model is named as on the page or by its engine, a language as `zh-TW`, `nan-TW`, `hak-TW` or `en`, both in any case. A link that names a clip, model, language, order or view the site does not hold shows a message saying so, in Chinese and English.

**Crawling.** While `index` is false, `robots.txt` disallows everything, the page carries a robots meta tag, and every response carries `X-Robots-Tag: noindex, nofollow, noarchive`. These ask search engines and polite crawlers to stay away. They do not stop anyone who wants to copy the site. `verify` checks whichever the config asks for.

**Cost.** The public site has no Functions, no `_worker.js` and no bindings. `deploy` refuses to upload one that does, and checks that the deployment reports `uses_functions: false`. Requests that invoke no Function are static. Cloudflare's docs say static requests are "free and unlimited" on both Free and Paid plans ([Pages Functions pricing](https://developers.cloudflare.com/pages/functions/pricing/#static-asset-requests)). Limits: 20,000 files a deployment and 25 MiB a file on Free ([Pages limits](https://developers.cloudflare.com/pages/platform/limits/)). The sample site is about 410 files and 9 MB. Pages adds `Access-Control-Allow-Origin: *` to static files ([Serving Pages](https://developers.cloudflare.com/pages/configuration/serving-pages/#headers)); `_headers` detaches it ([Headers](https://developers.cloudflare.com/pages/configuration/headers/)).

### Removing a video or the site

Run these against `hosted/public.toml`. Each checks its result by request, as an anonymous client, on every hostname of the project.

| To remove | Command | Measured on a preview, 2026-12-26 |
| --- | --- | --- |
| one or more videos | `uv run python -m hosted takedown --config hosted/public.toml VIDEO_ID ...` | 143 s, most of it the rebuild |
| the whole site | `uv run python -m hosted withdraw --config hosted/public.toml` | 28 s |

Then follow the procedure in `dataset/README.md`.

**Why removed paths serve `{}`.** Pages keeps a file in each data center's cache for up to a week after a later deployment drops it ([Serving Pages, Asset retention](https://developers.cloudflare.com/pages/configuration/serving-pages/#asset-retention)). In the drill, a branch hostname kept serving a removed clip's text from cache after the new deployment had no such file. A file at the same path in the new deployment replaces the cached copy at once. So the build writes an empty file, `{}`, at every path of a video that is withdrawn in, or missing from, `dataset/sources.yaml`, and `withdraw` writes one at every path the site held. The checks accept 404 or `{}`.

**Drill.** Rehearse on a preview branch, never on production: `deploy --branch drill`, request a clip file of the video, `takedown --branch drill VIDEO_ID`, request it again, then `withdraw --branch drill`. Afterwards restore the registry with `git checkout dataset/sources.yaml`, and delete the drill deployment so the `drill.` hostname serves nothing. `deploy` to production deletes it too.

## Cost

The account is on Workers Free (measured 2026-12-26: a request for a Paid-only setting was refused). Nothing here can create a charge on that plan.

| Part | Free allowance | At the limit | How a visitor could drive it |
| --- | --- | --- | --- |
| Pages static files and bandwidth | Unlimited, not metered | none | not billable |
| Pages Functions (the gate) | 100,000 requests a day, shared by every Worker and Pages Function in the account | Requests fail until 00:00 UTC (error 1027). The site fails closed. The account's other Workers and Functions stop too. | Each request counts, refused ones included. A flood can exhaust the quota but cannot bill. |
| Storage | No charge. 20,000 files a deployment, 25 MiB a file | Upload refused | none |
| Pages secret | free | none | none |

No R2, KV, D1 or other billable binding is used. If the account ever moves to Workers Paid, gate requests beyond 10 million a month would cost $0.30 per million, on top of the $5 monthly minimum. The public results viewer runs no Function at all (see above).

**What a flood stops.** About 100,000 requests, a few minutes of scripted traffic, use up the quota for the rest of the UTC day. Every Worker and Pages Function on the same account then fails, not only this site. The fix that costs nothing is to keep this project in a Cloudflare account of its own, with no other Workers and no payment method, so that a flood stops only the report.

## Resources and how to remove them

| Resource | Id |
| --- | --- |
| Pages project | `twasr-report` (production branch `main`, `fail_open: false` for production and preview); `twasr-results` for the public viewer |
| Hostnames | `twasr-report.pages.dev` and `<deployment>.twasr-report.pages.dev`. `main.twasr-report.pages.dev` serves nothing. The same pattern for `twasr-results`. |
| Secret | `TWASR_ACCESS_KEY` (production) |
| Function | `functions/_middleware.js`, uploaded with each deployment of `twasr-report`; none for `twasr-results` |
| Deployments | only the latest; `deploy` deletes the rest |

The current deployment is recorded in `<out>/deployed.json`. To roll back, check out the commit you want and run `publish`.

To delete everything:

```bash
wrangler pages project delete twasr-report
```

This deletes the project, all its deployments, its secret and its hostnames. Then delete `<out>`. For the public viewer, `withdraw` first, then `wrangler pages project delete twasr-results`.
