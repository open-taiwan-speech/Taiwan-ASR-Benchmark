"""Trial of the caption timing corrections, off to the side of the published dataset.

    uv run python -m dataset.timing_trial prepare --trial-dir T   # cut the trial dataset, map segments, prove controls
    uv run python -m dataset.timing_trial compare --trial-dir T   # every model with a run on both sides
    uv run python -m dataset.timing_trial compare --trial-dir T --model whisper-large-v3 --new-review R

`prepare` re-cuts the four mistimed videos with their corrections, and three videos measured in time with no
correction, through the build's own code path into T/work, copies the language folders to T/dataset in the
snapshot's layout, writes the engine manifest T/manifest.jsonl, and proves by hash that every control clip equals
the snapshot's. It also writes T/mapping.jsonl: old and new segments that carry the same caption cues form a group,
so the two cuts can be scored on the same reference text. The rules `compare` applies are in T/design.md, fixed
before any model ran on the trial.
"""

import argparse
import functools
import hashlib
import json
import re
import shutil
import statistics
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import yaml

from dataset.build import build
from dataset.captions import NO_SHIFT, CleanCue, Timing, clean_cues, parse_vtt
from dataset.manifest import read_manifest
from dataset.media import SAMPLE_RATE, num_samples
from dataset.registry import REGISTRY_PATH, load_registry
from dataset.review import load_review, scored
from dataset.segments import Span, cues_in
from twasr.contract import write_manifest
from twasr.data import build_manifest
from twasr.score import MIN_CI_BLOCKS, Utterance, _interval, _sign_flip_p, score

TRIAL = {  # the corrections proposed by dataset/timing.py on version 0.2.0
    "F8QY8oPtM-Y": Timing(910, 0),
    "nn7WZCnIeNg": Timing(590, 0),
    "pX48VUVOTD4": Timing(-280, 0),
    "CS9gbgFOjDI": Timing(-70, -64),
}
CONTROLS = ("qn6eBu5p8zk", "vGs003-AZZ0", "E5UG2XFAvDw")  # measured +20, -20 and +20 ms: cut with no correction
CHECKED_WITH = {"blackbear-asr", "taiwan-tongues-asr-ce", "qwen3-asr-0-6b"}  # engines already used on the offsets
FAMILIES = (  # name prefix -> family; an engine matching none is a family of its own
    ("whisper", "whisper"),
    ("breeze-asr", "whisper"),
    ("taiwan-tongues", "whisper"),
    ("nutn-", "whisper"),
    ("qwen3-asr", "alibaba"),
    ("fun-asr", "alibaba"),
    ("firered", "firered"),
    ("nemotron", "nvidia"),
    ("blackbear", "blackbear"),
    ("mimo", "xiaomi"),
    ("cohere", "cohere"),
    ("gpt-", "openai-api"),
    ("gemini", "google"),
    ("scribe", "elevenlabs"),
)
SNAPSHOT = Path("/mnt/HDD1/twasr-runs/preview-2026-12-26/_dataset/snapshot")
OLD_ROOTS = ("/mnt/HDD1/twasr-runs/preview-2026-12-26*",)
NOT_RUNS = {"dataset", "work"}


@dataclass(frozen=True)
class Group:
    """Old and new segments of one video that carry the same caption cues."""

    name: str
    video: str
    language: str
    old: tuple[str, ...]
    new: tuple[str, ...]
    same_cues: bool  # False when a cue is kept on one side only: the two sides would score different text


def group_segments(
    video: str,
    language: str,
    old: Mapping[str, Span],
    new: Mapping[str, Span],
    old_cues: Sequence[CleanCue],
    new_cues: Sequence[CleanCue],
) -> list[Group]:
    """Join old and new segments that share a cue. `old_cues` and `new_cues` are one caption track cleaned at the
    two timings, so cue k is the same caption on both sides."""

    def members(cues: Sequence[CleanCue], span: Span) -> set[int]:
        inside = {id(c) for c in cues_in(cues, span)}
        return {k for k, c in enumerate(cues) if id(c) in inside}

    nodes = {("old", i): members(old_cues, s) for i, s in old.items()} | {
        ("new", i): members(new_cues, s) for i, s in new.items()
    }
    parent = {n: n for n in nodes}

    def root(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    owner: dict[int, tuple[str, str]] = {}
    for node, cues in nodes.items():
        for k in cues:
            if k in owner:
                parent[root(node)] = root(owner[k])
            else:
                owner[k] = node
    components: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for node in nodes:
        components.setdefault(root(node), []).append(node)
    span = {("old", i): s for i, s in old.items()} | {("new", i): s for i, s in new.items()}
    out = []
    for members_ in sorted(components.values(), key=lambda ms: min(span[m].start_ms for m in ms)):
        sides = {
            side: sorted((i for s, i in members_ if s == side), key=lambda i: span[side, i].start_ms)
            for side in ("old", "new")
        }
        cues = {side: set().union(*(nodes[side, i] for i in sides[side])) for side in ("old", "new")}
        name = f"{video}#{len(out) + 1:03d}"
        out.append(Group(name, video, language, tuple(sides["old"]), tuple(sides["new"]), cues["old"] == cues["new"]))
    return out


def edge_errors(ops: Sequence[str]) -> int:
    """Insertions and deletions at the two ends of an alignment, before the first match or substitution."""
    inner = [k for k, op in enumerate(ops) if op in ("match", "substitution")]
    if not inner:
        return len(ops)
    return inner[0] + (len(ops) - 1 - inner[-1])


@dataclass(frozen=True)
class Side:
    errors: int
    length: int
    edges: int


def _add(a: Side, b: Side) -> Side:
    return Side(a.errors + b.errors, a.length + b.length, a.edges + b.edges)


@dataclass(frozen=True)
class VideoResult:
    video: str
    clips: str  # "all" or "scored"
    pairs: tuple[tuple[Side, Side], ...]  # (old, new) per group

    @property
    def groups(self) -> int:
        return len(self.pairs)

    @property
    def old(self) -> Side:
        return functools.reduce(_add, (o for o, _ in self.pairs), Side(0, 0, 0))

    @property
    def new(self) -> Side:
        return functools.reduce(_add, (n for _, n in self.pairs), Side(0, 0, 0))

    @property
    def difference(self) -> float:
        """New error rate minus old, both over the old reference length (the two sides score the same text)."""
        old, new = self.old, self.new
        return (new.errors - old.errors) / old.length if old.length else 0.0

    @property
    def edge_difference(self) -> float:
        """Change in edge errors per old reference token."""
        old, new = self.old, self.new
        return (new.edges - old.edges) / old.length if old.length else 0.0

    @property
    def _blocks(self) -> list[tuple[int, int]]:
        return [(n.errors - o.errors, o.length) for o, n in self.pairs]

    @property
    def ci95(self) -> tuple[float, float] | None:
        enough = self.groups >= MIN_CI_BLOCKS and self.old.length > 0
        return _interval(self._blocks, log_scale=False) if enough else None

    @property
    def p_value(self) -> float | None:
        return _sign_flip_p([d for d, _ in self._blocks]) if self.groups >= MIN_CI_BLOCKS else None

    @property
    def better(self) -> int:
        return sum(d < 0 for d, _ in self._blocks)

    @property
    def worse(self) -> int:
        return sum(d > 0 for d, _ in self._blocks)

    @property
    def old_rate(self) -> float:
        return self.old.errors / self.old.length if self.old.length else 0.0

    @property
    def new_rate(self) -> float:
        return self.new.errors / self.new.length if self.new.length else 0.0


def pool(results: Sequence[VideoResult]) -> VideoResult:
    """Several passes of one engine over the same groups, as one engine: errors summed group by group."""
    first = results[0]
    pairs = tuple(
        functools.reduce(lambda x, y: (_add(x[0], y[0]), _add(x[1], y[1])), group)
        for group in zip(*(r.pairs for r in results), strict=True)
    )
    return VideoResult(first.video, first.clips, pairs)


@dataclass(frozen=True)
class Cut:
    """One side of the comparison: the segments of one cut, each with its reference and the engine's text."""

    references: Mapping[str, tuple[str, str, str]]  # segment id -> (language, reference_type, reference text)
    hypotheses: Mapping[str, str | None]  # segment id -> engine text; None when missing or failed
    excluded: frozenset[str] = frozenset()  # segment ids flagged on this side


def compare_sides(groups: Iterable[Group], old_cut: Cut, new_cut: Cut) -> list[VideoResult]:
    """Per video, the old cut against the new cut over groups that score the same text: all of them, and those
    whose segments are unflagged on both sides. A control video's segments keep their ids, so each side is
    scored on its own."""
    groups = [g for g in groups if g.same_cues]
    rows = {}
    for name, cut, ids in (
        ("old", old_cut, [i for g in groups for i in g.old]),
        ("new", new_cut, [i for g in groups for i in g.new]),
    ):
        utterances = [
            Utterance(
                id=i,
                language=cut.references[i][0],
                reference=cut.references[i][2],
                hypothesis=cut.hypotheses.get(i) or "",
                block=i[:11],
                reference_type=cut.references[i][1],
                prediction="ok" if cut.hypotheses.get(i) is not None else "missing",
            )
            for i in ids
        ]
        rows[name] = {r.id: r for r in score(utterances).utterances}

    def side(name: str, seg_ids: Sequence[str]) -> Side:
        rs = [rows[name][i] for i in seg_ids]
        return Side(
            sum(r.substitutions + r.deletions + r.insertions for r in rs),
            sum(r.reference_length for r in rs),
            sum(edge_errors([t.op for t in r.alignment]) for r in rs),
        )

    results = []
    for video in dict.fromkeys(g.video for g in groups):
        mine = [g for g in groups if g.video == video]
        unflagged = [g for g in mine if not (old_cut.excluded & set(g.old) or new_cut.excluded & set(g.new))]
        for clips, chosen in (("all", mine), ("scored", unflagged)):
            pairs = tuple((side("old", g.old), side("new", g.new)) for g in chosen)
            results.append(VideoResult(video, clips, pairs))
    return results


def family(model: str) -> str:
    return next((f for prefix, f in FAMILIES if model.startswith(prefix)), model)


# ---- prepare -------------------------------------------------------------------------------------------------


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _metadata(directory: Path) -> dict[str, dict]:
    out = {}
    for path in sorted(directory.glob("*/metadata.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                out[record["id"]] = record
    return out


def write_registry(path: Path) -> None:
    """The trial's sources.yaml: the seven videos, the four with their corrections."""
    doc = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8"))
    sources = []
    for record in doc["sources"]:
        if record["video_id"] in TRIAL:
            t = TRIAL[record["video_id"]]
            record["caption_timing"] = {"offset_ms": t.offset_ms, "drift_ms_per_min": t.drift_ms_per_min}
        if record["video_id"] in TRIAL or record["video_id"] in CONTROLS:
            sources.append(record)
    doc = {"version": f"{doc['version']}+timing-trial", "sources": sources}
    path.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")


def prepare(trial_dir: Path, data_dir: Path, snapshot: Path, jobs: int) -> int:
    work, dataset = trial_dir / "work", trial_dir / "dataset"
    registry_path = trial_dir / "trial-sources.yaml"
    trial_dir.mkdir(parents=True, exist_ok=True)
    write_registry(registry_path)
    registry = load_registry(registry_path)
    for source in registry.sources:  # a copy, so the build never writes into the repository's data/
        if not (work / "cache" / source.video_id).exists():
            shutil.copytree(data_dir / "cache" / source.video_id, work / "cache" / source.video_id)
    if build(registry, work, jobs, None, load_review()) != 0:
        return 1
    for language_dir in sorted(p.parent for p in work.glob("*/metadata.jsonl")):
        shutil.copytree(language_dir, dataset / language_dir.name, dirs_exist_ok=True)
    languages = sorted(p.parent.name for p in dataset.glob("*/metadata.jsonl"))
    write_manifest(trial_dir / "manifest.jsonl", build_manifest(dataset, languages))

    new_meta, old_meta = _metadata(dataset), _metadata(snapshot)
    proof, bad = ["id\taudio_sha256\tsnapshot_audio_sha256\ttext_sha256_equal\tmetadata_equal"], 0
    for i, record in sorted(new_meta.items()):
        if record["source_video_id"] not in CONTROLS:
            continue
        lang = record["language"]
        mine, theirs = _sha256(dataset / lang / record["file_name"]), _sha256(snapshot / lang / record["file_name"])
        same_text = i in old_meta and old_meta[i]["text"] == record["text"]
        same_meta = old_meta.get(i) == record
        bad += not (mine == theirs and same_text and same_meta)
        proof.append(f"{i}\t{mine}\t{theirs}\t{same_text}\t{same_meta}")
    controls_old = sorted(i for i, r in old_meta.items() if r["source_video_id"] in CONTROLS)
    controls_new = sorted(i for i, r in new_meta.items() if r["source_video_id"] in CONTROLS)
    bad += controls_old != controls_new
    (trial_dir / "controls.tsv").write_text("\n".join(proof) + "\n", encoding="utf-8")

    old_rows = {r.id: r for r in read_manifest().rows}
    new_rows = {r.id: r for r in read_manifest(work / "rebuild_manifest").rows}
    lines = []
    for source in registry.sources:
        vtt = work / "cache" / source.video_id / f"subtitles.{source.subtitle_track}.vtt"
        flac = work / "cache" / source.video_id / "audio_16k.flac"
        duration_ms = num_samples(flac) * 1000 // SAMPLE_RATE
        raw = parse_vtt(vtt.read_text(encoding="utf-8"))
        exclude = [(e.start_ms, e.end_ms) for e in source.exclude]
        cues = {
            side: clean_cues(raw, duration_ms=duration_ms, exclude=exclude, timing=timing)
            for side, timing in (("old", NO_SHIFT), ("new", source.caption_timing))
        }
        old = {i: r.span for i, r in old_rows.items() if r.video_id == source.video_id}
        new = {i: r.span for i, r in new_rows.items() if r.video_id == source.video_id}
        for g in group_segments(source.video_id, str(source.language), old, new, cues["old"], cues["new"]):

            def seg(row, meta):
                return {
                    "id": row.id,
                    "start_ms": row.span.start_ms,
                    "end_ms": row.span.end_ms,
                    "text_sha256": row.text_sha256,
                    "scored": scored(row.status) if meta == "old" else None,
                }

            joined = {
                side: hashlib.sha256(" ".join(m[i]["text"] for i in ids).encode("utf-8")).hexdigest()
                for side, ids, m in (("old", g.old, old_meta), ("new", g.new, new_meta))
            }
            lines.append(
                json.dumps(
                    {
                        "group": g.name,
                        "video": g.video,
                        "language": g.language,
                        "role": "corrected" if g.video in TRIAL else "control",
                        "timing": {
                            "offset_ms": source.caption_timing.offset_ms,
                            "drift_ms_per_min": source.caption_timing.drift_ms_per_min,
                        },
                        "same_cues": g.same_cues,
                        "same_text": joined["old"] == joined["new"],
                        "old": [seg(old_rows[i], "old") for i in g.old],
                        "new": [seg(new_rows[i], "new") for i in g.new],
                        "text_sha256_old": joined["old"],
                        "text_sha256_new": joined["new"],
                    }
                )
            )
    (trial_dir / "mapping.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    _summarise_mapping(trial_dir, new_meta)
    print(f"controls: {len(controls_new)} clips, {'all identical to the snapshot' if not bad else f'{bad} DIFFER'}")
    return 1 if bad else 0


def _summarise_mapping(trial_dir: Path, new_meta: Mapping[str, dict]) -> None:
    groups = [json.loads(line) for line in (trial_dir / "mapping.jsonl").read_text(encoding="utf-8").splitlines()]
    for video in dict.fromkeys(g["video"] for g in groups):
        mine = [g for g in groups if g["video"] == video]
        old = sum(len(g["old"]) for g in mine)
        new = sum(len(g["new"]) for g in mine)
        shapes: dict[str, int] = {}
        for g in mine:
            key = f"{len(g['old'])}:{len(g['new'])}"
            shapes[key] = shapes.get(key, 0) + 1
        print(
            f"{video} {mine[0]['language']:6} {mine[0]['role']:9} segments {old:3} -> {new:3}, groups {len(mine):3}"
            f" ({sum(g['same_text'] for g in mine)} same text), old:new shapes {dict(sorted(shapes.items()))}"
        )
    per_language: dict[str, int] = {}
    for record in new_meta.values():
        per_language[record["language"]] = per_language.get(record["language"], 0) + 1
    print(f"trial clips: {len(new_meta)} {per_language}")


# ---- compare -------------------------------------------------------------------------------------------------


def _predictions(run: Path) -> dict[str, str | None]:
    path = run / "predictions.jsonl" if run.is_dir() else run
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            out[d["id"]] = None if d.get("error") else d.get("text", "")
    return out


def _old_run(model: str, roots: Sequence[str]) -> Path | None:
    found = sorted({p.parent for root in roots for p in Path("/").glob(f"{root.strip('/')}/{model}/predictions.jsonl")})
    if len(found) > 1:
        raise SystemExit(f"{model}: more than one old run {found}; pass --old")
    return found[0] if found else None


class Incomplete(Exception):
    """A run that does not answer every segment of its side of the trial: its comparison would score the gap."""


def _groups(trial_dir: Path) -> list[Group]:
    groups = []
    for line in (trial_dir / "mapping.jsonl").read_text(encoding="utf-8").splitlines():
        g = json.loads(line)
        old, new = tuple(s["id"] for s in g["old"]), tuple(s["id"] for s in g["new"])
        groups.append(Group(g["group"], g["video"], g["language"], old, new, g["same_cues"] and g["same_text"]))
    return groups


def run_compare(
    trial_dir: Path, snapshot: Path, old_run: Path, new_run: Path, new_review: Path | None
) -> list[VideoResult]:
    """Raises Incomplete when either run lacks a segment: a run still in progress must not count as an engine."""
    groups = _groups(trial_dir)
    old_meta, new_meta = _metadata(snapshot), _metadata(trial_dir / "dataset")

    def references(meta: Mapping[str, dict], ids: Iterable[str]) -> dict[str, tuple[str, str, str]]:
        return {i: (meta[i]["language"], meta[i]["reference_type"], meta[i]["text"]) for i in ids}

    old_ids, new_ids = [i for g in groups for i in g.old], [i for g in groups for i in g.new]
    old_hyp, new_hyp = _predictions(old_run), _predictions(new_run)
    for side, ids, hyp, run in (("old", old_ids, old_hyp, old_run), ("new", new_ids, new_hyp, new_run)):
        if missing := [i for i in ids if i not in hyp]:
            raise Incomplete(f"{side} run {run} lacks {len(missing)} of {len(ids)} trial segments")
    old_excluded = frozenset(i for i in old_ids if not old_meta[i]["scored"])
    # The trial metadata marks every new segment scored: only a review file from dataset.flag on the trial says.
    new_excluded = (
        frozenset(i for i, e in load_review(new_review).items() if not scored(e.status)) if new_review else frozenset()
    )
    return compare_sides(
        groups,
        Cut(references(old_meta, old_ids), old_hyp, old_excluded),
        Cut(references(new_meta, new_ids), new_hyp, new_excluded),
    )


def _line(model: str, r: VideoResult) -> str:
    ci = f"[{100 * r.ci95[0]:+6.2f}, {100 * r.ci95[1]:+6.2f}]" if r.ci95 else "      (too few groups)"
    p = f"p={r.p_value:.3f}" if r.p_value is not None else ""
    return (
        f"{model:40} {r.video} {r.clips:6} groups {r.groups:3}"
        f"  error {100 * r.old_rate:6.2f} -> {100 * r.new_rate:6.2f}"
        f"  diff {100 * r.difference:+6.2f} {ci} {p:8}  edge D+I {r.old.edges:4} -> {r.new.edges:4}"
        f"  groups better/worse {r.better}/{r.worse}"
    )


# ---- verdict -------------------------------------------------------------------------------------------------

# design.md says "engines" without saying whether the passes of one API, or the experiment entries of the one
# checking model run another way, are one engine each. Every combination is read, and all must agree.
READINGS = {  # name -> (pool the passes of one API, count Taiwan Tongues experiment entries as fresh engines)
    "passes apart, TT entries fresh": (False, True),
    "passes apart, TT entries checking": (False, False),
    "passes pooled, TT entries fresh": (True, True),
    "passes pooled, TT entries checking": (True, False),
}


def model_of(run: str) -> str:
    """The model a run folder belongs to: API passes (-runN) and Taiwan Tongues experiment entries fold together."""
    if run.startswith("taiwan-tongues-asr-ce"):
        return "taiwan-tongues-asr-ce"
    return re.sub(r"-run\d+$", "", run)


def engines(every: Mapping[str, list[VideoResult]], reading: str) -> dict[str, list[VideoResult]]:
    """The engines of a reading: run folders, with the passes of one API pooled group by group when it says so."""
    pool_passes, _ = READINGS[reading]
    if not pool_passes:
        return dict(every)
    by_model: dict[str, list[list[VideoResult]]] = {}
    for run, results in every.items():
        key = re.sub(r"-run\d+$", "", run)
        by_model.setdefault(key, []).append(results)
    return {m: [pool([rs[k] for rs in runs]) for k in range(len(runs[0]))] for m, runs in sorted(by_model.items())}


def checking(engine: str, reading: str) -> bool:
    _, tt_fresh = READINGS[reading]
    return (engine if tt_fresh else model_of(engine)) in CHECKED_WITH


@dataclass(frozen=True)
class Noise:
    """An engine's change on the control videos, whose audio is identical: its run-to-run noise."""

    error: float  # |change in error rate|, pooled over the control clips
    edges: float  # |change in edge errors per reference token|


def noise(results: Sequence[VideoResult], clips: str = "all") -> Noise:
    controls = [r for r in results if r.video in CONTROLS and r.clips == clips]
    if not controls:
        return Noise(0.0, 0.0)
    pooled = VideoResult("controls", clips, tuple(p for r in controls for p in r.pairs))
    return Noise(abs(pooled.difference), abs(pooled.edge_difference))


@dataclass(frozen=True)
class Verdict:
    video: str
    clips: str
    reading: str
    fresh: int
    median: float  # of the fresh engines' changes, a change within the engine's control noise counted as zero
    edges_fall: float  # share of fresh engines whose edge errors fall by more than their control noise
    worse_families: tuple[str, ...]
    checking: tuple[float, ...]  # the checking engines' changes, shown apart

    @property
    def supported(self) -> bool:
        return self.fresh > 0 and self.median < 0 and self.edges_fall >= 0.8 and not self.worse_families


def judge(every: Mapping[str, list[VideoResult]], video: str, clips: str, reading: str) -> Verdict:
    """design.md's rule, as written, for one corrected video."""
    pooled = engines(every, reading)
    rows = {e: r for e, rs in pooled.items() for r in rs if r.video == video and r.clips == clips}
    fresh = {e: r for e, r in rows.items() if not checking(e, reading)}
    quiet = {e: noise(pooled[e], clips) for e in fresh}

    def change(e: str) -> float:
        d = fresh[e].difference
        return 0.0 if abs(d) <= quiet[e].error else d

    def falls(e: str) -> bool:
        return fresh[e].edge_difference < -quiet[e].edges

    def worse(e: str) -> bool:
        ci = fresh[e].ci95
        return bool(ci and ci[0] > 0 and fresh[e].difference > quiet[e].error)

    families = {family(e) for e in fresh}
    return Verdict(
        video,
        clips,
        reading,
        len(fresh),
        statistics.median(change(e) for e in fresh) if fresh else 0.0,
        sum(falls(e) for e in fresh) / len(fresh) if fresh else 0.0,
        tuple(sorted(f for f in families if all(worse(e) for e in fresh if family(e) == f))),
        tuple(rows[e].difference for e in sorted(rows) if checking(e, reading)),
    )


def decide(every: Mapping[str, list[VideoResult]], scored_too: bool) -> dict[str, bool]:
    """A video is corrected only if every reading supports it on all clips and, when re-flagged, the scored clips
    do not change sign."""
    out = {}
    for video in TRIAL:
        ok = all(judge(every, video, "all", reading).supported for reading in READINGS)
        if scored_too:
            for reading in READINGS:
                a, b = judge(every, video, "all", reading), judge(every, video, "scored", reading)
                ok &= (a.median < 0) == (b.median < 0)
        out[video] = ok
    return out


def _verdict(every: Mapping[str, list[VideoResult]], scored_too: bool, left_out: Mapping[str, str]) -> None:
    if left_out:
        print("\nleft out, without a complete run on both sides:")
        for model, why in left_out.items():
            print(f"  {model}: {why}")
    if not every:
        return
    print("\nverdict (design.md); engines used to check the offsets are shown apart and do not count")
    for video in TRIAL:
        for reading in READINGS:
            for clips in ("all", "scored") if scored_too else ("all",):
                v = judge(every, video, clips, reading)
                print(
                    f"{video} {clips:6} {reading:35} {v.fresh:2} fresh: median change {100 * v.median:+.2f}"
                    f" points, edge errors fall for {100 * v.edges_fall:.0f}%,"
                    f" families worse {', '.join(v.worse_families) or 'none'};"
                    f" checking {', '.join(f'{100 * d:+.2f}' for d in v.checking) or 'none'}"
                    f" -> {'SUPPORTED' if v.supported else 'NOT SUPPORTED'}"
                )
    for video, ok in decide(every, scored_too).items():
        print(f"{video}: {'CORRECT' if ok else 'KEEP THE CURRENT CUT'}")
    for engine, results in every.items():
        n = noise(results)
        if n.error or n.edges:
            print(
                f"control noise {engine}: error {100 * n.error:.2f} points,"
                f" edge errors {100 * n.edges:.2f} per 100 tokens"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dataset.timing_trial", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--trial-dir", type=Path, required=True)
    p.add_argument("--data-dir", type=Path, default=Path("data"))
    p.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    p.add_argument("--jobs", type=int, default=4)
    c = sub.add_parser("compare")
    c.add_argument("--trial-dir", type=Path, required=True)
    c.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    c.add_argument("--model", action="append", help="engine name; repeat (default: every run under --trial-dir)")
    c.add_argument("--old", type=Path, help="the old run of a single --model, when its name differs")
    c.add_argument("--old-root", action="append", help="glob of folders holding old runs (default: preview runs)")
    c.add_argument("--new-review", type=Path, help="review.tsv from dataset.flag on the trial; enables scored clips")
    c.add_argument("--json", type=Path, help="also write every result here")
    args = parser.parse_args(argv)
    if args.command == "prepare":
        return prepare(args.trial_dir, args.data_dir, args.snapshot, args.jobs)

    models = args.model or sorted(
        p.parent.name for p in args.trial_dir.glob("*/predictions.jsonl") if p.parent.name not in NOT_RUNS
    )
    if args.old and len(models) != 1:
        raise SystemExit("--old needs exactly one --model")
    every: dict[str, list[VideoResult]] = {}
    left_out: dict[str, str] = {}
    for model in models:
        old = args.old or _old_run(model, args.old_root or OLD_ROOTS)
        if old is None:
            left_out[model] = "no old run"
            continue
        try:
            every[model] = run_compare(args.trial_dir, args.snapshot, old, args.trial_dir / model, args.new_review)
        except Incomplete as e:
            left_out[model] = str(e)
            continue
        for r in every[model]:
            if r.clips == "all" or args.new_review:
                print(_line(model, r))
    if not args.new_review:
        print("scored clips: not reported until the new segments are re-flagged (pass --new-review)")
    _verdict(every, bool(args.new_review), left_out)
    if args.json:
        rows = {
            m: [
                {"video": r.video, "clips": r.clips, "groups": r.groups, "old": r.old.__dict__, "new": r.new.__dict__}
                | {
                    "difference": r.difference,
                    "ci95": r.ci95,
                    "p_value": r.p_value,
                    "edge_difference": r.edge_difference,
                }
                for r in rs
            ]
            for m, rs in every.items()
        }
        args.json.write_text(json.dumps({"results": rows, "left_out": left_out}, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
