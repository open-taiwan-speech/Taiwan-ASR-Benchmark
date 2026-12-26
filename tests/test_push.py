"""dataset.push against an in-memory Hub: what reaches the repository, what is refused, and the card."""

import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace

import httpx2
import pytest
from huggingface_hub import CommitOperationAdd, CommitOperationDelete
from huggingface_hub.errors import RepositoryNotFoundError
from huggingface_hub.hf_api import GitRefInfo, RepoFile
from test_data import flac, write_data

from dataset import push
from dataset.manifest import MANIFEST_DIR
from dataset.registry import load_registry
from twasr.data import manifest_revision

REPO = "org/bench"


class FakeHub:
    """The part of HfApi that dataset.push calls. FLAC files are kept in LFS, the rest as git blobs."""

    def __init__(self, tmp: Path, *, exists: bool = False, private: bool = True, gated: bool | str = False):
        self.tmp = tmp
        self.exists, self.private, self.gated = exists, private, gated
        self.files: dict[str, bytes] = {}
        self.commits: list[str] = ["initial"] if exists else []
        self.tags: dict[str, str] = {}
        self.squashed = 0

    def dataset_info(self, repo):
        if not self.exists:
            request = httpx2.Request("GET", f"https://huggingface.co/api/datasets/{repo}")
            raise RepositoryNotFoundError("not found", response=httpx2.Response(404, request=request))
        return SimpleNamespace(private=self.private, gated=self.gated, sha=self.commits[-1])

    def create_repo(self, repo, *, repo_type, private):
        assert repo_type == "dataset"
        self.exists, self.private, self.commits = True, private, ["initial"]

    def list_repo_tree(self, repo, *, recursive, repo_type):
        for path, content in self.files.items():
            oid = hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()
            lfs = {"size": len(content), "oid": hashlib.sha256(content).hexdigest(), "pointerSize": 128}
            yield RepoFile(path=path, size=len(content), oid=oid, lfs=lfs if path.endswith(".flac") else None)

    def list_repo_refs(self, repo, *, repo_type, include_pull_requests=False):
        tags = [GitRefInfo(name, f"refs/tags/{name}", sha) for name, sha in self.tags.items()]
        main = [GitRefInfo("main", "refs/heads/main", self.commits[-1])]
        pulls = [] if include_pull_requests else None
        return SimpleNamespace(tags=tags, branches=main, converts=[], pull_requests=pulls)

    def create_commit(self, repo, operations, *, commit_message, repo_type, parent_commit):
        assert parent_commit == self.commits[-1]
        for op in operations:
            if isinstance(op, CommitOperationAdd):
                source = op.path_or_fileobj
                self.files[op.path_in_repo] = source if isinstance(source, bytes) else Path(source).read_bytes()
            else:
                assert isinstance(op, CommitOperationDelete)
                del self.files[op.path_in_repo]
        self.commits.append(f"commit{len(self.commits)}")
        return SimpleNamespace(oid=self.commits[-1])

    def create_tag(self, repo, *, tag, tag_message, revision, repo_type):
        assert tag not in self.tags
        self.tags[tag] = revision

    def delete_tag(self, repo, *, tag, repo_type):
        del self.tags[tag]

    def super_squash_history(self, repo, *, repo_type, commit_message):
        self.squashed += 1
        self.commits.append(f"squashed{self.squashed}")

    def hf_hub_download(self, repo, filename, *, repo_type):
        path = self.tmp / "downloads" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.files[filename])
        return str(path)


def files(audio: bytes = b"fLaC one", metadata: bytes = b'{"id": "a"}\n') -> list[push.File]:
    return [
        push.File.of("README.md", b"card"),
        push.File.of("zh-TW/metadata.jsonl", metadata),
        push.File.of("zh-TW/audio/a.flac", audio),
    ]


def publish(hub: FakeHub, wanted: list[push.File], tags: tuple[str, ...] = ("v1", "v1-aaaa"), **flags) -> int:
    options = {"dry_run": False, "allow_audio_changes": False, "withdraw": False} | flags
    managed = push.managed_by_dataset
    return push.publish(hub, REPO, wanted, managed=managed, message="m", tags=tags, tag_message="t", **options)


def test_first_push_creates_a_private_repository_and_a_second_push_changes_nothing(tmp_path, capsys):
    hub = FakeHub(tmp_path)
    assert publish(hub, files()) == 0
    assert hub.private and set(hub.files) == {"README.md", "zh-TW/metadata.jsonl", "zh-TW/audio/a.flac"}
    assert hub.tags == {"v1": "commit1", "v1-aaaa": "commit1"}
    assert publish(hub, files()) == 0
    assert hub.commits == ["initial", "commit1"] and hub.tags == {"v1": "commit1", "v1-aaaa": "commit1"}
    assert "3 unchanged, 0 to upload" in capsys.readouterr().out


def test_dry_run_uploads_nothing_and_creates_nothing(tmp_path, capsys):
    hub = FakeHub(tmp_path)
    assert publish(hub, files(), dry_run=True) == 0
    assert not hub.exists and not hub.files
    out = capsys.readouterr().out
    assert "would be created private" in out and "Would tag v1.\n" in out and "Would tag v1-aaaa." in out


def test_a_review_change_is_a_new_version_that_uploads_metadata_only(tmp_path, capsys):
    hub = FakeHub(tmp_path)
    publish(hub, files())
    changed = files(metadata=b'{"id": "a", "scored": false}\n')
    with pytest.raises(push.PushError, match="v1 already names other data than v1-bbbb"):
        publish(hub, changed, tags=("v1", "v1-bbbb"))
    assert hub.commits == ["initial", "commit1"]
    capsys.readouterr()
    assert publish(hub, changed, tags=("v2", "v2-bbbb")) == 0
    out = capsys.readouterr().out
    assert "1 to upload" in out and "upload zh-TW/metadata.jsonl: 1" in out and "audio" not in out
    assert hub.tags == {"v1": "commit1", "v1-aaaa": "commit1", "v2": "commit2", "v2-bbbb": "commit2"}


def test_audio_is_replaced_only_for_a_new_dataset_version(tmp_path):
    hub = FakeHub(tmp_path)
    publish(hub, files())
    with pytest.raises(push.PushError, match="replace or delete 1 audio"):
        publish(hub, files(audio=b"fLaC other"))
    with pytest.raises(push.PushError, match="published with other audio"):
        publish(hub, files(audio=b"fLaC other"), allow_audio_changes=True)
    assert hub.files["zh-TW/audio/a.flac"] == b"fLaC one"
    assert publish(hub, files(audio=b"fLaC other"), tags=("v2", "v2-cccc"), allow_audio_changes=True) == 0
    assert hub.files["zh-TW/audio/a.flac"] == b"fLaC other"


def test_refuses_a_public_repository_that_is_not_gated(tmp_path):
    hub = FakeHub(tmp_path, exists=True, private=False, gated=False)
    with pytest.raises(push.PushError, match="public and not gated"):
        publish(hub, files())
    assert not hub.files
    assert publish(FakeHub(tmp_path, exists=True, private=False, gated="auto"), files()) == 0


def test_withdraw_deletes_the_audio_squashes_history_and_drops_older_tags(tmp_path, capsys):
    hub = FakeHub(tmp_path)
    publish(hub, files())
    hub.files["notes.txt"] = b"not managed"
    smaller = [f for f in files() if not f.path.endswith(".flac")]
    with pytest.raises(push.PushError, match="replace or delete 1 audio"):
        publish(hub, smaller, tags=("v2", "v2-dddd"))
    assert publish(hub, smaller, tags=("v2", "v2-dddd"), withdraw=True) == 0
    assert set(hub.files) == {"README.md", "zh-TW/metadata.jsonl", "notes.txt"}
    assert hub.squashed == 1
    assert hub.tags == {"v2": "squashed1", "v2-dddd": "squashed1"}
    out = capsys.readouterr().out
    assert "Deleted tag v1.\n" in out and "Deleted tag v1-aaaa." in out


def test_withdraw_moves_the_tags_of_the_version_it_publishes_onto_the_squashed_commit(tmp_path):
    hub = FakeHub(tmp_path)
    publish(hub, files())
    publish(hub, files(audio=b"fLaC two"), tags=("v2", "v2-dddd"), allow_audio_changes=True)
    assert publish(hub, files(), withdraw=True) == 0  # v1 again, its tags still on the old history
    assert hub.tags == {"v1": "squashed1", "v1-aaaa": "squashed1"}


def test_results_withdraw_removes_every_line_of_a_withdrawn_video_and_its_stale_summaries(tmp_path, monkeypatch):
    registry = tmp_path / "sources.yaml"
    record = "  - video_id: E_cGvcUsyaI\n"
    text = Path(push.REGISTRY_PATH).read_text(encoding="utf-8")
    registry.write_text(text.replace(record, record + "    withdrawn: 2027-01-02\n"), encoding="utf-8")
    monkeypatch.setattr(push, "REGISTRY_PATH", registry)
    hub = FakeHub(tmp_path, exists=True)
    lines = [{"id": "E_cGvcUsyaI_0000000_0005000", "text": "x"}, {"id": "KXJFMTp-bZA_0000000_0005000", "text": "y"}]
    run = "whisper/v0.2.0-a1f2a846"
    hub.files = {
        f"{run}/predictions.jsonl": "".join(json.dumps(line) + "\n" for line in lines).encode(),
        f"{run}/summary.public.json": b"{}",
        f"{run}/run.json": b"{}",
        "other/v0.2.0-a1f2a846/predictions.jsonl": json.dumps(lines[1]).encode() + b"\n",
        "other/v0.2.0-a1f2a846/summary.public.json": b"{}",
    }
    assert push.push_results(hub, REPO, dry_run=False, withdraw=True) == 0
    kept = [json.loads(line)["id"] for line in hub.files[f"{run}/predictions.jsonl"].splitlines()]
    assert kept == ["KXJFMTp-bZA_0000000_0005000"]
    assert f"{run}/summary.public.json" not in hub.files and f"{run}/run.json" in hub.files
    assert "other/v0.2.0-a1f2a846/summary.public.json" in hub.files
    assert hub.squashed == 1 and "E_cGvcUsyaI" in hub.files["README.md"].decode()


def test_results_withdraw_needs_a_takedown_recorded_in_sources_yaml(tmp_path):
    with pytest.raises(push.PushError, match="withdrawn: <date>"):
        push.push_results(FakeHub(tmp_path, exists=True), REPO, dry_run=True, withdraw=True)


def test_a_video_id_with_underscores_is_read_from_a_segment_id():
    assert push.video_of("E_cGvcUsyaI_0012345_0023456") == "E_cGvcUsyaI"


def manifest_records() -> dict[str, list[dict]]:
    """Records shaped like metadata.jsonl, from the committed manifest and registry, without reference text."""
    sources = {source.video_id: source for source in load_registry().sources}
    records: dict[str, list[dict]] = {}
    for line in (MANIFEST_DIR / "segments.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        source = sources[row["video_id"]]
        record = row | {"source_video_id": row["video_id"], "programme": source.programme}
        records.setdefault(row["language"], []).append(record | {"duration": row["end"] - row["start"]})
    return records


def test_the_committed_card_renders_from_the_committed_manifest_with_no_placeholder_left():
    card = push.dataset_card(manifest_records(), load_registry(), manifest_revision(MANIFEST_DIR), "4.4.2")
    assert "$" not in card
    assert card.count(manifest_revision(MANIFEST_DIR).name) >= 4
    head = card.split("---\n")[1]
    assert "license: other" in head and "license_name: taiwan-asr-benchmark-terms" in head
    assert "extra_gated_fields:" in head
    clips = sum(len(rows) for rows in manifest_records().values())
    assert f"{clips:,} clips" in head and f"{clips:,} 個片段" in head  # the access prompt states the size
    assert all(source.url in card for source in load_registry().sources)  # every source video is linked
    results = push.results_card(load_registry(), manifest_revision(MANIFEST_DIR))
    assert "$" not in results and "viewer: false" in results and "extra_gated_fields:" in results


def test_the_card_links_only_public_places_and_headings_it_has():
    card = push.dataset_card(manifest_records(), load_registry(), manifest_revision(MANIFEST_DIR), "4.4.2")
    assert {"terms-of-access", "caption-timing", "source-videos"} <= links_only_public_places_and_its_headings(card)


def links_only_public_places_and_its_headings(card: str) -> set[str]:
    """The card's in-page anchors, after checking each names a heading and each URL a public place."""
    headings = {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^#+ (.+)$", card, re.M)}
    anchors = {a or b for a, b in re.findall(r"\(#([^)\s]+)\)|^license_link: \S+#(\S+)$", card, re.M)}
    assert "terms-of-access" in anchors and anchors <= headings
    public = (push.GITHUB, f"https://huggingface.co/datasets/{push.DATASET_REPO}#", "https://www.youtube.com/watch?v=")
    assert all(url.startswith(public) for url in re.findall(r"https?://[^\s)>|`]+", card))
    assert push.RESULTS_REPO not in card  # private, so a public reader would get a 404
    return anchors


def test_an_earlier_versions_card_keeps_the_rights_and_terms_under_a_notice_that_it_is_superseded():
    card = push.dataset_card(manifest_records(), load_registry(), manifest_revision(MANIFEST_DIR), "4.4.2")
    old = push.superseded_card(card, "0.1.0", "9.9.9")
    assert old.split("\n---\n")[0] == card.split("\n---\n")[0]  # the same configs, licence and access form
    assert "**這是 0.1.0 版，已由 9.9.9 版取代。**" in old
    assert "**This is version 0.1.0, superseded by version 9.9.9.**" in old
    keeps = push.SUPERSEDED_KEEPS
    headings = re.findall(r"^#+ (.+)$", old, re.M)
    assert headings == ["Taiwan ASR Benchmark", "中文", *keeps["中文"], "English", *keeps["English"]]
    assert all(section in card for section in re.split(r"(?m)^(?=##+ )", old) if section.startswith("### "))
    links_only_public_places_and_its_headings(old)


def test_card_counts_come_from_the_data(tmp_path):
    records = manifest_records()
    values = push.card_values(records, load_registry(), manifest_revision(MANIFEST_DIR))
    every = [row for rows in records.values() for row in rows]
    assert values["clips"] == f"{len(every):,}"
    assert values["excluded"] == str(sum(not row["scored"] for row in every))
    one = records["en"][0]
    records["en"][0] = one | {"scored": False, "flag": "reference_mismatch", "review": "manual"}
    changed = push.card_values(records, load_registry(), manifest_revision(MANIFEST_DIR))
    assert int(changed["excluded"]) == int(values["excluded"]) + (1 if one["scored"] else 0)
    assert "| maintainer |" in changed["exclusions_en"] and "| 維護者 |" in changed["exclusions_zh"]


def test_flag_precision_applies_each_readings_rate_to_the_flags_now_and_refuses_unread_kinds(tmp_path):
    table = tmp_path / "precision.tsv"
    table.write_text(
        "flags\tlanguage\tspoken_language\tflagged\tread\treal_problem\tfalse_alarm\tunclear\tlabel_en\tlabel_zh\n"
        "language_mismatch\tnan-TW\tzh-TW\t2\t2\t1\t1\t0\tMandarin in Taigi\t台語中的華語\n",
        encoding="utf-8",
    )
    flagged = {"flag": "language_mismatch", "language": "nan-TW", "spoken_language": "zh-TW", "review": "auto"}
    precision = push.flag_precision([flagged] * 4, table)
    assert precision.values["false_alarms"] == "2" and precision.values["false_alarm_share"] == "50%"
    assert precision.values["taigi_rule_share"] == "50%"
    assert "| Mandarin in Taigi | `nan-TW` | 2 | 2 | 1 | 1 | 0 | 4 |" in precision.table("en")
    other = flagged | {"flag": "markup"}
    with pytest.raises(push.PushError, match="1 automatic flags fall in no row"):
        push.flag_precision([flagged, flagged, other], table)
    manual = flagged | {"review": "manual"}
    assert push.flag_precision([flagged, flagged, manual], table).values["false_alarms"] == "1"


def test_dataset_files_refuse_a_folder_that_differs_from_the_rebuild_manifest(tmp_path):
    data = write_data(tmp_path / "data", {"z0": "甲乙丙"})
    manifest = tmp_path / "manifest"
    manifest.mkdir()
    audio = {"codec": "flac", "sample_rate": 16000, "channels": 1}
    (manifest / "params.json").write_text(json.dumps({"dataset_version": "9", "audio": audio}), encoding="utf-8")
    row = {"id": "z0", "language": "zh-TW", "reference_type": "verbatim", "scored": True}
    row["text_sha256"] = hashlib.sha256("另一句".encode()).hexdigest()
    (manifest / "segments.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    with pytest.raises(push.PushError, match="1 reference differs"):
        push.dataset_files(data, manifest, load_registry())
    assert (data / "zh-TW" / "audio" / "z0.flac").read_bytes() == flac()


def test_the_cards_precision_table_is_the_one_dataset_readme_reports():
    readme = (Path(push.__file__).parent / "README.md").read_text(encoding="utf-8")
    header = "| Flag | Config | Flagged | Read | Real problem | False alarm | Unclear |\n"
    table = readme.split(header)[1].split("\n\n")[0]
    reported = []
    for line in table.splitlines()[1:]:
        flagged, read, real, false_alarm, unclear = (cell.strip() for cell in line.split("|")[3:8])
        numbers = [flagged, flagged if read.startswith("all") else read, real, false_alarm, unclear]
        reported.append(tuple(int(re.match(r"\d+", number)[0]) for number in numbers))
    lines = push.PRECISION_PATH.read_text(encoding="utf-8").splitlines()[1:]
    rows = [push._precision_row(line) for line in lines]
    assert reported == [(r.flagged, r.read, r.real, r.false_alarm, r.unclear) for r in rows]
