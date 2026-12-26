"""Machine flags for dataset/review.tsv, from a build and from model transcripts of its segments.

Nobody listens to clips, so these checks are the dataset's only quality control. Their thresholds
favour catching problems over keeping good segments: a good segment wrongly excluded only makes the
scored set smaller, while a wrong-language or broken segment left in corrupts a language column.

    uv run python -m dataset.flag --data-dir data --transcripts runs/flags

`--transcripts` holds one JSON-lines file per model, one {"id", "text"} line per segment, the
predictions.jsonl shape of docs/adapter-contract.md. dataset/README.md names each model, its
revision and its settings.

    whisper.jsonl  Whisper large-v3, language forced to the programme's: Mandarin or English
    qwen.jsonl     Qwen3-ASR, language left to the model; each line also carries its "language"
    taigi.jsonl    Breeze-ASR-26, which renders Taigi speech as Mandarin text (nan-TW only)

The tool rewrites every `auto` row of review.tsv and keeps the rows the owner wrote.
"""

import argparse
import json
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import opencc
from rapidfuzz.distance import Levenshtein

from dataset.captions import clean_cues, parse_vtt, residue
from dataset.registry import REGISTRY_PATH, Language, Registry, load_registry
from dataset.review import REVIEW_PATH, Entry, Flag, Review, Status, load_review, write_review
from dataset.segments import TOUCH_MS, Span, repeated_cues

ROLES = ("whisper", "qwen", "taigi")

# Thresholds. Each one was set by reading transcripts on this dataset; dataset/README.md gives the
# precision measured for the flags they raise.
MANDARIN_COVERAGE = 0.3  # nan-TW or hak-TW: Mandarin models reproduce this share of the reference verbatim
MANDARIN_MARKS = 1  # ...and Qwen writes at most this many dialect characters
TAIGI_GAP = 0.2  # nan-TW: ...and Whisper's error rate is within this of the Taigi model's
DIALECT_MARKS = 1  # zh-TW: Qwen writes at least this many dialect characters
NAMING_MARKS = 2  # ...and the dialect is named only when one family has at least this many
MISMATCH_ERROR = 0.6  # zh-TW, en (verbatim references): every model's error rate against the reference is at least this
VERBATIM_COVERAGE = 0.6  # zh-TW, en: ...or Whisper and Qwen reproduce less than this share of it word for word
AGREEMENT = 0.35  # ...while agreeing with each other within this share of the longer transcript
SILENT_LENGTH = 0.3  # every model writes less than this share of the reference's length
MATCH_RUN = {Language.EN: 2}  # tokens in a row that count as a verbatim match; 4 Han characters otherwise
EDGE_RUN = {Language.EN: 2}  # zh-TW, en: words (3 Han characters otherwise) both models leave out or add at a cut

# Characters Qwen3-ASR writes for Taigi or Hakka speech and never once wrote for this dataset's
# Mandarin speech (zero of 483 zh-TW segments). It writes Hakka in Cantonese script.
TAIGI_MARKS = frozenset("伊咱拢攏伫佇迄阵陣侪儕阮毋袂搁擱佫拄遐厝囡")
HAKKA_MARKS = frozenset("啲冇嚟喺係佢咩咪咁哋睇咯嗰嘢嘞乜")
SHARED_MARKS = frozenset("嘅咧佮")

# Qwen3-ASR's language identification, where it is reliable on this dataset. It calls Hakka speech
# Cantonese, Thai or Malay, and Amis speech Malay or Hindi, so those names prove nothing by themselves.
RELIABLE_LID = {"Chinese": "zh-TW", "English": "en", "Japanese": "ja", "Korean": "ko"}

_T2S = opencc.OpenCC("t2s")
_HAN_TOKEN = re.compile(r"[a-z0-9]+|[\u3400-\u9fff\uf900-\ufaff]")
_EN_TOKEN = re.compile(r"[a-z0-9']+")


def tokens(text: str, language: Language) -> list[str]:
    """Words for English; Han characters and Latin or digit runs, folded to Simplified, for the rest."""
    if language == Language.EN:
        return _EN_TOKEN.findall(text.lower())
    return _HAN_TOKEN.findall(_T2S.convert(text).lower())


def error_rate(ref: Sequence[str], hyp: Sequence[str]) -> float:
    return Levenshtein.distance(ref, hyp) / max(1, len(ref))


def coverage(ref: Sequence[str], hyp: Sequence[str], run: int) -> float:
    """Share of reference tokens inside runs of at least `run` tokens that the hypothesis matches exactly."""
    equal = (o for o in Levenshtein.opcodes(ref, hyp) if o.tag == "equal" and o.src_end - o.src_start >= run)
    return sum(o.src_end - o.src_start for o in equal) / max(1, len(ref))


def marks(text: str, characters: frozenset[str]) -> int:
    return sum(c in characters for c in text)


@dataclass(frozen=True)
class Segment:
    id: str
    language: Language
    reference: str
    repeated_cues: int
    touching: tuple[bool, bool] = (False, False)  # another cue meets the cut at the start, at the end


@dataclass(frozen=True)
class Heard:
    """What the models made of one segment's audio."""

    text: Mapping[str, str]  # role -> transcript
    lid: str  # the language Qwen3-ASR identified


def _roles(language: Language) -> set[str]:
    return {"whisper", "qwen", "taigi"} if language == Language.NAN_TW else {"whisper", "qwen"}


def evidence(seg: Segment, heard: Heard) -> dict[str, float]:
    """Every number the model-based rules read, for one segment."""
    ref = tokens(seg.reference, seg.language)
    hyp = {role: tokens(heard.text[role], seg.language) for role in sorted(_roles(seg.language))}
    qwen = heard.text["qwen"]
    out: dict[str, float] = {"ref_tokens": len(ref)}
    for role, h in hyp.items():
        out[f"{role}_err"] = round(error_rate(ref, h), 3)
        out[f"{role}_len"] = round(len(h) / max(1, len(ref)), 3)
    w, q = hyp["whisper"], hyp["qwen"]
    out["models_diff"] = round(Levenshtein.distance(w, q) / max(1, len(w), len(q)), 3)
    run = MATCH_RUN.get(seg.language, 4)
    out["verbatim_cov"] = round(max(coverage(ref, hyp[r], run) for r in ("whisper", "qwen")), 3)
    out["taigi_marks"] = marks(qwen, TAIGI_MARKS)
    out["hakka_marks"] = marks(qwen, HAKKA_MARKS)
    out["dialect_marks"] = out["taigi_marks"] + out["hakka_marks"] + marks(qwen, SHARED_MARKS)
    out["lid_chinese"] = int(heard.lid == "Chinese")
    return out


def judge(language: Language, ev: Mapping[str, float], lid: str) -> tuple[Flag, str | None] | None:
    """The flag model evidence raises for a segment, with the spoken language where it differs."""
    spoken = RELIABLE_LID.get(lid)
    if spoken in ("en", "ja", "ko") and spoken != language:
        return Flag.LANGUAGE_MISMATCH, spoken
    if language == Language.EN and spoken == "zh-TW":
        return Flag.LANGUAGE_MISMATCH, spoken
    if language in (Language.NAN_TW, Language.HAK_TW):
        mandarin = ev["dialect_marks"] <= MANDARIN_MARKS and ev["verbatim_cov"] >= MANDARIN_COVERAGE
        taigi_better = language == Language.NAN_TW and ev["whisper_err"] - ev["taigi_err"] > TAIGI_GAP
        if lid == "Chinese" and mandarin and not taigi_better:
            return Flag.LANGUAGE_MISMATCH, str(Language.ZH_TW)
    if language == Language.ZH_TW and (ev["dialect_marks"] >= DIALECT_MARKS or spoken is None):
        taigi, hakka = ev["taigi_marks"], ev["hakka_marks"]
        named = "nan-TW" if taigi > hakka else "hak-TW" if hakka > taigi else "und"
        return Flag.LANGUAGE_MISMATCH, named if max(taigi, hakka) >= NAMING_MARKS else "und"
    if max(ev["whisper_len"], ev["qwen_len"]) < SILENT_LENGTH:
        return Flag.REFERENCE_MISMATCH, None
    if language not in (Language.ZH_TW, Language.EN):
        return None  # a Mandarin rendering differs from any model's rendering in words and numbers alike
    far = min(ev["whisper_err"], ev["qwen_err"]) >= MISMATCH_ERROR
    rewritten = ev["verbatim_cov"] < VERBATIM_COVERAGE and ev["models_diff"] <= AGREEMENT
    return (Flag.REFERENCE_MISMATCH, None) if far or rewritten else None


def edge_runs(ref: Sequence[str], hyp: Sequence[str]) -> dict[str, int]:
    """Tokens a transcript adds (ins) or leaves out (del) at the start (head) and end (tail) of the reference,
    before any token matches or is substituted."""
    ops = Levenshtein.opcodes(ref, hyp)
    runs = dict.fromkeys(("head_del", "head_ins", "tail_del", "tail_ins"), 0)
    for side, op in (("head", ops[0]), ("tail", ops[-1])) if ops else ():
        if op.tag == "delete":
            runs[f"{side}_del"] = op.src_end - op.src_start
        elif op.tag == "insert":
            runs[f"{side}_ins"] = op.dest_end - op.dest_start
    return runs


def boundary(seg: Segment, heard: Heard) -> dict[str, float] | None:
    """Evidence that words cross one of the segment's cuts, or None. Verbatim references only.

    Where a cue meets the cut with no pause in the caption timing, speech can run across it: the caption's last
    words are spoken after the cut, or the clip opens on the previous caption's words. Both unrelated models must
    then leave out, or both add, at least EDGE_RUN tokens at that cut. Only the ends of the alignment count, never
    the error rate, so a model that is merely worse elsewhere cannot raise the flag.
    """
    ref = tokens(seg.reference, seg.language)
    runs = [edge_runs(ref, tokens(heard.text[role], seg.language)) for role in ("whisper", "qwen")]
    ev: dict[str, float] = {k: min(r[k] for r in runs) for k in runs[0]}
    ev["head_touch"], ev["tail_touch"] = int(seg.touching[0]), int(seg.touching[1])
    run = EDGE_RUN.get(seg.language, 3)
    crossed = any(ev[f"{side}_touch"] and max(ev[f"{side}_del"], ev[f"{side}_ins"]) >= run for side in ("head", "tail"))
    return ev if crossed else None


def flag(seg: Segment, heard: Heard | None) -> Entry | None:
    """The auto row for one segment, or None when no check fires. Caption checks come first: they need no model."""
    if kinds := residue(seg.reference):
        return Entry(seg.id, Status(Flag.MARKUP, Review.AUTO), {str(k): 1 for k in sorted(kinds)})
    if seg.repeated_cues:
        return Entry(seg.id, Status(Flag.REPEATED_CUE, Review.AUTO), {"repeated_cues": seg.repeated_cues})
    if heard is None:
        return None
    ev = evidence(seg, heard)
    if verdict := judge(seg.language, ev, heard.lid):
        return Entry(seg.id, Status(verdict[0], Review.AUTO, verdict[1]), ev)
    if seg.language in (Language.ZH_TW, Language.EN) and (edges := boundary(seg, heard)):
        return Entry(seg.id, Status(Flag.BOUNDARY_MISMATCH, Review.AUTO), edges)
    return None


def merge(auto: Iterable[Entry], existing: Mapping[str, Entry]) -> list[Entry]:
    """New auto rows, with every row the owner wrote kept as it is."""
    owner = {i: e for i, e in existing.items() if e.status.review != Review.AUTO}
    return [*owner.values(), *(e for e in auto if e.id not in owner)]


def load_segments(data_dir: Path, registry: Registry) -> list[Segment]:
    """Every segment of a build, with its reference and its count of repeated cues from the cached captions."""
    records: dict[str, list[dict]] = {}
    for language in Language:
        path = data_dir / language / "metadata.jsonl"
        for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
            r = json.loads(line)
            records.setdefault(r["source_video_id"], []).append(r)
    segments = []
    for source in registry.sources:
        if source.video_id not in records:
            continue
        vtt = data_dir / "cache" / source.video_id / f"subtitles.{source.subtitle_track}.vtt"
        excluded = [(e.start_ms, e.end_ms) for e in source.exclude]
        cues = clean_cues(
            parse_vtt(vtt.read_text(encoding="utf-8")),
            duration_ms=sys.maxsize,
            exclude=excluded,
            timing=source.caption_timing,
        )
        for r in records[source.video_id]:
            span = Span(round(r["start"] * 1000), round(r["end"] * 1000))
            touching = (
                any(span.start_ms - TOUCH_MS < c.end_ms <= span.start_ms for c in cues),
                any(span.end_ms <= c.start_ms < span.end_ms + TOUCH_MS for c in cues),
            )
            segments.append(Segment(r["id"], source.language, r["text"], repeated_cues(cues, span), touching))
    return segments


def load_heard(directory: Path) -> dict[str, Heard]:
    text: dict[str, dict[str, str]] = {}
    lid: dict[str, str] = {}
    for role in ROLES:
        path = directory / f"{role}.jsonl"
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            d = json.loads(line)
            text.setdefault(d["id"], {})[role] = d["text"]
            if role == "qwen":
                lid[d["id"]] = d["language"]
    return {i: Heard(t, lid[i]) for i, t in text.items() if i in lid}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dataset.flag", description=__doc__.split("\n\n")[0])
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--transcripts", type=Path, required=True)
    parser.add_argument("--review", type=Path, default=REVIEW_PATH, help=argparse.SUPPRESS)
    parser.add_argument("--registry", type=Path, default=REGISTRY_PATH, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    segments = load_segments(args.data_dir, load_registry(args.registry))
    heard = load_heard(args.transcripts)
    if missing := [s.id for s in segments if s.id not in heard or not _roles(s.language) <= heard[s.id].text.keys()]:
        print(f"{len(missing)} segments lack a transcript their language needs: {missing[:5]}", file=sys.stderr)
        return 1
    auto = [e for s in segments if (e := flag(s, heard[s.id]))]
    entries = merge(auto, load_review(args.review))
    write_review(args.review, entries)
    print(f"{len(auto)} of {len(segments)} segments flagged; review.tsv has {len(entries)} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
