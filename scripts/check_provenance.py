"""Check each open-weight model's Hub dates in the registry against the Hugging Face Hub.

For every registry entry with open weights this reads, at the pinned revision:

    hub_created    the repository's createdAt
    revision_date  when the weights the adapter loads were last changed: the latest last-commit
                   date over the files `weight_files` names, and that commit (revision_source)

and compares them with the entry's [provenance] table. It prints one line per Hub repo and exits 1
on any difference. `weight_files` holds glob patterns over the snapshot's paths. An entry without
them is dated by every file with a suffix in WEIGHTS, and the line lists those files so you can pick
the ones the adapter loads: a GGUF, ONNX or openai-whisper copy beside the safetensors is not loaded,
and a later conversion must not move the date.

An `hf` component (another Hub repo the model loads) is dated by WEIGHTS too. The model's weights are
final only when the component's are, so a component changed after the model is reported.

Run from the repository root, with network access. A gated repo needs a token in HF_TOKEN:

    uv run python scripts/check_provenance.py
"""

import fnmatch
import json
import os
import re
import sys
import urllib.request

from adapters import registry

HUB = "https://huggingface.co"
WEIGHTS = ("*.safetensors", "*.bin", "*.pt", "*.pth", "*.pth.tar", "*.ckpt", "*.nemo", "*.gguf", "*.onnx")


def get(url: str) -> tuple[object, str | None]:
    """The JSON at `url`, and the next page's URL if the Hub paginates it."""
    request = urllib.request.Request(url)
    if token := os.environ.get("HF_TOKEN"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=60) as response:
        found = re.search(r'<([^>]+)>;\s*rel="next"', response.headers.get("Link") or "")
        return json.load(response), found and found.group(1)


def utc(stamp: str) -> str:
    """The Hub's "2025-11-28T04:01:35.000Z" as the registry writes it: "2025-11-28T04:01:35Z"."""
    return re.sub(r"\.\d+Z$", "Z", stamp)


def hub_dates(repo: str, revision: str, patterns: tuple[str, ...]) -> tuple[dict[str, str], list[str]]:
    """The [provenance] values the Hub gives for one snapshot, and the files it dated. Each pattern the
    registry names must match a file; of the WEIGHTS suffixes, any may."""
    info, _ = get(f"{HUB}/api/models/{repo}")
    url: str | None = f"{HUB}/api/models/{repo}/tree/{revision}?recursive=true&expand=true"
    files = []
    while url:
        page, url = get(url)
        files += [entry for entry in page if entry["type"] == "file"]
    dated = [entry for entry in files if any(fnmatch.fnmatch(entry["path"], pattern) for pattern in patterns)]
    unmatched = [p for p in patterns if patterns != WEIGHTS and not any(fnmatch.fnmatch(e["path"], p) for e in dated)]
    if not dated or unmatched:
        raise SystemExit(f"{repo}@{revision}: no file matches {', '.join(unmatched or patterns)}")
    date, commit = max((utc(entry["lastCommit"]["date"]), entry["lastCommit"]["id"]) for entry in dated)
    found = {
        "revision_date": date,
        "revision_source": f"{HUB}/{repo}/commit/{commit}",
        "hub_created": utc(info["createdAt"]),
        "hub_created_source": f"{HUB}/api/models/{repo}",
    }
    return found, [entry["path"] for entry in dated]


def main() -> int:
    problems = []
    for model in registry.load_all():
        if model.access != "open-weights":
            continue
        patterns = tuple(model.provenance.get("weight_files") or WEIGHTS)
        found, files = hub_dates(model.model_id, model.revision, patterns)
        print(f"{model.name}: weights {found['revision_date']}, created {found['hub_created']} ({', '.join(files)})")
        problems += [
            f"{model.name}: provenance.{key} is {model.provenance.get(key)!r}, the Hub says {value!r}"
            for key, value in found.items()
            if model.provenance.get(key) != value
        ]
        for component in model.components:
            if component.kind == "hf":
                other, files = hub_dates(component.source, component.revision, WEIGHTS)
                print(f"  + {component.source}: weights {other['revision_date']} ({', '.join(files)})")
                if other["revision_date"] > found["revision_date"]:
                    problems.append(f"{model.name}: {component.source} changed its weights after the model did")
    print("\n".join(problems) or "Every recorded Hub date matches the Hub.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
