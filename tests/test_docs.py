"""Markdown in git names earlier work by its subject, never by pull-request or issue number.

The repository is to be recreated as a fresh public one, where numbering starts again at 1, so a number
written here would point at an unrelated item there. Cite this repository's work by its subject, a file
path or a commit subject; cite another project's issue or discussion with a link to it."""

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
OWN_LINK = re.compile(r"github\.com/open-taiwan-speech/Taiwan-ASR-Benchmark/(?:pull|issues)/\d+", re.I)
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
URL = re.compile(r"\]\([^)\s]*\)|https?://\S+")  # link targets (anchors included) and bare addresses
CITATION = re.compile(
    r"(?<![A-Za-z0-9_&/#])[#＃]\d+(?![\w-])"  # #12 or ＃12, not &#12; or a path
    r"|(?<![A-Za-z])PRs?\s*[#＃]?\s*\d+(?![\d-])"  # PR 12, PR #12, PR12; not a date
    r"|(?<![A-Za-z])pull[ -]requests?\s*[#＃]?\s*\d+(?![\d-])",  # pull request 12
    re.I,
)


def citations(text: str) -> list[tuple[int, str]]:
    """(line, text) of each pull-request or issue number in Markdown, outside code and link targets."""

    def blank(match: re.Match) -> str:  # keeps the line breaks, so positions still give line numbers
        return re.sub(r"[^\n]", " ", match.group())

    prose = URL.sub(blank, CODE.sub(blank, text))
    matches = [*OWN_LINK.finditer(text), *CITATION.finditer(prose)]
    return [(text.count("\n", 0, match.start()) + 1, match.group()) for match in matches]


def tracked_markdown() -> list[Path]:
    try:
        listed = subprocess.run(["git", "ls-files", "-z", "--", "*.md"], cwd=REPO, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    return [REPO / name for name in listed.stdout.decode().split("\0") if name and (REPO / name).is_file()]


@pytest.mark.parametrize(
    "text",
    [
        "merged in #12",
        "（PR #6、#7）",
        "見#6",
        "PR 12 and PR12's test",
        "pull requests #22 and #26",
        "「PR 3」",
        "＃12",
        "https://github.com/open-taiwan-speech/Taiwan-ASR-Benchmark/pull/12",
    ],
)
def test_a_number_citation_is_found(text):
    assert citations(text)


@pytest.mark.parametrize(
    "text",
    [
        "the vendor's [issue 8](https://github.com/adi-gov-tw/Taiwan-Tongues-ASR-CE/issues/8)",
        "https://github.com/anthropics/claude-code/issues/31005",
        "see [the section](#8-repo-structure), `#12`, &#12; and\n```\n# 1 step\n#12\n```",
        "## 7.1 Breeze-ASR-26: 17 models, step 2 of the plan, a PR template, the PR 2026-12-26 comment",
    ],
)
def test_links_code_anchors_and_plain_numbers_pass(text):
    assert citations(text) == []


def test_markdown_names_earlier_work_by_subject_not_number():
    hits = [
        f"{path.relative_to(REPO)}:{line}: {found}"
        for path in tracked_markdown()
        for line, found in citations(path.read_text(encoding="utf-8"))
    ]
    assert not hits, "cite earlier work by subject or path, other projects' items by link:\n" + "\n".join(hits)
