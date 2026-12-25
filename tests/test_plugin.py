"""The agent plugin in plugins/twasr: valid skills, consistent manifests, and no drift from the CLIs it names."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugins" / "twasr"
SKILLS = sorted(path.parent for path in (PLUGIN / "skills").glob("*/SKILL.md"))
DOCS = sorted([*PLUGIN.rglob("*.md"), REPO / "README.md"])
SCRIPTS = PLUGIN / "skills" / "taiwan-asr-benchmark" / "scripts"

# Agent Skills open standard (agentskills.io/specification). Anything else is one vendor's extension.
OPEN_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}

# The command-line tools the skills tell an agent to run, each with the argv that prints its help.
CLIS = {
    "twasr": [sys.executable, "-m", "twasr.cli"],
    "python -m adapters": [sys.executable, "-m", "adapters"],
    "python -m dataset.build": [sys.executable, "-m", "dataset.build"],
    "scripts/check_data.py": [sys.executable, str(SCRIPTS / "check_data.py")],
    "scripts/clips.py": [sys.executable, str(SCRIPTS / "clips.py")],
}
CLI_WITH_SUBCOMMANDS = {"twasr", "python -m adapters"}
# Flags of other people's tools that the skills use: uv, pip, hf.
OTHER_TOOLS_FLAGS = {"--project", "--no-deps", "--python", "--repo-type", "--local-dir"}


def frontmatter(skill: Path) -> dict:
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert match, f"{skill.name}: SKILL.md must open with YAML frontmatter"
    return yaml.safe_load(match[1])


def test_there_is_a_skill_to_evaluate_and_one_to_submit():
    assert [skill.name for skill in SKILLS] == ["taiwan-asr-benchmark", "taiwan-asr-benchmark-submit"]


@pytest.mark.parametrize("skill", SKILLS, ids=lambda path: path.name)
def test_frontmatter_follows_the_open_standard(skill):
    meta = frontmatter(skill)
    assert set(meta) <= OPEN_FIELDS, f"vendor-only fields: {set(meta) - OPEN_FIELDS}"
    assert meta["name"] == skill.name
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", meta["name"]) and len(meta["name"]) <= 64
    description = meta["description"]
    assert isinstance(description, str) and 0 < len(description) <= 1024
    # Users ask in Traditional Chinese or English, so the triggers must be in both.
    assert re.search(r"[\u4e00-\u9fff]", description) and re.search(r"\b(evaluate|submit)\b", description)
    assert len(meta.get("compatibility", "")) <= 500
    assert all(isinstance(k, str) and isinstance(v, str) for k, v in meta.get("metadata", {}).items())


@pytest.mark.parametrize("skill", SKILLS, ids=lambda path: path.name)
def test_each_skill_is_self_contained_and_its_links_resolve(skill):
    body_lines = (skill / "SKILL.md").read_text(encoding="utf-8").count("\n")
    assert body_lines < 500, "the open standard asks for SKILL.md under 500 lines"
    for page in skill.rglob("*.md"):
        for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", page.read_text(encoding="utf-8")):
            if re.match(r"[a-z]+://", target):
                continue
            resolved = (page.parent / target).resolve()
            assert resolved.is_relative_to(skill.resolve()), f"{page}: {target} leaves the skill's folder"
            assert resolved.exists(), f"{page}: {target} does not exist"


def test_both_marketplaces_and_both_manifests_name_the_same_plugin():
    claude = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    codex = json.loads((PLUGIN / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert claude["name"] == codex["name"] == "twasr"
    assert claude["version"] == codex["version"]
    assert (PLUGIN / codex["skills"]).resolve() == (PLUGIN / "skills").resolve()

    claude_market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    codex_market = json.loads((REPO / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
    assert claude_market["name"] == codex_market["name"]
    [claude_entry] = claude_market["plugins"]
    [codex_entry] = codex_market["plugins"]
    assert claude_entry["name"] == codex_entry["name"] == "twasr"
    assert (REPO / claude_entry["source"]).resolve() == PLUGIN.resolve()
    assert (REPO / codex_entry["source"]["path"]).resolve() == PLUGIN.resolve()


def code(text: str) -> list[str]:
    """Commands in fenced blocks, line continuations joined, then inline code spans."""
    blocks = re.findall(r"```[^\n]*\n(.*?)```", text, re.S)
    lines = [line for block in blocks for line in block.replace("\\\n", " ").splitlines()]
    lines = [re.sub(r"(^|\s)#\s.*", "", line) for line in lines]  # comments are prose
    inline = re.findall(r"`([^`\n]+)`", re.sub(r"```.*?```", "", text, flags=re.S))
    return [part for line in [*lines, *inline] for part in re.split(r"&&|;|\s\|\s", line)]


def mentions() -> list[tuple[str, str | None, set[str], str]]:
    """(cli, subcommand, flags, where) for every command the plugin's docs and the root README show."""
    found = []
    for doc in DOCS:
        for command in code(doc.read_text(encoding="utf-8")):
            for cli in CLIS:
                match = re.search(rf"(?<![\w$.-]){re.escape(cli)}(?![\w.-])(.*)", command)
                # `claude plugin install twasr` names the plugin, not the CLI.
                if match and not re.search(r"\b(install|add|update|uninstall|remove)\s+$", command[: match.start()]):
                    rest = match[1]
                    sub = re.match(r"\s+([a-z][a-z-]*)", rest) if cli in CLI_WITH_SUBCOMMANDS else None
                    flags = set(re.findall(r"(?<!\S)(--?[a-zA-Z][\w-]*)", rest))
                    found.append((cli, sub[1] if sub else None, flags, f"{doc.relative_to(REPO)}: {command.strip()}"))
    return found


def help_text(cli: str, sub: str | None) -> str | None:
    """The CLI's own help for the subcommand, or None when it does not exist."""
    done = subprocess.run([*CLIS[cli], *([sub] if sub else []), "--help"], capture_output=True, text=True, cwd=REPO)
    return done.stdout if done.returncode == 0 else None


def test_every_command_and_flag_the_docs_show_exists():
    seen = mentions()
    assert {cli for cli, *_ in seen} == set(CLIS), "a CLI in CLIS is never mentioned, or the parser missed it"
    helps: dict[tuple[str, str | None], str | None] = {}
    problems = []
    for cli, sub, flags, where in seen:
        if cli in CLI_WITH_SUBCOMMANDS and sub is None:
            if not flags <= {"--version", "--help"}:
                problems.append(f"{where}: {cli} with no subcommand")
            continue
        if (cli, sub) not in helps:
            helps[cli, sub] = help_text(cli, sub)
        text = helps[cli, sub]
        if text is None:
            problems.append(f"{where}: `{cli} {sub}` does not exist")
            continue
        for flag in sorted(flags - OTHER_TOOLS_FLAGS - {"--help", "-h"}):
            if not re.search(rf"(?<![\w-]){re.escape(flag)}(?![\w-])", text):
                problems.append(f"{where}: `{cli} {sub or ''}` has no {flag}")
    assert not problems, "\n".join(problems)


def test_the_drift_check_catches_a_flag_the_cli_lacks(tmp_path, monkeypatch):
    doc = tmp_path / "doc.md"
    doc.write_text("```bash\ntwasr score runs/x --dataset data --no-such-flag\ntwasr fly\n```\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "DOCS", [doc])
    monkeypatch.setattr(sys.modules[__name__], "REPO", tmp_path)
    found = mentions()
    assert [(cli, sub, flags) for cli, sub, flags, _ in found] == [
        ("twasr", "score", {"--dataset", "--no-such-flag"}),
        ("twasr", "fly", set()),
    ]
    assert "--dataset" in help_text("twasr", "score") and "--no-such-flag" not in help_text("twasr", "score")
    assert help_text("twasr", "fly") is None


# The two scripts the skill runs, on a two-segment dataset that matches a two-row rebuild manifest.


def write_dataset(root: Path, texts: dict[str, str]) -> tuple[Path, Path]:
    checkout = root / "checkout" / "dataset" / "rebuild_manifest"
    checkout.mkdir(parents=True)
    (checkout / "params.json").write_text(json.dumps({"dataset_version": "9.9.9"}), encoding="utf-8")
    rows = [
        {"id": clip_id, "language": "zh-TW", "scored": True, "text_sha256": hashlib.sha256(t.encode()).hexdigest()}
        for clip_id, t in {"a": "今天天氣很好", "b": "明天會下雨"}.items()
    ]
    (checkout / "segments.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    data = root / "data"
    (data / "zh-TW" / "audio").mkdir(parents=True)
    records = []
    for clip_id, text in texts.items():
        (data / "zh-TW" / "audio" / f"{clip_id}.flac").write_bytes(b"fLaC")
        records.append({"id": clip_id, "file_name": f"audio/{clip_id}.flac", "text": text, "language": "zh-TW"})
    (data / "zh-TW" / "metadata.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8"
    )
    return data, root / "checkout"


def check_data(data: Path, checkout: Path) -> subprocess.CompletedProcess:
    return subprocess.run([*CLIS["scripts/check_data.py"], str(data), "--checkout", str(checkout)], capture_output=True)


def test_check_data_passes_an_exact_copy(tmp_path):
    data, checkout = write_dataset(tmp_path, {"a": "今天天氣很好", "b": "明天會下雨"})
    done = check_data(data, checkout)
    assert done.returncode == 0
    assert "Every segment matches" in done.stdout.decode()


def test_check_data_rejects_a_changed_reference_without_printing_it(tmp_path):
    data, checkout = write_dataset(tmp_path, {"a": "今天天氣很好", "b": "明天不會下雨"})
    done = check_data(data, checkout)
    assert done.returncode == 2
    assert "不會" not in (done.stdout + done.stderr).decode()
    assert "differ: b" in done.stderr.decode()


def test_check_data_reports_a_smaller_rebuild_as_missing_only(tmp_path):
    data, checkout = write_dataset(tmp_path, {"a": "今天天氣很好"})
    assert check_data(data, checkout).returncode == 1


def test_clips_shows_output_beside_reference_and_flags_silent_failures(tmp_path):
    data, _ = write_dataset(tmp_path, {"a": "今天天氣很好", "b": "明天會下雨"})
    run = tmp_path / "run"
    run.mkdir()
    lines = [{"id": "a", "text": "[00:01.000] 今天天气很好"}, {"id": "b", "text": ""}]
    (run / "predictions.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    done = subprocess.run([*CLIS["scripts/clips.py"], str(run), "--dataset", str(data)], capture_output=True)
    out = done.stdout.decode()
    assert done.returncode == 0
    assert "ref: 今天天氣很好" in out and "out: [00:01.000] 今天天气很好" in out
    assert "markup?" in out and "EMPTY output" in out
