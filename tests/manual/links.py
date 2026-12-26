"""Every link of a built page, and the rules it must keep. `problems` is what tests/test_announce_share.py runs;
as a script it also lists the links and, with --fetch, requests each one. Not collected by pytest.

    python tests/manual/links.py SITE/index.html SITE/data.html --url https://example.org/ [--fetch]
        [--viewer https://viewer.example.org/]

With --viewer and --fetch, every link into the clip-by-clip viewer must name a run and a language that the
viewer's own data/index.json holds.

The rules: the repository, dataset and Threads links are exactly the configured addresses; a link into the
repository names the main branch and a path that exists; no link to another GitHub account, to a pull request,
an issue or another branch, to a Hugging Face Space or another dataset, or to a pages.dev address that is not the
page's own or the configured clip-by-clip viewer's; no plain http; every in-page anchor has a target; every link
that leaves the page has rel noopener; a relative link is one of the files published beside the page.
"""

import json
import re
import sys
import urllib.request
from pathlib import Path

REPOSITORY = "https://github.com/open-taiwan-speech/Taiwan-ASR-Benchmark"
DATASET = "https://huggingface.co/datasets/open-taiwan-speech/taiwan-asr-benchmark"
THREADS = "https://www.threads.com/@miblue119"
BESIDE = {"index.html", "data.html", "card.png", "apple-touch-icon.png"}


def links(html: str) -> list[tuple[str, str, str]]:
    """(visible text, href, rel) of every <a> in the markup; script and style are not markup."""
    body = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S)
    found = []
    for attributes, inner in re.findall(r"<a\b([^>]*)>(.*?)</a>", body, flags=re.S):
        href = re.search(r'\bhref="([^"]*)"', attributes)
        rel = re.search(r'\brel="([^"]*)"', attributes)
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", inner)).strip()
        found.append((text, href.group(1) if href else "", rel.group(1) if rel else ""))
    return found


def problems(
    html: str,
    *,
    url: str | None = None,
    repository: str = REPOSITORY,
    dataset: str = DATASET,
    threads: str = THREADS,
    viewer: str | None = None,
    root: Path | None = None,
) -> list[str]:
    """What breaks a rule, one line each. `root` is a checkout of main, to check that deep links' paths exist;
    `viewer` is the clip-by-clip viewer's configured address, the one other preview address a page may link to."""
    body = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S)
    ids = set(re.findall(r'\bid="([^"]+)"', body))
    out = []
    for text, href, rel in links(html):
        where = f"{href!r} ({text[:30]!r})"
        if href.startswith("#"):
            if href[1:] not in ids:
                out.append(f"anchor without a target: {where}")
            continue
        if href.startswith("mailto:"):
            continue
        if not href.startswith("https://"):
            if href.split("#")[0].split("?")[0] not in BESIDE:
                out.append(f"not https, and not a file published beside the page: {where}")
            continue
        if "noopener" not in rel.split():
            out.append(f"leaves the page without rel noopener: {where}")
        host, _, path = href.removeprefix("https://").partition("/")
        if host == "github.com":
            if href != repository and not href.startswith(repository + "/"):
                out.append(f"GitHub link outside the project's repository: {where}")
                continue
            rest = href.removeprefix(repository).strip("/")
            deep = re.fullmatch(r"(blob|tree)/([^/]+)/(.+)", rest)
            if rest and not deep:
                out.append(f"repository link that is not a file or folder on a branch: {where}")
            elif deep and deep.group(2) != "main":
                out.append(f"repository link to a branch other than main: {where}")
            elif deep and root is not None and not (root / deep.group(3).split("#")[0]).exists():
                out.append(f"repository path that does not exist on main: {where}")
        elif host == "huggingface.co" and path.startswith("spaces/"):
            out.append(f"link to a Hugging Face Space: {where}")
        elif host == "huggingface.co" and path.startswith("datasets/") and href != dataset:
            out.append(f"link to a dataset other than the benchmark's: {where}")
        elif host.endswith("threads.com") or host.endswith("threads.net"):
            if href != threads:
                out.append(f"Threads link that is not the maintainer's: {where}")
        elif host.endswith(".pages.dev") and not any(own and href.startswith(own) for own in (url, viewer)):
            out.append(f"preview address that is not the page's own: {where}")
    return out


def viewer_problems(html: str, viewer: str, index: dict) -> list[str]:
    """Links into the clip-by-clip viewer that name a language or a run its data/index.json does not hold. The
    forms are #clips/<language>, #clips/all/<run> and #clips/<language>/<run>; any other fragment is a problem."""
    runs = {run["name"] for run in index["runs"]}
    languages = {group["language"] for group in index["groups"]}
    out = []
    for text, href, _ in links(html):
        if not href.startswith(viewer) or href == viewer:
            continue
        where = f"{href!r} ({text[:30]!r})"
        match = re.fullmatch(r"#clips/([^/]+)(?:/([^/]+))?", href.removeprefix(viewer))
        if not match:
            out.append(f"viewer link in a form the viewer does not document: {where}")
            continue
        language, run = match.groups()
        if language != "all" and language not in languages:
            out.append(f"viewer link to a language the viewer does not hold: {where}")
        if language == "all" and run is None:
            out.append(f"viewer link in a form the viewer does not document: {where}")
        if run is not None and run not in runs:
            out.append(f"viewer link to a run the viewer does not hold: {where}")
    return out


def main(argv: list[str]) -> int:
    fetch = "--fetch" in argv
    url = argv[argv.index("--url") + 1] if "--url" in argv else None
    viewer = argv[argv.index("--viewer") + 1] if "--viewer" in argv else None
    index = None
    if viewer and fetch:  # the viewer's own list of runs and languages
        request = urllib.request.Request(viewer + "data/index.json", headers={"User-Agent": "Mozilla/5.0 (link check)"})
        with urllib.request.urlopen(request, timeout=30) as response:
            index = json.load(response)
    pages = [Path(arg) for arg in argv if arg.endswith(".html")]
    root = Path(__file__).resolve().parents[2]
    failed = False
    for page in pages:
        html = page.read_text(encoding="utf-8")
        seen: dict[str, list[str]] = {}
        for text, href, _ in links(html):
            if not href.startswith("#"):
                seen.setdefault(href, []).append(text)
        print(f"{page.name}: {len(links(html))} links, {len(seen)} addresses that leave the page")
        for href, texts in sorted(seen.items()):
            status = ""
            if fetch and href.startswith("https://"):
                request = urllib.request.Request(href, headers={"User-Agent": "Mozilla/5.0 (link check)"})
                try:
                    with urllib.request.urlopen(request, timeout=30) as response:
                        status = str(response.status)
                except Exception as error:  # noqa: BLE001  (any failure is the answer)
                    status = str(getattr(error, "code", type(error).__name__))
            print(f"  {status:>4} {href}  <- {' | '.join(sorted(set(texts)))[:90]}")
        found = problems(html, url=url, viewer=viewer, root=root)
        if index is not None:
            into = [href for _, href, _ in links(html) if href.startswith(viewer) and href != viewer]
            print(f"  {len(into)} links into the viewer, checked against its {len(index['runs'])} runs")
            found += viewer_problems(html, viewer, index)
        failed |= bool(found)
        for line in found:
            print(f"  PROBLEM {line}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
