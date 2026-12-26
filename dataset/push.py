"""Publish the dataset and the results repository's card to Hugging Face.

    uv run python -m dataset.push dataset --data-dir data --dry-run   # show what would change
    uv run python -m dataset.push dataset --data-dir data             # upload it
    uv run python -m dataset.push results                             # the results repository's card
    uv run python -m dataset.push results --withdraw                  # takedown: purge withdrawn videos

The token comes from HF_TOKEN or `hf auth login`. Each run reads the repository, compares every file
with what the repository should hold, and uploads only the difference in one commit, so a second
run changes nothing. It refuses:

- a data folder that does not match the rebuild manifest completely: every segment present and
  matching, as `twasr check-data` reports it, and nothing else;
- to create a repository that is not private, or to upload to one that is public and not gated;
- to replace or delete audio, unless --allow-audio-changes (a new dataset version) or --withdraw
  (a takedown, which also squashes the history and recreates the tags on the squashed commit, so
  nothing withdrawn stays downloadable).

A data commit is tagged twice: v<version>, the name to cite, and v<version>-<hash>, the revision of the
rebuild manifest it matches, which `twasr score` records. One version names one set of data, so new data
under a version that is already tagged is refused. The card is rendered from dataset/card/ with numbers
read from the data, the registry and the manifest at upload time. Given --manifest-dir of an earlier
version, the data is published under the superseded card: today's sources, rights, terms and version
history, below a notice naming the current version.
"""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from string import Template

from dataset.captions import NO_SHIFT
from dataset.manifest import MANIFEST_DIR
from dataset.registry import REGISTRY_PATH, Language, Registry, load_registry
from twasr.data import Revision, check_data, manifest_revision
from twasr.normalize import __version__ as normaliser_version

DATASET_REPO = "open-taiwan-speech/taiwan-asr-benchmark"
RESULTS_REPO = "open-taiwan-speech/taiwan-asr-benchmark-results"
GITHUB = "https://github.com/open-taiwan-speech/Taiwan-ASR-Benchmark"
CARD_DIR = Path(__file__).with_name("card")
PRECISION_PATH = CARD_DIR / "flag_precision.tsv"
REPO_TYPE = "dataset"


class PushError(RuntimeError):
    pass


@dataclass(frozen=True)
class File:
    """A file the repository should hold, with the two hashes the Hub may report for it."""

    path: str  # in the repository
    source: Path | bytes
    sha256: str  # what the Hub reports for a file it keeps in LFS or Xet
    git_oid: str  # the git blob id, what it reports for any other file

    @classmethod
    def of(cls, path: str, source: Path | bytes) -> "File":
        content = source.read_bytes() if isinstance(source, Path) else source
        git_oid = hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()
        return cls(path, source, hashlib.sha256(content).hexdigest(), git_oid)

    @property
    def size(self) -> int:
        return self.source.stat().st_size if isinstance(self.source, Path) else len(self.source)

    def matches(self, remote) -> bool:
        """Whether a RepoFile of the Hub holds this content."""
        return remote.lfs.sha256 == self.sha256 if remote.lfs else remote.blob_id == self.git_oid


@dataclass(frozen=True)
class Plan:
    upload: tuple[File, ...]  # new or changed
    delete: tuple[str, ...]  # managed paths the repository holds and should not
    unchanged: int
    replaced_audio: int  # audio paths the repository holds with other content

    @property
    def empty(self) -> bool:
        return not self.upload and not self.delete

    @property
    def audio_changes(self) -> int:
        return self.replaced_audio + sum(path.endswith(".flac") for path in self.delete)


def plan(files: Iterable[File], remote: Mapping, managed: Callable[[str], bool]) -> Plan:
    files = list(files)
    upload = tuple(f for f in files if f.path not in remote or not f.matches(remote[f.path]))
    wanted = {f.path for f in files}
    delete = tuple(sorted(path for path in remote if managed(path) and path not in wanted))
    replaced = sum(f.path.endswith(".flac") and f.path in remote for f in upload)
    return Plan(upload, delete, len(files) - len(upload), replaced)


# The dataset


def dataset_files(data: Path, manifest_dir: Path, registry: Registry, superseded_by: str | None = None) -> list[File]:
    """The card, the identity file and every metadata and audio file of the data folder.

    Refuses unless every segment of the rebuild manifest is present and matches, and nothing else is.
    An earlier version's data, superseded_by the current version, gets the superseded card.
    """
    check = check_data(data, manifest_dir)
    if check.problems:
        counts = ", ".join(f"{len(ids)} {outcome}" for outcome, ids in check.problems.items())
        raise PushError(f"{data} does not match the rebuild manifest ({counts}). Run `twasr check-data {data}`.")
    revision = manifest_revision(manifest_dir)
    records = {language: _records(data / language / "metadata.jsonl") for language in Language}
    identity = {
        "dataset_version": revision.version,
        "revision": revision.name,
        "rebuild_manifest_sha256": revision.sha256,
    }
    card = dataset_card(records, registry, revision, _ffmpeg(data))
    if superseded_by:
        card = superseded_card(card, revision.version, superseded_by)
    files = [
        File.of("README.md", card.encode("utf-8")),
        File.of("dataset.json", (json.dumps(identity, indent=2) + "\n").encode("utf-8")),
    ]
    for language, rows in records.items():
        files.append(File.of(f"{language}/metadata.jsonl", data / language / "metadata.jsonl"))
        files += [File.of(f"{language}/{row['file_name']}", data / language / row["file_name"]) for row in rows]
    return files


def push_dataset(
    api,
    repo: str,
    data: Path,
    *,
    dry_run: bool,
    allow_audio_changes: bool,
    withdraw: bool,
    manifest_dir: Path = MANIFEST_DIR,
) -> int:
    registry = load_registry(REGISTRY_PATH)
    revision, current = manifest_revision(manifest_dir), manifest_revision(MANIFEST_DIR)
    files = dataset_files(data, manifest_dir, registry, None if revision == current else current.version)
    return publish(
        api,
        repo,
        files,
        managed=managed_by_dataset,
        message=f"Data of rebuild manifest {revision.name}",
        tags=(f"v{revision.version}", revision.name),
        tag_message=f"Dataset version {revision.version}, rebuild manifest {revision.name}, sha256 {revision.sha256}",
        dry_run=dry_run,
        allow_audio_changes=allow_audio_changes,
        withdraw=withdraw,
    )


def managed_by_dataset(path: str) -> bool:
    """The dataset repository's files the tool owns besides the card and dataset.json: the language folders."""
    return path.split("/")[0] in set(Language)


def publish(
    api,
    repo: str,
    files: list[File],
    *,
    managed: Callable[[str], bool],
    message: str,
    tags: tuple[str, ...],
    tag_message: str | None,
    dry_run: bool,
    allow_audio_changes: bool,
    withdraw: bool,
) -> int:
    from huggingface_hub import CommitOperationAdd, CommitOperationDelete

    info = _repository(api, repo, dry_run)
    remote = _remote_files(api, repo) if info else {}
    existing = {ref.name for ref in api.list_repo_refs(repo, repo_type=REPO_TYPE).tags} if info else set()
    todo = plan(files, remote, managed)
    _describe(repo, todo)
    if todo.audio_changes and not (allow_audio_changes or withdraw):
        raise PushError(
            f"this would replace or delete {todo.audio_changes} audio files. Audio changes only with a new dataset"
            " version (--allow-audio-changes) or a takedown (--withdraw)."
        )
    published = sorted(existing & set(tags))
    if published and len(published) < len(tags):
        raise PushError(
            f"{', '.join(published)} already names other data than {', '.join(sorted(set(tags) - existing))}."
            " New data needs a new dataset version: bump version in dataset/sources.yaml and"
            " dataset_version in dataset/rebuild_manifest/params.json."
        )
    if todo.audio_changes and published and not withdraw:
        raise PushError(f"{published[0]} is published with other audio; a change of audio needs a new dataset version")
    if dry_run:
        print("Dry run: nothing uploaded.")
        if withdraw:
            print(f"Would squash the history and delete the tags {sorted(existing)}.")
        for tag in tags:
            if withdraw or tag not in existing:
                print(f"Would tag {tag}.")
        return 0

    head = info.sha
    if not todo.empty:
        operations = [CommitOperationAdd(f.path, f.source) for f in todo.upload]
        operations += [CommitOperationDelete(path) for path in todo.delete]
        commit = api.create_commit(
            repo, operations, commit_message=message, repo_type=REPO_TYPE, parent_commit=info.sha
        )
        head = commit.oid
        print(f"Committed {head}.")
    if withdraw:  # every tag points into the history the squash drops, so each is deleted and the new ones made
        api.super_squash_history(repo, repo_type=REPO_TYPE, commit_message=f"{message} (history squashed)")
        for old in sorted(existing):
            api.delete_tag(repo, tag=old, repo_type=REPO_TYPE)
            print(f"Deleted tag {old}.")
        existing = set()
        head = api.dataset_info(repo).sha
    for tag in tags:
        if tag not in existing:
            api.create_tag(repo, tag=tag, tag_message=tag_message, revision=head, repo_type=REPO_TYPE)
            print(f"Tagged {head} as {tag}.")
    left = plan(files, _remote_files(api, repo), managed)
    if not left.empty:
        raise PushError(f"after the upload, {len(left.upload)} files still differ and {len(left.delete)} remain")
    print(f"{repo} holds every file ({len(files)}), each with the content uploaded.")
    if withdraw:
        _report_refs(api, repo)
    return 0


def _repository(api, repo: str, dry_run: bool):
    from huggingface_hub.errors import RepositoryNotFoundError

    try:
        info = api.dataset_info(repo)
    except RepositoryNotFoundError:
        if dry_run:
            print(f"{repo} does not exist; it would be created private.")
            return None
        api.create_repo(repo, repo_type=REPO_TYPE, private=True)
        print(f"Created {repo}, private.")
        info = api.dataset_info(repo)
    if not info.private and not info.gated:
        raise PushError(f"{repo} is public and not gated, so anyone could download it. Enable gating first.")
    print(f"{repo}: {'private' if info.private else 'public'}, gated {info.gated or 'no'}, head {info.sha}")
    return info


def _remote_files(api, repo: str) -> dict:
    from huggingface_hub.hf_api import RepoFile

    tree = api.list_repo_tree(repo, recursive=True, repo_type=REPO_TYPE)
    return {item.path: item for item in tree if isinstance(item, RepoFile)}


def _describe(repo: str, todo: Plan) -> None:
    kinds = Counter("audio" if f.path.endswith(".flac") else f.path for f in todo.upload)
    size = sum(f.size for f in todo.upload) / 1e6
    print(f"{todo.unchanged} unchanged, {len(todo.upload)} to upload ({size:.1f} MB), {len(todo.delete)} to delete")
    for kind, count in sorted(kinds.items()):
        print(f"  upload {kind}: {count}")
    deleted = Counter("audio" if path.endswith(".flac") else path for path in todo.delete)
    for kind, count in sorted(deleted.items()):
        print(f"  delete {kind}: {count}")
    if todo.replaced_audio:
        print(f"  of the audio uploads, {todo.replaced_audio} replace files {repo} already holds")


def _report_refs(api, repo: str) -> None:
    refs = api.list_repo_refs(repo, repo_type=REPO_TYPE, include_pull_requests=True)
    others = [ref.ref for ref in (*refs.branches, *refs.converts, *refs.pull_requests) if ref.name != "main"]
    if others:
        print(f"Check by hand that these refs hold nothing withdrawn, or delete them: {others}")


def _records(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [{**row, "file_name": row.get("file_name") or f"audio/{row['id']}.flac"} for row in rows]


# The results repository


def push_results(api, repo: str, *, dry_run: bool, withdraw: bool) -> int:
    registry = load_registry(REGISTRY_PATH)
    revision = manifest_revision(MANIFEST_DIR)
    files = [File.of("README.md", results_card(registry, revision).encode("utf-8"))]
    stale: set[str] = set()
    if withdraw:
        files, stale = withdrawn_results(api, repo, registry, files)
    return publish(
        api,
        repo,
        files,
        managed=lambda path: path in stale,
        message="Withdraw " + ", ".join(s.video_id for s in registry.withdrawn) if withdraw else "Results card",
        tags=(),
        tag_message=None,
        dry_run=dry_run,
        allow_audio_changes=False,
        withdraw=withdraw,
    )


def withdrawn_results(api, repo: str, registry: Registry, files: list[File]) -> tuple[list[File], set[str]]:
    """Every per-utterance file of the results repository without the lines of withdrawn videos, and the
    summaries of the runs that change, which go stale and must be scored again."""
    withdrawn = {source.video_id for source in registry.withdrawn}
    if not withdrawn:
        raise PushError("no source in sources.yaml carries withdrawn: <date>; mark the takedown there first")
    remote = _remote_files(api, repo)
    changed_runs: set[str] = set()
    for path in sorted(remote):
        if not path.endswith(("predictions.jsonl", ".private.jsonl")):
            continue
        lines = Path(api.hf_hub_download(repo, path, repo_type=REPO_TYPE)).read_bytes().splitlines(keepends=True)
        kept = [line for line in lines if not line.strip() or video_of(json.loads(line)["id"]) not in withdrawn]
        if len(kept) < len(lines):
            files.append(File.of(path, b"".join(kept)))
            changed_runs.add(_run_folder(path))
    stale = {path for path in remote if path.endswith("summary.public.json") and _run_folder(path) in changed_runs}
    return files, stale


def video_of(segment_id: str) -> str:
    """A segment id is <video_id>_<start ms>_<end ms>, and a video id may hold underscores."""
    return segment_id.rsplit("_", 2)[0]


def _run_folder(path: str) -> str:
    return "/".join(path.split("/")[:2])  # <model>/<dataset revision>


# The cards


def dataset_card(records: Mapping[str, list[dict]], registry: Registry, revision: Revision, ffmpeg: str) -> str:
    return _render(CARD_DIR / "dataset.md", card_values(records, registry, revision) | {"ffmpeg": ffmpeg})


SUPERSEDED_NOTICE = {
    "中文": (
        "**這是 {version} 版，已由 {current} 版取代。** 保留這一版只是為了讓用它算出的分數可以重現；"
        "新的評測請用最新版（`main` 或 tag `v{current}`）。這份資料卡只留來源、權利、取用條款與版本紀錄，"
        "其餘說明見最新版的資料卡。"
    ),
    "English": (
        "**This is version {version}, superseded by version {current}.** It is kept only so that scores computed"
        " on it can be reproduced; for a new evaluation use the current version (`main` or the tag `v{current}`)."
        " This card keeps only the sources, rights, terms of access and version history; the current card"
        " describes the rest."
    ),
}
SUPERSEDED_KEEPS = {
    "中文": ("來源與權利", "權利人聯絡", "取用條款", "發布者", "來源影片", "版本"),
    "English": (
        "Source and rights",
        "Rights holder contact",
        "Terms of access",
        "Publisher",
        "Source videos",
        "Versions",
    ),
}


def superseded_card(card: str, version: str, current: str) -> str:
    """An earlier version's card: its front matter and the sections that hold for every version, under a notice.

    The sections kept are worded as today's card words them, with that version's numbers.
    """
    head, *sections = re.split(r"(?m)^(?=##+ )", card)
    kept, language = [head], None
    for section in sections:
        heading, body = section.split("\n", 1)
        level, title = heading.split(" ", 1)
        if level == "##":
            language = title
            kept.append(f"{heading}\n\n{SUPERSEDED_NOTICE[title].format(version=version, current=current)}\n{body}")
        elif title in SUPERSEDED_KEEPS[language]:
            kept.append(section)
    titles = {section.split("\n", 1)[0].split(" ", 1)[1] for section in kept[1:]}
    if missing := {t for keeps in SUPERSEDED_KEEPS.values() for t in keeps} - titles:
        raise PushError(f"the card has no section {', '.join(sorted(missing))}; update SUPERSEDED_KEEPS")
    return "".join(kept)


def results_card(registry: Registry, revision: Revision) -> str:
    values = {"revision": revision.name, "dataset_repo": DATASET_REPO, "results_repo": RESULTS_REPO, "github": GITHUB}
    values |= _size(MANIFEST_DIR) | {"dataset_version": revision.version}
    values |= {f"withdrawn_{lang}": _withdrawn(registry, lang) for lang in ("en", "zh")}
    return _render(CARD_DIR / "results.md", values)


def _ffmpeg(data: Path) -> str:
    """The ffmpeg version that encoded the audio, from the build report; a rebuild with it writes the same bytes."""
    report = data / "build_report.json"
    line = json.loads(report.read_text(encoding="utf-8"))["tools"]["ffmpeg"] if report.exists() else ""
    return line.split()[2] if line.startswith("ffmpeg version ") else "version not recorded"


def card_values(records: Mapping[str, list[dict]], registry: Registry, revision: Revision) -> dict[str, str]:
    every = [row for rows in records.values() for row in rows]
    excluded = [row for row in every if not row["scored"]]
    precision = flag_precision(excluded, PRECISION_PATH)
    footprints = [row for row in every if row["programme"] == "Sustainable Footprints"]
    values = {
        "revision": revision.name,
        "revision_sha256": revision.sha256,
        "dataset_version": revision.version,
        "version_tag": f"v{revision.version}",
        "normaliser_version": normaliser_version,
        "dataset_repo": DATASET_REPO,
        "github": GITHUB,
        "clips": f"{len(every):,}",
        "hours": f"{_hours(every):.2f}",
        "videos": str(len({row["source_video_id"] for row in every})),
        "scored": f"{sum(row['scored'] for row in every):,}",
        "scored_hours": f"{_hours([row for row in every if row['scored']]):.2f}",
        "excluded": str(len(excluded)),
        "excluded_auto": str(sum(row["review"] == "auto" for row in excluded)),
        "excluded_owner": str(sum(row["review"] == "manual" for row in excluded)),
        "footprints_clips": str(len(footprints)),
        "footprints_scored": str(sum(row["scored"] for row in footprints)),
        **precision.values,
    }
    for lang in ("en", "zh"):
        values[f"languages_{lang}"] = _languages_table(records, lang)
        values[f"programmes_{lang}"] = _programmes_table(every, registry, lang)
        values[f"exclusions_{lang}"] = _exclusions_table(records, lang)
        values[f"precision_{lang}"] = precision.table(lang)
        values[f"withdrawn_{lang}"] = _withdrawn(registry, lang)
        values[f"timing_{lang}"] = _timing_corrections(registry, lang)
        values[f"sources_{lang}"] = _sources_table(every, registry, lang)
        values[f"rights_notes_{lang}"] = _rights_notes(registry, lang)
    return values


def _size(manifest_dir: Path) -> dict[str, str]:
    """Clips and hours of the rebuild manifest, for the access form the results card shares."""
    rows = [json.loads(line) for line in (manifest_dir / "segments.jsonl").read_text(encoding="utf-8").splitlines()]
    return {"clips": f"{len(rows):,}", "hours": f"{sum(r['end'] - r['start'] for r in rows) / 3600:.2f}"}


def _render(template: Path, values: Mapping[str, str]) -> str:
    try:
        gating = Template((CARD_DIR / "gating.yaml").read_text(encoding="utf-8").rstrip("\n")).substitute(values)
        return Template(template.read_text(encoding="utf-8")).substitute(values, gating=gating)
    except KeyError as e:
        raise PushError(f"{template.name} or gating.yaml names ${e.args[0]}, which nothing computes") from None


def _hours(rows: list[dict]) -> float:
    return sum(row["duration"] for row in rows) / 3600


LANGUAGE_NAMES = {
    "nan-TW": ("Taiwanese Hokkien (Taigi)", "台語"),
    "hak-TW": ("Hakka", "客語"),
    "zh-TW": ("Taiwan Mandarin", "臺灣華語"),
    "en": ("English", "英語"),
    "ja": ("Japanese", "日語"),
    "ko": ("Korean", "韓語"),
    "und": ("unidentified", "無法辨認"),
}
REFERENCE_TYPES = {"verbatim": ("verbatim", "逐字"), "mandarin_rendering": ("Mandarin rendering", "華語轉寫")}
METRICS = {"en": "WER"}
FLAGS = {
    "markup": ("text nobody said, such as caption residue", "參考答案含有沒人說出的文字，例如字幕殘留"),
    "repeated_cue": ("a caption cue repeated word for word", "字幕重複出現同一句"),
    "language_mismatch": ("speech in another language", "說的不是節目的語言"),
    "reference_mismatch": ("the reference does not follow the speech", "參考答案與語音對不上"),
    "boundary_mismatch": ("words cross the cut", "字詞跨過切點"),
}
DECIDED_BY = {"auto": ("automatic check", "自動檢查"), "manual": ("maintainer", "維護者")}


def _name(table: Mapping[str, tuple[str, str]], key: str, lang: str) -> str:
    return table[key][lang == "zh"]


def _table(headers: list[str], rows: Iterable[Iterable[object]], right_from: int) -> str:
    align = ["---" if i < right_from else "---:" for i in range(len(headers))]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(align) + " |"]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def _languages_table(records: Mapping[str, list[dict]], lang: str) -> str:
    headers = {
        "en": [
            "Config",
            "Language",
            "Reference",
            "Metric",
            "Episodes",
            "Clips",
            "Hours",
            "Scored clips",
            "Scored hours",
        ],
        "zh": ["Config", "語言", "參考答案", "指標", "集數", "片段", "時數", "計分片段", "計分時數"],
    }[lang]
    rows = []
    for language, items in records.items():
        if not items:
            continue
        scored = [row for row in items if row["scored"]]
        rows.append(
            [
                f"`{language}`",
                _name(LANGUAGE_NAMES, language, lang),
                _name(REFERENCE_TYPES, items[0]["reference_type"], lang),
                METRICS.get(language, "CER"),
                len({row["source_video_id"] for row in items}),
                f"{len(items):,}",
                f"{_hours(items):.2f}",
                f"{len(scored):,}",
                f"{_hours(scored):.2f}",
            ]
        )
    return _table(headers, rows, right_from=4)


def _programmes_table(rows: list[dict], registry: Registry, lang: str) -> str:
    """Programmes with their rights holders, which come from sources.yaml, the one home of rights information."""
    sources = {source.video_id: source for source in registry.sources}
    groups: dict[tuple[str, str, str, str], list[dict]] = defaultdict(list)
    for row in rows:
        source = sources[row["source_video_id"]]
        groups[source.programme, source.channel, source.language, source.rights_holder].append(row)
    headers = {
        "en": ["Programme", "Channel", "Config", "Rights holder", "Episodes", "Clips", "Scored"],
        "zh": ["節目", "頻道", "Config", "權利人", "集數", "片段", "計分"],
    }[lang]
    order = list(Language)
    table = [
        [programme, channel, f"`{language}`", holder, len({r["source_video_id"] for r in items}), len(items)]
        + [sum(r["scored"] for r in items)]
        for (programme, channel, language, holder), items in sorted(groups.items(), key=lambda g: order.index(g[0][2]))
    ]
    return _table(headers, table, right_from=4)


def _exclusions_table(records: Mapping[str, list[dict]], lang: str) -> str:
    counts: Counter = Counter()
    for language, rows in records.items():
        for row in rows:
            if not row["scored"]:
                counts[row["flag"], row["spoken_language"], row["review"], language] += 1
    headers = {
        "en": ["Flag", "Meaning", "Language heard", "Decided by", *[f"`{lang}`" for lang in Language], "Total"],
        "zh": ["標記", "意思", "實際語言", "判定", *[f"`{lang}`" for lang in Language], "合計"],
    }[lang]
    keys = sorted({key[:3] for key in counts}, key=lambda k: (k[0], k[1] or "", k[2]))
    rows = []
    for flag, spoken, review in keys:
        per_language = [counts[flag, spoken, review, language] for language in Language]
        rows.append(
            [
                f"`{flag}`",
                _name(FLAGS, flag, lang),
                _name(LANGUAGE_NAMES, spoken, lang) if spoken else "",
                _name(DECIDED_BY, review, lang),
                *(count or "" for count in per_language),
                sum(per_language),
            ]
        )
    totals = [sum(not row["scored"] for row in records[language]) for language in Language]
    rows.append(["**" + ("Total" if lang == "en" else "合計") + "**", "", "", "", *totals, sum(totals)])
    return _table(headers, rows, right_from=4)


def _sources_table(rows: list[dict], registry: Registry, lang: str) -> str:
    """Every source video with its link, from sources.yaml, and the clips cut from it."""
    clips = Counter(row["source_video_id"] for row in rows)
    headers = {
        "en": ["Programme", "Episode", "Published", "Config", "Source video", "Clips"],
        "zh": ["節目", "集數", "上架日期", "Config", "來源影片", "片段"],
    }[lang]
    order = list(Language)
    sources = sorted(registry.sources, key=lambda s: (order.index(s.language), s.programme, s.publish_date))
    table = [
        [s.programme, s.episode or "", s.publish_date.isoformat(), f"`{s.language}`", s.url, clips[s.video_id]]
        for s in sources
        if clips[s.video_id]
    ]
    return _table(headers, table, right_from=5)


def _rights_notes(registry: Registry, lang: str) -> str:
    """The rights notes of sources.yaml, once per note, with the programmes they apply to."""
    programmes: dict[str, list[str]] = defaultdict(list)
    for s in registry.sources:
        if s.rights_note and s.programme not in programmes[s.rights_note]:
            programmes[s.rights_note].append(s.programme)
    label = {"en": "Note in `sources.yaml` on {}: {}", "zh": "`sources.yaml` 對{}的註記：{}"}[lang]
    joiner = {"en": " and ", "zh": "、"}[lang]
    return "\n\n".join(label.format(joiner.join(names), note) for note, names in programmes.items())


def _timing_corrections(registry: Registry, lang: str) -> str:
    """The caption timing corrections sources.yaml applies, one line per video."""
    line = {
        "en": "- {programme} `{video}` (`{language}`): {offset:+d} ms{drift}",
        "zh": "- {programme} `{video}`（`{language}`）：{offset:+d} ms{drift}",
    }[lang]
    drift = {"en": ", {:+d} ms per minute", "zh": "，每分鐘 {:+d} ms"}[lang]
    lines = [
        line.format(
            programme=s.programme,
            video=s.video_id,
            language=s.language,
            offset=s.caption_timing.offset_ms,
            drift=drift.format(s.caption_timing.drift_ms_per_min) if s.caption_timing.drift_ms_per_min else "",
        )
        for s in registry.sources
        if s.caption_timing != NO_SHIFT
    ]
    return "\n".join(lines) or ("None." if lang == "en" else "沒有。")


def _withdrawn(registry: Registry, lang: str) -> str:
    if not registry.withdrawn:
        return "None so far." if lang == "en" else "目前沒有。"
    label = "withdrawn" if lang == "en" else "撤下"
    return "\n".join(f"- {s.programme} `{s.video_id}`, {label} {s.withdrawn.isoformat()}" for s in registry.withdrawn)


@dataclass(frozen=True)
class PrecisionRow:
    flags: frozenset[str]
    language: str  # a config, or * for every config
    spoken: frozenset[str] | None  # languages heard, or None for any
    flagged: int  # flags of this kind when they were read
    read: int
    real: int
    false_alarm: int
    unclear: int
    label_en: str
    label_zh: str

    def selects(self, row: dict) -> bool:
        return (
            row["flag"] in self.flags
            and self.language in ("*", row["language"])
            and (self.spoken is None or row["spoken_language"] in self.spoken)
        )


@dataclass(frozen=True)
class Precision:
    rows: tuple[PrecisionRow, ...]
    now: tuple[int, ...]  # automatic flags of each row in the data
    values: dict[str, str]

    def table(self, lang: str) -> str:
        headers = {
            "en": [
                "Flags",
                "Config",
                "Flagged when read",
                "Read",
                "Real problem",
                "False alarm",
                "Unclear",
                "Flagged now",
            ],
            "zh": ["標記", "Config", "檢查時標記數", "檢查數", "確有問題", "誤判", "無法判斷", "本版標記數"],
        }[lang]
        body = [
            [r.label_en if lang == "en" else r.label_zh, "all" if r.language == "*" else f"`{r.language}`"]
            + [r.flagged, r.read, r.real, r.false_alarm, r.unclear, now]
            for r, now in zip(self.rows, self.now, strict=True)
        ]
        return _table(headers, body, right_from=2)


def flag_precision(excluded: list[dict], path: Path) -> Precision:
    """The measured precision of the automatic flags, and how many flags of each kind the data carries.

    The readings in flag_precision.tsv were made on the flags of their time. Since then the owner has
    taken some flags over by hand and re-cut videos were flagged again, so the counts may differ; each
    row's measured rate is applied to the flags the data has now. An automatic flag that no row
    covers has never been read, and is refused.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    rows = tuple(_precision_row(line) for line in lines[1:] if line.strip())
    auto = [row for row in excluded if row["review"] == "auto"]
    if uncovered := sum(not any(r.selects(row) for r in rows) for row in auto):
        raise PushError(f"{uncovered} automatic flags fall in no row of {path.name}; read a sample of them first")
    now = tuple(sum(r.selects(row) for row in auto) for r in rows)
    false_alarms = sum(n * r.false_alarm / r.read for r, n in zip(rows, now, strict=True))
    taigi = next(r for r in rows if r.language == "nan-TW" and r.flags == {"language_mismatch"})
    values = {
        "false_alarms": str(round(false_alarms)),
        "false_alarm_share": f"{false_alarms / len(auto):.0%}",
        "taigi_rule_real": str(taigi.real),
        "taigi_rule_read": str(taigi.read),
        "taigi_rule_share": f"{taigi.real / taigi.read:.0%}",
    }
    return Precision(rows, now, values)


def _precision_row(line: str) -> PrecisionRow:
    flags, language, spoken, flagged, read, real, false_alarm, unclear, label_en, label_zh = line.split("\t")
    return PrecisionRow(
        frozenset(flags.split(",")),
        language,
        None if spoken == "*" else frozenset(spoken.split(",")),
        *map(int, (flagged, read, real, false_alarm, unclear)),
        label_en,
        label_zh,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dataset.push", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    data = commands.add_parser("dataset", help="the data, its card and its revision tag")
    data.add_argument("--data-dir", type=Path, default=Path("data"))
    data.add_argument("--repo", default=DATASET_REPO)
    data.add_argument("--allow-audio-changes", action="store_true", help="a new dataset version changes audio")
    data.add_argument(
        "--manifest-dir",
        type=Path,
        default=MANIFEST_DIR,
        help="an earlier version's rebuild manifest, to publish that version under the superseded card",
    )
    data.add_argument("--withdraw", action="store_true", help="a takedown: also squash history and delete old tags")
    results = commands.add_parser("results", help="the results repository's card")
    results.add_argument("--repo", default=RESULTS_REPO)
    results.add_argument(
        "--withdraw", action="store_true", help="remove every line of a withdrawn video, then squash history"
    )
    for command in (data, results):
        command.add_argument("--dry-run", action="store_true", help="show what would change and upload nothing")
    args = parser.parse_args(argv)

    from huggingface_hub import HfApi

    api = HfApi()
    try:
        if args.command == "dataset":
            return push_dataset(
                api,
                args.repo,
                args.data_dir,
                dry_run=args.dry_run,
                allow_audio_changes=args.allow_audio_changes,
                withdraw=args.withdraw,
                manifest_dir=args.manifest_dir,
            )
        return push_results(api, args.repo, dry_run=args.dry_run, withdraw=args.withdraw)
    except PushError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
