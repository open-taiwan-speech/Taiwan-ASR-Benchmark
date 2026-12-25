"""How often twasr's intervals cover the truth, and how often its paired test rejects a true null, by block count.

Synthetic episodes only. Each has 1,500 to 8,000 reference tokens and an error rate that varies
lognormally around 12% between episodes (CV). The "one bad episode" column makes each episode five
times worse with probability 1/8. The paired columns draw a second system whose rate in each episode is
the first's times a lognormal ratio (mean 0.75 for coverage, 1.0 for the null).

  uv run python scripts/simulate_ci_coverage.py [--trials 4000]
"""

import argparse
import math
import random

from twasr.score import _interval, _sign_flip_p

BLOCK_COUNTS = (3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 30)
RATE = 0.12


def lognormal(rng: random.Random, mean: float, cv: float) -> float:
    if not cv:
        return mean
    sigma = math.sqrt(math.log(1 + cv * cv))
    return mean * math.exp(rng.gauss(-sigma * sigma / 2, sigma))


def approx_poisson(rng: random.Random, expected: float) -> int:
    return max(0, round(rng.gauss(expected, math.sqrt(expected))))


def episodes(rng: random.Random, blocks: int, cv: float, bad: float, ratio: float | None, ratio_cv: float):
    out = []
    for _ in range(blocks):
        tokens = rng.randint(1500, 8000)
        rate = lognormal(rng, RATE, cv) * (5 if rng.random() < bad else 1)
        errors = approx_poisson(rng, tokens * rate)
        if ratio is not None:
            errors -= approx_poisson(rng, tokens * rate * lognormal(rng, ratio, ratio_cv))
        out.append((errors, tokens))
    return out


def single(blocks: int, cv: float, bad: float, trials: int, rng: random.Random) -> float:
    truth = RATE * (1 + 4 * bad)
    hits = 0
    for _ in range(trials):
        low, high = _interval(episodes(rng, blocks, cv, bad, None, 0), log_scale=True)
        hits += low <= truth <= high
    return hits / trials


def paired(blocks: int, cv: float, ratio: float, ratio_cv: float, trials: int, rng: random.Random):
    truth = RATE * (1 - ratio)
    covered = interval_rejects = test_rejects = 0
    for _ in range(trials):
        sample = episodes(rng, blocks, cv, 0, ratio, ratio_cv)
        low, high = _interval(sample, log_scale=False)
        covered += low <= truth <= high
        interval_rejects += low > 0 or high < 0
        test_rejects += _sign_flip_p([errors for errors, _ in sample]) <= 0.05
    return covered / trials, interval_rejects / trials, test_rejects / trials


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--trials", type=int, default=4000)
    args = parser.parse_args()
    print(f"{args.trials} trials per cell. Coverage of the approximate 95% interval:")
    print("blocks | CV 0.25 | CV 0.5 | CV 1.0 | CV 0.25, one bad episode | paired CV 0.5 | paired CV 1.0")
    for blocks in BLOCK_COUNTS:
        rng = random.Random(blocks)
        cells = [
            single(blocks, cv, bad, args.trials, rng) for cv, bad in ((0.25, 0), (0.5, 0), (1.0, 0), (0.25, 1 / 8))
        ]
        cells += [paired(blocks, cv, 0.75, ratio_cv, args.trials, rng)[0] for cv, ratio_cv in ((0.5, 0.15), (1.0, 0.3))]
        print(f"{blocks:6} | " + " | ".join(f"{cell:.3f}" for cell in cells), flush=True)
    print("Two systems with equal rates: share of trials the interval excludes 0 / the sign-flip test gives p <= 0.05")
    print("blocks | CV 0.5, ratio CV 0.15 | CV 1.0, ratio CV 0.3")
    for blocks in BLOCK_COUNTS:
        rng = random.Random(1000 + blocks)
        cells = [paired(blocks, cv, 1.0, ratio_cv, args.trials, rng)[1:] for cv, ratio_cv in ((0.5, 0.15), (1.0, 0.3))]
        print(f"{blocks:6} | " + " | ".join(f"{a:.3f} / {b:.3f}" for a, b in cells), flush=True)


if __name__ == "__main__":
    main()
