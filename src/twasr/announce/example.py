"""The example component: a reference and one or more outputs with their errors marked and counted.

`render_example` takes an ExampleModel and has two sources. The public page feeds it illustrations,
sentences written for the page and scored at build time with `twasr.score` (`illustration`). A gated
page can feed it a real clip: a title, an audio URL, the reference and each output's alignment ops, as
the private report already holds them. Text is shown as written, not in the normaliser's folded form.
"""

import html
import unicodedata
from dataclasses import dataclass

from twasr.score import LANGUAGES as RULES
from twasr.score import Utterance, score

OPS = {"match": "=", "substitution": "S", "deletion": "D", "insertion": "I"}
Text = dict[str, str]  # {"zh": ..., "en": ...}, plain text


@dataclass(frozen=True)
class Op:
    """One aligned pair: "=" match, "S" substitution, "D" deletion (ref only), "I" insertion (hyp only)."""

    kind: str
    ref: str | None
    hyp: str | None


@dataclass(frozen=True)
class Output:
    label: Text
    ops: tuple[Op, ...]


@dataclass(frozen=True)
class ExampleModel:
    title: Text
    language: str
    reference: str
    outputs: tuple[Output, ...]
    reference_label: Text | None = None  # default: 參考答案 / Reference
    spoken: tuple[Text, str] | None = None  # label and text of what was said, when the reference renders it
    audio: str | None = None  # URL of the clip's audio, for a gated page
    illustration: bool = True
    ident: str | None = None


class ExampleError(ValueError):
    pass


def illustration(
    language: str,
    reference_type: str,
    reference: str,
    outputs: list[tuple[Text, str]],
    *,
    title: Text,
    reference_label: Text | None = None,
    spoken: tuple[Text, str] | None = None,
    ident: str | None = None,
) -> ExampleModel:
    """Score each output against the reference with the benchmark's scorer, and map the alignment back
    to the characters (or words) as written. Fails when the written text does not map one to one."""
    scored = score(
        Utterance(f"x{index}", language, reference, text, "illustration", reference_type)
        for index, (_, text) in enumerate(outputs)
    )
    built = []
    for (label, text), row in zip(outputs, scored.utterances, strict=True):
        refs, hyps = _units(reference, language), _units(text, language)
        ops = []
        for token in row.alignment:
            kind = OPS[token.op]
            ref = _take(refs, token.ref, language) if token.ref is not None else None
            hyp = _take(hyps, token.hyp, language) if token.hyp is not None else None
            ops.append(Op(kind, ref, hyp))
        if refs or hyps:
            raise ExampleError(f"{text!r} against {reference!r}: the written text does not map onto the scored tokens")
        built.append(Output(label, tuple(ops)))
    return ExampleModel(title, language, reference, tuple(built), reference_label, spoken, None, True, ident)


def counts(output: Output) -> tuple[int, int, int, int]:
    """Substitutions, deletions, insertions and reference length of one output."""
    kinds = [op.kind for op in output.ops]
    return kinds.count("S"), kinds.count("D"), kinds.count("I"), sum(kind != "I" for kind in kinds)


def _units(text: str, language: str) -> list[str]:
    """Characters (or words, for English) as written, without punctuation or spaces."""
    if RULES[language].metric == "wer":
        words = ("".join(ch for ch in word if unicodedata.category(ch)[0] not in "PS") for word in text.split())
        return [word for word in words if word]
    return [ch for ch in text if unicodedata.category(ch)[0] not in "PSZ" and not ch.isspace()]


def _take(units: list[str], token: str, language: str) -> str:
    size = len(token.split()) if RULES[language].metric == "wer" else len(token)
    if len(units) < size:
        raise ExampleError(f"the written text runs out before the scored token {token!r}")
    taken = units[:size]
    del units[:size]
    return " ".join(taken) if RULES[language].metric == "wer" else "".join(taken)


# Rendering ------------------------------------------------------------------------------------

UI = {
    "illustration": ("示意，不是評測資料", "Illustration, not benchmark data"),
    "clip": ("節目片段（僅供內部檢視）", "Programme clip (gated view only)"),
    "reference": ("參考答案", "Reference"),
    "S": ("替換", "substitution"),
    "D": ("刪除", "deletion"),
    "I": ("插入", "insertion"),
}


def _esc(text: str) -> str:
    return html.escape(text, quote=True)


def _both(zh: str, en: str, tag: str = "span", cls: str = "") -> str:
    extra = f" {cls}" if cls else ""
    return f'<{tag} class="l-zh{extra}">{zh}</{tag}><{tag} class="l-en{extra}" lang="en">{en}</{tag}>'


def _text(text: Text) -> str:
    return _both(_esc(text["zh"]), _esc(text["en"]))


def _mark(op: Op, words: bool) -> str:
    """One aligned unit of an output line, marked by shape as well as colour."""
    gap = " " if words else ""
    if op.kind == "=":
        return _esc(op.hyp) + gap
    if op.kind == "S":
        hidden = _both(f"（替換，原為 {_esc(op.ref)}）", f" (substituted for {_esc(op.ref)})", cls="sr-only")
        return f'<span class="op op-s">{_esc(op.hyp)}</span>{hidden}{gap}'
    if op.kind == "D":
        hidden = _both("（刪除）", " (deleted)", cls="sr-only")
        return f'<span class="op op-d"><s>{_esc(op.ref)}</s></span>{hidden}{gap}'
    hidden = _both("（插入）", " (inserted)", cls="sr-only")
    return f'<span class="op op-i">{_esc(op.hyp)}</span>{hidden}{gap}'


def _arithmetic(output: Output, language: str) -> str:
    s, d, i, n = counts(output)
    metric = RULES[language].metric.upper()
    rate = f"{(s + d + i) / n * 100:.1f}%" if n else "—"
    words = RULES[language].metric == "wer"
    zh = f"替換 {s}、刪除 {d}、插入 {i}，共 {s + d + i} 處 ÷ 參考答案 {n} {'詞' if words else '字'} = {metric} {rate}"
    unit = "words" if words else "characters"
    en = (
        f"{s} substitution{'s' * (s != 1)} + {d} deletion{'s' * (d != 1)} + {i} insertion{'s' * (i != 1)}"
        f" = {s + d + i} edits ÷ {n} reference {unit} = {metric} {rate}"
    )
    return _both(_esc(zh), _esc(en))


def render_example(model: ExampleModel) -> str:
    words = RULES[model.language].metric == "wer"
    tag = _both(*map(_esc, UI["illustration" if model.illustration else "clip"]))
    audio = f'<audio controls preload="none" src="{_esc(model.audio)}"></audio>' if model.audio else ""
    lines = []
    if model.spoken:
        label, text = model.spoken
        lines.append(f'<div class="ex-line ex-spoken"><dt>{_text(label)}</dt><dd>{_esc(text)}</dd></div>')
    reference_label = model.reference_label or dict(zip(("zh", "en"), UI["reference"], strict=True))
    lines.append(f'<div class="ex-line ex-ref"><dt>{_text(reference_label)}</dt><dd>{_esc(model.reference)}</dd></div>')
    for output in model.outputs:
        marked = "".join(_mark(op, words) for op in output.ops).rstrip()
        lines.append(
            f'<div class="ex-line ex-out"><dt>{_text(output.label)}</dt><dd class="ex-text">{marked}</dd>'
            f'<dd class="ex-math">{_arithmetic(output, model.language)}</dd></div>'
        )
    used = {op.kind for output in model.outputs for op in output.ops} - {"="}
    legend = "".join(
        f'<li><span class="op op-{kind.lower()}">{"字" if not words else "w"}</span>{_both(*map(_esc, UI[kind]))}</li>'
        for kind in "SDI"
        if kind in used
    )
    legend = f'<ul class="legend ex-legend">{legend}</ul>' if legend else ""
    ident = f' id="{_esc(model.ident)}"' if model.ident else ""
    return (
        f'<figure class="example"{ident}><p class="ex-tag">{tag}</p><p class="chart-title">{_text(model.title)}</p>'
        f'{audio}<dl class="ex-lines">{"".join(lines)}</dl>{legend}</figure>'
    )
