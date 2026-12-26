"""The scores a results page may state, and the facts and checks the copy file computes from them.

A Board holds one Entry per run with its score in each language, the paired comparisons, and the
size of the data. Sets, the leading group, facts and checks are pure functions of it.

Honesty rules that live here:
- experiments are in no set, so they reach no chart, tile or leading group;
- a run the registry marks [domain_mismatch] (trained on a different kind of speech) is in no set but
  @mismatch, so it reaches no chart, tile or leading group either; it still counts in {models};
- a run claims a language when the registry says supported or experimental;
- the leading group is the claimed run with the lowest error rate and every claimed run whose paired
  95% interval of the difference with it includes zero. A pair without an interval counts as level.

A printed number is what checks compare, and a printed difference is the difference of the two printed
rates: 97.6% and 9.2% are 88.4 points apart, never 88.5.

Episode ratios compare one run with the field episode by episode: the run's error rate on an episode
divided by the median error rate of every other run in @all (claimed or not) on the same episode.
An episode was published after a run's weights when its publication date, a Taiwan calendar date, is
later than the run's revision date in UTC+8. Episode keys stay inside the Board; no fact renders one.
"""

import operator
import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from twasr.announce.copy import BEST, CHECKS, FACTS, LANGUAGES, REVISION, parse_check, parse_fact

CLAIMED = ("supported", "experimental")
MINUS = "\u2212"
DASH = "\u2013"
NBSP = "\u00a0"
_OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge, "==": operator.eq}


class FactError(Exception):
    """A fact or check that cannot be computed from these runs."""


@dataclass(frozen=True)
class Score:
    rate: float
    ci: tuple[float, float] | None
    metric: str  # cer | wer
    claim: str  # supported | experimental | unsupported
    sent: str | None  # the language code the run sent, from the registry
    traditional: int | None
    simplified: int | None

    @property
    def claimed(self) -> bool:
        return self.claim in CLAIMED


@dataclass(frozen=True)
class Entry:
    index: int  # position in the payload's runs, which its pairs refer to
    name: str
    label: str | dict[str, str]  # one string, or zh and en
    maker: str | dict[str, str] | None  # one string, or zh and en
    model_id: str | None
    access: str | None
    experiment: bool
    contamination: dict[str, str] | None
    scores: dict[str, Score]
    speed: dict[str, Any] | None = None
    # language -> episode -> (errors, reference length), from the payload's anatomy
    episodes: dict[str, dict[str, tuple[int, int]]] = field(default_factory=dict)
    released: str | None = None  # public release date, YYYY-MM-DD
    released_about: str | None = None  # an estimated month, YYYY-MM, when the maker states no date
    revision_date: str | None = None  # date of the pinned revision's weights, UTC+8, YYYY-MM-DD
    source_url: str | None = None  # the model's page: Hugging Face, or the vendor's page for an API
    mismatch: str | None = None  # the registry's [domain_mismatch] basis: trained on another kind of speech
    date: str | None = None  # the day the run was made, YYYY-MM-DD
    license: str | None = None  # the registry's licence id for the model, such as CC-BY-NC-4.0

    def label_in(self, lang: str) -> str:
        return self.label[lang] if isinstance(self.label, dict) else self.label

    @property
    def labels(self) -> "Value":
        return Value(self.label_in("zh"), self.label_in("en"))


@dataclass(frozen=True)
class Value:
    """A computed fact: its text in each page language and, when it is a number, the number."""

    zh: str
    en: str
    num: float | None = None


def same(text: str, num: float | None = None) -> Value:
    return Value(text, text, num)


def percent(rate: float) -> str:
    return f"{rate * 100:.1f}%"


def printed(rate: float) -> Decimal:
    """A rate as the page prints it, in percent: 0.24249 is Decimal("24.2")."""
    return Decimal(f"{rate * 100:.1f}")


def rate_value(rate: float) -> "Value":
    return Value(percent(rate), percent(rate), float(printed(rate)))


def gap(high: float, low: float) -> "Value":
    """The distance in points between two rates as printed, so it always matches the two printed numbers."""
    distance = abs(printed(high) - printed(low))
    return Value(f"{distance}", f"{distance}", float(distance))


def interval(low: float, high: float, unit: str = "%") -> str:
    return f"{low * 100:.1f}{DASH}{high * 100:.1f}{unit}"


def signed(value: float) -> str:
    rounded = round(value * 100, 1)
    if rounded == 0:
        return "0.0"
    return f"{'+' if rounded > 0 else MINUS}{abs(rounded):.1f}"


def span(first: str, last: str) -> Value:
    """Two days as a range, or one day when they are the same."""
    if first == last:
        return same(first)
    return Value(f"{first} 至 {last}", f"{first} to {last}")


def join(labels: list[Value]) -> Value:
    zh, en = [label.zh for label in labels], [label.en for label in labels]
    if len(labels) == 1:
        return Value(zh[0], en[0])
    return Value("、".join(zh[:-1]) + " 與 " + zh[-1], ", ".join(en[:-1]) + " and " + en[-1])


@dataclass
class Board:
    entries: tuple[Entry, ...]
    pairs: dict[tuple[int, int, str], tuple[float | None, tuple[float, float] | None]]
    data: dict[str, tuple[int, int, float]]  # language -> clips, episodes, hours
    normaliser: str
    generated: str
    label: str | None
    warnings: dict[str, None] = field(default_factory=dict)  # ordered, without repeats
    published: dict[str, dict[str, str | None]] = field(default_factory=dict)  # language -> episode -> date
    # language -> (programmes, channels), as the dataset metadata names them, most clips first
    sources: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = field(default_factory=dict)
    clip_seconds: tuple[float, float] | None = None  # the shortest and longest scored clip, in seconds
    channels: tuple[str, ...] = ()  # the scored clips' channels in every language, most clips first
    programme_of: dict[str, dict[str, str]] = field(default_factory=dict)  # language -> episode -> programme
    # dataset version -> the runs scored on it, from each summary's dataset.version; None for a summary that has none
    dataset_versions: dict[str | None, tuple[str, ...]] = field(default_factory=dict)

    def entry(self, name: str, language: str | None = None) -> Entry:
        if name == BEST:
            if language is None:
                raise FactError(f"{BEST} needs a language")
            best = self.best(language)
            if best is None:
                raise FactError(f"no run claims {language}, so there is no {BEST}")
            return best
        for entry in self.entries:
            if entry.name == name:
                return entry
        raise FactError(f"unknown run {name!r}: not among the scored runs")

    def score(self, name: str, language: str) -> Score:
        entry = self.entry(name, language)
        if language not in entry.scores:
            raise FactError(f"{entry.name} has no score in {language}")
        return entry.scores[language]

    def members(self, name: str, language: str) -> list[Entry]:
        """A set's runs with a score in the language, by error rate. Experiments are in no set."""
        if name == "@level":
            return self.leading(language)[1:]
        runs = [entry for entry in self.entries if not entry.experiment and language in entry.scores]
        if name == "@mismatch":
            return sorted((entry for entry in runs if entry.mismatch), key=lambda entry: _order(entry, language))
        runs = [entry for entry in runs if not entry.mismatch]
        keep = {
            "@all": lambda entry: True,
            "@claimed": lambda entry: entry.scores[language].claimed,
            "@unclaimed": lambda entry: not entry.scores[language].claimed,
            "@api": lambda entry: entry.access == "api",
            "@open": lambda entry: entry.access == "open-weights",
        }[name]
        return sorted((entry for entry in runs if keep(entry)), key=lambda entry: _order(entry, language))

    def best(self, language: str) -> Entry | None:
        claimed = self.members("@claimed", language)
        return claimed[0] if claimed else None

    def leading(self, language: str) -> list[Entry]:
        """The leading group: the lowest claimed run, then every claimed run level with it, by error rate."""
        claimed = self.members("@claimed", language)
        if not claimed:
            return []
        best = claimed[0]
        return [best, *(entry for entry in claimed[1:] if self.level(best, entry, language))]

    def skipped(self, language: str) -> list[Entry]:
        """Claimed runs outside the leading group whose rate is below its highest member's: the group skips them."""
        group = self.leading(language)
        if not group:
            return []
        names = {entry.name for entry in group}
        last = group[-1].scores[language].rate
        return [
            entry
            for entry in self.members("@claimed", language)
            if entry.name not in names and entry.scores[language].rate < last
        ]

    def paired(self, a: Entry, b: Entry, language: str) -> tuple[float | None, tuple[float, float] | None]:
        """rate(a) - rate(b) and its paired 95% interval, from the payload's comparisons."""
        if (a.index, b.index, language) in self.pairs:
            return self.pairs[a.index, b.index, language]
        if (b.index, a.index, language) in self.pairs:
            difference, ci = self.pairs[b.index, a.index, language]
            return (None if difference is None else -difference), (ci and (-ci[1], -ci[0]))
        return None, None

    def level(self, a: Entry, b: Entry, language: str) -> bool:
        if a.index == b.index:
            return True
        _, ci = self.paired(a, b, language)
        if ci is None:
            self.warn(
                f"{a.name} and {b.name} have no paired interval in {language} (too few episodes or not compared);"
                " counted as cannot be told apart"
            )
            return True
        return ci[0] <= 0 <= ci[1]

    def warn(self, text: str) -> None:
        self.warnings[text] = None

    # Facts -----------------------------------------------------------------------------------

    def fact(self, text: str) -> Value:
        try:
            name, args = parse_fact(text)
        except ValueError as exc:
            raise FactError(str(exc)) from None
        return self.compute(name, args)

    def compute(self, name: str, args: list[Any]) -> Value:
        if name == "licenses":
            licences = []
            for entry in self.any_language(args[0]):
                if not entry.license:
                    raise FactError(f"{entry.name} has no licence in the registry")
                licences += [] if entry.license in licences else [entry.license]
            return join([same(licence) for licence in licences])
        if FACTS[name] and FACTS[name][0] == "set":
            return self._set_fact(name, *args)
        if name in ("rate", "ci", "per100"):
            score = self.score(*args)
            if name == "rate":
                return rate_value(score.rate)
            if name == "per100":
                return same(f"{round(score.rate * 100)}", round(score.rate * 100))
            if score.ci is None:
                raise FactError(f"{args[0]} has no 95% interval in {args[1]} (too few episodes)")
            return same(interval(*score.ci))
        if name in ("diff", "diff_ci"):
            a, b, language = args
            if name == "diff":
                return gap(self.score(a, language).rate, self.score(b, language).rate)
            _, ci = self.paired(self.entry(a, language), self.entry(b, language), language)
            if ci is None:
                raise FactError(f"{a} and {b} have no paired interval in {language}")
            low, high = signed(ci[0]), signed(ci[1])  # one unbreakable run of text, like every interval
            return Value(f"{low}{NBSP}到{NBSP}{high}", f"{low}{NBSP}to{NBSP}{high}")
        if name == "name":
            return self.entry(args[0], args[1] if len(args) > 1 else None).labels
        if name in ("clips", "episodes", "hours"):
            (scope,) = args
            rows = self.data.values() if scope == "total" else [self._data(scope)]
            column = ("clips", "episodes", "hours").index(name)
            total = sum(row[column] for row in rows)
            return same(f"{total:.1f}" if name == "hours" else f"{total}", total)
        if name in ("models", "experiments"):
            count = sum(entry.experiment == (name == "experiments") for entry in self.entries)
            return same(f"{count}", count)
        if name in ("open_models", "api_models"):  # the models fact, split by how a model is obtained
            access = "open-weights" if name == "open_models" else "api"
            count = sum(entry.access == access and not entry.experiment for entry in self.entries)
            return same(f"{count}", count)
        if name == "count_experimental":  # cells the registry marks experimental, in every run the page shows
            count = sum(score.claim == "experimental" for entry in self.entries for score in entry.scores.values())
            return same(f"{count}", count)
        if name == "mismatched":
            count = sum(bool(entry.mismatch) and not entry.experiment for entry in self.entries)
            return same(f"{count}", count)
        if name in ("predates_all", "count_predates_all"):
            runs = self.predating()
            if name == "count_predates_all":
                return same(f"{len(runs)}", len(runs))
            if not runs:
                raise FactError("no run's weights predate every episode")
            return join([entry.labels for entry in runs])
        if name == "count_after_revision":
            run, language = args
            episodes = self.entry(run, language).episodes.get(language) or {}
            count = len(self.after(language, self.revision_date(run, language), episodes))
            return same(f"{count}", count)
        if name == "episode_ratio":
            run, language, which, *day = args
            ratios = self.episode_ratios(run, language)
            if which == "after":
                day = [self.revision_date(run, language) if day[0] == REVISION else day[0]]
                later = sorted(ratios[episode] for episode in self.after(language, day[0], ratios))
                if not later:
                    raise FactError(f"no {language} episode of {run} was published after {day[0]}")
                if len(later) > 1:  # several episodes: their range
                    text = f"{later[0]:.2f}{DASH}{later[-1]:.2f}"
                    return Value(text, text, None)
                value = later[0]
            else:
                values = list(ratios.values())
                value = {"min": min, "max": max, "median": statistics.median}[which](values)
            return same(f"{value:.2f}", value)
        if name == "revision_date":
            return same(self.revision_date(args[0], None))
        if name == "published_range":
            (language,) = args
            self._data(language)
            dates = [str(day)[:10] if day else None for day in self.published.get(language, {}).values()]
            if not dates or None in dates:
                raise FactError(f"some {language} episodes have no publication date")
            return span(min(dates), max(dates))
        if name == "published_months":
            (scope,) = args
            languages = list(self.data) if scope == "total" else [scope]
            months = []
            for language in languages:
                self._data(language)
                days = list(self.published.get(language, {}).values())
                if not days or None in days:
                    raise FactError(f"some {language} episodes have no publication date")
                months += [str(day)[:7] for day in days]
            return span(min(months), max(months))
        if name == "channels":
            (scope,) = args
            if scope != "total":
                self._data(scope)
            names = self.channels if scope == "total" else self.sources.get(scope, ((), ()))[1]
            if not names:
                raise FactError(f"the dataset metadata names no channel for {scope}")
            return join([same(channel) for channel in names])
        if name == "programmes":
            (language,) = args
            self._data(language)
            count = len(self.sources.get(language, ((), ()))[0])
            if not count:
                raise FactError(f"the dataset metadata names no programme for {language}")
            return same(f"{count}", count)
        if name in ("programme", "programme_share"):
            language, n = args
            shares = self.programme_shares(language)
            if n > len(shares):
                raise FactError(f"{language} has {len(shares)} programmes, so there is no programme {n}")
            programme, share = shares[n - 1]
            return same(programme) if name == "programme" else same(f"{share:.0f}%", share)
        if name == "episode_share":
            (language,) = args
            lengths = self.reference_lengths(language)
            share = 100 * max(lengths.values()) / sum(lengths.values())
            return same(f"{share:.0f}%", share)
        if name in ("clip_min", "clip_max"):
            if not self.clip_seconds:
                raise FactError("the dataset gives no clip durations")
            seconds = self.clip_seconds[name == "clip_max"]
            return same(f"{seconds:.1f}", seconds)
        if name == "run_dates":
            dates = [entry.date for entry in self.entries]
            if not dates or None in dates:
                missing = sum(day is None for day in dates)
                raise FactError(f"{missing} of {len(dates)} runs record no date, so when the models ran is unknown")
            return span(min(dates), max(dates))
        if name == "others":
            count = len(self.others(self.entry(*args), args[1]))
            return same(f"{count}", count)
        if name == "episodes_after":
            language, day = args
            count = len(self.after(language, day, self.published.get(language, {})))
            return same(f"{count}", count)
        if name == "dataset_version":
            return same(self.dataset_version())
        if name == "normaliser":
            return same(self.normaliser)
        if name == "generated":
            return same(self.generated)
        return Value(self.label or "評測結果", self.label or "Results")

    def reference_lengths(self, language: str) -> dict[str, int]:
        """Each scored episode's reference length in the language's metric unit (characters or words)."""
        self._data(language)
        lengths: dict[str, int] = {}
        for entry in self.entries:
            for episode, (_, length) in entry.episodes.get(language, {}).items():
                if lengths.setdefault(episode, length) != length:
                    raise FactError(f"{language}: the runs disagree on how long the references of {episode} are")
        if not lengths or not sum(lengths.values()):
            raise FactError(f"no run gives the reference lengths of {language}'s episodes")
        return lengths

    def programme_shares(self, language: str) -> list[tuple[str, float]]:
        """The language's programmes, each with its share (percent) of the scored reference, largest first."""
        lengths = self.reference_lengths(language)
        programmes = self.programme_of.get(language, {})
        if set(lengths) - set(programmes):
            raise FactError(f"the dataset metadata names no programme for some of {language}'s episodes")
        totals: Counter = Counter()
        for episode, length in lengths.items():
            totals[programmes[episode]] += length
        whole = sum(totals.values())
        return sorted(((name, 100 * count / whole) for name, count in totals.items()), key=lambda kv: (-kv[1], kv[0]))

    def dataset_version(self) -> str:
        """The one dataset version every run was scored on. Never a guess: runs that disagree, or a summary that
        records no version (scored on a dataset without a build report), make it an error."""
        known = sorted(version for version in self.dataset_versions if version is not None)
        if len(known) > 1:
            listed = "; ".join(f"{version}: {', '.join(self.dataset_versions[version])}" for version in known)
            raise FactError(f"the runs were scored on different dataset versions ({listed}); build from one version")
        if None in self.dataset_versions:
            runs = ", ".join(self.dataset_versions[None])
            raise FactError(f"{runs}: scored on a dataset that records no version, so the dataset version is unknown")
        if not known:
            raise FactError("no run records a dataset version")
        return known[0]

    def any_language(self, set_name: str) -> list[Entry]:
        """A set's runs in any language, in table order. An error when it is empty."""
        found = {entry.index: entry for code in LANGUAGES for entry in self.members(set_name, code)}
        if not found:
            raise FactError(f"the set {set_name} is empty in every language")
        return [entry for _, entry in sorted(found.items())]

    def revision_date(self, run: str, language: str | None) -> str:
        entry = self.entry(run, language)
        if not entry.revision_date:
            raise FactError(f"{entry.name} has no revision date in the registry")
        return entry.revision_date

    def others(self, entry: Entry, language: str) -> list[Entry]:
        """The runs an episode ratio is taken against: every other run in @all for the language."""
        return [other for other in self.members("@all", language) if other.index != entry.index]

    def predating(self) -> list[Entry]:
        """Runs in @all whose weights predate every scored episode, in table order; a run without a date is not."""
        dates = [str(day)[:10] for episodes in self.published.values() for day in episodes.values()]
        if not dates or not all(day and day != "None" for day in dates):
            raise FactError("some episodes have no publication date, so which weights predate them is unknown")
        first = min(dates)
        runs = {entry.index: entry for code in self.published for entry in self.members("@all", code)}
        return [entry for _, entry in sorted(runs.items()) if entry.revision_date and entry.revision_date < first]

    def episode_ratios(self, run: str, language: str) -> dict[str, float]:
        """Episode -> the run's error rate there divided by the median of the other runs' rates there."""
        entry = self.entry(run, language)
        self.score(entry.name, language)
        episodes = entry.episodes.get(language) or {}
        if not episodes:
            raise FactError(f"{entry.name} has no per-episode counts in {language}")
        others = self.others(entry, language)
        if not others:
            raise FactError(f"no other run was scored in {language}, so there is nothing to compare with")
        ratios = {}
        for episode, (errors, length) in episodes.items():
            rates = [
                other.episodes[language][episode][0] / other.episodes[language][episode][1]
                for other in others
                if episode in other.episodes.get(language, {}) and other.episodes[language][episode][1]
            ]
            if len(rates) < len(others):
                self.warn(
                    f"episode ratio of {entry.name} in {language}: {len(others) - len(rates)} of the other runs "
                    "lack an episode it has; its median is over fewer runs"
                )
            median = statistics.median(rates) if rates else 0.0
            if not length or not median:
                raise FactError(f"an episode in {language} has no errors in the other runs, so no ratio")
            ratios[episode] = errors / length / median
        return ratios

    def after(self, language: str, day: str, episodes: dict[str, Any]) -> list[str]:
        """The episodes among these published after the day. Every episode must have a date."""
        dates = self.published.get(language, {})
        missing = [episode for episode in episodes if not dates.get(episode)]
        if missing:
            raise FactError(f"{len(missing)} {language} episodes have no publication date, so 'after' is unknown")
        return [episode for episode in episodes if str(dates[episode])[:10] > day]

    def _data(self, language: str) -> tuple[int, int, float]:
        if language not in self.data:
            raise FactError(f"no run was scored in {language}")
        return self.data[language]

    def _set_fact(self, name: str, set_name: str, language: str, *extra: Any) -> Value:
        runs = self.members(set_name, language)
        rates = [entry.scores[language].rate for entry in runs]
        if name == "count":
            return same(f"{len(runs)}", len(runs))
        if name == "count_within":
            count = sum(rate - rates[0] <= extra[0] / 100 + 1e-12 for rate in rates)
            return same(f"{count}", count)
        if name in ("count_above", "count_below"):
            limit = extra[0] / 100
            count = sum(rate > limit if name == "count_above" else rate < limit for rate in rates)
            return same(f"{count}", count)
        if not runs:
            raise FactError(f"the set {set_name} is empty in {language}")
        if name == "names":
            return join([entry.labels for entry in runs])
        if name == "min":
            return rate_value(rates[0])
        if name == "max":
            return rate_value(rates[-1])
        if name == "range":
            return same(interval(rates[0], rates[-1]))
        if name == "spread":
            return gap(rates[-1], rates[0])
        if name == "lead":
            if len(rates) < 2:
                raise FactError(f"the set {set_name} has one run in {language}, so no lead")
            return gap(rates[1], rates[0])
        (n,) = extra  # nth
        if n > len(rates):
            raise FactError(f"the set {set_name} has {len(rates)} runs in {language}, not {n}")
        return rate_value(rates[n - 1])

    # Checks ----------------------------------------------------------------------------------

    def check(self, text: str) -> bool:
        try:
            kind, args = parse_check(text)
        except ValueError as exc:
            raise FactError(str(exc)) from None
        if kind == "compare":
            left, op, right = args
            value = self.compute(*left).num
            other = right if isinstance(right, float) else self.compute(*right).num
            if value is None or other is None:
                raise FactError(f"{text}: a side is not a single number, so it cannot be compared")
            return _OPS[op](value, other)
        assert kind in CHECKS
        if kind in ("level", "separable", "lower"):
            a, b, language = args
            first, second = self.entry(a, language), self.entry(b, language)
            self.score(first.name, language), self.score(second.name, language)
            level = self.level(first, second, language)
            if kind == "level":
                return level
            if kind == "separable":
                return not level
            return not level and first.scores[language].rate < second.scores[language].rate
        if kind == "lowest":
            run, set_name, language = args
            runs = self.members(set_name, language)
            return bool(runs) and runs[0].name == self.entry(run, language).name
        if kind in ("above", "below"):
            run, language, limit = args
            rate = self.score(run, language).rate * 100
            return rate > limit if kind == "above" else rate < limit
        if kind in ("claims", "unclaimed"):
            run, language = args
            return self.score(run, language).claimed == (kind == "claims")
        if kind == "experimental":
            run, language = args
            return self.score(run, language).claim == "experimental"
        if kind in ("episode_ratio_below", "episode_ratio_above"):
            run, language, limit = args
            ratios = self.episode_ratios(run, language).values()
            return all(ratio < limit if kind == "episode_ratio_below" else ratio > limit for ratio in ratios)
        if kind == "noncommercial":  # every run's licence is a Creative Commons NonCommercial one
            return all(re.search(r"-NC(-|$)", entry.license or "") for entry in self.any_language(args[0]))
        set_a, set_b, language = args  # level_best
        runs_a, runs_b = self.members(set_a, language), self.members(set_b, language)
        if not runs_a or not runs_b:
            raise FactError(f"{set_a if not runs_a else set_b} is empty in {language}")
        return self.level(runs_a[0], runs_b[0], language)


def _order(entry: Entry, language: str) -> tuple[float, str]:
    return entry.scores[language].rate, entry.name
