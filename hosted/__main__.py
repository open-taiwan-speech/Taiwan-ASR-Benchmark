"""python -m hosted: build, deploy and take down the hosted full report or the public viewer. See hosted/README.md."""

import argparse
import datetime as dt
import json
import secrets
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from dataset.registry import load_registry
from hosted import cloudflare
from hosted.build import (
    DETACHED,
    HEADERS,
    NOT_FOUND,
    PLACEHOLDER,
    ROBOTS,
    SOURCES,
    Config,
    build,
    load_config,
    withdraw_sources,
)
from twasr.contract import ContractError

DEFAULT_CONFIG = Path(__file__).with_name("preview.toml")
KEY = "TWASR_ACCESS_KEY"
PRODUCTION = "main"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m hosted", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("build", "score every finished run and write the site into the config's out folder"),
        ("deploy", "upload the built site and delete every older deployment; gated unless the config says public"),
        ("publish", "build, then deploy"),
        ("verify", "fetch every kind of path on every hostname with no cookie and check the answer"),
        ("key", "set a new access key, redeploy, and print the sign-in link once; signs everyone out"),
        ("takedown", "remove source videos from dataset/sources.yaml, deploy without them, and check by request"),
        ("withdraw", "replace the whole site with a notice that it was withdrawn and delete every other deployment"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="default: hosted/preview.toml")
        if name in ("deploy", "publish", "takedown", "withdraw"):
            command.add_argument(
                "--branch",
                default=PRODUCTION,
                help=f"deploy as a preview on this branch instead of production ({PRODUCTION}); for drills",
            )
        if name in ("build", "publish"):
            command.add_argument(
                "--sample-per-language",
                type=int,
                metavar="N",
                help="the text of N clips per language, a seeded random sample stratified over episodes;"
                " overrides the config's sample_per_language; 0 puts every clip on a gated site",
            )
        if name == "takedown":
            command.add_argument("videos", nargs="+", metavar="VIDEO_ID", help="YouTube ids of the source videos")
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        if args.command == "build":
            _build(config, args.sample_per_language)
        elif args.command == "deploy":
            _deploy(config, args.branch)
        elif args.command == "publish":
            _build(config, args.sample_per_language)
            _deploy(config, args.branch)
        elif args.command == "verify":
            state = _deployed(config)
            if not state:
                raise ContractError([f"{config.out}: nothing deployed from here yet"])
            _verify(config, state)
        elif args.command == "key":
            _key(config)
        elif args.command == "takedown":
            _takedown(config, args.videos, args.branch)
        elif args.command == "withdraw":
            _withdraw(config, args.branch)
    except (ContractError, cloudflare.CloudflareError) as exc:
        problems = exc.problems if isinstance(exc, ContractError) else [str(exc)]
        print("\n".join(f"error: {problem}" for problem in problems), file=sys.stderr)
        return 1
    return 0


def _build(config: Config, sample: int | None = None) -> dict:
    """Build with the config's sample unless `sample` says otherwise; a sample of 0 is every clip."""
    sample = config.sample_per_language if sample is None else sample
    report = build(config, sample=sample or None)
    print(f"Built {config.out / 'public'}: {len(report['runs'])} runs, {report['clips']} clips,")
    print(f"{report['files']} files, {report['bytes'] / 1e6:.0f} MB, largest {report['largest'][1]}.")
    print(f"  {'PUBLIC, no access gate' if config.public else 'behind the access gate'}; audio {config.audio}")
    if report["sample"]:
        print(f"  text of a sample: {report['sample']['clips']} of {report['sample']['of']} clips")
    for run in report["runs"]:
        print(f"  run {run['name']}: {run['folder']}")
    for skipped in report["skipped"]:
        print(f"  skipped {skipped}")
    if report["withheld_videos"]:
        print(f"  withheld, withdrawn in or missing from dataset/sources.yaml: {', '.join(report['withheld_videos'])}")
    for finding in report["findings"]:
        print(f"  finding {finding['id']}: {'holds' if finding['holds'] else 'NO LONGER HOLDS, see the page'}")
    for warning in report["warnings"]:
        print(f"warning: {warning}", file=sys.stderr)
    return report


def upload_source(config: Config, site: Path) -> tuple[Path, str]:
    """The folder wrangler runs in and the folder it uploads. A gated site goes up with the gate's functions/;
    anything else goes up from a folder with no functions/ and holds no _worker.js or _routes.json, so no
    request to it runs a Function (hosted/README.md, Cost)."""
    if not config.public and site == config.out / "public":
        return config.out / "gate", "../public"
    found = [
        str(path)
        for path in (config.out / "functions", site / "_worker.js", site / "_routes.json", site / "functions")
        if path.exists()
    ]
    if found:
        raise ContractError(["a static site must not carry code that Pages runs:", *found])
    return config.out, site.name


def _deploy(config: Config, branch: str = PRODUCTION, site: Path | None = None) -> dict:
    """Upload the site (the build, or the withdrawal notice), delete every other deployment of the project on
    any branch, record what is live in <out>/deployed.json, and check it by request."""
    site = site or config.out / "public"
    if not (config.out / "build.json").exists():
        raise ContractError([f"{config.out}: nothing built; run python -m hosted build first"])
    account = cloudflare.account_id()
    host = cloudflare.ensure_project(account, config.project)["subdomain"]
    if not config.public and site == config.out / "public" and KEY not in cloudflare.secret_names(config.project):
        _set_key(config, host)
    cwd, directory = upload_source(config, site)
    if branch != PRODUCTION and any(
        d.get("environment") == "production" for d in cloudflare.deployments(account, config.project)
    ):
        raise ContractError(
            [f"{config.project} has a production deployment, which a preview deploy would delete; drill elsewhere"]
        )
    deployment = cloudflare.deploy(config.project, cwd, directory, branch)
    found = [d for d in cloudflare.deployments(account, config.project) if d["short_id"] == deployment]
    functions = found[0].get("uses_functions") if found else None
    if config.public and functions:
        raise cloudflare.CloudflareError(f"{deployment}: Pages reports that it runs a Function; delete it")
    removed = _delete_older(account, config.project, deployment)
    state = {
        "project": config.project,
        "host": host,
        "deployment": deployment,
        "branch": branch,
        "public": config.public,
        "withdrawn": site.name == "withdrawn",
        "uses_functions": functions,
    }
    (config.out / "deployed.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    kind = "WITHDRAWN notice" if state["withdrawn"] else "PUBLIC" if config.public else "behind the gate"
    where = f"https://{host}" if branch == PRODUCTION else f"preview branch {branch}"
    print(f"Deployed {deployment} to {where} ({kind}); uses_functions={functions};")
    print(f"deleted {removed} older deployments.")
    _verify(config, state)
    return state


def _delete_older(account: str, project: str, keep: str) -> int:
    removed = 0
    for found in cloudflare.deployments(account, project):
        if found["short_id"] != keep and not found["id"].startswith(keep):
            cloudflare.delete_deployment(account, project, found["id"])
            removed += 1
    left = [found["short_id"] for found in cloudflare.deployments(account, project)]
    if left != [keep]:
        raise cloudflare.CloudflareError(f"{project}: deployments left after cleanup: {left}")
    return removed


def _set_key(config: Config, host: str) -> None:
    key = secrets.token_urlsafe(32)
    cloudflare.put_secret(config.project, KEY, key)
    print(f"New access key set. Sign-in link, shown once: https://{host}/__signin#key={key}")


def _key(config: Config) -> None:
    if config.public:
        raise ContractError([f"{config.project}: a public site has no access key"])
    host = cloudflare.ensure_project(cloudflare.account_id(), config.project)["subdomain"]
    _set_key(config, host)
    _deploy(config)


def _clip_paths(config: Config, videos: list[str]) -> list[str]:
    """The data paths of every clip of `videos` in the site as last built."""
    path = config.out / "public" / "data" / "clips.json"
    if not path.exists():
        return []
    clips = json.loads(path.read_text(encoding="utf-8"))["clips"]
    return [
        f"/data/text/{video}/{clip}.json"
        for clip, video in zip(clips["id"], clips["block"], strict=True)
        if video in videos
    ]


def _takedown(config: Config, videos: list[str], branch: str = PRODUCTION) -> None:
    started = time.monotonic()
    removed_paths = _clip_paths(config, videos)
    gone = [d["short_id"] for d in cloudflare.deployments(cloudflare.account_id(), config.project)]
    text, withdrawn = withdraw_sources(SOURCES.read_text(encoding="utf-8"), videos, dt.date.today())
    if withdrawn:
        SOURCES.write_text(text, encoding="utf-8")
        print(f"{SOURCES}: withdrew {', '.join(withdrawn)}; version {load_registry(SOURCES).version}")
    for video in sorted(set(videos) - set(withdrawn)):
        print(f"{video}: already withdrawn, or not in {SOURCES}", file=sys.stderr)
    report = _build(config)  # the config's sample, never a wider one
    if not set(videos) <= set(report["withheld_videos"]):
        missing = sorted(set(videos) - set(report["withheld_videos"]))
        raise ContractError([f"{', '.join(missing)}: no clip of these videos is in the dataset; check the ids"])
    left = [
        str(path)
        for video in videos
        for path in (config.out / "public").rglob(f"*{video}*")
        if path.is_file() and path.read_bytes() != PLACEHOLDER
    ]
    if left:
        raise ContractError(["files of the removed videos are still in the site:", *left[:5]])
    state = _deploy(config, branch)
    _check_removed(state, videos, removed_paths, [d for d in gone if d != state["deployment"]])
    print(f"Done in {time.monotonic() - started:.0f} s. The site no longer serves these videos.")
    print("Continue with dataset/README.md, Takedown procedure.")


def _check_removed(state: dict, videos: list[str], paths: list[str], gone: list[str]) -> None:
    """By request: no hostname of the new deployment serves a removed clip, its data names none of the videos,
    and no older deployment answers at its own address."""
    names = _hostnames(state)
    failures = []
    for name in names:
        for path in paths:
            status, _, body = _fetch(f"https://{name}{path}", body=True)
            if status != 404 and body != PLACEHOLDER:
                failures.append(f"https://{name}{path}: HTTP {status}, {len(body)} bytes")
        for path in ("/data/index.json", "/data/clips.json"):
            status, _, body = _fetch(f"https://{name}{path}", body=True)
            if status != 200 or any(video.encode() in body for video in videos):
                failures.append(f"https://{name}{path}: HTTP {status}, names a removed video")
    if failures:
        raise cloudflare.CloudflareError("the removed videos are still served:\n" + "\n".join(failures))
    print(
        f"Checked by request: {len(paths)} clip files of {', '.join(videos)} answer 404 or an empty placeholder"
        f" on {', '.join(names)}; index.json and clips.json name none of them."
    )
    _check_gone(state, gone)


def _check_gone(state: dict, gone: list[str]) -> None:
    """By request: no deleted deployment answers at its own address."""
    answering = []
    for deployment in gone:
        status, _, _ = _fetch(f"https://{deployment}.{state['host']}/data/index.json")
        if status not in (0, 404):
            answering.append(f"https://{deployment}.{state['host']}/data/index.json: HTTP {status}")
    if answering:
        raise cloudflare.CloudflareError("deleted deployments still answer:\n" + "\n".join(answering))
    print(f"Checked by request: {len(gone)} older deployments ({', '.join(gone) or 'none'}) no longer answer.")


WITHDRAWN = """<!DOCTYPE html>
<html lang="zh-Hant-TW"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>Taiwan ASR Benchmark</title></head>
<body><h1>Taiwan ASR Benchmark</h1><p>本網站目前沒有內容。聯絡：{contact}</p>
<p>This site has no content at present. Contact: {contact}</p></body></html>
"""


def _withdraw(config: Config, branch: str = PRODUCTION) -> None:
    """Replace the site with a page that says it has no content, and delete every other deployment: nothing of
    the benchmark stays reachable on any hostname of the project, and the project's name stays taken so no one
    else can serve something else at its address. `publish` brings the site back."""
    started = time.monotonic()
    site = withdrawn_site(config)
    gone = [d["short_id"] for d in cloudflare.deployments(cloudflare.account_id(), config.project)]
    state = _deploy(config, branch, site)
    _check_gone(state, [d for d in gone if d != state["deployment"]])
    print(f"Done in {time.monotonic() - started:.0f} s. To bring the site back: python -m hosted publish.")


def withdrawn_site(config: Config) -> Path:
    """The site `withdraw` deploys: a neutral page, and an empty placeholder at the path of every file the
    built site holds, so no data center's cached copy of one is served (build.PLACEHOLDER)."""
    site = config.out / "withdrawn"
    shutil.rmtree(site, ignore_errors=True)
    site.mkdir(parents=True)
    built = config.out / "public"
    for path in built.rglob("*"):
        if path.is_file():
            (site / path.relative_to(built)).parent.mkdir(parents=True, exist_ok=True)
            (site / path.relative_to(built)).write_bytes(PLACEHOLDER)
    (site / "index.html").write_text(WITHDRAWN.replace("{contact}", config.contact), encoding="utf-8")
    (site / "404.html").write_text(NOT_FOUND, encoding="utf-8")
    (site / "robots.txt").write_text(ROBOTS, encoding="utf-8")
    rules = "".join(f"  {name}: {value}\n" for name, value in HEADERS.items() if name != "Content-Security-Policy")
    rules += "".join(f"  ! {name}\n" for name in DETACHED)
    (site / "_headers").write_text(
        f"/*\n{rules}  Content-Security-Policy: default-src 'none'\n  Cache-Control: no-cache\n", encoding="utf-8"
    )
    return site


def _deployed(config: Config) -> dict:
    path = config.out / "deployed.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _hostnames(state: dict) -> list[str]:
    """Every hostname that serves the deployment: the project's own one only for production, the deployment's
    own address, and its aliases (a preview branch's alias)."""
    host, deployment = state["host"], state["deployment"]
    found = [
        d for d in cloudflare.deployments(cloudflare.account_id(), state["project"]) if d["short_id"] == deployment
    ]
    aliases = [url.removeprefix("https://") for d in found for url in d.get("aliases") or []]
    production = [host] if state.get("branch", PRODUCTION) == PRODUCTION else []
    return list(dict.fromkeys([*production, f"{deployment}.{host}", *aliases]))


def _verify(config: Config, state: dict) -> None:
    """Fetch the site with no cookie on every hostname the deployment answers on, and check what comes back. A
    hostname whose TLS certificate is not issued yet (new projects take minutes) serves nothing; it is listed
    so that `python -m hosted verify` can be run again once it is."""
    host = state["host"]
    clips = json.loads((config.out / "public" / "data" / "clips.json").read_text(encoding="utf-8"))["clips"]
    clip, video = clips["id"][0], clips["block"][0]
    served = ["/", "/index.html", "/app.js", "/data/index.json", "/data/clips.json"]
    served += [] if state["public"] else ["/hosted.js"]
    served.append(f"/data/text/{video}/{clip}.json")
    audio = [f"/audio/{video}/{clip}.flac"]
    never = ["/audio/", "/data/", "/_headers", "/build.json", "/deployed.json", "/functions/_middleware.js"]
    if state.get("withdrawn"):  # data paths serve nothing or the empty placeholder
        expect = {"/": {200}, **dict.fromkeys([*served[1:], *audio, *never], {404, PLACEHOLDER})}
        expect["/index.html"] = {200, 308}
    elif state["public"]:
        expect = {**dict.fromkeys(served, {200}), **dict.fromkeys(audio, {200} if config.audio else {404})}
        expect.update(dict.fromkeys(never, {404}))
        expect["/index.html"] = {200, 308}  # Pages may redirect /index.html to /
    else:
        expect = {path: {302} if path in ("/", "/index.html") else {401} for path in [*served, *audio, *never]}
    expect["/robots.txt"] = {200}
    indexed = config.index and not state.get("withdrawn")  # search engines may index it: no noindex anywhere
    names = _hostnames(state)
    stray = f"{PRODUCTION}.{host}"  # a branch alias Pages does not create for production; it must serve nothing
    failures, unserved = [], []
    for name in [*names, stray] if state.get("branch", PRODUCTION) == PRODUCTION else names:
        for path, statuses in expect.items():
            status, headers, body = _fetch(
                f"https://{name}{path}", body=path == "/robots.txt" or state.get("withdrawn")
            )
            if status == 0:
                unserved.append(f"https://{name}{path}")
                continue
            if name == stray:
                if status not in (302, 401, 404) and path != "/robots.txt":
                    failures.append(f"https://{name}{path}: HTTP {status}")
                continue
            if PLACEHOLDER in statuses and status == 200 and body == PLACEHOLDER:
                status = PLACEHOLDER
            noindex = "noindex" in headers.get("x-robots-tag", "")
            if status not in statuses or noindex == indexed:
                failures.append(f"https://{name}{path}: HTTP {status}, X-Robots-Tag {headers.get('x-robots-tag')}")
            if path == "/robots.txt" and status == 200 and (b"Disallow: /" in body) == indexed:
                failures.append(f"https://{name}/robots.txt does not say what the config's index asks")
            if state["public"] and "access-control-allow-origin" in headers:
                failures.append(f"https://{name}{path}: sends Access-Control-Allow-Origin")
    if failures:
        raise cloudflare.CloudflareError("the site does not answer as it should:\n" + "\n".join(failures))
    what = (
        "only the withdrawal notice answers"
        if state.get("withdrawn")
        else f"pages and data answer, audio {'answers' if config.audio else 'is 404'}"
        if state["public"]
        else "every page redirected to sign-in, every other path refused"
    )
    indexing = "indexing allowed" if indexed else "noindex"
    print(f"Checked {', '.join(names)} x {len(expect)} paths with no cookie: {what}; robots.txt; {indexing}.")
    for name in sorted({url.split("/")[2] for url in unserved}):
        print(f"  {name}: no TLS certificate yet, so it serves nothing; run python -m hosted verify again later")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _fetch(url: str, attempts: int = 4, body: bool = False) -> tuple[int, dict[str, str], bytes]:
    """The status, headers and (if asked) body of a GET without following redirects; status 0 when no TLS
    connection could be made."""
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(url, headers={"User-Agent": "twasr-hosted-check"})
    for attempt in range(attempts):
        try:
            with opener.open(request, timeout=30) as response:
                content = response.read() if body else b""
                return response.status, {k.lower(): v for k, v in response.headers.items()}, content
        except urllib.error.HTTPError as exc:
            if exc.code in (522, 530) and attempt < attempts - 1:  # a new deployment is still spreading
                time.sleep(10)
                continue
            return exc.code, {k.lower(): v for k, v in exc.headers.items()}, b""
        except urllib.error.URLError:
            if attempt < attempts - 1:
                time.sleep(10)
    return 0, {}, b""


if __name__ == "__main__":
    raise SystemExit(main())
